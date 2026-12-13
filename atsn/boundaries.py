"""Deterministic bilingual boundary heuristic; not semantic verification."""
import re

ENDS = re.compile(r'[.!?](?:["\u201d\u00bb])?\s+')
DEPENDENT = re.compile(
    r"^[\s\"'\u201c\u201d\u00ab\u00bb]*(?:"
    r"that|this|these|those|it|its|they|their|such|however|but|yet|unless|except|otherwise|"
    r"the (?:former|latter)|in that case|only if|not necessarily|"
    r"ce|cet|cette|ces|cela|ceci|\u00e7a|il|elle|ils|elles|celui|celle|ceux|celles|"
    r"mais|pourtant|cependant|toutefois|sinon|sauf|en revanche|dans ce cas|"
    r"\u00e0 condition|seulement si|pas n\u00e9cessairement)\b", re.I)
STOP = set(('a an the and or of to in on at for from with as by is are was were be been '
            'we you i our your have has had do does did can could would should will '
            'le la les un une des du de et ou a au aux en sur pour par avec est sont '
            'nous vous je notre votre ont avait avoir etre qui que qu d l').split())
INTRO = re.compile(r"\b(?:let me (?:clarify|explain)|(?:correct|clarify) (?:one thing|one point)|"
                   r"je (?:pr\u00e9cise|corrige) (?:un point|une chose)|voici (?:la|le|les)|pr\u00e9cisons un point)\b",re.I)


def dependent_cut(before, after):
    return bool(DEPENDENT.match(after) or INTRO.search(ENDS.split(before.rstrip())[-1]))


def byte_end(text, start, capacity):
    end=start;size=0
    while end<len(text) and size+len(text[end].encode('utf-8'))<=capacity:
        size+=len(text[end].encode('utf-8'));end+=1
    return end


def affinity(before, after):
    def words(value):return set(re.findall(r'[^\W\d_]+',value.casefold()))-STOP
    left=ENDS.split(before.rstrip())[-1]
    right=ENDS.split(after)[0]
    return len(words(left)&words(right))


def windows(text, capacity):
    """Prefer low lexical overlap near capacity; never hide an unavoidable cut."""
    ends=[m.end() for m in ENDS.finditer(text)]
    result=[];start=0
    while start<len(text):
        limit=byte_end(text,start,capacity)
        if limit==len(text):end=limit;forced=False
        else:
            candidates=[p for p in ends if start<p<=limit and not dependent_cut(text[start:p],text[p:])]
            near=[p for p in candidates if len(text[start:p].encode('utf-8'))>=capacity*.6]
            if candidates:
                end=min(near or candidates,key=lambda p:(affinity(text[start:p],text[p:]),-p));forced=False
            else:
                available=[p for p in ends if start<p<=limit]
                end=max(available) if available else limit
                if not available:
                    spaces=list(re.finditer(r'\s+',text[start:end]))
                    if spaces:end=start+spaces[-1].end()
                forced=True
        result.append({'range':[start,end],'forced':forced});start=end
    return result


def split_index(batch):
    """Budget/output recovery also avoids starting on a dependent continuation."""
    choices=[i for i in range(1,len(batch)) if not dependent_cut(batch[i-1]['text'],batch[i]['text'])]
    return min(choices,key=lambda i:(affinity(batch[i-1]['text'],batch[i]['text']),abs(i-len(batch)/2))) if choices else len(batch)//2
