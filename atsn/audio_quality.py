"""Conservative warning for text aligned to exact digital silence; never edit ASR."""
import math
import wave
from .schema import validate


def digital_silence(path, source):
    validate(source)
    flagged = []
    padding = .25
    with wave.open(str(path), "rb") as audio:
        if audio.getsampwidth() != 2 or audio.getcomptype() != "NONE":
            raise ValueError("UNSUPPORTED_DECODED_PCM")
        rate, frames = audio.getframerate(), audio.getnframes()
        for segment in source["segments"]:
            if not segment["text"].strip() or segment["end"] <= segment["start"]:
                continue
            start = max(0, math.floor((segment["start"] - padding) * rate))
            end = min(frames, math.ceil((segment["end"] + padding) * rate))
            if start >= end:
                continue
            audio.setpos(start)
            remaining, silent = end - start, True
            while remaining:
                count = min(remaining, 16384)
                block = audio.readframes(count)
                if not block or any(block):
                    silent = False
                    break
                remaining -= count
            if silent:
                flagged.append(segment["id"])
    return {"method": "exact_zero_s16_pcm_with_padding", "padding_seconds": padding,
            "raw_source_sha256": source["sha256"], "segment_ids": flagged,
            "warning_count": len(flagged),
            "scope": "Only exact digital silence; not a speech detector or general ASR accuracy score. Text remains unchanged."}
