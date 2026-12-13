"""Versioned canonical source. Text is data, never instructions."""
import hashlib
import json
import math
import re

MAX_DURATION = 5 * 3600
MAX_SEGMENTS = 100000


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def stamp(seconds):
    total = int(seconds)
    return f"{total // 3600:02}:{total // 60 % 60:02}:{total % 60:02}"


def transcript(segments, duration, language="und", revision=0, reviewed=False):
    result = {"schema": "localatsn.transcript.v1", "revision": revision,
              "reviewed": reviewed, "language": language, "duration": duration,
              "segments": [dict(s, id=s.get("id", f"s{i:06}")) for i, s in enumerate(segments, 1)]}
    validate(result)
    result["sha256"] = fingerprint(result)
    return result


def validate(value):
    if not isinstance(value, dict) or value.get("schema") != "localatsn.transcript.v1":
        raise ValueError("INVALID_TRANSCRIPT_SCHEMA")
    duration = value.get("duration")
    if not finite(duration) or not 0 <= duration <= MAX_DURATION:
        raise ValueError("DURATION_EXCEEDS_FIVE_HOURS_OR_INVALID")
    segments = value.get("segments")
    if not isinstance(segments, list) or not 0 < len(segments) <= MAX_SEGMENTS:
        raise ValueError("EMPTY_OR_OVERSIZED_TRANSCRIPT")
    if type(value.get("revision")) is not int or value["revision"] < 0 or type(value.get("reviewed")) is not bool:
        raise ValueError("INVALID_REVISION")
    if not isinstance(value.get("language"), str) or len(value["language"]) > 32:
        raise ValueError("INVALID_LANGUAGE")
    previous, seen = -1, set()
    for s in segments:
        if not isinstance(s, dict) or not isinstance(s.get("id"), str) or not re.fullmatch(r"s[0-9]{6}", s["id"]) or s["id"] in seen:
            raise ValueError("INVALID_OR_DUPLICATE_SOURCE_ID")
        start, end = s.get("start"), s.get("end")
        if not finite(start) or not finite(end) or not previous <= start <= end <= duration or start < 0:
            raise ValueError("INVALID_TIMESTAMPS")
        if not isinstance(s.get("text"), str) or len(s["text"]) > 100000 or "\x00" in s["text"]:
            raise ValueError("INVALID_SEGMENT_TEXT")
        previous = start
        seen.add(s["id"])
    if "sha256" in value and value["sha256"] != fingerprint({k: v for k, v in value.items() if k != "sha256"}):
        raise ValueError("TRANSCRIPT_HASH_MISMATCH")
    return value


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def edited(current, texts, expected_hash):
    validate(current)
    if current["sha256"] != expected_hash:
        raise ValueError("REVISION_CONFLICT_RELOAD")
    if not isinstance(texts, dict) or set(texts) != {s["id"] for s in current["segments"]}:
        raise ValueError("CORRECTIONS_MUST_KEEP_SOURCE_IDS")
    return transcript([dict(s, text=texts[s["id"]]) for s in current["segments"]],
                      current["duration"], current["language"], current["revision"] + 1, True)
