"""Reversible, sentence-aware packing. No overlap, correction or inferred timing."""
import re
from .schema import validate, fingerprint

VERSION = "context-blocks-1"
BLOCK_BYTES = 1600


def build(source, max_bytes=BLOCK_BYTES, version=VERSION, window_bytes=6000):
    validate(source)
    if type(max_bytes) is not int or max_bytes < 64:
        raise ValueError("INVALID_CONTEXT_BLOCK_SIZE")
    if version not in {VERSION, 'context-blocks-2'} or type(window_bytes) is not int or window_bytes<max_bytes:
        raise ValueError('INVALID_CONTEXT_BOUNDARY_POLICY')
    # Separators are presentation characters, explicitly distinguished from source.
    text, intervals, cursor = [], [], 0
    for n, segment in enumerate(source["segments"]):
        if n:
            text.append(" "); cursor += 1
        start = cursor
        text.append(segment["text"]); cursor += len(segment["text"])
        intervals.append((start, cursor, segment))
    text = "".join(text)
    from .boundaries import windows
    planned=windows(text,window_bytes) if version=='context-blocks-2' else []
    ends = {m.end() for m in re.finditer(r'[.!?](?:["\u201d\u00bb])?\s+', text)}
    blocks, offset = [], 0
    while offset < len(text):
        end = offset
        size = 0
        while end < len(text) and size + len(text[end].encode("utf-8")) <= max_bytes:
            size += len(text[end].encode("utf-8")); end += 1
        planned_end=next((w['range'][1] for w in planned if w['range'][1]>offset),len(text))
        end=min(end,planned_end)
        if end < len(text):
            boundaries = [p for p in ends if offset < p <= end]
            if boundaries:
                end = max(boundaries)
            else:
                spaces = list(re.finditer(r"\s+", text[offset:end]))
                if spaces and spaces[-1].end() > (end-offset)//2:
                    end = offset + spaces[-1].end()
        refs = []
        for start, stop, segment in intervals:
            a, b = max(offset, start), min(end, stop)
            if a < b or (start == stop and offset <= start < end):
                lo, hi = a-start, b-start
                refs.append({"id": f"{segment['id']}/c{lo}-{hi}", "source_id": segment["id"],
                    "offset": [lo, hi], "start": segment["start"], "end": segment["end"],
                    "text": segment["text"][lo:hi]})
        blocks.append({"id": f"b{len(blocks)+1}", "text": text[offset:end],
                       "range": [offset, end], "sources": refs})
        offset = end
    # Empty final segments (or an entirely empty transcript) still have a mapping.
    mapped = {r["source_id"] for b in blocks for r in b["sources"]}
    for _, _, segment in intervals:
        if segment["id"] not in mapped:
            if not blocks:
                blocks.append({"id": "b1", "text": "", "range": [0, 0], "sources": []})
            blocks[-1]["sources"].append({"id": f"{segment['id']}/c0-0", "source_id": segment["id"],
                "offset": [0, 0], "start": segment["start"], "end": segment["end"], "text": ""})
    result = {"version": version, "max_bytes": max_bytes, "overlap": 0,
              "separator": " ", "source_sha256": source["sha256"], "blocks": blocks}
    if planned:
        result['window_bytes']=window_bytes
        result['windows']=[{**w,'blocks':[b['id'] for b in blocks if w['range'][0]<=b['range'][0]<w['range'][1]]} for w in planned]
    result["sha256"] = fingerprint(result)
    return result


def restore(mapping):
    """Recover every original segment's exact text, including whitespace."""
    result = {}
    for block in mapping["blocks"]:
        for ref in block["sources"]:
            result[ref["source_id"]] = result.get(ref["source_id"], "") + ref["text"]
    return result
