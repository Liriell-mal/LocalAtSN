"""Pure synthetic-test helper extracted from the private development harness."""

def gold_origins(source, reference_source, refs):
    """Map exact character spans, never coincidentally equal IDs after resegmentation."""
    if source['sha256']==reference_source['sha256']:
        return {r['source_id'] for r in refs}
    if ' '.join(s['text'] for s in source['segments']) != ' '.join(s['text'] for s in reference_source['segments']):
        return set()
    actual={}; offset=0
    for s in source['segments']:
        actual[s['id']]=offset;offset+=len(s['text'])+1
    original=[];offset=0
    for s in reference_source['segments']:
        original.append((offset,offset+len(s['text']),s['id']));offset+=len(s['text'])+1
    result=set()
    for r in refs:
        a,b=(actual[r['source_id']]+x for x in r['offset'])
        result.update(sid for start,end,sid in original if a<end and b>start)
    return result
