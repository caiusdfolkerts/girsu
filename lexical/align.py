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


def _face_order(local, external, sections, a, b, unique):
    """Test just one alternative layout, with the two tablet faces reversed."""
    faces = [surface for env, seal, surface in sections if not env and not seal]
    o, r = faces.count('@obverse'), faces.count('@reverse')
    n = o + r
    if (len(faces) != len(external) or min(o, r) < 2 or
            faces[:n] != ['@obverse']*o + ['@reverse']*r):
        return
    if [l.label.split(' ')[0] for l in external[:n]] != ['o']*r + ['r']*o:
        return
    order = [*range(r, n), *range(r), *range(n, len(faces))]

    def supported(face):
        return (sum(i in unique for i in face) >= 2 and
                sum(a[i] == b[order[i]] for i in face) * 2 > len(face))

    # Require two independent anchors in each direction and no contrary
    # anchor. Keep edge material in place. Identical lists do not qualify.
    if (all(order[i] == j for i, j in unique.items()) and
            all(local[i].label == external[j].n for i, j in enumerate(order)) and
            a[n:] == b[n:] and supported(range(o)) and supported(range(o, n))):
        return order


def _blocks(local, external, sections):
    """Yield paired line ordinals, usually a single line on each side."""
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
        excluded = editorial(words)[1] if any('($' in w or '<<' in w for w in words) else ()
        return sum(readable(t) for j, t in enumerate(words) if j not in excluded)

    # In most texts even printed line numbers agree, but a completely
    # different edition can start at the same printed coordinate.
    same = len(a) == len(b)
    right_at = {sig: j for j, sig in enumerate(b) if cb[sig] == 1}
    unique = {i: right_at[sig] for i, sig in enumerate(a)
              if ca[sig] == 1 and sig in right_at and support_count(i)}
    displaced = any(i != j for i, j in unique.items())
    if same and displaced and (order := _face_order(local, external, sections, a, b, unique)):
        for i, j in enumerate(order):
            yield (i,), (j,), 'swapped' if i != j else 'run'
        return
    labels = same and all(l.label == r.n for l, r in zip(local, external))
    if same and not displaced and (a == b or labels):
        support = [i for i in range(len(a)) if a[i] == b[i] and support_count(i)]
        if (len(support) >= 2 and len(support) * 2 >= len(a)) or (
                a == b and len(a) == 1 and support_count(0) > 1):
            for i in range(len(a)):
                yield (i,), (i,), 'parallel' if labels else 'renumbered'
            return

    # Restrict matching blocks to runs containing a unique anchor, or
    # sufficiently distinctive contiguous context on both sides.
    anchors = []
    for i, j, n in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        if not n:
            continue
        good = [k for k in range(i, i+n) if support_count(k)]
        distinct = any(k in unique for k in good)
        if not distinct and len(good) >= 2:
            seq = a[i:i+n]
            distinct = all(sum(s[p:p+n] == seq for p in range(len(s)-n+1)) == 1
                           for s in (a, b))
        if distinct:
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
                    yield (x+offset,), (y+offset,), 'bracketed'
            elif unique.get(x) == y and unique.get(i) == j:
                # Between two independent anchors some editions number a
                # blank or distribute the same passage over different lines.
                left = range(x+1, i)
                right = [p for p in range(y+1, j) if external[p].words]
                if left and right and len(left) == len(right):
                    if all(unique.get(u, v) == v for u, v in zip(left, right)):
                        for u, v in zip(left, right):
                            yield (u,), (v,), 'blank'
                elif left and right:
                    yield left, right, 'reflow'
        repeated = ca[a[i]] > 1 or cb[a[i]] > 1
        before = k > 0 and anchors[k-1] == (i-1, j-1)
        after = k+1 < len(anchors) and anchors[k+1] == (i+1, j+1)
        if not repeated or (before and after) or (
                (before or after) and local[i].label == external[j].n and ca[a[i]] == cb[a[i]]):
            yield (i,), (j,), 'run'
    # Leading/trailing partial lines require matching lengths, labels and
    # independent support from several intact lines.
    if len(anchors) >= 2:
        i, j = anchors[0]
        x, y = anchors[-1]
        if i == j:
            for p in range(i):
                if local[p].label == external[p].n:
                    yield (p,), (p,), 'edge'
        if len(a)-x == len(b)-y:
            for t in range(1, len(a)-x):
                if local[x+t].label == external[y+t].n:
                    yield (x+t,), (y+t,), 'edge'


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


def _layout(witness):
    envelope = False
    seal = surface = None
    local, sections = [], []
    for l in fields.lines(witness):
        if l.raw.startswith('@'):
            surface = l.raw.strip()
        if l.raw.strip() in ('@tablet', '@envelope'):
            envelope = l.raw.strip() == '@envelope'
            seal = None
        if l.tokens and l.tokens[0] == '@seal':
            seal = l.tokens[1] if len(l.tokens) > 1 else '?'
        if l.label and l.tokens:
            local.append(l)
            sections.append((envelope, seal, surface))
    return local, sections


def _word_pairs(local, external, left, right):
    """Compare whole groups. Keep each side addressable within its original line."""
    if len(left) == len(right) == 1:
        i, j = left[0], right[0]
        forms = tuple(w.form for w in external[j].words)
        for group in _groups(local[i].tokens, forms):
            yield i, j, group
        return

    # Changed line breaks require equality of the entire intervening text.
    lp = [(i, k, w) for i in left for k, w in enumerate(local[i].tokens)]
    rp = [(j, k, w) for j in right for k, w in enumerate(external[j].words)]
    a = [w for _, _, w in lp]
    b = [w.form for _, _, w in rp]
    if _signature(a) != _signature(b):
        return
    if editorial(a)[1] or editorial(w.frag or w.form for _, _, w in rp)[1]:
        return
    for u, v, x, y, match in _groups(a, b):
        i, start, _ = lp[u]
        j, first, _ = rp[x]
        if lp[v-1][0] == i and rp[y-1][0] == j:
            yield i, j, (start, start+v-u, first, first+y-x, match)


def align(witness: str, text: oracc.Text) -> list[Link]:
    local, sections = _layout(witness)
    external = text.lines
    has_envelope = any(l.label.startswith('env ') for l in external)
    local_flags = [editorial(l.tokens) for l in local]
    external_flags = [editorial(w.frag or w.form for w in r.words) for r in external]
    links = []

    def compatible(section, r):
        env, seal, _ = section
        ext_seal = re.search(r'\bseal (\d+)', r.label)
        if (seal or None) != (ext_seal[1] if ext_seal else None):
            return False
        return not has_envelope or env == r.label.startswith('env ')

    for left, right, basis in _blocks(local, external, sections):
        section = sections[left[0]]
        if (any(sections[i][:2] != section[:2] for i in left)
                or not all(compatible(section, external[j]) for j in right)):
            continue
        for i, j, group in _word_pairs(local, external, left, right):
            start, end, first, stop, match = group
            l, r = local[i], external[j]
            local_marks, local_deleted = local_flags[i]
            ext_marks, ext_deleted = external_flags[j]
            raw = l.tokens[start:end] + tuple(w.frag or w.form for w in r.words[first:stop])
            lp, rp = range(start, end), range(first, stop)
            if (not all(map(readable, raw)) or local_deleted.intersection(lp)
                    or ext_deleted.intersection(rp)):
                match = 'lost'
            marked = bool(local_marks.intersection(lp) or ext_marks.intersection(rp))
            links.append(Link(l.number, start, end, j, first, stop, basis, match, marked))
    return sorted(links, key=lambda a: (a.line, a.start))
