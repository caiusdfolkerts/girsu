"""Lexical descriptions and search keys for Girsu place mentions without a QPN."""

from .institutions import facility_word
from .resolve import (
    CLASSES,
    Span,
    contradictory,
    exact_sequence,
    incomplete,
    segmented_sequence,
)

# Reviewed ePSD2 noun entries, not inferred QPN classes. The guide alone
# can mislead (daggi is a city quarter, kiʾutu[locus]N denotes a ritual).
# In particular, iku[unit]N for GAN₂ is not a field designation here.
_LOCATIONS = {
    ('GAN₂.gud', 'land'),
    ('absin', 'furrow'),
    ('agar', 'meadow'),
    ('ambar', 'reed-bed'),
    ('anzagar', 'tower'),
    ('ašag', 'field'),
    ('aʾabak', 'sea'),
    ('aʾea', 'breach'),
    ('bad', 'wall'),
    ('daggi', 'quarter'),
    ('dalbana', 'space'),
    ('dud', 'mound'),
    ('eduru', 'village'),
    ('eg', 'levee'),
    ('elam', 'highland'),
    ('eria', 'wasteland'),
    ('ešdam', 'tavern'),
    ('gana', 'field'),
    ('giguna', 'terrace'),
    ('hursaŋ', 'mountain'),
    ('id', 'river'),
    ('iginim', 'land'),
    ('iri', 'city'),
    ('kar', 'harbor'),
    ('ki', 'place'),
    ('kiduru', 'land'),
    ('kimah', 'grave'),
    ('kimungazi', '~land'),
    ('kiri', 'orchard'),
    ('kirimah', 'garden'),
    ('kisal', 'courtyard'),
    ('kisumun', 'waste ground'),
    ('kisur', 'locus'),
    ('kisura', 'border'),
    ('kituš', 'dwelling'),
    ('kiʾezen', 'locus'),
    ('kunzida', 'weir'),
    ('mada', 'land'),
    ('par', 'canal'),
    ('pu', 'orchard'),
    ('sila', 'street'),
    ('tir', 'forest'),
    ('tul', 'fountain'),
    ('ŋešgi', 'thicket'),
    ('ŋeškešda', 'dam'),
}

# Attested introductions to a location, e.g. gu₂ i₇ Idigna and us₂-sa
# ambar-silim. A later place name alone could belong to an accounting clause.
_PREFIXES = {
    ('gaba', 'chest', 'N'),
    ('gu', 'neck', 'N'),
    ('igi', 'face', 'N'),
    ('kag', 'mouth', 'N'),
    ('kun', 'tail', 'N'),
    ('murgu', 'shoulder', 'N'),
    ('saŋki', 'forehead', 'N'),
    ('sug', 'empty', 'V/i'),
    ('us', 'follow', 'V/t'),
    ('zag', 'side', 'N'),
    ('šag', 'heart', 'N'),
}


def location_word(a):
    return a['pos'] in CLASSES['place'] or (a['pos'] == 'N' and (a['cf'], a['gw']) in _LOCATIONS)


def _clear(a):
    return (
        not a['hit_marked'] and a['entry_id'] and not incomplete(a['cf']) and '?' not in (a['gw'] or '')
    )


def description(span, readings):
    """Retain a directly annotated location noun in its own lexical class."""
    # e₂-kurušda-še₃ is one local token, with a complete lexical PSU
    # and two separately annotated words. Keep all three references.
    if len(readings) == 3:
        words = [r for r in readings if r['kind'] == 'word' and r['scope'] == 'part']
        whole = [r for r in readings if r['kind'] == 'psu' and r['scope'] == 'whole']
        if (
            len(whole) == 1
            and whole[0]['entry_id'] == 'sux:o0026589'
            and (whole[0]['cf'], whole[0]['gw']) == ('e kurušda', 'building')
            and [(w['cf'], w['gw']) for w in words] == [('e', 'house'), ('kurušda', 'fattener')]
            and all(
                r['route'] == 'context' and r['pos'] == r['epos'] == 'N' and _clear(r) for r in readings
            )
            and segmented_sequence(span, words)
        ):
            return 'segmented_description', 'supported', whole[0]['cf']
    if len(readings) != 1:
        return None
    a = readings[0]
    if (
        a['route'] != 'context'
        or a['scope'] != 'whole'
        or a['kind'] != 'word'
        or a['pos'] != 'N'
        or (a['epos'] and a['epos'] != 'N')
        or not (location_word(a) or facility_word(a))
        or not _clear(a)
    ):
        return None
    if exact_sequence(span, readings):
        return 'description', 'supported', a['cf']
    if segmented_sequence(span, readings):
        return 'segmented_description', 'supported', a['cf']
    return None


def sequence(span, readings):
    """Use only the complete ordered words of an independently bounded mention.

    The caller has already checked the local writing, contextual resolution
    and precedence of whole annotations. Nested PSUs remain separate evidence.
    """
    if any(a['route'] != 'context' or a['scope'] != 'part' for a in readings):
        return None
    # One local token may cover a complete sequence (ša₃-iri → ša₃ iri).
    words = [a for a in readings if a['kind'] == 'word']
    if len(words) < 2:
        return None
    first = words[0]
    # A facility can head the mention. It cannot itself establish a
    # geographical use of a preceding word (e.g. disputed KA é-gal).
    if not (location_word(first) or facility_word(first)) and not (
        (first['cf'], first['gw'], first['pos']) in _PREFIXES and location_word(words[1])
    ):
        return None
    if any(a['epos'] and a['epos'] != a['pos'] for a in readings):
        return 'effective_pos', 'conflict', None
    if any(contradictory(a) for a in readings):
        return 'guide_word', 'conflict', None
    if not all(map(_clear, readings)):
        return None
    # Do not combine a list of places, a quantity or a calendar expression.
    if (
        any(a['pos'] in ('CNJ', 'NU', 'MN') or a['gw'] == 'unit' for a in words)
        or sum(a['pos'] in CLASSES['place'] for a in words) > 1
    ):
        return None
    if exact_sequence(span, words):
        method = 'components'
    elif segmented_sequence(span, words):
        method = 'segmented_components'
    else:
        return None
    return method, 'supported', ' '.join(a['cf'] for a in words)


def span_words(lex, source, line, lo, hi):
    """All word analyses wholly inside a Girsu span, including gaps and competing readings."""
    return list(
        lex.execute(
            """
        SELECT l.local_text,l.id alignment,l.marked hit_marked,l.match,l.line,l.start,l.end,
               l.external,l.first word_first,l.stop word_stop,w.ref,w.line_no,w.position,
               a.id,a.cf,a.gw,a.pos,a.epos,a.kind,a.entry_id,l.start-:lo AS first,l.end-:lo AS stop,
               'context' route,'part' scope, EXISTS (
                  SELECT 1 FROM constituent c WHERE c.member=a.id) AS in_phrase
        FROM alignment l JOIN word w ON w.alignment=l.id JOIN analysis a ON a.word=w.id
        WHERE l.source=:sid AND l.line=:line AND l.start>=:lo AND l.end<=:hi AND a.kind='word'
        ORDER BY l.start,w.position,a.id""",
            dict(sid=source, line=line, lo=lo, hi=hi),
        )
    )


def roles(db, writer):
    """Use a complete, explicitly cited place role when the mention is its tail.

    Exclude competing scopes, other mentions, PSU members and unaligned
    material. The new row belongs to the text. The shorter mention keeps
    its own analysis and all its entry paths, even when the class differs.
    """
    prefixes = {
        ('ašag', 'field'),
        ('id', 'river'),
        ('idub', 'granary'),
        ('eduru', 'village'),
        ('kiri', 'orchard'),
    }
    extras = {}
    for layer in ('default', 'canonical'):
        candidates = db.execute(
            """
            SELECT o.source, o.line, s.start, o.start, o.end, o.target
            FROM occurrence o JOIN lex.target t ON t.id=o.target
            JOIN place_span s ON s.source=o.source AND s.owner=t.owner AND s.line=o.line
            WHERE o.category='place' AND o.status!='supported' AND o.reported IS NULL
              AND o.layer IN ('both',:layer) AND s.layer IN ('both',:layer)
              AND NOT o.marked AND t.search_form!='' AND t.resolution='context'
              AND s.start<o.start AND s.end>=o.end
            GROUP BY o.id HAVING min(s.start)=max(s.start) AND max(s.end)=o.end
            ORDER BY o.id""",
            dict(layer=layer),
        ).fetchall()
        for source, line, lo, cut, hi, target in candidates:
            if (
                cut - lo > 2
                or db.execute(
                    """
                SELECT 1 FROM occurrence WHERE source=? AND line=? AND start<? AND end>?
                AND layer IN ('both',?) AND target IS NOT ? LIMIT 1""",
                    (source, line, hi, lo, layer, target),
                ).fetchone()
            ):
                continue
            words = span_words(writer.lex, source, line, lo, hi)
            span = Span(line, lo, hi)
            result = sequence(span, words)
            if (
                not result
                or result[1] != 'supported'
                or any(a['in_phrase'] or a['pos'] == 'ON' for a in words)
            ):
                continue
            head = words[cut - lo - 1]
            if (head['cf'], head['gw']) not in prefixes or head['pos'] != 'N' or head['end'] != cut:
                continue
            if cut - lo == 2 and (words[0]['cf'], words[0]['gw'], words[0]['pos']) not in _PREFIXES:
                continue
            local = {w['alignment']: w['local_text'] for w in words}
            readings = [(a['first'] + 1, a['id']) for a in words]
            row = (source, span, ' '.join(local.values()), result, tuple(readings))
            extras[row] = 'both' if row in extras else layer
    for (source, span, raw, result, readings), layer in extras.items():
        writer.add(source, 'place', None, span, raw, *result, False, readings, layer)
