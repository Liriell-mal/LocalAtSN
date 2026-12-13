"""Compact display only; canonical references and offsets remain unchanged."""
from .schema import stamp


def label(refs):
    unique = {r['source_id']: r for r in refs}
    ordered = sorted(unique.values(), key=lambda r: (r['start'], r['source_id']))
    groups = []
    for r in ordered:
        if groups and int(r['source_id'][1:]) == int(groups[-1][-1]['source_id'][1:])+1:
            groups[-1].append(r)
        else:
            groups.append([r])
    return '; '.join((g[0]['source_id'] if len(g)==1 else g[0]['source_id']+'–'+g[-1]['source_id']) +
                     f" [{stamp(min(r['start'] for r in g))}–{stamp(max(r['end'] for r in g))}]" for g in groups)
