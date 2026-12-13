"""Local editable notes, separate from the immutable generated notes version."""
import copy
import re
from .reconstruct import verify
from .schema import fingerprint
from .storage import read

EDITABLE = ("id", "kind", "level", "runs", "origins")


def content(block):
    return {key: copy.deepcopy(block[key]) for key in EDITABLE}


def original_document(source, notes):
    verify(source, notes)
    blocks = []
    for section in notes["sections"]:
        blocks.append({"id": f"a{len(blocks):06}", "kind": "heading", "level": 2,
                       "runs": [{"text": section["title"], "bold": False, "italic": False}],
                       "sources": []})
        for passage in section["passages"]:
            blocks.append({"id": f"a{len(blocks):06}", "kind": "paragraph", "level": 0,
                           "runs": [{"text": passage["text"], "bold": False, "italic": False}],
                           "sources": copy.deepcopy(passage["sources"]),
                           "verification": passage.get("provenance", "source-span-verified")})
    for block in blocks:
        block["origins"] = [block["id"]]
        block["user_modified"] = False
        block.setdefault("verification", "ai-heading-unverified")
    result = {"schema": "localatsn.document.v2", "source_sha256": source["sha256"],
              "ai_sha256": notes["sha256"], "revision": 0, "blocks": blocks,
              "user_modified": False, "removed_original_blocks": [],
              "warnings": copy.deepcopy(notes["warnings"]), "architecture": notes["architecture"],
              "fallback_used": notes.get("fallback_used", notes["architecture"] == "E-source-first-extractive"),
              "semantic_review": "Not performed; edited wording and organization are not automatically verified"}
    result["sha256"] = fingerprint(result)
    return result


def build_document(original, blocks, revision):
    if not isinstance(blocks, list) or len(blocks) > 100000:
        raise ValueError("INVALID_DOCUMENT_BLOCKS")
    if type(revision) is not int or revision < 0:
        raise ValueError("INVALID_DOCUMENT_REVISION")
    baseline = {b["id"]: b for b in original["blocks"]}
    normalized, identifiers, represented = [], set(), set()
    characters = 0
    for raw in blocks:
        if not isinstance(raw, dict):
            raise ValueError("INVALID_DOCUMENT_BLOCK")
        identifier, kind, level = raw.get("id"), raw.get("kind"), raw.get("level")
        if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", identifier) or identifier in identifiers:
            raise ValueError("INVALID_DOCUMENT_BLOCK_ID")
        identifiers.add(identifier)
        if kind not in {"heading", "paragraph", "bullet", "number"} or type(level) is not int or level not in ({1, 2, 3} if kind == "heading" else {0}):
            raise ValueError("INVALID_DOCUMENT_FORMAT")
        origins, runs = raw.get("origins"), raw.get("runs")
        if not isinstance(origins, list) or len(origins) > len(baseline) or any(not isinstance(o, str) or o not in baseline for o in origins) or len(set(origins)) != len(origins):
            raise ValueError("INVALID_DOCUMENT_REFERENCE")
        if not isinstance(runs, list) or len(runs) > 10000:
            raise ValueError("INVALID_DOCUMENT_RUNS")
        cleaned = []
        for run in runs:
            if not isinstance(run, dict) or not isinstance(run.get("text"), str) or "\x00" in run["text"] or type(run.get("bold")) is not bool or type(run.get("italic")) is not bool:
                raise ValueError("INVALID_DOCUMENT_TEXT")
            characters += len(run["text"])
            if characters > 4_000_000:
                raise ValueError("DOCUMENT_SIZE_LIMIT")
            item = {key: run[key] for key in ("text", "bold", "italic")}
            if not item["text"]:
                continue
            if cleaned and all(cleaned[-1][k] == item[k] for k in ("bold", "italic")):
                cleaned[-1]["text"] += item["text"]
            else:
                cleaned.append(item)
        block = {"id": identifier, "kind": kind, "level": level, "runs": cleaned, "origins": list(origins)}
        unchanged = identifier in baseline and content(block) == content(baseline[identifier])
        # Lineage is not evidence. Only a block whose complete original wording
        # remains intact keeps its citations; split/pasted/inserted text cannot
        # obtain references by supplying another block's origins (or sources).
        same_wording = (identifier in baseline and origins == [identifier] and
                        "".join(r["text"] for r in cleaned) ==
                        "".join(r["text"] for r in baseline[identifier]["runs"]))
        refs = {r["id"]: copy.deepcopy(r) for r in baseline[identifier]["sources"]} if same_wording else {}
        block.update(sources=list(refs.values()), user_modified=not unchanged,
                     verification=baseline[identifier]["verification"] if unchanged else "user-modified-unverified")
        represented.update(origins)
        normalized.append(block)
    result = {k: copy.deepcopy(v) for k, v in original.items() if k != "sha256"}
    result.update(blocks=normalized, revision=revision,
                  user_modified=normalized != original["blocks"],
                  removed_original_blocks=[b["id"] for b in original["blocks"] if b["id"] not in represented])
    result["sha256"] = fingerprint(result)
    return result


def verify_document(source, notes, document):
    original = original_document(source, notes)
    if document.get("schema") != original["schema"] or document.get("source_sha256") != original["source_sha256"] or document.get("ai_sha256") != original["ai_sha256"]:
        raise ValueError("DOCUMENT_SOURCE_VERSION_MISMATCH")
    expected = build_document(original, document.get("blocks"), document.get("revision"))
    if document != expected:
        raise ValueError("DOCUMENT_HASH_OR_PROVENANCE_MISMATCH")
    return document


def current_document(directory):
    source, notes = read(directory / "transcript.json"), read(directory / "notes.json")
    original = original_document(source, notes)
    path = directory / "notes-edited.json"
    document = original
    if path.is_file():
        saved = read(path)
        if saved.get("schema") == "localatsn.document.v1":
            # Project old drafts into the safer provenance schema without losing
            # text/formatting or writing during a GET. Persist on the next save.
            if saved.get("source_sha256") != source["sha256"] or saved.get("ai_sha256") != notes["sha256"] or saved.get("sha256") != fingerprint({k: v for k, v in saved.items() if k != "sha256"}):
                raise ValueError("DOCUMENT_HASH_OR_PROVENANCE_MISMATCH")
            document = build_document(original, saved["blocks"], saved["revision"] + 1)
        else:
            document = verify_document(source, notes, saved)
    return document, original


def export_document(document, original):
    """Keep the editor draft intact. Skip cleared sections in both exports."""
    if not document["user_modified"]:
        return document
    kept = []
    ancestors = []
    for block in document["blocks"]:
        if block["kind"] == "heading":
            while ancestors and ancestors[-1]["level"] >= block["level"]:
                ancestors.pop()
            ancestors.append(block)
        if not any(run["text"].strip() for run in block["runs"]):
            continue
        if block["kind"] != "heading":
            kept.extend(h for h in ancestors if any(r["text"].strip() for r in h["runs"]))
            ancestors.clear()
            kept.append(block)
    if len(kept) == len(document["blocks"]):
        return document
    return build_document(original, kept, document["revision"])


def require_no_edits(directory):
    if (directory / "notes-edited.json").is_file() and current_document(directory)[0]["user_modified"]:
        raise ValueError("NOTES_EDITS_PRESENT_RESTORE_OR_EXPORT_FIRST")
