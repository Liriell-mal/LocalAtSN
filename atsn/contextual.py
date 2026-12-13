"""Bounded reconstruction from reversible context blocks; no model-written memory."""
from collections import OrderedDict
from copy import deepcopy
from .budget import budget, output_reserve
from .context_blocks import build
from .editorial import WRITE, AUDIT, encoded, checked, output_schema
from .schema import fingerprint
from .thematic import reference, verify, safe_code
from .reconstruct import clean
from .inference import initialization_failure
from .boundaries import split_index, DEPENDENT

VERSION = "contextual-2-boundaries"


def outcome(notes):
    passages = [p for s in notes["sections"] for p in s["passages"]]
    fallback = sum(p.get("provenance") == "extractive-fallback" for p in passages)
    reconstructed = sum(p.get("provenance") == "ai-reconstructed-unverified" for p in passages)
    if notes.get("architecture") == "E-source-first-extractive":
        return "extractive", "not_attempted"
    if fallback and not reconstructed:
        return "extractive-fallback", "failed"
    if fallback:
        return "mixed", "partial"
    if any(w.get('stage') in {'arrangement','reconciliation','targeted_check','audit','boundary'} for w in notes.get('warnings',[])):
        return "reconstructed", "partial"
    return "reconstructed", "generated_unverified"


def reconstruct(source, model, progress=lambda *args: None, max_bytes=3000, strategy="audited_arrangement", trace=None):
    if strategy not in {"rewrite_audit", "audited_arrangement"}:
        raise ValueError("INVALID_CONTEXT_STRATEGY")
    if type(max_bytes) is not int or max_bytes < 64:
        raise ValueError("INVALID_CHUNK_SIZE")
    window_bytes=max(1600,max_bytes*2)
    mapping = build(source,version='context-blocks-2',window_bytes=window_bytes)
    if model.identity is None:
        model.inspect()
    blocks = mapping["blocks"]
    substantive = [b for b in blocks if clean(b["text"])]
    lang = source["language"] if source["language"] != "und" else "same language as source"
    warnings, issues, drafts, window_groups = [], [], [], []
    halted = False
    failed_calls = 0

    def write(batch):
        nonlocal halted, failed_calls
        if halted:
            return []
        payload = {"document_language": lang, "selected_topic": None,
                   "segments": [{"id": b["id"], "text": b["text"]} for b in batch]}
        schema = output_schema([b["id"] for b in batch])
        output = output_reserve(batch)
        plan = budget(model.context, WRITE, encoded(payload), output, schema)
        # Calls are bounded in both source and output. Split before sending; never truncate.
        if len(batch) > 1 and (not plan["fits"] or sum(len(b["text"].encode()) for b in batch) > window_bytes):
            middle = split_index(batch)
            if DEPENDENT.match(batch[middle]['text']):
                warnings.append({'stage':'boundary','code':'DEPENDENCY_BOUNDARY_REVIEW_REQUIRED'})
            return write(batch[:middle]) + write(batch[middle:])
        progress(0, f"Reconstructing context blocks {batch[0]['id']} to {batch[-1]['id']}")
        try:
            draft = checked(model.generate(WRITE, encoded(payload), output, schema), batch)
        except (ValueError, RuntimeError, KeyError, TypeError) as error:
            failed_calls += 1
            code = safe_code(error)
            warnings.append({"stage": "writing", "blocks": [b["id"] for b in batch], "code": code})
            if initialization_failure(error) or getattr(error, 'diagnostics', {}).get('http_status', 0) >= 500 or code in {"LOCAL_MODEL_TIMEOUT", "LOCAL_MODEL_CONNECTION_FAILED"}:
                halted = True
                return []
            if code == "MODEL_OUTPUT_INCOMPLETE" and budget(model.context, WRITE, encoded(payload), output*2, schema)["fits"]:
                try:
                    draft = checked(model.generate(WRITE, encoded(payload), output*2, schema), batch)
                except (ValueError, RuntimeError, KeyError, TypeError) as retry:
                    failed_calls += 1
                    code = safe_code(retry)
                    warnings.append({"stage": "expanded_output", "code": code})
                    if initialization_failure(retry) or code in {"LOCAL_MODEL_TIMEOUT", "LOCAL_MODEL_CONNECTION_FAILED"}:
                        halted = True
                    draft = None
            else:
                draft = None
            if draft is None:
                if failed_calls >= 4:
                    halted=True
                    warnings.append({'stage':'writing','code':'INFERENCE_FAILURE_BUDGET_EXHAUSTED'})
                if len(batch) > 1 and not halted:
                    middle = split_index(batch)
                    if DEPENDENT.match(batch[middle]['text']):
                        warnings.append({'stage':'boundary','code':'DEPENDENCY_BOUNDARY_REVIEW_REQUIRED'})
                    return write(batch[:middle]) + write(batch[middle:])
                return []
        failed_calls=0
        window_groups.append({b['id'] for b in batch})
        if trace:
            trace('written', [b['id'] for b in batch], deepcopy(draft))
        audit_payload = {**payload, "draft": draft}
        audit_schema = output_schema([b["id"] for b in batch], True)
        if budget(model.context, AUDIT, encoded(audit_payload), output, audit_schema)["fits"]:
            try:
                value = model.generate(AUDIT, encoded(audit_payload), output, audit_schema)
                corrected = checked(value, batch)
                if not isinstance(value.get("issues"), list) or any(not isinstance(i, str) for i in value["issues"]):
                    raise ValueError("INVALID_AUDIT_RESULT")
                draft = corrected
                issues.extend(value["issues"])
            except (ValueError, RuntimeError, KeyError, TypeError) as error:
                code = safe_code(error)
                warnings.append({"stage": "audit", "code": code})
                if initialization_failure(error) or code in {"LOCAL_MODEL_TIMEOUT", "LOCAL_MODEL_CONNECTION_FAILED"}:
                    halted = True
        else:
            warnings.append({"stage": "audit", "code": "AUDIT_CONTEXT_LIMIT_REVIEW_REQUIRED"})
        if trace:
            trace('audited', [b['id'] for b in batch], deepcopy(draft))
        return draft["sections"]

    if substantive:
        for window in mapping.get('windows',[]):
            selected=[b for b in substantive if b['id'] in window['blocks']]
            if selected:
                if window['forced']:
                    warnings.append({'stage':'boundary','code':'DEPENDENCY_BOUNDARY_REVIEW_REQUIRED','blocks':window['blocks']})
                drafts.extend(write(selected))
    if strategy == 'audited_arrangement' and len(window_groups)>1 and not halted:
        from .arrangement import arrange
        try:
            progress(.8,'Arranging written paragraphs without rewriting')
            drafts = arrange(model,drafts,lang,warnings)
        except (RuntimeError,ValueError) as error:
            warnings.append({'stage':'arrangement','code':safe_code(error)})
            halted=True
    by_id = {b["id"]: b for b in blocks}
    grouped = OrderedDict()
    represented = set()
    for section in drafts:
        dest = grouped.setdefault(section["title"].casefold(), {"title": section["title"], "passages": []})
        for p in section["paragraphs"]:
            represented.update(p["source_ids"])
            refs = [reference(r) for i in p["source_ids"] for r in by_id[i]["sources"]]
            dest["passages"].append({"text": p["text"], "sources": refs,
                                      "provenance": "ai-reconstructed-unverified"})
    sections = list(grouped.values())
    missing = [b for b in substantive if b["id"] not in represented]
    if missing:
        heading = "Passages sources à relire" if lang.startswith("fr") else "Source passages requiring review"
        while heading.casefold() in grouped:
            heading += " *"
        passages = [{"text": r["text"].strip(), "sources": [reference(r)], "provenance": "extractive-fallback"}
                    for b in missing for r in b["sources"] if clean(r["text"])]
        if passages:
            sections.append({"title": heading, "passages": passages})
        warnings.append({"stage": "writing", "code": "EXTRACTIVE_FALLBACK_USED", "context_blocks": len(missing)})
    coverage, seen = [], set()
    for section in sections:
        for p in section["passages"]:
            for r in p["sources"]:
                key = (r["id"], section["title"])
                if key not in seen:
                    coverage.append({"unit": r["id"], "source_id": r["source_id"], "topic": section["title"],
                                     "disposition": "cited_not_semantically_verified"})
                    seen.add(key)
    cited = {i for i, _ in seen}
    for b in blocks:
        for r in b["sources"]:
            if r["id"] not in cited:
                if clean(r["text"]) and b["id"] in represented:
                    raise ValueError("UNACCOUNTED_CONTEXT_REFERENCE")
                coverage.append({"unit": r["id"], "source_id": r["source_id"], "topic": "", "disposition": "noise"})
    notes = {"schema": "localatsn.notes.v2", "source_granularity": "context",
        "architecture": {"rewrite_audit":"C-context-block-editorial",
                         "audited_arrangement":"A-bounded-audit-arrangement"}[strategy], "prompt_version": VERSION, "execution": "bounded_windows",
        "language": source["language"], "source_sha256": source["sha256"], "source_revision": source["revision"],
        "source_reviewed": source["reviewed"], "review_status": "DRAFT — independent semantic review required",
        "sections": sections, "coverage": coverage, "warnings": warnings, "fallback_used": bool(missing),
        "self_audit_issues": issues, "context_mapping_sha256": mapping["sha256"],
        "context_builder": {**{k: mapping[k] for k in ("version", "max_bytes", "overlap", "separator")},'window_bytes':window_bytes},
        "model": deepcopy(model.identity), "measurements": deepcopy(model.calls),
        "settings": {"context": model.context, "window_max_source_bytes": window_bytes, "temperature": 0, "seed": 42,
                     "strategy":strategy,"windows":len(window_groups),"consecutive_failed_call_limit":4},
        "semantic_review": "Not independently performed; structural accounting is not semantic coverage"}
    notes["content_mode"], notes["reconstruction_status"] = outcome(notes)
    verify(source, notes)
    notes["sha256"] = fingerprint(notes)
    return notes
