"""Local configuration. No package or model acquisition paths."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = {"localasr": str(ROOT.parent / "LocalASR"), "ollama_port": 11434,
            "model": "qwen3.8:27b", "context": 32768, "chunk_chars": 3000,
            "reconstruction": "thematic",
            "model_timeout": 300, "asr_profile": "vad_regions", "max_upload_bytes": 8 * 1024**3,
            "data_dir": str(ROOT / "job_data"), "port": 8790}


def settings():
    value = dict(DEFAULTS)
    path = ROOT / "local.json"
    if path.is_file():
        value.update(json.loads(path.read_text("utf-8")))
    for key in ("ollama_port", "port"):
        if type(value[key]) is not int or not 1024 <= value[key] <= 65535:
            raise ValueError("INVALID_LOCAL_PORT")
    if type(value["context"]) is not int or not 4096 <= value["context"] <= 32768:
        raise ValueError("INVALID_CONTEXT")
    if type(value["chunk_chars"]) is not int or not 1000 <= value["chunk_chars"] <= 12000:
        raise ValueError("INVALID_CHUNK_SIZE")
    if value["asr_profile"] not in {"vad_regions", "reference"}:
        raise ValueError("INVALID_ASR_PROFILE")
    if value["reconstruction"] not in {"thematic", "extractive"}:
        raise ValueError("INVALID_RECONSTRUCTION_ENGINE")
    return value
