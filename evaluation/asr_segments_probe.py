"""Pure synthetic-test helper extracted from the private development harness."""

def split_at_pauses(segment, pause_seconds=2.0):
    original = {"start": float(segment.start), "end": float(segment.end), "text": segment.text.strip()}
    words = segment.words or []
    if not words or "".join(word.word for word in words).strip() != original["text"]:
        return [original], "WORD_ALIGNMENT_UNAVAILABLE_OR_TEXT_MISMATCH"
    if any(word.end < word.start or (i and word.start < words[i-1].start) for i, word in enumerate(words)):
        return [original], "WORD_ALIGNMENT_INVALID_TIMESTAMPS"
    groups, current = [], []
    for word in words:
        if current and word.start - current[-1].end > pause_seconds:
            groups.append(current); current = []
        current.append(word)
    if current:
        groups.append(current)
    result = [{"start": float(group[0].start), "end": float(group[-1].end),
               "text": "".join(word.word for word in group).strip()} for group in groups]
    if " ".join(item["text"] for item in result).split() != original["text"].split():
        return [original], "WORD_GROUPING_TEXT_MISMATCH"
    return result, None
