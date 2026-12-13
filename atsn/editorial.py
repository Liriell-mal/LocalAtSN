"""Reconstruct from complete source segments; split by theme only when necessary."""
import json
import re
from collections import OrderedDict
from .schema import fingerprint, validate
from .reconstruct import chunks, clean
from .thematic import BASE, obj, array, title, source_spans, reference, verify, safe_code

PROMPT_VERSION = "editorial-reconstruction-7"
WRITE = BASE + """Write a complete, detailed thematic document from the transcript.
This is editorial reconstruction, not a short summary or verbatim classification.
Remove conversational noise, false starts and redundant repetition. Integrate
distant related ideas. Preserve substantive details, examples, technical reasoning,
arguments, exceptions, qualifications, contradictions, uncertainties and questions.
Distinguish proposals from decisions and meaningful changes from corrected false
starts. Keep caveats attached to claims. Add no explanations or causal links that
the source does not establish. Do not invent consensus, deadlines or certainty.
Use descriptive headings in document_language and connected paragraphs. One source
segment may contribute to several topics and paragraphs. Use source_ids for
references; do not insert citation markers into paragraph text. No short length
target: preserve the information. Where selected_topic is supplied, reconstruct
only information relevant to it; complete source segments include context and may
also contain information handled by other topics. Do not strip that context away.
"""
AUDIT = BASE + """Audit the draft against the COMPLETE original segments in both
directions. Find missing details, examples, restrictions, conditions, disagreements
and uncertainty, then find unsupported or distorted draft assertions. Correct the
draft while retaining all valid content and its original language. Check numerical
values, units, negations, scope, proposals versus decisions and claim/caveat links.
Do not treat citations as evidence that all details were retained. Remove redundant
restatements, but never drop a qualification as repetition. Where selected_topic
is supplied, focus on that topic; other information is handled by other sections.
Return the COMPLETE corrected sections and an issues list describing what needed
correction. Keep citations in source_ids, not paragraph text. No external knowledge.
"""
MAP = BASE + """Discover the specific topics in these COMPLETE source segments.
Assign every segment one or more topics: a segment may contain several separate
information units. Keep claims with their caveats/objections. Use concrete neutral
headings in document_language. Avoid generic labels such as Overview, Process or
Other. Discover topics afresh; do not force later material into earlier themes.
This is an index for subsequent reconstruction from the full original text.
"""
MERGE = BASE + """Consolidate this topic index into document-level themes. Merge
synonyms and related subtopics under the SAME concrete heading; do not make a
separate heading for each fact, requirement or qualification. Keep distinct subject
areas separate instead of one generic umbrella for a whole meeting. Return an
assignments OBJECT: every supplied index is a required key and its value is the
consolidated heading from document_themes. Use ONLY those supplied headings.
This merges labels only: all source details remain available
to the subsequent writer. Do not create a summary or discard an index.
"""
CATALOG = BASE + """Design a small document outline for ALL of these discovered
subtopics. Return concrete document-level themes in document_language. Combine
related requirements, qualifications and examples into the same subject area;
do not repeat each supplied subtopic as a heading. Avoid generic Overview/Other.
Cover the breadth of subjects without forcing unrelated subjects together.
Choose complementary scopes. Do not include an umbrella theme whose coverage
duplicates several of the other themes; give each subject a useful primary home.
This outline organizes the complete original evidence, which is not summarized
or discarded. It is not a list of claims, a conclusion or a task list.
"""
TOPIC_SCOPE = """
The document_themes outline shows the other sections being written separately.
Use it to distinguish this selected_topic from neighboring subjects. Reconstruct
the relevant information units, not every sentence of a shared source segment.
Do not repeat a whole source passage merely because one detail belongs here.
Preserve the claim and all its qualifying conditions together in their primary
section. Keep necessary context and genuine cross-topic relationships, without
turning every section into another account of the whole meeting. Do not discard
unique information or a caveat to avoid repetition.
"""
NOISE = BASE + """Assess the uncited candidate in its ORIGINAL conversation context.
Is it only conversational noise or an empty acknowledgement, with no substantive
information? Return non_content=true ONLY then. Keep any decision, substantive
question/answer, disagreement, correction, qualification, example or uncertainty.
An acknowledgement that changes or confirms a decision is substantive. Irrelevance
to a heading does not make information noise. If context is incomplete or meaning
is uncertain, retain the candidate. Give a brief reason, without outside facts.
"""


def encoded(payload):
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def fits(model, system, payload, output):
    from .budget import budget
    return budget(model.context, system, encoded(payload), output)["fits"]


def output_schema(ids, audit=False):
    result = obj({"sections": array(obj({"title": {"type": "string"}, "paragraphs": array(obj({
        "text": {"type": "string"}, "source_ids": array({"type": "string", "enum": ids}, minItems=1)}), minItems=1)}), minItems=1)})
    if audit:
        result["properties"]["issues"] = array({"type": "string"})
        result["required"].append("issues")
    return result


def checked(value, batch):
    names, ids = set(), {s["id"] for s in batch}
    sections = value.get("sections")
    if not isinstance(sections, list) or not sections:
        raise ValueError("EMPTY_RECONSTRUCTION")
    # Strip redundant generated citation markers only when not literal source data.
    marker = r"(?:s\d{6}|b\d+)"
    pattern = rf"\s*\[{marker}(?:\s*,\s*{marker})*\]"
    literal_markers = any(re.search(rf"\b{marker}\b", s["text"], re.I) for s in batch)
    result = []
    for section in sections:
        heading = title(section["title"])
        if heading.casefold() in names or not isinstance(section.get("paragraphs"), list) or not section["paragraphs"]:
            raise ValueError("INVALID_DOCUMENT_STRUCTURE")
        names.add(heading.casefold()); paragraphs = []
        for p in section["paragraphs"]:
            text, refs = p.get("text"), p.get("source_ids")
            if not isinstance(text, str) or not text.strip() or len(text) > 40000 or "\x00" in text:
                raise ValueError("INVALID_RECONSTRUCTED_PARAGRAPH")
            if not isinstance(refs, list) or not refs or any(not isinstance(i, str) or i not in ids for i in refs):
                raise ValueError("INVALID_SOURCE_REFERENCE")
            if not literal_markers:
                text = re.sub(pattern, "", text)
                text = re.sub(rf"(?<=[.!?])(?:\s+{marker}(?:\s*,\s*{marker})*)+\s*$", "", text)
            if not text.strip():
                raise ValueError("EMPTY_RECONSTRUCTED_PARAGRAPH")
            paragraphs.append({"text": text.strip(),
                               "source_ids": list(dict.fromkeys(refs))})
        result.append({"title": heading, "paragraphs": paragraphs})
    return {"sections": result}


def write_section(model, batch, lang, warnings, audit_issues, output, topic=None, outline=None):
    payload = {"document_language": lang, "selected_topic": topic,
               "segments": [{"id": s["id"], "text": s["text"]} for s in batch]}
    scope = TOPIC_SCOPE if topic is not None else ''
    if outline is not None:
        payload['document_themes'] = outline
    schema = output_schema([s["id"] for s in batch])
    draft = None
    for attempt in range(2):
        try:
            draft = checked(model.generate(WRITE + scope, encoded(payload), output, schema), batch)
            break
        except (ValueError, RuntimeError, KeyError, TypeError) as error:
            warnings.append({"stage": "writing", "topic": topic, "attempt": attempt+1, "code": safe_code(error)})
    if draft is None:
        return []
    audit_payload = {**payload, "draft": draft}
    if fits(model, AUDIT + scope, audit_payload, output):
        try:
            value = model.generate(AUDIT + scope, encoded(audit_payload), output, output_schema([s["id"] for s in batch], True))
            corrected = checked(value, batch)
            if not isinstance(value.get("issues"), list) or any(not isinstance(i, str) for i in value["issues"]):
                raise ValueError("INVALID_AUDIT_RESULT")
            draft = corrected
            audit_issues.extend({"topic": topic, "issue": issue} for issue in value["issues"])
        except (ValueError, RuntimeError, KeyError, TypeError) as error:
            warnings.append({"stage": "audit", "topic": topic, "code": safe_code(error)})
    else:
        warnings.append({"stage": "audit", "topic": topic, "code": "AUDIT_CONTEXT_LIMIT_REVIEW_REQUIRED"})
    return draft["sections"]


def discover(model, spans, lang, progress, warnings, max_bytes):
    topics = OrderedDict()
    batches = list(chunks(spans, min(max_bytes, max(1000, model.context-5000))))
    for n,batch in enumerate(batches):
        progress(.3*n/len(batches), f"Discovering topics {n+1} of {len(batches)}")
        ids = [s["id"] for s in batch]
        schema = obj({"assignments": array(obj({"id": {"type": "string", "enum": ids},
                     "topics": array({"type": "string"}, minItems=1, maxItems=4)}), minItems=len(ids), maxItems=len(ids))})
        payload = {"document_language": lang, "segments": [{"id": s["id"], "text": s["text"]} for s in batch]}
        mapping = None
        for attempt in range(2):
            try:
                value = model.generate(MAP, encoded(payload), 2000, schema)["assignments"]
                if sorted(v["id"] for v in value) != sorted(ids):
                    raise ValueError("INCOMPLETE_THEME_MAP")
                mapping = {}
                for row in value:
                    if not isinstance(row["topics"], list) or not 1 <= len(row["topics"]) <= 4:
                        raise ValueError("INVALID_THEME_MAP")
                    mapping[row["id"]] = [title(t) for t in row["topics"]]
                break
            except (ValueError, RuntimeError, KeyError, TypeError) as error:
                warnings.append({"stage": "mapping", "batch": n+1, "attempt": attempt+1, "code": safe_code(error)})
        if mapping is None:
            continue  # Unmapped source is retained by the final fallback queue.
        for sid, labels in mapping.items():
            for label in labels:
                key = next((t for t in topics if t.casefold()==label.casefold()), label)
                topics.setdefault(key,set()).add(sid)
    names = list(topics)
    if len(names) < 2:
        return topics
    progress(.3, f"Consolidating {len(names)} discovered topics")
    payload = {"document_language":lang,"topics":[{"index":i,"title":n} for i,n in enumerate(names)]}
    themes = None
    for attempt in range(2):
        try:
            if themes is None:
                # Bound outline granularity, not information retained in its body.
                maximum = min(24, max(6, (len(spans)+3)//4))
                catalog = model.generate(CATALOG,encoded(payload),2000,
                    obj({'themes':array({'type':'string'},minItems=1,maxItems=maximum)}))['themes']
                if not isinstance(catalog,list):
                    raise ValueError('INVALID_DOCUMENT_OUTLINE')
                themes = [title(t) for t in catalog]
                if not 1<=len(themes)<=maximum or len({t.casefold() for t in themes})!=len(themes):
                    themes=None
                    raise ValueError('INVALID_DOCUMENT_OUTLINE')
            schema = obj({"assignments":obj({str(i):{'type':'string','enum':themes} for i in range(len(names))})})
            value = model.generate(MERGE,encoded({**payload,'document_themes':themes}),
                                   min(8000,max(2000,len(names)*32)),schema)['assignments']
            if not isinstance(value,dict) or set(value)!={str(i) for i in range(len(names))}:
                raise ValueError("INCOMPLETE_GLOBAL_TOPIC_MAP")
            merged = OrderedDict()
            for i,name in enumerate(names):
                heading=title(value[str(i)])
                if heading not in themes:
                    raise ValueError('INVALID_CONSOLIDATED_THEME')
                key=next((t for t in merged if t.casefold()==heading.casefold()),heading)
                merged.setdefault(key,set()).update(topics[name])
            return merged
        except (ValueError, RuntimeError, KeyError, TypeError) as error:
            warnings.append({"stage":"global_topics","attempt":attempt+1,"code":safe_code(error)})
    # Never expand hundreds of unmerged subtopics into repetitive pseudo-notes.
    # The final fallback queue retains every original substantive segment.
    return OrderedDict()


def review_uncited_noise(source, missing, model, warnings):
    """Conservative contextual decisions; original transcript always remains intact."""
    retained, decisions = [], []
    segments=source['segments'];positions={s['id']:i for i,s in enumerate(segments)}
    # Never use this small-noise check to discard longer passages or explicit
    # numbers, negations, decisions or conditions. It is not a semantic verifier.
    meaningful=re.compile(r"\d|\b(?:no|not|never|unless|but|however|approved|agreed|rejected|non|pas|jamais|mais|sauf|accord|refus)\b",re.I)
    for candidate in missing:
        if len(candidate['text'])>240 or meaningful.search(candidate['text']):
            retained.append(candidate);continue
        payload={'document_language':source['language'],'candidate':candidate,
                 'context_complete':True,'source_context':segments}
        if not fits(model,NOISE,payload,500):
            at=positions[candidate['source_id']]
            payload.update(context_complete=False,source_context=segments[max(0,at-2):at+3])
        try:
            value=model.generate(NOISE,encoded(payload),500,obj({'non_content':{'type':'boolean'},'reason':{'type':'string'}}))
            if type(value.get('non_content')) is not bool or not isinstance(value.get('reason'),str) or not value['reason'].strip():
                raise ValueError('INVALID_NOISE_ASSESSMENT')
            if value['non_content']:
                decisions.append({'source_id':candidate['source_id'],'reason':value['reason'],
                                  'verification':'model-assessed-unverified'})
            else:retained.append(candidate)
        except (ValueError,RuntimeError,KeyError,TypeError) as error:
            retained.append(candidate)
            warnings.append({'stage':'uncited_source_review','code':safe_code(error)})
    return retained,decisions


def reconstruct(source, model, progress=lambda *args:None, max_bytes=3000):
    validate(source)
    if model.identity is None:
        model.inspect()
    spans = source_spans(source, "segments"); by_id = {s["id"]:s for s in spans}
    substantive = [s for s in spans if clean(s["text"])]
    lang = source["language"] if source["language"] != "und" else "same language as source"
    output = min(5000, model.context//3)
    payload = {"document_language":lang,"selected_topic":None,
               "segments":[{"id":s["id"],"text":s["text"]} for s in substantive]}
    warnings, audit_issues, drafts = [], [], []
    direct = fits(model, WRITE, payload, output)
    if substantive and direct:
        progress(.1,"Reconstructing the complete source")
        drafts = write_section(model, substantive, lang, warnings, audit_issues, output)
    elif substantive:
        topics = discover(model, substantive, lang, progress, warnings, max_bytes)
        # Reserve enough input space for source AND draft in the later audit.
        writing_bytes = max(1000,(model.context-output-len((AUDIT+TOPIC_SCOPE).encode("utf-8"))-
                           len(encoded(list(topics)).encode('utf-8'))-2048)//2)
        for n,(topic,ids) in enumerate(topics.items()):
            progress(.3+.7*n/max(1,len(topics)),f"Reconstructing topic {n+1} of {len(topics)}")
            batches = list(chunks([s for s in substantive if s["id"] in ids],writing_bytes))
            if len(batches)>1:
                warnings.append({"stage":"writing","topic":topic,"code":"OVERSIZED_TOPIC_SPLIT_REVIEW_DISTANT_RELATIONSHIPS"})
            for batch in batches:
                result = write_section(model,batch,lang,warnings,audit_issues,output,topic,list(topics))
                # The selected topic is the validated global heading, even when
                # the model supplies subsidiary labels for a partition.
                drafts.extend({"title":topic,"paragraphs":s["paragraphs"]} for s in result)
    grouped = OrderedDict()
    for section in drafts:
        key = section["title"].casefold()
        grouped.setdefault(key,{"title":section["title"],"passages":[]})
        for p in section["paragraphs"]:
            grouped[key]["passages"].append({"text":p["text"],"sources":[reference(by_id[i]) for i in p["source_ids"]],
                                             "provenance":"ai-reconstructed-unverified"})
    sections = list(grouped.values())
    represented = {r["id"] for s in sections for p in s["passages"] for r in p["sources"]}
    missing = [s for s in substantive if s["id"] not in represented]
    non_content=[]
    if sections and missing:
        missing,non_content=review_uncited_noise(source,missing,model,warnings)
    if missing:
        heading = "Passages sources à relire" if lang.startswith("fr") else "Source passages requiring review"
        while heading.casefold() in grouped:
            heading += " *"
        sections.append({"title":heading,"passages":[{"text":s["text"].strip(),"sources":[reference(s)],
                         "provenance":"extractive-fallback"} for s in missing]})
        warnings.append({"stage":"writing","code":"EXTRACTIVE_FALLBACK_USED","source_segments":len(missing)})
    coverage=[]
    for section in sections:
        ids={r["id"] for p in section["passages"] for r in p["sources"]}
        coverage.extend({"unit":i,"source_id":i,"topic":section["title"],"disposition":"cited_not_semantically_verified"} for i in sorted(ids))
    coverage.extend({"unit":s["id"],"source_id":s["id"],"topic":"","disposition":"noise"} for s in spans if not clean(s["text"]))
    coverage.extend({'unit':d['source_id'],'source_id':d['source_id'],'topic':'','disposition':'noise',
                     'reason':d['reason'],'verification':d['verification']} for d in non_content)
    notes={"schema":"localatsn.notes.v2","source_granularity":"segments",
           "architecture":"R-full-source-editorial","execution":"direct" if direct else "global_topics",
           "prompt_version":PROMPT_VERSION,"language":source["language"],"source_sha256":source["sha256"],
           "source_revision":source["revision"],"source_reviewed":source["reviewed"],
           "review_status":"DRAFT — independent semantic review required","sections":sections,"coverage":coverage,
           "warnings":warnings,"fallback_used":bool(missing),"self_audit_issues":audit_issues,
           "non_content_decisions":non_content,
           "model":model.identity,"measurements":model.calls,
           "settings":{"context":model.context,"output_tokens_per_call":output,"temperature":0,"seed":42},
           "semantic_review":"Not independently performed; model self-audit and citation coverage do not certify fidelity"}
    verify(source,notes);notes["sha256"]=fingerprint(notes)
    return notes
