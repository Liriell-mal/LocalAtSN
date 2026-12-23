"""Single-user loopback HTTP API. Bundled assets, no CORS or remote APIs."""
import hmac
import json
import mimetypes
import os
import secrets
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from .config import ROOT, settings
from .document import current_document, export_document
from .engine import Manager, BUSY
from .inference import Ollama
from .schema import validate
from .storage import Store, local_path, read, write

EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".mov", ".mkv", ".json"}
EXPORTS = {"transcript.json": ("transcript.json", "application/json", "Full Transcript.json"),
    "notes-edited.json": ("notes-edited.json", "application/json", "Structured Notes.json"),
    "notes.json": ("notes.json", "application/json", "Original AI Notes.json"),
    "transcript.pdf": ("transcript_pdf.pdf", "application/pdf", "Full Transcript.pdf"),
    "notes.pdf": ("notes_pdf.pdf", "application/pdf", "Detailed Structured Notes.pdf")}


def export_path(directory, key):
    name = EXPORTS[key][0]
    path = directory / name
    if not path.is_file():
        raise FileNotFoundError("EXPORT_NOT_READY")
    source = validate(read(directory / "transcript.json"))
    if key.startswith("notes"):
        from .reconstruct import verify
        notes = read(directory / "notes.json")
        verify(source, notes)
        document, original = current_document(directory)
    if key.endswith(".pdf"):
        version = read(directory / (name[:-4] + ".version.json"))
        if version["source_sha256"] != source["sha256"]:
            raise ValueError("EXPORT_SOURCE_VERSION_MISMATCH")
        if key == "notes.pdf" and version["notes_sha256"] != notes["sha256"]:
            raise ValueError("EXPORT_NOTES_VERSION_MISMATCH")
        if key == "notes.pdf" and version.get("document_sha256") != document["sha256"] and (document["revision"] or version.get("document_sha256")):
            raise ValueError("EXPORT_DOCUMENT_VERSION_MISMATCH")
        if key == "notes.pdf" and version.get("export_sha256", document["sha256"]) != export_document(document, original)["sha256"]:
            raise ValueError("EXPORT_DOCUMENT_VERSION_MISMATCH")
    return path


def available_exports(directory):
    result = []
    for key in EXPORTS:
        try:
            export_path(directory, key)
            result.append(key)
        except (OSError, ValueError, KeyError):
            pass
    if "notes.json" in result and "notes-edited.json" not in result:
        result.append("notes-edited.json")
    return result


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, store, port=8790):
        self.store, self.manager = store, Manager(store)
        self.token, self.upload_lock = secrets.token_urlsafe(32), threading.Lock()
        super().__init__(("127.0.0.1", port), Handler)

    def server_close(self):
        self.manager.close()
        super().server_close()


class Handler(BaseHTTPRequestHandler):
    server_version = "LocalAtSN"
    sys_version = ""

    def log_message(self, *args):
        pass  # No filenames, source text, tokens or request paths in logs.

    def setup(self):
        super().setup()
        self.connection.settimeout(120)

    def allowed(self, write_request=False):
        authority = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != authority:
            raise PermissionError("INVALID_HOST")
        if self.headers.get("Origin") not in {None, "http://" + authority}:
            raise PermissionError("CROSS_ORIGIN_FORBIDDEN")
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise PermissionError("CROSS_SITE_FORBIDDEN")
        if write_request and not hmac.compare_digest(self.headers.get("X-LocalAtSN-Token", ""), self.server.token):
            raise PermissionError("INVALID_REQUEST_TOKEN")

    def headers_out(self, status, content_type, length, extra=None):
        extra = dict(extra or {})
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", extra.pop("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; media-src 'self' blob:; connect-src 'self'; object-src 'none'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()

    def respond(self, value, status=200):
        data = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.headers_out(status, "application/json; charset=utf-8", len(data))
        self.wfile.write(data)

    def fail(self, error):
        code = str(error)
        import re
        if not re.fullmatch(r"[A-Z_0-9]{1,120}", code):
            code = type(error).__name__
        self.respond({"error": code}, 403 if isinstance(error, PermissionError) else 404 if isinstance(error, FileNotFoundError) else 400)

    def send_file(self, path, kind, filename=None, ranged=False, preview=False):
        size = path.stat().st_size
        start, end, status = 0, size - 1, 200
        extra = {}
        if filename:
            extra["Content-Disposition"] = 'attachment; filename="' + filename + '"'
        if preview:
            extra["Content-Disposition"] = 'inline; filename="Detailed Structured Notes.pdf"'
            extra["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'self'; base-uri 'none'"
        if ranged:
            extra["Accept-Ranges"] = "bytes"
            requested = self.headers.get("Range")
            if requested:
                import re
                match = re.fullmatch(r"bytes=(\d+)-(\d*)", requested)
                if not match:
                    raise ValueError("UNSUPPORTED_RANGE")
                start = int(match[1])
                end = min(int(match[2]) if match[2] else end, end)
                if not 0 <= start <= end < size:
                    self.headers_out(416, kind, 0, {"Content-Range": f"bytes */{size}"})
                    return
                status = 206
                extra["Content-Range"] = f"bytes {start}-{end}/{size}"
        length = max(0, end - start + 1)
        self.headers_out(status, kind, length, extra)
        with path.open("rb") as stream:
            stream.seek(start)
            while length:
                block = stream.read(min(length, 1024 * 1024))
                if not block:
                    break
                self.wfile.write(block)
                length -= len(block)

    def notes_download(self, directory, key, preview=False):
        expected = parse_qs(urlsplit(self.path).query).get("v", [None])[0]
        with self.server.manager.lock:
            document, original = current_document(directory)
            if expected is not None and expected != document["sha256"]:
                raise ValueError("DOCUMENT_REVISION_CONFLICT_RELOAD")
            if key == "notes-edited.json":
                value = export_document(document, original)
                data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").replace("\n", os.linesep).encode()
                self.headers_out(200, "application/json", len(data),
                                 {"Content-Disposition": 'attachment; filename="Structured Notes.json"'})
                self.wfile.write(data)
            else:
                self.send_file(export_path(directory, key), "application/pdf",
                               None if preview else EXPORTS[key][2], preview=preview)

    def do_GET(self):
        try:
            self.allowed()
            path = urlsplit(self.path).path
            if path in {"/", "/app.js", "/editor.js", "/style.css"}:
                name = "index.html" if path == "/" else path[1:]
                self.send_file(ROOT / "web" / name, {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8", "editor.js": "text/javascript; charset=utf-8", "style.css": "text/css; charset=utf-8"}[name])
            elif path == "/api/config":
                cfg = settings()
                try:
                    models = [m["name"] for m in Ollama(cfg["model"], port=cfg["ollama_port"], timeout=3).installed()]
                except Exception:
                    models = []
                self.respond({"application": "LocalAtSN", "version": "0.1.0rc1", "token": self.server.token,
                    "models": models, "default_model": cfg["model"], "history_default": False,
                    "runtime_approved": (ROOT / "runtime-approval.json").is_file()})
            elif path == "/api/jobs":
                self.respond(self.server.store.list())
            elif path.startswith("/api/jobs/"):
                parts = path.split("/")
                identifier = parts[3]
                directory = self.server.store.job(identifier)
                if len(parts) == 4:
                    meta = self.server.store.get(identifier)
                    self.respond(dict(meta, exports=available_exports(directory)))
                elif len(parts) == 5 and parts[4] in {"notes.pdf", "notes-edited.json"}:
                    self.notes_download(directory, parts[4])
                elif len(parts) == 5 and parts[4] in EXPORTS:
                    name, kind, filename = EXPORTS[parts[4]]
                    self.send_file(export_path(directory, parts[4]), kind, filename)
                elif len(parts) == 5 and parts[4] == "notes-document":
                    with self.server.manager.lock:
                        document, original = current_document(directory)
                        can_recover = False
                        try:
                            backup = local_path(directory / "notes-before-restore.json")
                            if backup.is_file():
                                from .document import build_document
                                recovery = read(backup)
                                can_recover = (isinstance(recovery, dict) and recovery.get("user_modified") is True
                                               and recovery == build_document(original, recovery["blocks"], recovery["revision"]))
                        except (OSError, KeyError, TypeError, ValueError):
                            # A damaged checkpoint must not prevent opening the live draft.
                            can_recover = False
                    self.respond({"document": document, "original": original,
                                  "can_recover": can_recover})
                elif len(parts) == 5 and parts[4] == "notes-preview":
                    self.notes_download(directory, "notes.pdf", preview=True)
                elif len(parts) == 5 and parts[4] == "media":
                    meta = self.server.store.get(identifier)
                    if not meta.get("media_file"):
                        raise FileNotFoundError("MEDIA_NOT_AVAILABLE")
                    media = local_path(directory / meta["media_file"])
                    if not media.is_relative_to(directory):
                        raise ValueError("UNSAFE_MEDIA")
                    self.send_file(media, mimetypes.guess_type(str(media))[0] or "application/octet-stream", ranged=True)
                else:
                    raise FileNotFoundError("NOT_FOUND")
            else:
                raise FileNotFoundError("NOT_FOUND")
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as error:
            self.fail(error)

    def length(self, maximum):
        if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) != 1:
            raise ValueError("CONTENT_LENGTH_REQUIRED")
        try:
            length = int(self.headers["Content-Length"])
        except ValueError:
            raise ValueError("INVALID_CONTENT_LENGTH") from None
        if not 0 <= length <= maximum:
            raise ValueError("UPLOAD_SIZE_LIMIT")
        return length

    def body_json(self):
        if self.headers.get_content_type() != "application/json":
            raise ValueError("JSON_REQUIRED")
        length = self.length(32 * 1024 * 1024)
        data = self.rfile.read(length)
        if len(data) != length:
            raise ValueError("INCOMPLETE_REQUEST")
        value = json.loads(data)
        if not isinstance(value, dict):
            raise ValueError("JSON_OBJECT_REQUIRED")
        return value

    def upload(self, query):
        if not self.server.upload_lock.acquire(blocking=False):
            raise ValueError("ANOTHER_UPLOAD_IS_RUNNING")
        identifier = None
        try:
            if self.server.manager.active:
                raise ValueError("ANOTHER_JOB_IS_RUNNING")
            value = {k: v[0] for k, v in parse_qs(query).items()}
            name = value.get("name", "")
            extension = Path(name).suffix.lower()
            if extension not in EXTENSIONS:
                raise ValueError("UNSUPPORTED_INPUT_FORMAT")
            cfg = settings()
            size = self.length(32 * 1024 * 1024 if extension == ".json" else cfg["max_upload_bytes"])
            if size == 0:
                raise ValueError("EMPTY_UPLOAD")
            if shutil.disk_usage(self.server.store.root).free < size + 3 * 1024**3:
                raise ValueError("INSUFFICIENT_DISK_SPACE")
            job = self.server.store.create(name, value.get("mode", "automatic"), value.get("model", cfg["model"]),
                value.get("history") == "true", value.get("language", "auto"))
            identifier = job["id"]
            directory = self.server.store.job(identifier)
            destination = directory / ("input" + extension)
            remaining = size
            with destination.open("xb") as output:
                while remaining:
                    block = self.rfile.read(min(remaining, 1024 * 1024))
                    if not block:
                        raise ValueError("INCOMPLETE_UPLOAD")
                    output.write(block)
                    remaining -= len(block)
            if extension == ".json":
                source = validate(read(destination))
                # Import is a new unreviewed raw version, regardless of uploaded flags.
                from .schema import transcript
                source = transcript(source["segments"], source["duration"], source["language"])
                write(directory / "raw.json", source)
                write(directory / "transcript-v0.json", source)
                write(directory / "transcript.json", source)
                self.server.store.update(identifier, transcript=True, revision=0, source_sha256=source["sha256"])
            else:
                from .media import identity
                self.server.store.update(identifier, media_file=destination.name,
                    owned_upload={"name": destination.name, "identity": identity(destination)})
            self.server.manager.launch(identifier)
            self.respond(self.server.store.get(identifier), 201)
        except Exception:
            if identifier:
                self.server.store.update(identifier, status="error", error="UPLOAD_OR_START_FAILED", stage="Input was not started; retry or delete this job")
            raise
        finally:
            self.server.upload_lock.release()

    def do_POST(self):
        try:
            self.allowed(True)
            url = urlsplit(self.path)
            if url.path == "/api/jobs":
                self.upload(url.query)
                return
            body = self.body_json()
            if url.path == "/api/shutdown":
                if self.server.manager.active:
                    raise ValueError("CANCEL_ACTIVE_JOB_BEFORE_SHUTDOWN")
                self.respond({"stopped": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            parts = url.path.split("/")
            if len(parts) != 5 or parts[1:3] != ["api", "jobs"]:
                raise FileNotFoundError("NOT_FOUND")
            identifier, action = parts[3:]
            manager = self.server.manager
            if action == "cancel":
                manager.cancel(identifier)
            elif action == "retry":
                manager.launch(identifier, retry=self.server.store.get(identifier)["transcript"], pdf_only=bool(body.get("pdf_only", False)))
            elif action == "correct":
                source = manager.correct(identifier, body.get("texts"), body.get("sha256"))
                self.respond(source)
                return
            elif action == "notes-document":
                self.respond(manager.save_document(identifier, body.get("blocks"), body.get("sha256")))
                return
            elif action in {"notes-restore", "notes-recover"}:
                self.respond(manager.switch_document(identifier, body.get("sha256"), action == "notes-recover"))
                return
            elif action == "notes-preview":
                manager.preview_document(identifier, body.get("sha256"))
            elif action in {"media-preview", "release-media"}:
                from .media import preview, reclaim
                with manager.lock:
                    if manager.active == identifier:
                        raise ValueError("WAIT_FOR_JOB_BEFORE_CLEANUP")
                    if action == "media-preview":
                        result = preview(manager.store, identifier)
                    else:
                        if body.get("confirmed") is not True or not body.get("token"):
                            raise ValueError("CONFIRM_MEDIA_RELEASE_FIRST")
                        result = {"bytes": reclaim(manager.store, identifier, token=body["token"])}
                self.respond(result)
                return
            elif action == "confirm-export":
                if type(body.get("history")) is not bool:
                    raise ValueError("BOOLEAN_REQUIRED")
                self.respond(manager.confirm_export(identifier, body.get("source_sha256"), body.get("document_sha256"),
                                                    body.get("exports_saved"), body["history"], body.get("media_token")))
                return
            elif action == "history":
                manager.set_history(identifier, body.get("enabled"))
            elif action in {"delete", "cleanup"}:
                if action == "cleanup" and body.get("exports_saved") is not True:
                    raise ValueError("CONFIRM_EXPORTS_SAVED_FIRST")
                with manager.lock:
                    if action == "cleanup" and manager.store.get(identifier).get("media_file"):
                        raise ValueError("USE_CONFIRM_EXPORT_WITH_MEDIA_PREVIEW")
                    manager.delete(identifier)
            else:
                raise ValueError("UNKNOWN_ACTION")
            self.respond({"ok": True})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as error:
            self.close_connection = True
            self.fail(error)


def serve(port=None, data=None, ready=None):
    cfg = settings()
    with LocalServer(Store(data or cfg["data_dir"]), cfg["port"] if port is None else port) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        if ready:
            write(Path(ready), {"url": url, "pid": os.getpid()})
        print("LocalAtSN: " + url, flush=True)
        try:
            server.serve_forever(poll_interval=.25)
        except KeyboardInterrupt:
            pass
