"""Synthetic files only. Exercise the real job manager with stubbed recognition/PDF stages."""
import hashlib
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from atsn.engine import Manager
from atsn.media import identity, preview, reclaim
from atsn.schema import transcript
from atsn.storage import Store, read, write


def fixture(store, owned=True, history=True):
    key = store.create("example.mp4", "transcription", "", history)["id"]
    path = store.job(key)
    upload = path / "input.mp4"
    upload.write_bytes(b"x" * 100000)
    wav = path / "asr-regions" / ("a" * 32) / "audio.wav"
    wav.parent.mkdir(parents=True)
    with wave.open(str(wav), "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", ""))
        stream.writeframes(bytes(32000))
    write(path / "asr-measurements.json", {"playback_wav": wav.relative_to(path).as_posix(),
                                           "source_unchanged": True, "source_mtime_unchanged": True})
    source = transcript([{"text": "Test", "start": 0, "end": 1}], 1)
    for name in ("raw", "transcript-v0", "transcript"):
        write(path / (name + ".json"), source)
    pdf = b"%PDF-1.4\nsynthetic\n%%EOF"
    (path / "transcript_pdf.pdf").write_bytes(pdf)
    write(path / "transcript_pdf.version.json", {"source_sha256": source["sha256"],
                                                  "pdf_sha256": hashlib.sha256(pdf).hexdigest()})
    marker = {"name": upload.name, "identity": identity(upload)} if owned else None
    store.update(key, media_file=upload.name, owned_upload=marker, transcript=True,
                 source_sha256=source["sha256"], status="complete")
    return key, upload, wav


class MediaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name) / "jobs")
        self.manager = Manager(self.store)

    def run_job(self, key, stage=lambda *_: True):
        with patch.object(self.manager, "_stage", side_effect=stage):
            self.manager.launch(key)
            self.manager.thread.join(5)
            self.assertIsNone(self.manager.active)

    def test_repeated_history_and_off(self):
        original = self.store.root.parent / "example.mp4"
        download = self.store.root.parent / "saved.pdf"
        original.write_bytes(b"x" * 100000)
        download.write_bytes(b"saved")
        other, untouched, _ = fixture(self.store)
        self.store.update(other, status="interrupted")
        for history in [True] * 8 + [False]:
            key, upload, wav = fixture(self.store, history=history)
            self.run_job(key)
            self.assertFalse(upload.exists())
            meta = self.store.get(key)
            self.assertEqual(upload.parent / meta["media_file"], wav)
            plan = preview(self.store, key)
            self.assertEqual(plan["bytes"], 32044)
            self.manager.confirm_export(key, meta["source_sha256"], None, True, history, plan["token"])
            self.assertFalse(wav.exists())
            self.assertEqual(upload.parent.exists(), history)
            if history:
                self.assertEqual(read(upload.parent / "transcript.json")["sha256"], meta["source_sha256"])
                self.assertTrue((upload.parent / "transcript_pdf.pdf").is_file())
        self.assertEqual(list(self.store.root.rglob("input.mp4")), [untouched])
        self.assertEqual(original.read_bytes(), b"x" * 100000)
        self.assertEqual(download.read_bytes(), b"saved")

    def test_failed_cancelled_interrupted_retry(self):
        key, upload, wav = fixture(self.store)
        self.run_job(key, lambda *_: False)
        self.assertEqual(self.store.get(key)["status"], "error")
        self.run_job(key, lambda *_: self.manager.cancel(key))
        self.assertEqual(self.store.get(key)["status"], "cancelled")
        self.store.update(key, status="transcribing")
        self.manager = Manager(self.store)
        self.assertEqual(self.store.get(key)["status"], "interrupted")
        with self.assertRaises(ValueError):
            preview(self.store, key)
        self.assertTrue(upload.exists() and wav.exists())
        self.run_job(key)
        self.assertFalse(upload.exists())
        self.assertTrue(wav.exists())

    def test_legacy_and_changed_preview(self):
        key, upload, wav = fixture(self.store, owned=False)
        self.run_job(key)
        plan = preview(self.store, key)
        self.assertEqual(plan["bytes"], 132044)
        upload.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            reclaim(self.store, key, token=plan["token"])
        self.assertTrue(upload.exists() and wav.exists())

    def test_smaller_upload_retained_across_pdf_retries(self):
        key, upload, wav = fixture(self.store)
        upload.write_bytes(b"s" * 10000)
        self.store.update(key, owned_upload={"name": upload.name, "identity": identity(upload)})
        self.run_job(key)
        self.run_job(key)
        self.assertTrue(upload.exists())
        self.assertFalse(wav.exists())
        self.assertFalse(self.store.get(key)["media_cleanup_pending"])
        self.assertEqual(preview(self.store, key)["bytes"], 10000)

    def test_history_off_requires_fresh_plan_and_current_saved_pdf(self):
        key, upload, wav = fixture(self.store, owned=False, history=False)
        sha = self.store.get(key)["source_sha256"]
        with self.assertRaisesRegex(ValueError, "MEDIA_PREVIEW_CHANGED"):
            self.manager.confirm_export(key, sha, None, True, False)
        plan = preview(self.store, key)
        (upload.parent / "transcript_pdf.pdf").write_bytes(b"%PDF-1.4\nchanged\n%%EOF")
        with self.assertRaisesRegex(ValueError, "INVALID_SAVED_PDF"):
            self.manager.confirm_export(key, sha, None, True, False, plan["token"])
        self.assertTrue(upload.exists() and wav.exists())

    def test_unknown_files_survive_and_review_keeps_both_media(self):
        key, upload, wav = fixture(self.store)
        self.store.update(key, mode="supervised")
        unrelated = upload.parent / "audio.wav"
        unrelated.write_bytes(b"not a decoder file")
        self.run_job(key)
        self.assertEqual(self.store.get(key)["status"], "review")
        self.assertTrue(upload.exists() and wav.exists())
        self.store.update(key, mode="transcription")
        self.run_job(key)
        plan = preview(self.store, key)
        reclaim(self.store, key, token=plan["token"])
        self.assertEqual(unrelated.read_bytes(), b"not a decoder file")

    def test_changed_upload_and_truncated_playback_block_compaction(self):
        for change_upload in (True, False):
            key, upload, wav = fixture(self.store)
            if change_upload:
                upload.write_bytes(b"replacement")
            else:
                wav.write_bytes(wav.read_bytes()[:64])
            self.run_job(key)
            self.assertTrue(self.store.get(key)["media_cleanup_pending"])
            self.assertTrue(upload.exists() and wav.exists())

    def test_partial_notes_and_stale_edited_pdf_keep_media(self):
        from atsn.document import original_document, build_document, content
        from atsn.reconstruct import extractive
        from test_core import LocalModel
        key, upload, wav = fixture(self.store)
        path = upload.parent
        source = read(path / "transcript.json")
        notes = extractive(source, LocalModel())
        write(path / "notes.json", notes)
        original = original_document(source, notes)
        blocks = [content(block) for block in original["blocks"]]
        blocks[-1]["runs"][0]["bold"] = True
        draft = build_document(original, blocks, 1)
        write(path / "notes-edited.json", draft)
        (path / "notes_pdf.pdf").write_bytes(b"%PDF-1.4\nnotes\n%%EOF")
        version = {"source_sha256": source["sha256"], "notes_sha256": notes["sha256"],
                   "document_sha256": original["sha256"]}
        write(path / "notes_pdf.version.json", version)
        self.store.update(key, mode="automatic", notes=True, reconstruction_status="partial")
        with self.assertRaisesRegex(ValueError, "KEEP_MEDIA_FOR_RECOVERY"):
            preview(self.store, key)
        self.store.update(key, reconstruction_status="complete")
        with self.assertRaisesRegex(ValueError, "EXPORT_DOCUMENT_VERSION_MISMATCH"):
            preview(self.store, key)
        self.assertTrue(wav.exists() and upload.exists())
        write(path / "notes_pdf.version.json", dict(version, document_sha256=draft["sha256"]))
        plan = preview(self.store, key)
        reclaim(self.store, key, token=plan["token"])
        self.assertEqual(read(path / "notes-edited.json"), draft)
        self.assertTrue((path / "notes_pdf.pdf").exists())

    def test_invalid_export_and_hard_link(self):
        key, upload, wav = fixture(self.store)
        (upload.parent / "transcript_pdf.pdf").write_bytes(b"%PDF-1.4")
        self.run_job(key)
        self.assertTrue(upload.exists() and wav.exists())
        self.assertTrue(self.store.get(key)["media_cleanup_pending"])
        key, upload, wav = fixture(self.store)
        # Windows can restrict hardlink creation. Simulate its stat result.
        with patch("atsn.media.local_path") as checked:
            checked.return_value.stat.return_value.st_nlink = 2
            with self.assertRaisesRegex(ValueError, "UNSAFE_MEDIA"):
                identity(upload)
        self.assertTrue(upload.exists() and wav.exists())
