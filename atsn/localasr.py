"""Read-only process integration with the existing LocalASR engine."""
import hashlib
import json
import sys
from pathlib import Path
from .config import ROOT, settings
from .schema import transcript
from .storage import local_path, read, write


def runtime():
    root = local_path(Path(settings()["localasr"]))
    config = read(root / "runtime" / "independent" / "local.json")
    return root, config


def authorize_bridge():
    root, config = runtime()
    inventory = root / "runtime" / "independent" / "inventory.json"
    approval_file = ROOT / "runtime-approval.json"
    if not approval_file.is_file():
        raise PermissionError("LOCALATSN_RUNTIME_REUSE_APPROVAL_REQUIRED")
    approval = read(approval_file)
    actual = hashlib.sha256(inventory.read_bytes()).hexdigest()
    if approval.get("approved") is not True or approval.get("inventory_sha256") != actual or approval.get("localasr") != str(root):
        raise PermissionError("LOCALATSN_RUNTIME_APPROVAL_MISMATCH")
    if Path(sys.executable).resolve() != Path(config["python"]).resolve():
        raise PermissionError("APPROVED_BRIDGE_INTERPRETER_REQUIRED")
    sys.path.insert(0, str(root))
    from app.config import offline
    offline()
    return config


def approved_imports():
    config = authorize_bridge()
    from app.security import enable_reviewed_imports
    enable_reviewed_imports()  # Original hash-bound inventory + import checks.
    return config


def transcribe(job_path, metadata, progress):
    if settings()["asr_profile"] == "vad_regions":
        from .asr_regions import transcribe_regions
        return transcribe_regions(job_path, metadata, progress)
    config = authorize_bridge()
    from app.storage import Store as ASRStore
    from app.worker import run
    source = local_path(job_path / metadata["media_file"])
    store = ASRStore(job_path / "asr")
    profile = {"auto": "auto", "en": "anglais", "fr": "francais"}[metadata["language"]]
    identifier = store.create(source, profile, limit=18001)
    progress(.05, "Transcribing with LocalASR (CPU / INT8)")
    # Original worker verifies inventory and enables reviewed imports itself.
    run(store.root, identifier)
    state = store.metadata(identifier)
    if state["status"] != "DRAFT":
        raise RuntimeError("ASR_FAILED_" + state.get("error_code", "UNKNOWN"))
    raw = read(store.project(identifier) / "raw_transcript.json")
    result = transcript(raw["segments"], state["duration_seconds"], state.get("detected_language", "und"))
    from .audio_quality import digital_silence
    write(job_path / "asr-quality.json", digital_silence(store.project(identifier) / "work" / "audio.wav", result))
    write(job_path / "asr-measurements.json", {"asr_profile": "reference",
        "playback_wav": f"asr/projects/{identifier}/work/audio.wav", **{k: state.get(k) for k in (
        "asr_seconds", "total_seconds", "model", "model_revision", "versions", "device", "compute_type",
        "duration_seconds", "source_unchanged", "source_mtime_unchanged", "asr_timestamp_adjustment")}})
    return result
