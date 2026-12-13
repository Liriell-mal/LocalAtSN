import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from atsn.document import original_document, build_document, verify_document, current_document, content
from atsn.engine import Manager
from atsn.server import export_path
from atsn.storage import Store, read, write
from atsn.reconstruct import extractive as reconstruct
from test_core import sample, LocalModel


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.source = sample()
        self.notes = reconstruct(self.source, LocalModel())
        self.original = original_document(self.source, self.notes)
        self.blocks = [content(b) for b in self.original["blocks"]]
        self.body = next(i for i, b in enumerate(self.blocks) if b["kind"] == "paragraph")

    def test_roundtrip_original_and_separate_manual_version(self):
        self.assertEqual(verify_document(self.source, self.notes, self.original), self.original)
        original_notes = copy.deepcopy(self.notes)
        self.blocks[self.body]["runs"] = [{"text": "Edited amount 82731", "bold": True, "italic": True}]
        doc = build_document(self.original, self.blocks, 1)
        self.assertTrue(doc["user_modified"])
        self.assertEqual(doc["blocks"][self.body]["verification"], "user-modified-unverified")
        self.assertEqual(doc["blocks"][self.body]["sources"], [])
        self.assertEqual(verify_document(self.source, self.notes, doc), doc)
        self.assertEqual(self.notes, original_notes)

    def test_all_formats_and_user_text_are_data(self):
        for kind, level in (("heading", 1), ("heading", 2), ("heading", 3), ("paragraph", 0), ("bullet", 0), ("number", 0)):
            block = {"id": "new", "kind": kind, "level": level, "origins": [],
                     "runs": [{"text": '<script>alert("text only")</script>', "bold": True, "italic": False}]}
            doc = build_document(self.original, [block], 1)
            self.assertTrue(doc["blocks"][0]["user_modified"])
            self.assertEqual(doc["blocks"][0]["sources"], [])
            self.assertEqual(len(doc["removed_original_blocks"]), len(self.blocks))

    def test_provenance_cannot_be_forged_and_edited_body_is_not_span_verified(self):
        self.blocks[self.body].update(user_modified=False, verification="source-span-verified", sources=[])
        self.blocks[self.body]["runs"][0]["text"] = "Unsupported user sentence"
        doc = build_document(self.original, self.blocks, 1)
        self.assertTrue(doc["blocks"][self.body]["user_modified"])
        doc["blocks"][self.body]["user_modified"] = False
        with self.assertRaisesRegex(ValueError, "PROVENANCE"):
            verify_document(self.source, self.notes, doc)

    def test_unknown_reference_and_duplicate_ids_rejected(self):
        invalid = copy.deepcopy(self.blocks); invalid[0]["origins"] = ["nonexistent"]
        with self.assertRaisesRegex(ValueError, "REFERENCE"):
            build_document(self.original, invalid, 1)
        with self.assertRaisesRegex(ValueError, "BLOCK_ID"):
            build_document(self.original, self.blocks + [self.blocks[0]], 1)

    def test_formatting_keeps_citations_but_pasted_split_or_new_wording_does_not(self):
        body = self.blocks[self.body]
        body["runs"][0]["bold"] = True
        formatted = build_document(self.original, self.blocks, 1)
        self.assertTrue(formatted["blocks"][self.body]["sources"])
        self.assertEqual(formatted["blocks"][self.body]["verification"], "user-modified-unverified")
        body["runs"][0]["text"] = body["runs"][0]["text"][:10]
        split = copy.deepcopy(body); split["id"] = "new_fragment"
        pasted = copy.deepcopy(body); pasted["id"] = "new_paste"; pasted["runs"][0]["text"] = "Unsupported pasted text"
        # Even a malicious client cannot turn lineage into a source citation.
        doc = build_document(self.original, self.blocks + [split, pasted], 2)
        self.assertEqual(doc["blocks"][self.body]["sources"], [])
        self.assertEqual(doc["blocks"][-1]["sources"], [])
        self.assertEqual(doc["blocks"][-2]["sources"], [])

    def test_reorder_deletion_and_restore_have_distinct_status(self):
        reordered = build_document(self.original, list(reversed(self.blocks)), 1)
        self.assertTrue(reordered["user_modified"])
        self.assertFalse(any(b["user_modified"] for b in reordered["blocks"]))
        restored = build_document(self.original, self.blocks, 2)
        self.assertFalse(restored["user_modified"])
        self.assertEqual(build_document(self.original, [], 3)["removed_original_blocks"], [b["id"] for b in self.blocks])

    def test_wrong_ai_or_source_version_rejected(self):
        doc = copy.deepcopy(self.original); doc["ai_sha256"] = "changed"
        with self.assertRaisesRegex(ValueError, "VERSION"):
            verify_document(self.source, self.notes, doc)


class DocumentStorageTests(unittest.TestCase):
    def setUp(self):
        DocumentTests.setUp(self)
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "jobs")
        self.job = self.store.create("synthetic.json", "automatic", "test")
        self.id = self.job["id"]; self.path = self.store.job(self.id)
        write(self.path / "transcript.json", self.source); write(self.path / "notes.json", self.notes)
        self.store.update(self.id, transcript=True, notes=True)
        self.manager = Manager(self.store); self.addCleanup(self.manager.close)

    def save_edit(self):
        self.blocks[self.body]["runs"][0]["text"] = "Manual sentence"
        return self.manager.save_document(self.id, self.blocks, self.original["sha256"])

    def test_save_reload_and_compare_and_swap_preserve_original(self):
        raw = (self.path / "notes.json").read_bytes()
        saved = self.save_edit()
        self.assertEqual(current_document(self.path)[0], saved)
        self.assertEqual((self.path / "notes.json").read_bytes(), raw)
        with self.assertRaisesRegex(ValueError, "CONFLICT"):
            self.manager.save_document(self.id, [], self.original["sha256"])
        self.assertEqual(current_document(self.path)[0], saved)

    def test_rc1_draft_migration_preserves_text_but_removes_unsupported_citations(self):
        from atsn.schema import fingerprint
        old = copy.deepcopy(self.original)
        old["schema"] = "localatsn.document.v1"
        old["blocks"][self.body]["runs"][0]["text"] = "Existing RC1 manual correction"
        old["revision"] = 2
        for key in ("warnings", "architecture", "fallback_used", "sha256"):
            old.pop(key, None)
        old["sha256"] = fingerprint(old)
        write(self.path / "notes-edited.json", old)
        projected = current_document(self.path)[0]
        self.assertEqual(projected["blocks"][self.body]["runs"][0]["text"], "Existing RC1 manual correction")
        self.assertFalse(projected["blocks"][self.body]["sources"])
        self.assertEqual(read(self.path / "notes-edited.json"), old)  # GET cannot race a save by writing.
        self.assertEqual(projected["revision"], 3)

    def test_pdf_invalidated_and_mismatched_sidecar_rejected(self):
        saved = self.save_edit()
        (self.path / "notes_pdf.pdf").write_bytes(b"%PDF stale")
        write(self.path / "notes_pdf.version.json", {"source_sha256": self.source["sha256"],
              "notes_sha256": self.notes["sha256"], "document_sha256": self.original["sha256"]})
        with self.assertRaisesRegex(ValueError, "DOCUMENT_VERSION"):
            export_path(self.path, "notes.pdf")
        self.manager.save_document(self.id, self.blocks, saved["sha256"])
        self.assertFalse((self.path / "notes_pdf.pdf").exists())

    def test_pdf_regeneration_runs_only_pdf_stage(self):
        saved = self.save_edit()
        with patch.object(self.manager, "_stage", return_value=True) as stage:
            self.manager.preview_document(self.id, saved["sha256"])
            self.manager.thread.join(3)
        stage.assert_called_once_with(self.id, "notes_pdf")

    def test_regeneration_and_transcript_edits_cannot_silently_replace_draft(self):
        self.save_edit()
        with self.assertRaisesRegex(ValueError, "NOTES_EDITS_PRESENT"):
            self.manager.launch(self.id, retry=True)
        with self.assertRaisesRegex(ValueError, "NOTES_EDITS_PRESENT"):
            self.manager.correct(self.id, {}, self.source["sha256"])

    def test_cleanup_removes_both_versions_with_history_off(self):
        self.save_edit()
        self.assertFalse(self.store.get(self.id)["history"])
        self.manager.delete(self.id)
        self.assertFalse(self.path.exists())

    def test_export_confirmation_cleans_temporary_data_but_keeps_history_and_external_files(self):
        saved = self.save_edit()
        outside = Path(self.temp.name) / "user-export.pdf"; outside.write_bytes(b"export")
        with self.assertRaisesRegex(ValueError, "CONFIRM_EXPORTS"):
            self.manager.confirm_export(self.id, self.source["sha256"], saved["sha256"], False)
        with self.assertRaisesRegex(ValueError, "CONFLICT"):
            self.manager.confirm_export(self.id, self.source["sha256"], "stale", True)
        self.store.update(self.id, history=True)
        self.assertFalse(self.manager.confirm_export(self.id, self.source["sha256"], saved["sha256"], True)["removed"])
        self.assertTrue(self.path.exists())
        self.store.update(self.id, history=False)
        self.assertTrue(self.manager.confirm_export(self.id, self.source["sha256"], saved["sha256"], True)["removed"])
        self.assertFalse(self.path.exists()); self.assertEqual(outside.read_bytes(), b"export")

    def test_edit_while_worker_active_rejected(self):
        self.manager.active = self.id
        try:
            with self.assertRaisesRegex(ValueError, "WAIT_FOR_JOB"):
                self.save_edit()
        finally:
            self.manager.active = None
