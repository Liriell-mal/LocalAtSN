import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from atsn.config import ROOT
from atsn.engine import Manager, worker
from atsn.storage import Store, read, write
from test_core import sample


class JobTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(); self.addCleanup(self.temporary.cleanup)
        self.store = Store(Path(self.temporary.name) / "jobs")
        self.job = self.store.create("source.json", "automatic", "test")
        self.identifier = self.job["id"]; self.path = self.store.job(self.identifier)
        write(self.path / "transcript.json", sample())
        self.store.update(self.identifier, transcript=True)
        self.manager = Manager(self.store)
        self.addCleanup(self.manager.close)

    def test_only_one_job_runs(self):
        entered, release = threading.Event(), threading.Event()
        def wait_stage(identifier, stage):
            entered.set(); release.wait(5); return False
        with patch.object(self.manager, "_stage", side_effect=wait_stage):
            self.manager.launch(self.identifier); self.assertTrue(entered.wait(2))
            with self.assertRaisesRegex(ValueError, "ANOTHER_JOB"):
                self.manager.launch(self.identifier)
            release.set(); self.manager.thread.join(3)

    def test_cancel_retains_source(self):
        entered = threading.Event()
        def wait_stage(identifier, stage):
            entered.set(); self.manager.cancelled.wait(5); return False
        with patch.object(self.manager, "_stage", side_effect=wait_stage):
            self.manager.launch(self.identifier); self.assertTrue(entered.wait(2))
            self.manager.cancel(self.identifier); self.manager.thread.join(3)
        self.assertEqual(self.store.get(self.identifier)["status"], "cancelled")
        self.assertEqual(read(self.path / "transcript.json"), sample())

    def test_pdf_failure_does_not_prevent_notes(self):
        calls = []
        def stage(identifier, name):
            calls.append(name)
            if name == "transcript_pdf":
                self.store.update(identifier, status="error", error="PDF_FONT_UNSUPPORTED_CHARACTER_EXPORT_JSON")
                return False
            if name == "notes":
                self.store.update(identifier, notes=True)
            return True
        with patch.object(self.manager, "_stage", side_effect=stage):
            self.manager.launch(self.identifier); self.manager.thread.join(3)
        self.assertEqual(calls, ["transcript_pdf", "notes", "notes_pdf"])
        self.assertTrue(self.store.get(self.identifier)["notes"])
        self.assertEqual(self.store.get(self.identifier)["status"], "error")

    def test_pdf_only_does_not_claim_missing_notes_complete(self):
        with patch.object(self.manager, "_stage", return_value=True):
            self.manager.launch(self.identifier, pdf_only=True); self.manager.thread.join(3)
        self.assertEqual(self.store.get(self.identifier)["status"], "transcribed")

    def test_worker_publishes_reconstruction_warnings_and_fallback_for_the_ui(self):
        class UnavailableWriter:
            context = 32768
            identity = {'name':'test-double'}
            calls = []
            def generate(self, *args, **kwargs):
                raise ValueError('MODEL_OUTPUT_INCOMPLETE')
            def unload(self):
                pass
        with patch('atsn.engine.Ollama', return_value=UnavailableWriter()):
            worker(self.store.root, self.identifier, 'notes')
        meta = self.store.get(self.identifier)
        self.assertTrue(meta['notes'])
        self.assertTrue(meta['fallback_used'])
        self.assertEqual(meta['content_mode'], 'extractive-fallback')
        self.assertEqual(meta['reconstruction_status'], 'failed')
        self.assertEqual(meta['semantic_acceptance'], 'pending_independent_review')
        self.assertIn('EXTRACTIVE_FALLBACK_USED', meta['note_warning_codes'])
        self.assertGreater(meta['note_warnings'], 0)
        self.assertEqual(read(self.path / 'notes.json')['source_sha256'], sample()['sha256'])

    def test_supervised_requires_explicit_review(self):
        self.store.update(self.identifier, mode="supervised")
        with self.assertRaisesRegex(ValueError, "VALIDATE_CORRECTIONS"):
            self.manager.launch(self.identifier, retry=True)

    def test_delete_while_running_is_refused(self):
        self.manager.active = self.identifier
        with self.assertRaisesRegex(ValueError, "CANCEL_BEFORE"):
            self.manager.delete(self.identifier)
        self.manager.active = None

    def test_interprocess_metadata_updates_do_not_lose_fields(self):
        # Two separate Python processes, each updating distinct keys repeatedly.
        code = "import sys; sys.path.insert(0,sys.argv[1]); from atsn.storage import Store; s=Store(sys.argv[2]); [s.update(sys.argv[3],**{sys.argv[4]+str(i):i}) for i in range(25)]"
        processes = [subprocess.Popen([sys.executable, "-I", "-B", "-S", "-c", code, str(ROOT), str(self.store.root), self.identifier, prefix],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) for prefix in ("a", "b")]
        for process in processes:
            _, stderr = process.communicate(timeout=20)
            self.assertEqual(process.returncode, 0, stderr.decode())
        result = self.store.get(self.identifier)
        for prefix in ("a", "b"):
            for i in range(25):
                self.assertEqual(result[prefix + str(i)], i)
