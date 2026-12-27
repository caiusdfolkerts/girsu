"""Cross-references to distinct impressions of a CDLI composite seal."""

import csv
import json
import re
from pathlib import Path

from lexical.align import editorial, readable, technical
from lexical.fields import lines

TABLE = Path(__file__).with_name('seal_links.tsv')
CATALOGUE = '2e3232f75325b61c4d1e788d4d8c074c6230a947aed422110f9f35a6e353d09c'
CURRENT = 'f943fed62bacfe42f3a2875a604894fac651a27af838de188da51331d6ed364d'
PROJECT = 'epsd2/admin/ur3'


def legend(text, seal=None):
    """Keep the entire inscription, including line labels and column boundaries."""
    raw = list(lines(text))
    if seal:
        title = 'CDLI Seals ' + seal[1:] + ' (composite)'
        if not raw or raw[0].raw.partition('=')[2].strip() != title:
            return []
        if [ln.tokens for ln in raw if ln.raw.startswith('@') and ln.tokens[0] != '@column'] != [
            ('@object', 'seal'),
            ('@surface', 'a'),
        ]:
            return []
        start = ('@surface', 'a')
    else:
        start = ('@seal', '1')
        if sum(ln.tokens[:1] == ('@seal',) for ln in raw) != 1:
            return []
    starts = [i for i, ln in enumerate(raw) if ln.tokens == start]
    if len(starts) != 1:
        return []
    result = []
    column = ''
    for ln in raw[starts[0] + 1 :]:
        if not ln.tokens or ln.raw.startswith('#'):
            continue
        if ln.tokens[:1] == ('@column',) and len(ln.tokens) == 2:
            column = ln.tokens[1]
        elif not ln.label or any(editorial(ln.tokens)) or not all(map(readable, ln.tokens)):
            return []
        else:
            result.append((ln.number, column, ln.label, ln.tokens))
    return result


def same_seal(db, composite, impression, seal):
    """Check all three transcriptions, including words outside the name."""
    pair = dict(
        db.execute(
            'SELECT source,witness FROM lex.document WHERE source IN (?,?)', (composite, impression)
        )
    )
    if len(pair) != 2:
        return ()
    left = legend(pair[composite], seal)
    right = legend(pair[impression])
    if not left or [ln[1:] for ln in left] != [ln[1:] for ln in right]:
        return ()
    rows = db.execute(
        """
        SELECT l.line,l.start,l.end,l.local_text,w.form,w.label,l.match,l.marked,
               EXISTS(SELECT 1 FROM lex.analysis a JOIN sign_flag g ON g.analysis=a.id WHERE a.word=w.id)
        FROM lex.word w LEFT JOIN lex.alignment l ON l.id=w.alignment
        WHERE w.source=? AND (w.label GLOB 'seal *' OR w.label GLOB 'env seal *')
        ORDER BY w.line_no,w.position""",
        (impression,),
    )
    expected = [(n, i, word, label) for n, _, label, words in right for i, word in enumerate(words)]
    actual = list(rows)
    if len(expected) != len(actual):
        return ()
    for (number, i, word, label), row in zip(expected, actual, strict=True):
        if (
            row[:4] != (number, i, i + 1, word)
            or technical(row[4]) != technical(word)
            or not re.fullmatch(r'(?:env )?seal 1 (?:[ivxl]+ )?' + re.escape(label), row[5])
            or row[6:] != ('exact', 0, 0)
        ):
            return ()
    return [(x[0], y[0]) for x, y in zip(left, right, strict=True)]


def parallels(db):
    """Yield edition rows for comparison only. No person, seal owner or role is inferred."""
    # A different P number is an independent witness. Retain all matching
    # impressions. The donor must already have direct support and the
    # composite must list that precise glossary entry as a possibility.
    with TABLE.open(encoding='utf-8') as stream:
        links = list(csv.reader(stream, delimiter='\t'))[1:]
    for seal, composite, impression in links:
        for i, j in same_seal(db, composite, impression, seal):
            for row in db.execute(
                """
                SELECT c.id, w.ref,a.cf,a.gw,a.pos,a.epos,w.form,w.label,a.norm,a.base,a.morph,a.node,
                       c.line,c.start,c.end,a.entry_id,t.owner,u.owner
                FROM occurrence c JOIN lex.target t ON t.id=c.target
                JOIN occurrence m ON m.source=? AND m.line=? AND m.start=c.start AND m.end=c.end
                JOIN lex.target u ON u.id=m.target JOIN lex.document d ON d.source=m.source
                JOIN reading r ON r.occurrence=m.id AND r.part=0
                JOIN lex.analysis a ON a.id=r.analysis JOIN lex.word w ON w.id=a.word
                WHERE c.source=? AND c.line=? AND c.end=c.start+1 AND m.raw=c.raw AND m.category=c.category
                  AND c.layer='both' AND m.layer='both' AND t.location='exact' AND u.location='exact'
                  AND NOT c.marked AND NOT t.marked AND NOT u.marked AND t.search_form IS NOT NULL
                  AND c.status='candidate' AND c.method IN ('spelling','ambiguous') AND m.status='supported' AND m.method='exact'
                  AND json_extract(d.oracc,'$.project')=? AND json_extract(d.oracc,'$.textid')=m.source
                  AND EXISTS (SELECT 1 FROM reading x JOIN lex.analysis b ON b.id=x.analysis
                              WHERE x.occurrence=c.id AND x.part=0 AND b.entry_id=a.entry_id)
                  AND NOT EXISTS (SELECT 1 FROM caution z WHERE (z.source=t.source AND z.owner=t.owner)
                              OR (z.source=u.source AND z.owner=u.owner)) ORDER BY c.id,m.id""",
                (impression, j, composite, i, PROJECT),
            ):
                note = dict(
                    kind='seal_impression',
                    seal=seal,
                    composite=composite,
                    owner=row[-2],
                    impression=impression,
                    impression_owner=row[-1],
                    impression_line=j,
                    catalogue_sha256=CATALOGUE,
                    current_sha256=CURRENT,
                )
                yield row[0], PROJECT, impression, *row[1:16], json.dumps(note, sort_keys=True)
