"""Institutional expressions are written spans. Only an ORACC TN is a temple name."""

from itertools import groupby
from typing import NamedTuple

from girsu import Graph

from .resolve import CATEGORY, Span, anchors, contradictory, incomplete, scope

# ePSD2 guide words used as a positive check on a common noun. Girsu also
# labels isolated occupations and objects as institutions in some records.
_FACILITIES = {
    'abattoir',
    'administration',
    'brewery',
    'building',
    'cella',
    'estate',
    'granary',
    'hostel',
    'house',
    'household',
    'kitchen',
    'mill',
    'palace',
    'prison',
    'road-house',
    'sheepfold',
    'sheephouse',
    'shipyard',
    'shrine',
    'stall',
    'store',
    'storehouse',
    'storeroom',
    'workshop',
}


class Expression(NamedTuple):
    source: str
    line: int | None
    start: int | None
    end: int | None
    raw: str | None
    method: str
    status: str
    normalized: str | None
    components: tuple[tuple[int, ...], ...]  # 0 = whole, i+1 = starts at local piece i
    targets: tuple[int, ...]
    marked: bool
    layer: str


def _decision(target, span, hits):
    """Prefer a whole annotation. Otherwise require every component in order."""
    resolution = target['resolution']
    if not span:
        return 'mention', 'unresolved', None
    if resolution == 'conflict':
        return 'edition', 'conflict', None
    if resolution in ('dictionary', 'ambiguous', 'mixed'):
        return 'spelling', 'candidate', None
    if resolution != 'context':
        return 'mention', 'unresolved', None

    direct = [a for a in hits if a['route'] == 'context']
    whole = [a for a in direct if a['scope'] == 'whole']
    words = [a for a in direct if a['kind'] == 'word']
    if any(a['epos'] and a['epos'] != a['pos'] for a in direct):
        return 'effective_pos', 'conflict', None
    if len(whole) > 1:
        return 'multiple', 'conflict', None
    if whole:
        a = whole[0]
        # Named granaries can be classified as agricultural loci by ORACC.
        granary = (
            a['kind'] == 'psu'
            and a['pos'] == 'AN'
            and words
            and words[0]['cf'] == 'idub'
            and words[0]['gw'] == 'granary'
        )
        if a['pos'] not in ('TN', 'N') and not granary:
            return 'class', 'conflict', None
        method = 'phrase' if a['kind'] == 'psu' else 'lexeme'
        if a['pos'] == 'TN':
            method = 'temple'
        label = a['cf']
    else:
        if any(contradictory(a) for a in words):
            return 'guide_word', 'conflict', None
        method = 'components'
        label = ' '.join(a['cf'] or '' for a in words)
        # An ORACC segmentation difference or intervening word prevents
        # presenting adjacent citation forms as one supported sequence.
        if len(words) != span.end - span.start or any(
            a['first'] != i
            or a['stop'] != i + 1
            or a['line_no'] != words[0]['line_no']
            or a['position'] != words[0]['position'] + i
            for i, a in enumerate(words)
        ):
            return method, 'candidate', None
    if not any(a['pos'] == 'TN' or (a['pos'] == 'N' and a['gw'] in _FACILITIES) for a in words):
        return method, 'candidate', None
    if (
        target['marked']
        or not target['search_form']
        or not label
        or any(
            not a['entry_id']
            or incomplete(a['cf'])
            or a['hit_marked']
            or (a['kind'] == 'word' and a['match'] != 'exact')
            for a in direct
        )
    ):
        return method, 'candidate', None
    return method, 'supported', label


def _mentions(db, targets):
    rows = db.execute("""
        SELECT t.id tid,t.resolution,t.search_form,t.marked,h.route,h.scope,h.first,h.stop,
               h.marked AS hit_marked,a.id,a.cf,a.gw,a.pos,a.epos,a.kind,a.entry_id,
               w.line_no,w.position,l.match
        FROM target t LEFT JOIN hit h ON t.id=h.target AND h.route NOT GLOB 'mtaac_*'
        LEFT JOIN analysis a ON a.id=h.analysis LEFT JOIN word w ON a.word=w.id
        LEFT JOIN alignment l ON l.id=w.alignment
        WHERE t.kind='mention' AND t.code='institution'
        ORDER BY t.id,h.first,h.stop,w.position,a.id""")
    for tid, group in groupby(rows, lambda r: r['tid']):
        values = list(group)
        t, span = targets[tid]
        hits = [a for a in values if a['id'] is not None]
        decision = _decision(values[0], span, hits)
        parts = [[]]
        for a in hits:
            # Independent dictionary phrases can overlap a complete sequence
            # of contextual analyses. Keep them in lexical.hit only.
            if decision[1] == 'supported' and a['route'] != 'context':
                continue
            position = 0 if a['scope'] == 'whole' else a['first'] + 1
            while len(parts) <= position:
                parts.append([])
            parts[position].append(a['id'])
        yield Expression(
            t['source'],
            *(span or (None,) * 3),
            t['expression'],
            *decision,
            tuple(map(tuple, parts)),
            (tid,),
            bool(t['marked']),
            t['layer'],
        )


def _aligned(db):
    """A TN is a complete annotation. An é + name pair is a retrieval pattern."""
    yield from db.execute("""
        SELECT n.source,l.line,l.start,l.end,l.local_text AS raw,l.marked,
               n.id,n.cf,n.gw,n.pos,n.epos,n.entry_id,n.ftype,l.match,NULL AS head
        FROM analysis n JOIN word w ON n.word=w.id JOIN alignment l ON w.alignment=l.id
        WHERE n.kind='word' AND n.pos='TN' AND l.match IN ('exact','segmented') AND l.stop=l.first+1
          AND NOT EXISTS (SELECT 1 FROM analysis b WHERE b.word=w.id AND b.id!=n.id)
        ORDER BY n.id""")
    yield from db.execute("""
        SELECT n.source,l.line,l.start,r.end,l.local_text || ' ' || r.local_text AS raw,
               l.marked OR r.marked AS marked,n.id,n.cf,n.gw,n.pos,n.epos,n.entry_id,
               h.id AS head,r.id AS tail,r.match
        FROM analysis h JOIN word x ON x.id=h.word JOIN alignment l ON l.id=x.alignment
        JOIN alignment r ON r.source=l.source AND r.line=l.line AND r.start=l.end
                         AND r.external=l.external AND r.first=l.stop
        JOIN word y ON y.alignment=r.id JOIN analysis n ON n.word=y.id
        WHERE h.cf='e' AND h.gw='house' AND h.pos='N' AND h.morph='~'
          AND h.entry_id IS NOT NULL AND (h.epos='' OR h.epos=h.pos)
          AND n.pos IN ('PN','RN','DN','TN','SN')
          AND l.match='exact' AND r.match IN ('exact','conflict')
          AND r.stop=r.first+1 AND r.end=r.start+1
          AND NOT EXISTS (SELECT 1 FROM analysis b WHERE b.word=x.id AND b.id!=h.id)
          AND NOT EXISTS (SELECT 1 FROM analysis b WHERE b.word=y.id AND b.id!=n.id)
        ORDER BY h.id""")


def _associated(db, graph, a, linked, targets):
    """Verify both endpoints and their joint citation in both readings."""
    head = Span(a['line'], a['start'], a['start'] + 1)
    name = Span(a['line'], a['start'] + 1, a['end'])

    def owners(span, code):
        return {
            t['owner']
            for t, s in (targets[i] for i in linked)
            if code
            and s == span
            and t['layer'] == 'both'
            and t['code'] == code
            and not t['marked']
            and t['search_form']
        }

    houses, names = owners(head, 'institution'), owners(name, CATEGORY.get(a['pos']))
    if len(houses) != 1 or len(names) != 1:
        return False
    cited = {
        row['owner']
        for row in db.execute(
            """
        SELECT t.owner FROM passage p JOIN target t ON t.id=p.target
        JOIN passage q ON q.target=p.target JOIN alignment l ON l.id=q.alignment
        WHERE p.alignment=? AND t.layer='both' AND t.kind='relation'
          AND t.code='nominal_association' AND l.line=? AND l.start=?""",
            (a['tail'], head.line, head.start),
        )
    }
    if not cited:
        return False
    for read in (graph.record, graph.evidence_record):
        if not any(
            rel['id'] in cited
            and rel.get('type') == 'nominal_association'
            and rel.get('object_id') in houses
            and rel.get('subject_id') in names
            for rel in read(a['source'])['relations']
        ):
            return False
    return True


def _supplement(db, targets, lines, graph):
    for a in _aligned(db):
        span = Span(a['line'], a['start'], a['end'])
        linked = tuple(tid for tid, other in lines[a['source'], span.line] if scope(span, other))
        same = {targets[i][0]['code'] for i in linked if targets[i][1] == span}
        if 'institution' in same:
            continue
        if a['head'] is None:
            method, label = 'extra_temple', a['cf']
            parts = ((a['id'],),)
            contained = any(
                targets[i][0]['code'] == 'institution' and targets[i][0]['layer'] == 'both'
                for i in linked
            )
            status = 'supported' if (contained or a['ftype'] == 'yn') and not same else 'candidate'
        else:
            method, label = 'extra_house', 'e ' + (a['cf'] or '')
            parts = ((), (a['head'],), (a['id'],))
            # A different second reading is relevant only where Girsu
            # independently bounds the pair (P202065 r 8, ur-dun vs ur-DUN).
            if a['match'] == 'conflict' and not same:
                continue
            status = 'candidate'
            # Split Girsu mentions can be explicitly associated, e.g. P205975.
            # Adjacency alone never supplies this support.
            if _associated(db, graph, a, linked, targets):
                status = 'supported'
        if a['marked'] or a['match'] == 'segmented' or not a['entry_id'] or incomplete(a['cf']):
            status = 'candidate'
        if (
            a['match'] == 'conflict'
            or contradictory(a)
            or same & {'person', 'deity'}
            or (a['epos'] and a['epos'] != a['pos'])
        ):
            status = 'conflict'
        yield Expression(
            a['source'],
            *span,
            a['raw'],
            method,
            status,
            label if status == 'supported' else None,
            parts,
            linked,
            bool(a['marked']),
            'both',
        )


def iter_expressions(db, indexed=None, root=None):
    targets, lines = indexed if indexed is not None else anchors(db)
    yield from _mentions(db, targets)
    yield from _supplement(db, targets, lines, Graph(root))


def write(lex, writer, root=None):
    for e in iter_expressions(lex, (writer.targets, writer.lines), root):
        target = None if e.method.startswith('extra_') else e.targets[0]
        span = Span(e.line, e.start, e.end) if e.line is not None else None
        readings = [(i, aid) for i, part in enumerate(e.components) for aid in part]
        writer.add(
            e.source,
            'institution',
            target,
            span,
            e.raw,
            e.method,
            e.status,
            e.normalized,
            e.marked,
            readings,
            e.layer,
        )
