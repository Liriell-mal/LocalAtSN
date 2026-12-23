"""Durable, serial jobs with cancellable stage processes and retryable notes."""
import hashlib
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from .config import ROOT, settings
from .inference import Ollama
from .schema import edited, validate
from .storage import Store, local_path, read, write

BUSY = {"queued", "transcribing", "organizing", "exporting"}


def worker(root, identifier, stage):
    store = Store(root)
    path, meta = store.job(identifier), store.get(identifier)
    started = time.monotonic()
    def progress(amount, label):
        store.update(identifier, progress=round(amount * 100), stage=label)
    try:
        if stage == "asr":
            from .localasr import transcribe
            if (path / "raw.json").is_file():
                source = validate(read(path / "raw.json"))
            else:
                source = transcribe(path, meta, progress)
                write(path / "raw.json", source)
            write(path / "transcript-v0.json", source)
            write(path / "transcript.json", source)
            store.update(identifier, transcript=True, revision=0, source_sha256=source["sha256"])
            if (path / "asr-quality.json").is_file():
                quality = read(path / "asr-quality.json")
                store.update(identifier, asr_warning_count=quality["warning_count"], asr_silence_ids=quality["segment_ids"])
        elif stage == "notes":
            from .reconstruct import reconstruct, extractive
            from .document import require_no_edits
            require_no_edits(path)
            source = read(path / "transcript.json")
            cfg = settings()
            model = Ollama(meta["model"], port=cfg["ollama_port"], context=cfg["context"], timeout=cfg["model_timeout"])
            try:
                generate = extractive if cfg["reconstruction"] == "extractive" else reconstruct
                notes = generate(source, model, progress, cfg["chunk_chars"])
                local_path(path / "notes-edited.json").unlink(missing_ok=True)
                write(path / "notes.json", notes)
                from .contextual import outcome
                content_mode, reconstruction_status = outcome(notes)
                store.update(identifier, notes=True, notes_edited=False, document_revision=0,
                    content_mode=content_mode, reconstruction_status=reconstruction_status,
                    semantic_acceptance="pending_independent_review",
                    note_warnings=len(notes["warnings"]), note_warning_codes=list(dict.fromkeys(w["code"] for w in notes["warnings"])),
                    reconstruction=notes["architecture"], fallback_used=notes.get("fallback_used", cfg["reconstruction"] == "extractive"))
            finally:
                try:
                    model.unload()
                except Exception:
                    pass
        elif stage in {"transcript_pdf", "notes_pdf"}:
            from .localasr import approved_imports
            approved_imports()
            from .pdf import render
            source = read(path / "transcript.json")
            notes = read(path / "notes.json") if stage == "notes_pdf" else None
            from .document import current_document, export_document
            document = None
            if notes is not None:
                saved, original = current_document(path)
                document = export_document(saved, original)
            quality = read(path / "asr-quality.json") if (path / "asr-quality.json").is_file() else None
            output = render(source, notes, quality=quality, document=document if document and document["revision"] else None)
            temporary = path / (stage + ".tmp")
            temporary.write_bytes(output)
            os.replace(temporary, path / (stage + ".pdf"))
            write(path / (stage + ".version.json"), {"source_sha256": source["sha256"],
                "pdf_sha256": hashlib.sha256(output).hexdigest(),
                "notes_sha256": notes["sha256"] if notes else None,
                "document_sha256": saved["sha256"] if document else None,
                "export_sha256": document["sha256"] if document else None})
        else:
            raise ValueError("INVALID_WORKER_STAGE")
        from .resources import memory
        store.update(identifier, **{stage + "_seconds": round(time.monotonic() - started, 3), stage + "_memory": memory()})
    except Exception as error:
        # Native exception messages may contain private content. Safe fixed codes only.
        code = str(error)
        import re
        if not re.fullmatch(r"[A-Z_0-9]{1,120}", code):
            code = type(error).__name__
        store.update(identifier, status="error", stage="Processing stopped; saved transcript is retained",
            error=code, failure_stage=stage)
        raise SystemExit(1)


class Manager:
    def __init__(self, store):
        self.store, self.lock = store, threading.RLock()
        self.process, self.active, self.cancelled = None, None, threading.Event()
        self.thread = None
        for job in store.list():
            if job["status"] in BUSY | {"uploading"}:
                store.update(job["id"], status="interrupted", stage="Interrupted; saved files retained for recovery")

    def launch(self, identifier, retry=False, pdf_only=False):
        with self.lock:
            if self.active:
                raise ValueError("ANOTHER_JOB_IS_RUNNING")
            meta = self.store.get(identifier)
            if not meta.get("transcript") and not meta.get("media_file"):
                raise ValueError("INPUT_NOT_READY")
            if retry and not meta.get("transcript"):
                raise ValueError("TRANSCRIPT_REQUIRED_FOR_NOTES_RETRY")
            if not pdf_only:
                from .document import require_no_edits
                require_no_edits(self.store.job(identifier))
            if meta["mode"] == "supervised" and meta.get("transcript") and retry:
                source = read(self.store.job(identifier) / "transcript.json")
                if not source["reviewed"]:
                    raise ValueError("VALIDATE_CORRECTIONS_BEFORE_CONTINUING")
            self.active = identifier
            self.cancelled.clear()
            self.store.update(identifier, status="queued", error=None, progress=0)
            self.thread = threading.Thread(target=self._run, args=(identifier, pdf_only), daemon=True)
            self.thread.start()

    def _stage(self, identifier, stage):
        if self.cancelled.is_set():
            return False
        executable = sys.executable
        if stage != "notes":
            from .localasr import runtime
            _, cfg = runtime()
            executable = cfg["python"]
        state = "transcribing" if stage == "asr" else "organizing" if stage == "notes" else "exporting"
        self.store.update(identifier, status=state, stage={"asr": "Transcribing audio", "notes": "Organizing themes",
            "transcript_pdf": "Exporting transcript PDF", "notes_pdf": "Exporting structured notes PDF"}[stage], progress=0)
        with self.lock:
            if self.cancelled.is_set():
                return False
            self.process = subprocess.Popen([executable, "-I", "-B", "-S", str(ROOT / "run.py"),
                "worker", str(self.store.root), identifier, stage], cwd=ROOT, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            process = self.process
        code = process.wait()
        with self.lock:
            self.process = None
        if code != 0 and not self.cancelled.is_set() and self.store.get(identifier)["status"] != "error":
            self.store.update(identifier, status="error", error="WORKER_EXITED", failure_stage=stage)
        return code == 0 and not self.cancelled.is_set()

    def _run(self, identifier, pdf_only):
        started = time.monotonic()
        export_errors = []
        compact = False
        try:
            meta = self.store.get(identifier)
            if not meta["transcript"] and not self._stage(identifier, "asr"):
                return
            if not self._stage(identifier, "transcript_pdf"):
                if self.cancelled.is_set():
                    return
                export_errors.append(self.store.get(identifier).get("error", "TRANSCRIPT_PDF_FAILED"))
            meta = self.store.get(identifier)
            source = read(self.store.job(identifier) / "transcript.json")
            if meta["mode"] == "supervised" and not source["reviewed"]:
                self.store.update(identifier, status="review", stage="Review and validate the transcript", progress=100,
                    export_errors=export_errors)
                return
            if meta["mode"] != "transcription":
                if not pdf_only and not self._stage(identifier, "notes"):
                    return
                if self.store.get(identifier)["notes"] and not self._stage(identifier, "notes_pdf"):
                    if self.cancelled.is_set():
                        return
                    export_errors.append(self.store.get(identifier).get("error", "NOTES_PDF_FAILED"))
            if export_errors:
                self.store.update(identifier, status="error", stage="Documents saved; PDF export needs attention",
                    export_errors=export_errors, error=export_errors[0])
                return
            if meta["mode"] != "transcription" and not self.store.get(identifier)["notes"]:
                self.store.update(identifier, status="transcribed", stage="Transcript exported; structured notes not yet generated",
                    progress=100, error=None)
                return
            state = self.store.get(identifier).get("reconstruction_status")
            label = "Exports ready; reconstruction failed" if state == "failed" else "Exports ready; partial reconstruction" if state == "partial" else "Ready to review and export"
            self.store.update(identifier, status="complete", delivery_status="exported", stage=label, progress=100,
                total_seconds=round(time.monotonic() - started, 3), error=None, export_errors=[])
            compact = (meta.get("owned_upload") and meta.get("media_file")
                       and not meta.get("media_compacted") and state not in {"failed", "partial"})
        except Exception as error:
            self.store.update(identifier, status="error", error=type(error).__name__, stage="Check local runtime configuration; transcript retained")
        finally:
            with self.lock:
                try:
                    if self.cancelled.is_set():
                        self.store.update(identifier, status="cancelled", stage="Cancelled; saved transcript is retained")
                    elif compact:
                        from .media import reclaim
                        try:
                            reclaim(self.store, identifier, compact=True)
                            self.store.update(identifier, media_compacted=True, media_cleanup_pending=False)
                        except (OSError, ValueError, KeyError, TypeError, EOFError, AttributeError):
                            self.store.update(identifier, media_cleanup_pending=True)
                finally:
                    self.active = None

    def correct(self, identifier, texts, source_hash):
        with self.lock:
            if self.active == identifier:
                raise ValueError("WAIT_FOR_JOB_BEFORE_EDITING")
            path = self.store.job(identifier)
            from .document import require_no_edits
            require_no_edits(path)
            source = edited(read(path / "transcript.json"), texts, source_hash)
            write(path / f"transcript-v{source['revision']}.json", source)
            write(path / "transcript.json", source)
            for name in ("notes.json", "notes-edited.json", "transcript_pdf.pdf", "notes_pdf.pdf", "transcript_pdf.version.json", "notes_pdf.version.json"):
                local_path(path / name).unlink(missing_ok=True)
            self.store.update(identifier, transcript=True, notes=False, status="review", error=None,
                content_mode=None, reconstruction_status=None, semantic_acceptance=None,
                stage="Corrections validated; ready to continue", revision=source["revision"], source_sha256=source["sha256"])
            return source

    def save_document(self, identifier, blocks, expected_hash):
        from .document import current_document, build_document
        with self.lock:
            if self.active == identifier:
                raise ValueError("WAIT_FOR_JOB_BEFORE_EDITING")
            path = self.store.job(identifier)
            current, original = current_document(path)
            if expected_hash != current["sha256"]:
                raise ValueError("DOCUMENT_REVISION_CONFLICT_RELOAD")
            result = build_document(original, blocks, current["revision"] + 1)
            write(path / "notes-edited.json", result)
            for name in ("notes_pdf.pdf", "notes_pdf.version.json"):
                local_path(path / name).unlink(missing_ok=True)
            self.store.update(identifier, notes_edited=result["user_modified"], document_revision=result["revision"])
            return result

    def switch_document(self, identifier, expected_hash, recover):
        from .document import current_document, verify_document
        with self.lock:
            if self.active == identifier:
                raise ValueError("WAIT_FOR_JOB_BEFORE_EDITING")
            path = self.store.job(identifier)
            current, original = current_document(path)
            if expected_hash != current["sha256"]:
                raise ValueError("DOCUMENT_REVISION_CONFLICT_RELOAD")
            backup = local_path(path / "notes-before-restore.json")
            if recover:
                target = verify_document(read(path / "transcript.json"), read(path / "notes.json"), read(backup))
            else:
                target = original
                if current["user_modified"]:
                    write(backup, current)
            return self.save_document(identifier, target["blocks"], expected_hash)

    def preview_document(self, identifier, expected_hash):
        from .document import current_document
        with self.lock:
            if self.active:
                raise ValueError("ANOTHER_JOB_IS_RUNNING")
            if current_document(self.store.job(identifier))[0]["sha256"] != expected_hash:
                raise ValueError("DOCUMENT_REVISION_CONFLICT_RELOAD")
            self.active = identifier
            self.cancelled.clear()
            self.store.update(identifier, status="queued", error=None, progress=0)
            self.thread = threading.Thread(target=self._preview, args=(identifier,), daemon=True)
            self.thread.start()

    def _preview(self, identifier):
        try:
            if self._stage(identifier, "notes_pdf"):
                self.store.update(identifier, status="complete", stage="Notes PDF ready", progress=100, error=None)
        except Exception as error:
            self.store.update(identifier, status="error", error=type(error).__name__)
        finally:
            if self.cancelled.is_set():
                self.store.update(identifier, status="cancelled", stage="Cancelled; edited notes retained")
            with self.lock:
                self.active = None

    def cancel(self, identifier):
        with self.lock:
            if self.active != identifier:
                raise ValueError("JOB_NOT_RUNNING")
            self.cancelled.set()
            if self.process and self.process.poll() is None:
                self.process.terminate()

    def delete(self, identifier):
        with self.lock:
            if self.active == identifier:
                raise ValueError("CANCEL_BEFORE_DELETING")
            self.store.delete(identifier)

    def set_history(self, identifier, enabled):
        if type(enabled) is not bool:
            raise ValueError("BOOLEAN_REQUIRED")
        with self.lock:
            self.store.update(identifier, history=enabled)

    def confirm_export(self, identifier, source_hash, document_hash, saved, expected_history=None, media_token=None):
        """Browser downloads cannot prove that a file was saved; require confirmation.

        History OFF removes the owned working directory. History ON keeps the
        documents and releases playback only with a matching media preview.
        Bind confirmation to current versions so another tab cannot erase new edits.
        """
        from .document import current_document
        with self.lock:
            if saved is not True:
                raise ValueError("CONFIRM_EXPORTS_SAVED_FIRST")
            if self.active == identifier:
                raise ValueError("WAIT_FOR_JOB_BEFORE_CLEANUP")
            path, meta = self.store.job(identifier), self.store.get(identifier)
            if expected_history is not None and expected_history != meta["history"]:
                raise ValueError("HISTORY_CHANGED_REVIEW_EXPORT_CONFIRMATION")
            if not meta["transcript"] or read(path / "transcript.json")["sha256"] != source_hash:
                raise ValueError("REVISION_CONFLICT_RELOAD")
            expected = current_document(path)[0]["sha256"] if meta["notes"] else None
            if document_hash != expected:
                raise ValueError("DOCUMENT_REVISION_CONFLICT_RELOAD")
            if meta.get("media_file") and not meta["history"]:
                from .media import preview
                if preview(self.store, identifier)["token"] != media_token:
                    raise ValueError("MEDIA_PREVIEW_CHANGED")
            if meta["history"]:
                if media_token:
                    from .media import reclaim
                    reclaim(self.store, identifier, token=media_token)
                self.store.update(identifier, export_confirmation={"source_sha256": source_hash, "document_sha256": document_hash})
                return {"removed": False, "history": True}
            self.store.delete(identifier)
            return {"removed": True, "history": False}

    def close(self):
        if self.active:
            self.cancel(self.active)
        if self.thread:
            self.thread.join(10)
