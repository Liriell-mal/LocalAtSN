import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from atsn.server import LocalServer
from atsn.storage import Store, write, read
from test_core import sample


class HTTPTests(unittest.TestCase):
    def test_cleanup_needs_preview_and_confirmation(self):
        from test_media import fixture
        key, upload, wav = fixture(self.server.store, owned=False)
        url = "/api/jobs/" + key + "/"
        self.server.manager.active = key
        self.assertNotEqual(self.request("POST", url + "media-preview", {})[0], 200)
        self.server.manager.active = None
        self.assertEqual(self.request("POST", url + "cleanup", {"exports_saved": True})[0], 400)
        plan = json.loads(self.request("POST", url + "media-preview", {})[2])
        body = {"token": plan["token"]}
        self.assertNotEqual(self.request("POST", url + "release-media", body)[0], 200)
        self.assertTrue(upload.exists() and wav.exists())
        body["confirmed"] = True
        self.assertEqual(self.request("POST", url + "release-media", body)[0], 200)
        self.assertFalse(upload.exists() or wav.exists())
        self.assertTrue((upload.parent / "raw.json").exists())

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.server = LocalServer(Store(Path(self.temp.name) / "jobs"), 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True); self.thread.start()
        self.addCleanup(self.finish)

    def finish(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(3)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            data = None if body is None else json.dumps(body).encode()
            values = {"Content-Type": "application/json", "X-LocalAtSN-Token": self.server.token}
            values.update(headers or {})
            connection.request(method, path, data, values)
            response = connection.getresponse(); result = response.read()
            return response.status, dict(response.getheaders()), result
        finally:
            connection.close()

    def test_ui_and_headers(self):
        code, headers, body = self.request("GET", "/")
        self.assertEqual(code, 200); self.assertIn(b'lang="en"', body)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertIn("no-store", headers["Cache-Control"])

    def test_dns_rebinding_host_rejected(self):
        self.assertEqual(self.request("GET", "/api/jobs", headers={"Host": "evil.example"})[0], 403)

    def test_cross_origin_rejected(self):
        self.assertEqual(self.request("GET", "/api/jobs", headers={"Origin": "https://evil.example"})[0], 403)

    def test_post_token_required(self):
        self.assertEqual(self.request("POST", "/api/shutdown", {}, {"X-LocalAtSN-Token": "wrong"})[0], 403)

    def test_assets_and_traversal(self):
        self.assertEqual(self.request("GET", "/app.js")[0], 200)
        self.assertEqual(self.request("GET", "/style.css")[0], 200)
        self.assertEqual(self.request("GET", "/../local.json")[0], 404)

    def test_json_import_unreviewed_history_default_and_raw(self):
        data = sample(); data["reviewed"] = True; data.pop("sha256")
        with patch.object(self.server.manager, "launch") as launch:
            code, _, body = self.request("POST", "/api/jobs?name=example.json&mode=supervised", data)
        self.assertEqual(code, 201)
        job = json.loads(body); directory = self.server.store.job(job["id"])
        self.assertFalse(job["history"]); self.assertFalse(read(directory / "transcript.json")["reviewed"])
        self.assertTrue((directory / "raw.json").exists()); launch.assert_called_once()

    def test_invalid_upload_format(self):
        code, _, _ = self.request("POST", "/api/jobs?name=malicious.exe&mode=automatic", {})
        self.assertEqual(code, 400)

    def test_invalid_upload_schema_keeps_recoverable_error(self):
        code, _, _ = self.request("POST", "/api/jobs?name=broken.json&mode=automatic", {"bad": "data"})
        self.assertEqual(code, 400)
        self.assertEqual(self.server.store.list()[0]["status"], "error")

    def test_cleanup_requires_confirmation(self):
        job = self.server.store.create("one.wav", "automatic", "model")
        path = f"/api/jobs/{job['id']}/cleanup"
        self.assertEqual(self.request("POST", path, {})[0], 400)
        self.assertEqual(self.request("POST", path, {"exports_saved": True})[0], 200)
        self.assertEqual(self.server.store.list(), [])

    def test_export_confirmation_follows_history_choice_and_rejects_stale_version(self):
        source = sample()
        for history in (True, False):
            job = self.server.store.create("fixture.json", "transcription", "model", history=history)
            write(self.server.store.job(job["id"]) / "transcript.json", source)
            self.server.store.update(job["id"], transcript=True, status="complete")
            path = f"/api/jobs/{job['id']}/confirm-export"
            body = {"exports_saved": True, "source_sha256": "stale", "document_sha256": None, "history": history}
            self.assertEqual(self.request("POST", path, body)[0], 400)
            body["source_sha256"] = source["sha256"]
            body["history"] = not history
            self.assertEqual(self.request("POST", path, body)[0], 400)
            body["history"] = history
            self.assertEqual(self.request("POST", path, body, {"X-LocalAtSN-Token": "wrong"})[0], 403)
            code, _, data = self.request("POST", path, body)
            self.assertEqual(code, 200); self.assertEqual(json.loads(data)["removed"], not history)
            self.assertEqual(any(j["id"] == job["id"] for j in self.server.store.list()), history)

    def test_range_playback(self):
        job = self.server.store.create("one.wav", "automatic", "model")
        directory = self.server.store.job(job["id"]); (directory / "input.wav").write_bytes(b"0123456789")
        self.server.store.update(job["id"], media_file="input.wav")
        code, headers, body = self.request("GET", f"/api/jobs/{job['id']}/media", headers={"Range": "bytes=2-5"})
        self.assertEqual(code, 206); self.assertEqual(body, b"2345"); self.assertEqual(headers["Content-Range"], "bytes 2-5/10")

    def test_transcript_export_survives_notes_failure(self):
        job = self.server.store.create("one.wav", "automatic", "missing-model")
        write(self.server.store.job(job["id"]) / "transcript.json", sample())
        self.server.store.update(job["id"], status="error", transcript=True, error="MODEL_NOT_INSTALLED_LOCALLY")
        self.assertEqual(self.request("GET", f"/api/jobs/{job['id']}/transcript.json")[0], 200)

    def test_all_exports_repeat_in_any_order_and_cleanup_requires_confirmation(self):
        from atsn.document import original_document, build_document, content
        from atsn.reconstruct import extractive
        from test_core import LocalModel
        from atsn.server import EXPORTS
        source = sample(); notes = extractive(source, LocalModel())
        original = original_document(source, notes)
        blocks = [content(b) for b in original['blocks']]
        blocks[-1]['runs'][0]['bold'] = True
        edited = build_document(original, blocks, 1)
        keys = list(EXPORTS)
        for history in (False, True):
            with self.subTest(history=history):
                job = self.server.store.create('download-synthetic.json', 'automatic', 'not-used', history=history)
                directory = self.server.store.job(job['id'])
                for filename, value in [('transcript.json', source), ('notes.json', notes), ('notes-edited.json', edited)]:
                    write(directory / filename, value)
                for kind in ('transcript', 'notes'):
                    # HTTP delivery tests; these bytes are not a PDF rendering test.
                    (directory / (kind + '_pdf.pdf')).write_bytes(b'%PDF-1.4\nsynthetic download\n%%EOF')
                    write(directory / (kind + '_pdf.version.json'), {
                        'source_sha256': source['sha256'],
                        'notes_sha256': notes['sha256'] if kind == 'notes' else None,
                        'document_sha256': edited['sha256'] if kind == 'notes' else None})
                self.server.store.update(job['id'], status='complete', transcript=True, notes=True)
                original = Path(self.temp.name) / "original.wav"
                original.write_bytes(b"synthetic original")
                downloaded = Path(self.temp.name) / "download.pdf"
                before = {p.name: p.read_bytes() for p in directory.iterdir() if p.is_file()}
                base = '/api/jobs/' + job['id']
                for key in ['notes.pdf'] + keys + list(reversed(keys)) + ['notes.pdf', 'notes.pdf']:
                    code, headers, body = self.request('GET', base + '/' + key)
                    self.assertEqual(code, 200)
                    self.assertEqual(body, before[EXPORTS[key][0]])
                    if key == "notes.pdf":
                        downloaded.write_bytes(body)
                    self.assertEqual(headers['Content-Type'], EXPORTS[key][1])
                    self.assertIn('attachment;', headers['Content-Disposition'])
                    self.assertEqual({p.name: p.read_bytes() for p in directory.iterdir() if p.is_file()}, before)
                code, _, body = self.request('POST', base + '/confirm-export', {
                    'exports_saved': True, 'source_sha256': source['sha256'],
                    'document_sha256': edited['sha256'], 'history': history})
                self.assertEqual(code, 200)
                self.assertEqual(json.loads(body)['removed'], not history)
                self.assertEqual(original.read_bytes(), b"synthetic original")
                self.assertEqual(downloaded.read_bytes(), before["notes_pdf.pdf"])
                for key in keys:
                    code, _, body = self.request('GET', base + '/' + key)
                    self.assertEqual(code, 200 if history else 404)
                    if not history:
                        self.assertEqual(json.loads(body)['error'], 'JOB_NOT_FOUND')

    def test_history_opt_in_and_delete(self):
        job = self.server.store.create("one.wav", "transcription", "")
        base = f"/api/jobs/{job['id']}"
        self.assertEqual(self.request("POST", base + "/history", {"enabled": True})[0], 200)
        self.assertTrue(self.server.store.get(job["id"])["history"])
        self.assertEqual(self.request("POST", base + "/delete", {})[0], 200)

    def test_correction_hash_conflict(self):
        job = self.server.store.create("one.wav", "supervised", "model")
        write(self.server.store.job(job["id"]) / "transcript.json", sample())
        code, _, body = self.request("POST", f"/api/jobs/{job['id']}/correct", {"texts": {}, "sha256": "stale"})
        self.assertEqual(code, 400); self.assertIn(b"REVISION_CONFLICT", body)

    def test_stale_pdf_is_not_served_after_interrupted_edit(self):
        job = self.server.store.create("one.wav", "supervised", "model")
        directory = self.server.store.job(job["id"])
        write(directory / "transcript.json", sample())
        (directory / "transcript_pdf.pdf").write_bytes(b"%PDF stale")
        write(directory / "transcript_pdf.version.json", {"source_sha256": "older-version"})
        self.assertEqual(self.request("GET", f"/api/jobs/{job['id']}/transcript.pdf")[0], 400)
        _, _, data = self.request("GET", f"/api/jobs/{job['id']}")
        self.assertNotIn("transcript.pdf", json.loads(data)["exports"])

    def test_editor_save_conflict_original_export_and_inline_preview(self):
        from atsn.reconstruct import extractive as reconstruct
        from test_core import LocalModel
        source = sample(); notes = reconstruct(source, LocalModel())
        job = self.server.store.create("editor.json", "automatic", "test")
        directory = self.server.store.job(job["id"])
        write(directory / "transcript.json", source); write(directory / "notes.json", notes)
        self.server.store.update(job["id"], transcript=True, notes=True)
        base = f"/api/jobs/{job['id']}"
        code, _, raw = self.request("GET", base + "/notes-document")
        self.assertEqual(code, 200)
        envelope = json.loads(raw); draft = envelope["document"]
        draft["blocks"][1]["runs"][0]["text"] = "User amount 82731"
        payload = {"sha256": draft["sha256"], "blocks": draft["blocks"]}
        code, _, raw = self.request("POST", base + "/notes-document", payload)
        self.assertEqual(code, 200); saved = json.loads(raw)
        self.assertTrue(saved["blocks"][1]["user_modified"])
        self.assertEqual(self.request("POST", base + "/notes-document", payload)[0], 400)
        self.assertEqual(json.loads(self.request("GET", base + "/notes.json")[2]), notes)
        self.assertEqual(json.loads(self.request("GET", base + "/notes-edited.json")[2]), saved)
        (directory / "notes_pdf.pdf").write_bytes(b"%PDF synthetic response fixture")
        write(directory / "notes_pdf.version.json", {"source_sha256": source["sha256"],
              "notes_sha256": notes["sha256"], "document_sha256": saved["sha256"]})
        code, headers, raw = self.request("GET", base + "/notes-preview")
        self.assertEqual(code, 200); self.assertTrue(headers["Content-Disposition"].startswith("inline"))
        self.assertIn("frame-ancestors 'self'", headers["Content-Security-Policy"])
        self.assertEqual(self.request("POST", base + "/notes-document", payload, {"X-LocalAtSN-Token": "bad"})[0], 403)

    def test_recover_after_restore_and_export_clean_copy(self):
        from atsn.reconstruct import extractive
        from test_core import LocalModel
        from atsn.document import current_document, verify_document
        source = sample()
        notes = extractive(source, LocalModel())
        job = self.server.store.create("synthetic.json", "automatic", "unused", history=True)
        directory = self.server.store.job(job["id"])
        write(directory / "transcript.json", source)
        write(directory / "notes.json", notes)
        self.server.store.update(job["id"], notes=True, transcript=True)
        base = "/api/jobs/" + job["id"] + "/"

        def api(key, body=None):
            code, _, data = self.request("GET" if body is None else "POST", base + key, body)
            self.assertEqual(code, 200, data[:100])
            return json.loads(data)

        original = api("notes-document")["original"]
        self.assertEqual(api("notes-edited.json"), original)
        blocks = api("notes-document")["document"]["blocks"]
        blocks[1]["runs"][0].update(text="Human correction", bold=True)
        blocks.append(dict(blocks[0], id="empty_section", origins=[]))
        blocks.extend(dict(blocks[1], id=f"empty{i}", origins=[], runs=[]) for i in range(17))
        saved = api("notes-document", {"blocks": blocks, "sha256": original["sha256"]})
        self.assertEqual(api("notes-document")["document"], saved)
        exported = api("notes-edited.json?v=" + saved["sha256"])
        verify_document(source, notes, exported)
        self.assertEqual(exported["blocks"], saved["blocks"][:-18])
        self.assertEqual(exported["revision"], saved["revision"])
        restored = api("notes-restore", {"sha256": saved["sha256"]})
        self.assertEqual(restored["blocks"], original["blocks"])
        self.assertEqual(api("notes-document")["document"], restored)
        self.assertTrue(api("notes-document")["can_recover"])
        self.assertEqual(self.request("GET", base + "notes-edited.json?v=" + saved["sha256"])[0], 400)
        self.assertEqual(self.request("POST", base + "notes-recover", {"sha256": saved["sha256"]})[0], 400)
        recovered = api("notes-recover", {"sha256": restored["sha256"]})
        reopened = Store(directory.parent).job(job["id"])
        self.assertEqual(current_document(reopened)[0], recovered)
        self.assertEqual(recovered["blocks"], saved["blocks"])
        self.assertEqual(recovered["revision"], 3)
        write(directory / "notes-before-restore.json", dict(saved, sha256="damaged"))
        self.assertFalse(api("notes-document")["can_recover"])
        self.assertEqual(api("notes-document")["document"], recovered)
        self.assertEqual(api("notes.json"), notes)

    def test_confirm_and_delete_are_scoped_to_one_job(self):
        store = self.server.store
        source = sample()
        media = Path(self.temp.name) / "original.wav"
        media.write_bytes(b"synthetic audio")
        download = Path(self.temp.name) / "download.json"
        jobs = []
        for history in (False, True, False, False):
            job = store.create("sample.wav", "automatic", "unused", history=history)
            directory = store.job(job["id"])
            jobs.append(directory)
            (directory / "upload.wav").write_bytes(media.read_bytes())
            if len(jobs) < 4:
                write(directory / "transcript.json", source)
                store.update(job["id"], status="complete", transcript=True)
            else:
                store.update(job["id"], status="review")
        def snapshot(folder):
            return {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()}
        base = "/api/jobs/"
        code, _, data = self.request("GET", base + jobs[0].name + "/transcript.json")
        self.assertEqual(code, 200)
        download.write_bytes(data)
        for index, action in [(0, "confirm-export"), (1, "confirm-export"), (1, "delete"), (2, "delete")]:
            selected = jobs[index]
            others = {p: snapshot(p) for p in jobs if p != selected and p.exists()}
            body = {} if action == "delete" else dict(history=index == 1, exports_saved=True,
                                                       source_sha256=source["sha256"], document_sha256=None)
            code, _, _ = self.request("POST", base + selected.name + "/" + action, body)
            self.assertEqual(code, 200)
            self.assertEqual(selected.exists(), index == 1 and action == "confirm-export")
            if selected.exists():
                self.assertEqual(read(selected / "transcript.json"), source)
            for path, before in others.items():
                self.assertEqual(snapshot(path), before)
            self.assertEqual(media.read_bytes(), b"synthetic audio")
            self.assertEqual(download.read_bytes(), data)

    def test_editor_asset_is_local(self):
        self.assertEqual(self.request("GET", "/editor.js")[0], 200)
