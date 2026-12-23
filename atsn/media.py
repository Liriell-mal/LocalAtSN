"""Reclaim only job-owned working media. Never accept a path from the UI."""
import hashlib
import re
import wave

from .schema import fingerprint, validate
from .storage import local_path, read


def identity(path):
    stat = local_path(path).stat()
    if not path.is_file() or stat.st_nlink != 1 or getattr(stat, "st_file_attributes", 0) & 1024:
        raise ValueError("UNSAFE_MEDIA")
    return [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns]


def _verified(path, meta):
    from .server import export_path
    if (meta["status"] != "complete" or meta.get("error") or meta.get("export_errors")
            or meta.get("reconstruction_status") in {"failed", "partial"} or not meta["transcript"]):
        raise ValueError("KEEP_MEDIA_FOR_RECOVERY")
    source = validate(read(path / "transcript.json"))
    raw = validate(read(path / "raw.json"))
    if (not raw.get("sha256") or not any(s["text"].strip() for s in source["segments"])
            or source["sha256"] != meta["source_sha256"] or raw != read(path / "transcript-v0.json")):
        raise ValueError("KEEP_MEDIA_FOR_RECOVERY")
    versions = [source["sha256"], raw["sha256"]]
    required = ["transcript.pdf"]
    if meta["mode"] != "transcription":
        from .document import current_document
        if not meta["notes"] or (meta["mode"] == "supervised" and not source["reviewed"]):
            raise ValueError("KEEP_MEDIA_FOR_RECOVERY")
        versions.append(current_document(path)[0]["sha256"])
        required.append("notes.pdf")
    for key in required:
        pdf = local_path(export_path(path, key))
        version = read(local_path(pdf.with_suffix(".version.json")))
        with pdf.open("rb") as stream:
            if stream.read(5) != b"%PDF-":
                raise ValueError("INVALID_SAVED_PDF")
            stream.seek(max(0, pdf.stat().st_size - 128))
            if not stream.read().rstrip().endswith(b"%%EOF"):
                raise ValueError("INVALID_SAVED_PDF")
            stream.seek(0)
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if version.get("pdf_sha256", digest) != digest:
                raise ValueError("INVALID_SAVED_PDF")
            versions.append(digest)
    return versions


def _plan(store, identifier):
    path, meta = store.job(identifier), store.get(identifier)
    versions = _verified(path, meta)
    files = {}
    for folder, filename in (("asr-regions", "audio.wav"), ("asr/projects", "work/audio.wav")):
        root = local_path(path / folder)
        if not root.is_dir():
            continue
        for attempt in root.iterdir():
            if re.fullmatch(r"[a-f0-9]{32}", attempt.name):
                item = local_path(attempt / filename)
                if item.exists():
                    files[item.relative_to(path).as_posix()] = identity(item)
    media = meta.get("media_file")
    if media and re.fullmatch(r"input\.(wav|mp3|m4a|mp4|mov|mkv)", media):
        files[media] = identity(path / media)
    if media and media not in files:
        raise ValueError("UNSAFE_MEDIA")
    owned = meta.get("owned_upload")
    if owned:
        name = owned["name"]
        if not re.fullmatch(r"input\.(wav|mp3|m4a|mp4|mov|mkv)", name):
            raise ValueError("UNSAFE_MEDIA")
        if (path / name).exists():
            if identity(path / name) != owned["identity"]:
                raise ValueError("MEDIA_CHANGED")
            files[name] = owned["identity"]
    return path, meta, files, fingerprint([identifier, versions, meta["history"], media, files])


def preview(store, identifier):
    _, meta, files, token = _plan(store, identifier)
    return {"bytes": sum(v[2] for v in files.values()), "count": len(files),
            "playback": bool(meta.get("media_file")), "token": token}


def reclaim(store, identifier, *, token=None, compact=False):
    path, meta, files, current = _plan(store, identifier)
    media = meta.get("media_file")
    if compact:
        # Only new browser uploads have an ownership marker. Keep one playable
        # file until the owner confirms the exports or releases playback.
        if not meta.get("owned_upload") or not media:
            return 0
        keep = media
        measurements = read(path / "asr-measurements.json")
        if measurements.get("source_unchanged") is not True or measurements.get("source_mtime_unchanged") is not True:
            raise ValueError("MEDIA_CHANGED")
        decoded = measurements.get("playback_wav")
        if decoded not in files or not decoded.endswith("/audio.wav"):
            raise ValueError("UNSAFE_MEDIA")
        # Unrecognized leftovers are eligible only via the explicit preview.
        files = {name: info for name, info in files.items()
                 if name in {media, decoded, meta["owned_upload"]["name"]}}
        info = files[decoded]
        if info[2] < files[media][2]:
            try:
                audio = wave.open(str(path / decoded), "rb")
            except wave.Error as exc:
                raise ValueError("INVALID_PLAYBACK_WAV") from exc
            with audio:
                duration = read(path / "raw.json")["duration"]
                if (audio.getparams()[:3] == (1, 2, 16000) and audio.getnframes() > 0
                        and abs(audio.getnframes() / 16000 - duration) < .001
                        and info[2] >= audio.getnframes() * 2 + 44):
                    keep = decoded
                else:
                    raise ValueError("INVALID_PLAYBACK_WAV")
        files.pop(keep)
        if keep != media:
            store.update(identifier, media_file=keep)
    elif not token or token != current:
        raise ValueError("MEDIA_PREVIEW_CHANGED")
    freed = 0
    for name in sorted(files, key=lambda n: n == media):
        item = path / name
        if identity(item) != files[name]:
            raise ValueError("MEDIA_CHANGED")
        item.unlink()
        freed += files[name][2]
        if not compact and name == media:
            store.update(identifier, media_file=None, media_cleanup_pending=False)
    return freed
