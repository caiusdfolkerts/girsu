"""Preserve disagreements between a Girsu field and the annotation of its writing."""

import re
from collections import defaultdict
from itertools import groupby
from typing import NamedTuple

from lexical.align import key, readable
from lexical.fields import tokenize

from .context import other_fields

CLASSES = {
    'person': ('PN', 'RN'),
    'place': ('AN', 'FN', 'GN', 'QN', 'SN', 'WN'),
    'deity': ('DN',),
}
CATEGORY = {pos: name for name, codes in CLASSES.items() for pos in codes}


def search_key(text):
    return key(text).casefold() if text else None


def incomplete(cf):
    return not cf or bool(re.search(r'(^|[.× -])[Xx](?:$|[.× -])|[?…\[\]]|\.\.', cf))


class Span(NamedTuple):
    line: int
    start: int
    end: int


def anchors(db):
    """Only whole, contiguous tokens can be compared with another span."""
    by_target, by_line = {}, defaultdict(list)
    # Several unaligned fields can share a witness. Tokenize it once.
    last_source = None
    pieces = db.execute("""
        SELECT t.id,t.source,t.layer,t.code,t.owner,t.marked,t.expression,t.search_form,
               p.line,p.token,p.start,p.end,p.spelling
        FROM target t LEFT JOIN piece p ON p.target=t.id
        WHERE t.kind='mention' ORDER BY t.id,p.position""")
    for tid, group in groupby(pieces, lambda r: r['id']):
        parts = list(group)
        t = parts[0]
        if t['source'] != last_source:
            last_source = t['source']
            (witness,) = db.execute(
                'SELECT witness FROM document WHERE source=?', (last_source,)
            ).fetchone()
            tokens = tokenize(witness)
        span = None
        if t['line'] is not None and all(
            p['line'] == t['line']
            and p['token'] == t['token'] + i
            and p['start'] == 0
            and p['spelling'] == tokens[p['line'], p['token']]
            for i, p in enumerate(parts)
        ):
            span = Span(t['line'], t['token'], t['token'] + len(parts))
            by_line[t['source'], span.line].append((tid, span))
        by_target[tid] = (t, span)
    return by_target, by_line


def scope(span, other):
    if not span or not other or span.line != other.line:
        return None
    if span == other:
        return 'equal'
    if span.start <= other.start and span.end >= other.end:
        return 'contains'
    if span.start >= other.start and span.end <= other.end:
        return 'inside'
    return None


def contradictory(a):
    """Retain the archive's PN tag without endorsing its contradictory guide word."""
    return (a['cf'], a['gw'], a['pos']) == ('An', 'sky-god', 'PN')


def phrase_span(parts):
    """Require consecutive complete token groups on one line of each edition."""
    first = parts[0]
    start, position = first['start'], first['first']
    for _, group in groupby(parts, lambda p: p['alignment']):
        words = list(group)
        p = words[0]
        if (
            p['match'] not in ('exact', 'segmented')
            or p['line'] != first['line']
            or p['external'] != first['external']
            or p['start'] != start
            or p['first'] != position
            or [w['position'] for w in words] != list(range(position, p['stop']))
        ):
            return None
        start, position = p['end'], p['stop']
    return Span(first['line'], first['start'], start)


def phrase_spans(lex):
    parts = lex.execute("""
        SELECT c.compound,w.position,w.alignment,l.match,l.line,l.start,l.end,l.external,l.first,l.stop
        FROM constituent c JOIN analysis a ON a.id=c.compound
        JOIN analysis m ON m.id=c.member JOIN word w ON w.id=m.word
        LEFT JOIN alignment l ON l.id=w.alignment
        WHERE a.kind='psu' ORDER BY c.compound,c.position""")
    return {aid: phrase_span(list(seq)) for aid, seq in groupby(parts, lambda p: p['compound'])}


def decision(category, hits, safe):
    """Only a single contextual, class-compatible headword can be supported."""
    direct = [a for a in hits if a['route'] == 'context' and a['cf']]
    compatible = [a for a in hits if a['pos'] in CLASSES[category] and a['cf']]
    if any(a['route'] in ('variant', 'conflict') for a in hits):
        return 'variant' if any(a['route'] == 'variant' for a in hits) else 'edition', 'conflict', None
    if direct:
        if len(direct) != 1 or direct[0] not in compatible:
            return 'class' if len(direct) == 1 else 'multiple', 'conflict', None
        a = direct[0]
        if contradictory(a):
            return 'guide_word', 'conflict', None
        if a['epos'] and a['epos'] != a['pos']:
            return 'effective_pos', 'conflict', None
        method = 'phrase' if a['kind'] == 'psu' else a['match']
        if not safe or incomplete(a['cf']) or not a['entry_id'] or method not in ('exact', 'phrase'):
            return method, 'candidate', None
        return method, 'supported', a['cf']
    if compatible:
        return ('ambiguous' if len(hits) > 1 else 'spelling'), 'candidate', None
    return 'mention', 'unresolved', None


class Writer:
    def __init__(self, db, lex):
        self.db = db
        self.lex = lex
        self.targets, self.lines = anchors(lex)
        self.phrases = phrase_spans(lex)

    def add(
        self,
        source,
        category,
        target,
        span,
        raw,
        method,
        status,
        normalized,
        marked,
        readings,
        layer='both',
    ):
        if target is not None:
            layer = self.targets[target][0]['layer']
        readings = sorted(set(readings))
        # A whole field hit can still bridge a word missing in the local
        # edition. Do not treat it as a complete external phrase.
        if status == 'supported' and any(
            part == 0 and aid in self.phrases and self.phrases[aid] != span for part, aid in readings
        ):
            method, status, normalized = 'discontinuous', 'candidate', None
        # A QPN word can coincide with a complete item, title or other
        # accounting term (P135702.5.10). Without a designated mention,
        # retain both uses without choosing a name over the local field.
        if status == 'supported' and target is None and method in ('exact', 'extra_temple'):
            for part, aid in readings:
                if part == 0 and any(other_fields(self.lex, aid, layer)):
                    method, status, normalized = 'other_field', 'candidate', None
                    break
        row = (
            source,
            layer,
            category,
            target,
            *(span or (None,) * 3),
            raw,
            search_key(raw),
            normalized,
            search_key(normalized),
            method,
            status,
            int(marked),
        )
        oid = self.db.execute(
            'INSERT INTO occurrence VALUES(NULL,' + ','.join('?' * len(row)) + ')', row
        ).lastrowid
        self.db.executemany('INSERT INTO reading VALUES(?,?,?)', ((oid, i, aid) for i, aid in readings))
        if target is not None:
            self.db.execute("INSERT INTO anchor VALUES(?,?,'mention')", (oid, target))
        if span:
            for tid, other in self.lines[source, span.line]:
                relation = scope(span, other)
                if relation and tid != target:
                    self.db.execute('INSERT INTO anchor VALUES(?,?,?)', (oid, tid, relation))


def mentions(lex, writer):
    # The headword of a component can disagree with the class of the
    # whole (e.g. a personal name inside an ašag field designation).
    embedded = {
        member
        for (member,) in lex.execute("""
        SELECT c.member FROM constituent c JOIN analysis a ON a.id=c.compound
        JOIN analysis m ON m.id=c.member
        WHERE a.kind='psu' AND a.pos IN ('AN','FN','GN','QN','SN','WN')
        AND m.pos!=a.pos""")
    }
    seen = defaultdict(set)
    rows = lex.execute("""
        SELECT t.id AS tid,h.route,h.scope,h.first,h.marked,a.id,a.cf,a.gw,a.pos,a.epos,a.kind,a.entry_id,l.match
        FROM target t LEFT JOIN hit h ON t.id=h.target AND h.route NOT GLOB 'mtaac_*'
        LEFT JOIN analysis a ON a.id=h.analysis LEFT JOIN word w ON a.word=w.id
        LEFT JOIN alignment l ON l.id=w.alignment
        WHERE t.kind='mention' AND t.code IN ('person','place','deity')
        ORDER BY t.id,a.id""")
    for tid, group in groupby(rows, lambda r: r['tid']):
        t, span = writer.targets[tid]
        readings = [a for a in group if a['id'] is not None]
        hits = [a for a in readings if a['scope'] == 'whole']
        safe = bool(span and t['search_form'] and not t['marked'])
        method, status, cf = decision(t['code'], hits, safe)
        if status == 'supported' and any(a['id'] in embedded for a in hits):
            method, status, cf = 'embedded', 'candidate', None
        for a in hits:
            if a['route'] in ('context', 'tag'):
                seen[a['id']].add(t['layer'])
        # Components are searchable even when the complete phrase has
        # no QPN entry. Never use a partial hit as the field's headword.
        parts = [
            (0 if a['scope'] == 'whole' else 1 + a['first'], a['id'])
            for a in readings
            if status != 'supported' or a['route'] == 'context'
        ]
        writer.add(
            t['source'], t['code'], tid, span, t['expression'], method, status, cf, t['marked'], parts
        )
    return seen


def supplement(lex, writer, seen):
    """Include directly aligned names beyond mention boundaries, including date formulae.
    Never promote a member of a geographical PSU to a separate textual person.
    """
    members = set()
    parts = lex.execute("""
        SELECT a.id,a.cf,a.gw,a.pos,a.epos,a.source,a.entry_id,a.kind,'context' route,
               c.member,l.id alignment,l.local_text,l.marked,l.match
        FROM analysis a JOIN constituent c ON c.compound=a.id
        JOIN analysis m ON m.id=c.member JOIN word w ON w.id=m.word
        LEFT JOIN alignment l ON l.id=w.alignment
        WHERE a.kind='psu' AND a.pos IN ('AN','FN','GN','QN','SN','WN')
        ORDER BY a.id,c.position""")
    for _, group in groupby(parts, lambda r: r['id']):
        seq = list(group)
        members.update(p['member'] for p in seq)
        a = seq[0]
        span = writer.phrases[a['id']]
        if not span:
            continue
        # A complete PSU may group several external words in a single
        # witness token. Each alignment contributes its local text once.
        local = {p['alignment']: p['local_text'] for p in seq}
        extra(
            writer,
            seen,
            a,
            span,
            ' '.join(local.values()),
            any(p['marked'] for p in seq),
            [(i, p['member']) for i, p in enumerate(seq, 1)],
        )

    words = lex.execute("""
        SELECT a.id,a.cf,a.gw,a.pos,a.epos,a.source,a.entry_id,a.kind,'context' route,
               l.line,l.start,l.end,l.local_text,l.marked,l.match
        FROM analysis a JOIN word w ON w.id=a.word JOIN alignment l ON l.id=w.alignment
        WHERE a.kind='word' AND l.match IN ('exact','segmented') AND l.stop=l.first+1
          AND a.pos IN ('PN','RN','AN','FN','GN','QN','SN','WN','DN')
          AND NOT EXISTS (SELECT 1 FROM analysis b WHERE b.word=w.id AND b.id!=a.id)
        ORDER BY a.id""")
    for a in words:
        if a['id'] not in members:
            extra(
                writer, seen, a, Span(a['line'], a['start'], a['end']), a['local_text'], a['marked'], []
            )


def extra(writer, seen, a, span, raw, marked, parts):
    layers = seen.get(a['id'], set())
    if 'both' in layers or len(layers) == 2:
        return
    layer = 'both' if not layers else ('default' if 'canonical' in layers else 'canonical')
    category = CATEGORY[a['pos']]
    if a['cf']:
        method, status, cf = decision(category, [a], not marked and readable(raw))
    else:
        # Some date formulae supply a GN tag with no citation form.
        method, status, cf = 'tag', 'unresolved', None
    # A withheld classification or a role-only label is not affirmative
    # name evidence. Do not recover a held value by looking through views.
    for tid, other in writer.lines[a['source'], span.line]:
        t = writer.targets[tid][0]
        if layer != 'both' and t['layer'] not in (layer, 'both'):
            continue
        if status == 'supported' and span == other and t['code'] != category:
            status, cf = 'candidate', None
        if status == 'supported' and t['code'] == 'place' and scope(span, other) == 'inside':
            # E.g. the city in the name of a canal (DAS 20).
            method, status, cf = 'embedded', 'candidate', None
    writer.add(
        a['source'], category, None, span, raw, method, status, cf, marked, [(0, a['id']), *parts], layer
    )
