"""Conservative correspondence between two ordered editions of one text.

A line number is an editorial label, never a physical location. Establish
line pairs from the text, then compare complete token groups within a pair.
No vocabulary, accounting code, frequency, or inferred meaning enters here.
"""
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
import re
import unicodedata

from . import fields, oracc

# Canonicalize *toward* CDLI ATF. E.g. do not replace the number in 2(diš)
# with a sign index. Preserve case, sign operators, hyphens and determinatives.
_ASCII = str.maketrans({
    **dict(zip('₀₁₂₃₄₅₆₇₈₉ₓḫḪʾ×', "0123456789xhH'x")),
    'š': 'sz', 'Š': 'SZ', 'ṣ': 's,', 'Ṣ': 'S,', 'ṭ': 't,', 'Ṭ': 'T,',
    'ś': "s'", 'Ś': "S'", 'ŋ': 'j', 'Ŋ': 'J', 'ĝ': 'j', 'Ĝ': 'J',
})
_MARKS = str.maketrans('', '', '[]⸢⸣⸤⸥#?!<>*')
_LOST = re.compile(r'\.\.|…|(?:^|[-{}.(])(?:x|n|X)(?:$|[-{}.()])|<<|>>|\$')


@lru_cache(maxsize=65536)
def technical(text: str) -> str:
    """Encoding equivalence only. Editorial marks remain searchable."""
    return ' '.join(unicodedata.normalize('NFC', text).translate(_ASCII).split())


@lru_cache(maxsize=65536)
def key(text: str) -> str:
    """Broader retrieval key. Never substitute it for the source spelling."""
    return technical(text).translate(_MARKS)


def readable(text: str) -> bool:
    return bool(key(text)) and not _LOST.search(key(text)) and '<<' not in text and '>>' not in text


@dataclass(frozen=True, slots=True)
class Link:
    line: int               # 1-based witness line
    start: int              # half-open local token range
    end: int
    external: int           # 0-based ORACC line ordinal (not the label)
    first: int              # half-open ORACC word range
    stop: int
    basis: str
    match: str              # exact, segmented, conflict or lost
    marked: bool


def _signature(words):
    # A hyphen and a word boundary are comparable for alignment only.
    return '-'.join(key(w).replace('...', 'x') for w in words)


def _line_pairs(local, external):
    """Match intact runs first. Fill only equal-length gaps in supported order."""
    # In this export the explicit inline blank often has three "o"
    # placeholders (POS u). Compare these as layout in the line signature
    # only. The token comparison still sees all four original pieces.
    a = [_signature(l.tokens).replace('($-blank-space-$)', 'o-o-o') for l in local]
    b = [_signature(w.form for w in l.words) for l in external]
    if not a or not b:
        return
    ca, cb = Counter(a), Counter(b)

    def support_count(i):
        words = local[i].tokens
        excluded = editorial(words)[1] if '($' in words else ()
        return sum(readable(t) for j, t in enumerate(words) if j not in excluded)

    # In most texts even printed line numbers agree, but a completely
    # different edition can start at the same printed coordinate.
    same = len(a) == len(b)
    right_at = {sig: j for j, sig in enumerate(b) if cb[sig] == 1}
    displaced = any(ca[sig] == 1 and right_at.get(sig, i) != i and support_count(i)
                    for i, sig in enumerate(a))
    labels = same and all(l.label == r.n for l, r in zip(local, external))
    if same and not displaced and (a == b or labels):
        support = [i for i in range(len(a)) if a[i] == b[i] and support_count(i)]
        if (len(support) >= 2 and len(support) * 2 >= len(a)) or (
                a == b and len(a) == 1 and support_count(0) > 1):
            for i in range(len(a)):
                yield i, i, 'parallel' if labels else 'renumbered'
            return

    # Restrict matching blocks to runs containing a unique anchor, or
    # sufficiently distinctive contiguous context on both sides.
    anchors = []
    for i, j, n in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        if not n:
            continue
        good = [k for k in range(i, i+n) if support_count(k)]
        unique = any(ca[a[k]] == cb[a[k]] == 1 for k in good)
        if not unique and len(good) >= 2:
            seq = a[i:i+n]
            unique = all(sum(s[p:p+n] == seq for p in range(len(s)-n+1)) == 1
                         for s in (a, b))
        if unique:
            anchors.extend((i+k, j+k) for k in range(n))
    if not anchors:
        return
    if len(anchors) == 1:
        i, j = anchors[0]
        if (support_count(i) < 2 or
                (max(len(a), len(b)) > 1 and local[i].label != external[j].n)):
            return

    # Repeated boundary lines may belong to a different copy. At edited
    # joins insist on uniqueness or an unbroken run with corroborating labels.
    for k, (i, j) in enumerate(anchors):
        if k:
            x, y = anchors[k-1]
            if i-x == j-y:
                for offset in range(1, i-x):
                    yield x+offset, y+offset, 'bracketed'
        repeated = ca[a[i]] > 1 or cb[a[i]] > 1
        before = k > 0 and anchors[k-1] == (i-1, j-1)
        after = k+1 < len(anchors) and anchors[k+1] == (i+1, j+1)
        if not repeated or (before and after) or (
                (before or after) and local[i].label == external[j].n and ca[a[i]] == cb[a[i]]):
            yield i, j, 'run'
    # Leading/trailing partial lines require matching lengths, labels and
    # independent support from several intact lines.
    if len(anchors) >= 2:
        i, j = anchors[0]
        x, y = anchors[-1]
        if i == j:
            for p in range(i):
                if local[p].label == external[p].n:
                    yield p, p, 'edge'
        if len(a)-x == len(b)-y:
            for t in range(1, len(a)-x):
                if local[x+t].label == external[y+t].n:
                    yield x+t, y+t, 'edge'


def _groups(left, right):
    """Return minimal equal runs bounded by *whole words* in both editions."""
    # A deleted copy can flank the live word on either side. Accept the
    # remaining positions only if the entire line then agrees word for word.
    # A deletion inside a word or spanning words cannot license this shortcut.
    if len(left) > len(right) and any('<<' in w for w in left):
        live = [i for i, w in enumerate(left) if not re.fullmatch(r'<<[^<>]+>>', w)]
        if [key(left[i]) for i in live] == [key(w) for w in right]:
            for j, i in enumerate(live):
                yield i, i+1, j, j+1, 'exact'
            return

    def parts(words):
        signs, bounds = [], {0: 0}
        for i, w in enumerate(words):
            signs.extend(key(w).replace('...', 'x').split('-'))
            bounds[len(signs)] = i+1
        return signs, bounds

    a, la = parts(left)
    b, lb = parts(right)

    def unique(seq, sub):
        return sum(seq[p:p+len(sub)] == sub for p in range(len(seq)-len(sub)+1)) == 1

    if a == b:
        blocks = [(0, 0, len(a))]
    else:
        blocks = SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()
    x = y = 0
    for i, j, n in blocks:
        bounds = [(la[i+k], lb[j+k]) for k in range(n+1) if i+k in la and j+k in lb]
        if a != b and len(bounds) > 1:
            # Even a multi-sign repeated name may have several equally
            # good locations. Count the normalized *run*, not raw strings.
            sub = a[i:i+n]
            if not (unique(a, sub) and unique(b, sub)):
                continue
        for (u, v), (end, stop) in zip(bounds, bounds[1:]):
            if a != b:
                # A unique longer run may start/end with a repeated token
                # (gur gur lugal vs gur lugal). Its copy is not determined.
                def adjacent(words, start, stop):
                    segment = _signature(words[start:stop])
                    return ((start > 0 and key(words[start-1]) == segment) or
                            (stop < len(words) and key(words[stop]) == segment))

                if (u == bounds[0][0] or end == bounds[-1][0]) and (
                        adjacent(left, u, end) or adjacent(right, v, stop)):
                    continue
            if u > x and v > y:
                yield x, u, y, v, 'conflict'
            yield u, end, v, stop, 'exact' if end-u == stop-v == 1 else 'segmented'
            x, y = end, stop
    if len(left) > x and len(right) > y:
        yield x, len(left), y, len(right), 'conflict'


def editorial(words):
    """Carry restorations, deletions and inline dollar comments across tokens."""
    marked, deleted = set(), set()
    depth = removal = 0
    note = False
    for i, w in enumerate(words):
        if depth or key(w) != technical(w):
            marked.add(i)
        if '($' in w:
            note = True
        if note or removal or '<<' in w or '>>' in w:
            deleted.add(i)
        if '$)' in w:
            note = False
        depth = max(0, depth + sum(w.count(c) for c in '[<⸢⸤') -
                    sum(w.count(c) for c in ']>⸣⸥'))
        removal = max(0, removal + w.count('<<') - w.count('>>'))
    return marked, deleted


def _sections(witness):
    envelope = False
    seal = None
    for l in fields.lines(witness):
        if l.raw.strip() in ('@tablet', '@envelope'):
            envelope = l.raw.strip() == '@envelope'
            seal = None
        if l.tokens and l.tokens[0] == '@seal':
            seal = l.tokens[1] if len(l.tokens) > 1 else '?'
        if l.label:
            yield l.number, (envelope, seal)


def align(witness: str, text: oracc.Text) -> list[Link]:
    local = [l for l in fields.lines(witness) if l.label and l.tokens]
    external = text.lines
    sections = dict(_sections(witness))
    has_envelope = any(l.label.startswith('env ') for l in external)
    links = []
    for i, j, basis in _line_pairs(local, external):
        l, r = local[i], external[j]
        env, seal = sections[l.number]
        ext_seal = re.search(r'\bseal (\d+)', r.label)
        if (seal or None) != (ext_seal[1] if ext_seal else None):
            continue
        if has_envelope and env != r.label.startswith('env '):
            continue
        local_marks, local_deleted = editorial(l.tokens)
        ext_marks, ext_deleted = editorial(w.frag or w.form for w in r.words)
        forms = tuple(w.form for w in r.words)
        for start, end, first, stop, match in _groups(l.tokens, forms):
            raw = l.tokens[start:end] + tuple(w.frag or w.form for w in r.words[first:stop])
            left, right = range(start, end), range(first, stop)
            if (not all(map(readable, raw)) or local_deleted.intersection(left)
                    or ext_deleted.intersection(right)):
                match = 'lost'
            marked = bool(local_marks.intersection(left) or ext_marks.intersection(right))
            links.append(Link(l.number, start, end, j, first, stop, basis, match, marked))
    return sorted(links, key=lambda a: (a.line, a.start))
