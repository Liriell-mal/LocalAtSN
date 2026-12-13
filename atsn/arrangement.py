"""Label-only arrangement of already written paragraphs; no body rewriting."""
from collections import OrderedDict
from .budget import budget
from .editorial import encoded, CATALOG
from .thematic import BASE, obj, array, title, safe_code
from .inference import initialization_failure

ARRANGE = BASE + """Assign EACH written paragraph to exactly one supplied document
theme. Return paragraph IDs and headings only. Do not rewrite, omit, duplicate or
summarize the text. Place claims and related qualifications together, including
later clarifications of the same subject. Preserve distinct proposals and actual
decisions. Use the same theme for related ideas from distant windows.
"""


def flatten(draft):
    return [{'id':f'p{i+1}', 'title':s['title'], **p}
            for i,(s,p) in enumerate((s,p) for s in draft for p in s['paragraphs'])]


def arrange(model, drafts, lang, warnings):
    """Only labels change; paragraph words and references are assembled verbatim."""
    rows=flatten(drafts)
    if not rows: return drafts
    labels=list(dict.fromkeys(p['title'] for p in rows))
    if len(labels)<2: return drafts
    try:
        payload={'document_language':lang,'topics':[{'index':i,'title':t} for i,t in enumerate(labels)]}
        schema=obj({'themes':array({'type':'string'},minItems=1,maxItems=12)})
        if not budget(model.context,CATALOG,encoded(payload),1800,schema)['fits']:
            raise ValueError('OUTLINE_CONTEXT_LIMIT')
        themes=model.generate(CATALOG,encoded(payload),1800,schema)['themes']
        themes=[title(t) for t in themes]
        if not 1<=len(themes)<=12 or len(set(t.casefold() for t in themes))!=len(themes):
            raise ValueError('INVALID_DOCUMENT_OUTLINE')
        assignments={}
        batch=[]; size=0; batches=[]
        for p in rows:
            cost=len(encoded(p).encode())
            if batch and size+cost>6000: batches.append(batch);batch=[];size=0
            batch.append(p);size+=cost
        if batch: batches.append(batch)
        for batch in batches:
            payload={'document_language':lang,'document_themes':themes,'paragraphs':batch}
            schema=obj({'assignments':obj({p['id']:{'type':'string','enum':themes} for p in batch})})
            output=500+len(batch)*70
            if not budget(model.context,ARRANGE,encoded(payload),output,schema)['fits']:
                raise ValueError('ARRANGEMENT_CONTEXT_LIMIT')
            value=model.generate(ARRANGE,encoded(payload),output,schema)['assignments']
            if set(value)!=set(p['id'] for p in batch) or any(t not in themes for t in value.values()):
                raise ValueError('INCOMPLETE_PARAGRAPH_ARRANGEMENT')
            assignments.update(value)
        grouped=OrderedDict((t,[]) for t in themes)
        for p in rows:
            grouped[assignments[p['id']]].append({'text':p['text'],'source_ids':p['source_ids']})
        return [{'title':t,'paragraphs':p} for t,p in grouped.items() if p]
    except (ValueError,RuntimeError,KeyError,TypeError) as error:
        if initialization_failure(error) or safe_code(error) in {'LOCAL_MODEL_TIMEOUT','LOCAL_MODEL_CONNECTION_FAILED'}: raise
        warnings.append({'stage':'arrangement','code':safe_code(error)})
        return drafts
