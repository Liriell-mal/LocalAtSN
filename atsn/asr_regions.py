"""Recognize detected speech regions with the approved LocalASR components."""
import importlib.metadata
import sys
import time
import uuid
from .schema import MAX_DURATION, finite, transcript
from .storage import local_path, write
from .audio_quality import digital_silence

VAD_PARAMETERS = {"threshold": .2, "min_speech_duration_ms": 0,
                  "min_silence_duration_ms": 2000, "speech_pad_ms": 400}


def validate_regions(regions, sample_count):
    previous = 0
    for region in regions:
        start, end = region["start"], region["end"]
        if type(start) is not int or type(end) is not int or not previous <= start < end <= sample_count:
            raise ValueError("INVALID_SPEECH_REGIONS")
        previous = end
    return regions


def transcribe_regions(job_path, metadata, progress):
    from .localasr import approved_imports
    config = approved_imports()
    from app.source import protected_read, stream_digest
    from app.decoder import decode_media
    from app.worker import deny_network, validate_runtime, bound_final_asr_timestamp
    sys.addaudithook(deny_network)
    validate_runtime(config)
    from faster_whisper import WhisperModel
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    started = time.monotonic()
    source = local_path(job_path / metadata["media_file"])
    scratch = job_path / "asr-regions" / uuid.uuid4().hex
    scratch.mkdir(parents=True)
    decoded = scratch / "audio.wav"
    language = {"auto": None, "en": "en", "fr": "fr"}[metadata["language"]]
    configured = next((p for p in config["profiles"].values() if p.get("language") == language and p.get("task") == "transcribe"), None)
    if configured is None:
        raise ValueError("LOCALASR_LANGUAGE_PROFILE_MISSING")
    profile = {key: value for key, value in configured.items() if key != "label"}
    # Detection is separate; never concatenate distant speech before recognition.
    profile.update(vad_filter=False, word_timestamps=False)
    profile.pop("vad_parameters", None)
    raw, segments, adjustments = [], [], []
    before_stat = source.stat()
    with protected_read(source) as stream:
        before = stream_digest(stream)
        try:
            progress(.03, "Decoding with the approved local decoder")
            audio, duration = decode_media(stream, decoded, MAX_DURATION + 1)
            if not 0 < duration <= MAX_DURATION:
                raise ValueError("DURATION_EXCEEDS_FIVE_HOURS_OR_INVALID")
            progress(.1, "Detecting speech regions locally")
            asr_started = time.monotonic()
            regions = validate_regions(get_speech_timestamps(audio, VadOptions(**VAD_PARAMETERS)), len(audio))
            write(scratch / "regions.json", {"sample_rate": 16000, "parameters": VAD_PARAMETERS, "regions": regions})
            if not regions:
                raise ValueError("NO_SPEECH_DETECTED_REVIEW_AUDIO_OR_USE_REFERENCE_PROFILE")
            model = WhisperModel(config["model_path"], device=config["device"], compute_type=config["compute_type"], local_files_only=True)
            detected_language = language
            for index, region in enumerate(regions):
                progress(.15 + .8 * index / len(regions), f"Transcribing speech region {index + 1} of {len(regions)}")
                generated, info = model.transcribe(audio[region["start"]:region["end"]], **profile)
                local_segments = [{"start": float(s.start), "end": float(s.end), "text": s.text.strip()} for s in generated]
                if detected_language is None:
                    detected_language = info.language
                    profile["language"] = detected_language
                raw.append({"region": region, "segments": local_segments, "detected_language": info.language})
                local_duration = (region["end"] - region["start"]) / 16000
                bounded, adjustment = bound_final_asr_timestamp(local_segments, local_duration)
                if any(not finite(s["start"]) or not finite(s["end"]) or not 0 <= s["start"] <= s["end"] <= local_duration for s in bounded):
                    raise ValueError("ASR_REGION_TIMESTAMPS_OUT_OF_BOUNDS")
                if adjustment:
                    adjustments.append({"region_index": index, **adjustment})
                offset = region["start"] / 16000
                segments.extend(dict(s, start=s["start"] + offset, end=s["end"] + offset) for s in bounded)
            if not segments:
                raise ValueError("NO_SPEECH_DETECTED_REVIEW_AUDIO_OR_USE_REFERENCE_PROFILE")
            result = transcript(segments, duration, detected_language or "und")
            measurements = {"asr_seconds": round(time.monotonic() - asr_started, 3),
                "model": config["model"], "model_revision": config["revision"],
                "versions": {name: importlib.metadata.version(name) for name in ("faster-whisper", "ctranslate2", "av", "numpy", "onnxruntime")},
                "device": model.model.device, "compute_type": model.model.compute_type,
                "duration_seconds": duration, "speech_seconds": sum(r["end"]-r["start"] for r in regions) / 16000,
                "speech_region_count": len(regions), "asr_profile": "vad_regions",
                "vad_parameters": VAD_PARAMETERS, "recognition_parameters": profile,
                "asr_timestamp_adjustments": adjustments,
                "qualification": "Source recognition remains unreviewed; VAD can miss quiet speech"}
        finally:
            write(scratch / "recognized.json", {"regions": raw, "complete": "result" in locals()})
            after = stream_digest(stream)
            if before != after or before_stat.st_mtime_ns != source.stat().st_mtime_ns:
                raise ValueError("SOURCE_INTEGRITY_FAILED")
    write(job_path / "asr-quality.json", digital_silence(decoded, result))
    measurements.update(total_seconds=round(time.monotonic() - started, 3), source_unchanged=True, source_mtime_unchanged=True,
                        playback_wav=decoded.relative_to(job_path).as_posix())
    write(job_path / "asr-measurements.json", measurements)
    return result
