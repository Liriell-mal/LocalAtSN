"""Atomic local job state, bounded paths and explicit cleanup."""
import json
import os
import re
import shutil
import threading
import uuid
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


def local_path(path):
    path = Path(path).absolute()
    if str(path).startswith("\\\\") or ".." in path.parts:
        raise ValueError("LOCAL_PATH_REQUIRED")
    for parent in (path, *path.parents):
        if parent.is_symlink() or (hasattr(parent, "is_junction") and parent.is_junction()):
            raise ValueError("LINKED_PATH_FORBIDDEN")
    cloud = {"onedrive", "dropbox", "google drive", "icloud drive"}
    if any(part.casefold().split(" - ")[0] in cloud for part in path.parts):
        raise ValueError("SYNCED_PATH_FORBIDDEN")
    for key in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if os.environ.get(key) and path.is_relative_to(Path(os.environ[key]).absolute()):
            raise ValueError("SYNCED_PATH_FORBIDDEN")
    return path


def read(path):
    return json.loads(Path(path).read_text("utf-8"))


def write(path, value):
    path = local_path(path)
    temporary = path.with_name("." + path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8") as out:
            json.dump(value, out, ensure_ascii=False, allow_nan=False, indent=2)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def state_lock(path):
    """Synchronize metadata updates between the web and stage processes."""
    lock_path = local_path(path / ".state.lock")
    with lock_path.open("a+b") as stream:
        if stream.tell() == 0:
            stream.write(b"0"); stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            deadline = time.monotonic() + 10
            while True:
                try:
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        raise TimeoutError("JOB_STATE_BUSY") from None
                    time.sleep(.02)
            try:
                yield
            finally:
                stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)


class Store:
    def __init__(self, root):
        self.root = local_path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()

    def job(self, identifier):
        if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{32}", identifier):
            raise ValueError("INVALID_JOB_ID")
        path = local_path(self.root / identifier)
        if not path.is_dir():
            raise FileNotFoundError("JOB_NOT_FOUND")
        return path

    def create(self, name, mode, model, history=False, language="auto"):
        if mode not in {"automatic", "supervised", "transcription"} or language not in {"auto", "en", "fr"}:
            raise ValueError("INVALID_MODE_OR_LANGUAGE")
        if not isinstance(name, str) or not name or len(name) > 200 or any(c in name for c in "/\\\x00\r\n"):
            raise ValueError("INVALID_FILENAME")
        if not isinstance(model, str) or len(model) > 200 or type(history) is not bool:
            raise ValueError("INVALID_OPTIONS")
        with self.lock:
            if len(self.list()) >= 30:
                raise ValueError("JOB_LIMIT_DELETE_FINISHED_JOBS")
            identifier = uuid.uuid4().hex
            path = self.root / identifier
            path.mkdir()
            write(path / "job.json", {"id": identifier, "name": name, "mode": mode, "model": model,
                "history": history, "language": language, "created": now(), "updated": now(),
                "status": "uploading", "stage": "Waiting for input", "progress": 0,
                "transcript": False, "notes": False, "error": None})
            return self.get(identifier)

    def get(self, identifier):
        return read(self.job(identifier) / "job.json")

    def update(self, identifier, **fields):
        with self.lock, state_lock(self.job(identifier)):
            data = self.get(identifier)
            data.update(fields, updated=now())
            write(self.job(identifier) / "job.json", data)
            return data

    def list(self):
        result = []
        for path in self.root.iterdir():
            if re.fullmatch(r"[a-f0-9]{32}", path.name):
                try:
                    result.append(self.get(path.name))
                except (ValueError, OSError):
                    continue
        return sorted(result, key=lambda x: x["created"], reverse=True)

    def delete(self, identifier):
        with self.lock:
            path = self.job(identifier)
            if path.parent != self.root or path.resolve().parent != self.root.resolve():
                raise ValueError("UNSAFE_CLEANUP_PATH")
            # Validate every directory before recursive removal; no linked targets.
            for directory, dirs, files in os.walk(path, followlinks=False):
                local_path(directory)
                for name in dirs + files:
                    local_path(Path(directory) / name)
            shutil.rmtree(path)
