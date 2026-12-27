"""Bind an explicit Girsu prefix to the base of its own inflected ORACC word.

For multiword expressions only the last token can be abbreviated.
"""

import sqlite3
from itertools import groupby

from lexical.align import key, technical
from lexical.fields import tokenize

from . import institutions, places
from .context import other_fields
from .institutions import facility_word
from .places import location_word
from .resolve import Span, exact_sequence, incomplete, search_key


def boundaries(raw, written, cf, norm, morph):
    """The local editor delimits the prefix and ORACC supplies the inflection."""
    return (
        bool(raw and cf and morph and morph.startswith('~,') and morph[2:])
        and written.startswith(raw + '-')
        and len(written) > len(raw) + 1
        and norm == cf + morph[1:]
    )


def variant(db, row):
    """Same entry and same published base, with this prefix as a complete writing.

    The inflected word already has a unique direct analysis. The second tablet
    verifies only the relation between the two spellings of its base.
    """
    return db.execute(
        """
        SELECT a.id FROM lex.analysis a JOIN lex.word w ON w.id=a.word
        JOIN lex.lex_form f ON f.form_id=a.form_id
        JOIN reading r ON r.analysis=a.id AND r.part=0
        JOIN occurrence o ON o.id=r.occurrence
        WHERE a.entry_id=? AND a.base=? AND f.key=? AND f.form=w.form AND a.source!=?
          AND a.pos=a.epos AND a.norm=a.cf AND a.morph='~'
          AND o.method='exact' AND o.status='supported' AND o.layer='both'
          AND NOT EXISTS (SELECT 1 FROM sign_flag g WHERE g.analysis=a.id)
        ORDER BY a.id LIMIT 1""",
        (row['entry_id'], row['base'], key(row['raw']), row['source']),
    ).fetchone()


def description(db, row):
    # Common nouns have no supplementary QPN row. Check for an overlapping
    # use explicitly, and accept only a literal spelling of the base.
    if row['category'] not in ('place', 'institution') or not (
        facility_word(row) or (row['category'] == 'place' and location_word(row))
    ):
        return False
    if incomplete(row['normalized']) or '?' in (row['gw'] or ''):
        return False
    if any(other_fields(db, row['analysis'], row['layer'])):
        return False
    return not db.execute(
        """
        SELECT 1 FROM occurrence WHERE source=:source AND line=:line AND start<=:start AND end>:start
        UNION ALL SELECT 1 FROM lex.constituent WHERE member=:analysis
        UNION ALL SELECT 1 FROM tag_comparison WHERE analysis=:analysis AND NOT agrees
        LIMIT 1""",
        dict(row),
    ).fetchone()


def noun_witness(db, words):
    """Require the entire expression with identical senses on a second tablet."""
    raw = ' '.join(w['spelling'] for w in words)
    rows = db.execute(
        """
        SELECT o.id,r.part,a.entry_id,a.sense_id,a.id,a.base,a.morph,a.norm,a.cf,f.form,w.form
        FROM occurrence o JOIN reading r ON r.occurrence=o.id
        JOIN lex.analysis a ON a.id=r.analysis JOIN lex.word w ON w.id=a.word
        JOIN lex.lex_form f ON f.form_id=a.form_id
        WHERE o.method='components' AND o.raw=? AND o.layer='both' AND o.status='supported'
          AND o.source!=? AND NOT o.marked AND a.pos=a.epos
          AND NOT EXISTS (SELECT 1 FROM sign_flag g WHERE g.analysis=a.id)
          AND NOT EXISTS (SELECT 1 FROM tag_comparison c WHERE c.analysis=a.id AND NOT c.agrees)
        ORDER BY o.id,r.part""",
        (raw, words[0]['source']),
    )
    expected = [(k + 1, w['entry_id'], w['sense_id']) for k, w in enumerate(words)]
    for _, group in groupby(rows, lambda r: r[0]):
        parallel = list(group)
        if [tuple(r[1:4]) for r in parallel] != expected:
            continue
        aid, base, morph, norm, cf, form, written = parallel[-1][4:]
        if (
            base == words[-1]['base']
            and morph == '~'
            and cf == norm
            and form == written
            and technical(form) == technical(words[-1]['spelling'])
        ):
            return (aid,)


def matches(db):
    # The vocabulary resolver intentionally marks all partial tokens. Require
    # a single explicit prefix and a clean, independently supported word at
    # that very position. Its existing checks include manual disagreements,
    # withheld fields, other accounting uses and membership in place PSUs.
    cur = db.cursor()
    cur.row_factory = sqlite3.Row
    for row in cur.execute("""
        SELECT m.id, m.target, m.raw, m.source, m.category, m.layer, a.entry_id,
               l.local_text AS written, a.id AS analysis, l.line, l.start, l.end,
               a.cf AS normalized, a.cf, a.pos, a.gw, a.base, a.norm, a.morph
        FROM occurrence m JOIN lex.target t ON t.id=m.target
        JOIN lex.piece p ON p.target=t.id JOIN lex.alignment l ON l.id=p.alignment
        JOIN lex.word w ON w.alignment=l.id JOIN lex.analysis a ON a.word=w.id
        WHERE m.line IS NULL AND m.status IN ('unresolved','candidate')
          AND t.location='exact' AND t.search_form=m.raw
          AND p.position=0 AND p.start=0 AND p.spelling=m.raw AND p.end=length(m.raw)
          AND NOT EXISTS (SELECT 1 FROM lex.piece q WHERE q.target=t.id AND q.position>0)
          AND l.match='exact' AND NOT l.marked AND l.stop=l.first+1 AND l.end=l.start+1
          AND p.line=l.line AND p.token=l.start AND a.epos=a.pos AND a.base!=''
          AND a.entry_id IS NOT NULL AND a.form_id IS NOT NULL AND a.kind='word'
          AND NOT EXISTS (SELECT 1 FROM lex.analysis b WHERE b.word=a.word AND b.id!=a.id)
        ORDER BY m.id"""):
        if not boundaries(row['raw'], row['written'], row['normalized'], row['norm'], row['morph']):
            continue
        literal = technical(row['raw']) == technical(row['base'])
        result = dict(row, name_key=search_key(row['normalized']), witness=None, word=None)
        if row['pos'] == 'N':
            if literal and description(db, row):
                yield dict(result, method='base_description')
            continue
        extra = db.execute(
            """
            SELECT o.id FROM occurrence o JOIN reading r ON r.occurrence=o.id
            WHERE r.analysis=:analysis AND r.part=0 AND o.source=:source AND o.layer=:layer
              AND o.category=:category AND o.target IS NULL AND o.status='supported'
              AND o.method='exact'""",
            result,
        ).fetchone()
        if extra:
            if literal:
                yield dict(result, word=extra[0], method='base')
            elif example := variant(db, row):
                yield dict(result, word=extra[0], method='attested_base', witness=example[0])


def attach(db):
    """Move the textual evidence to every explicit owner, then retire the extra row."""
    found = list(matches(db))
    for r in found:
        db.execute(
            """
            UPDATE occurrence SET line=:line,start=:start,end=:end,marked=0,
                normalized=:normalized,name_key=:name_key,status='supported',method=:method
            WHERE id=:id""",
            r,
        )
        if r['witness'] is not None:
            db.execute('INSERT OR IGNORE INTO base_witness VALUES(?,?)', (r['analysis'], r['witness']))
        # Dictionary proposals remain available in the lexical field history.
        db.execute('DELETE FROM reading WHERE occurrence=?', (r['id'],))
        db.execute('INSERT INTO reading VALUES(?,0,?)', (r['id'], r['analysis']))
        db.execute(
            """
            INSERT INTO anchor SELECT ?,target,'inside' FROM anchor
            WHERE occurrence=? AND scope IN ('inside','equal')""",
            (r['id'], r['word']),
        )
        db.execute(
            """
            INSERT INTO anchor SELECT o.id,?,'contains' FROM occurrence o
            JOIN anchor b ON b.target=o.target WHERE b.occurrence=? AND b.scope='inside'""",
            (r['target'], r['id']),
        )
    # Distinct mentions can share the same token. Keep their accounting paths distinct.
    for word in sorted({r['word'] for r in found if r['word'] is not None}):
        db.execute('DELETE FROM reading WHERE occurrence=?', (word,))
        db.execute('DELETE FROM anchor WHERE occurrence=?', (word,))
        db.execute('DELETE FROM occurrence WHERE id=?', (word,))


# Keep ALL pieces and ALL readings. A missing or duplicate word must fail the proof.
GROUPS = """
    SELECT m.id oid,m.target,m.raw,m.category,m.source,t.owner,t.search_form,
           p.position piece,p.line,p.token,p.start lo,p.end hi,p.spelling,
           l.line physical,l.start,l.end,l.local_text written,l.match,l.marked hit_marked,
           l.external,l.first col,l.stop col_end,w.line_no,w.position,w.form,
           a.id,a.kind,a.cf,a.gw,a.pos,a.epos,a.entry_id,a.form_id,a.sense_id,a.base,a.morph,a.norm
    FROM occurrence m JOIN lex.target t ON m.target=t.id JOIN lex.piece p ON p.target=t.id
    LEFT JOIN lex.alignment l ON p.alignment=l.id AND l.source=m.source
    LEFT JOIN lex.word w ON w.alignment=l.id AND w.source=m.source
    LEFT JOIN lex.analysis a ON a.word=w.id AND a.source=m.source
    WHERE m.category IN ('institution','place') AND m.layer='both' AND m.line IS NULL
      AND m.status IN ('unresolved','candidate') AND t.location='exact' AND t.search_form!=''
      AND t.code=m.category AND t.layer=m.layer AND t.source=m.source AND t.expression=m.raw
      AND t.kind='mention' AND t.resolution!='conflict'
      AND EXISTS (SELECT 1 FROM lex.piece q WHERE q.target=t.id AND q.position>0)
      AND NOT EXISTS (SELECT 1 FROM caution c WHERE c.source=m.source AND c.owner=t.owner)
    ORDER BY m.id,p.position,w.position,a.id"""


def exact_prefix(db, words):
    """Prove every character against the witness. Only the last token may be clipped."""
    first, last = words[0], words[-1]
    raw = (first['raw'] or '').split()
    if len(raw) < 2 or len(raw) != len(words) or raw != first['search_form'].split():
        return False
    if first['line'] is None or first['token'] is None:
        return False
    (witness,) = db.execute(
        'SELECT witness FROM lex.document WHERE source=?', (first['source'],)
    ).fetchone()
    tokens = tokenize(witness)
    for i, word in enumerate(words):
        if not (
            word['piece'] == i
            and word['line'] == word['physical'] == first['line']
            and word['token'] == word['start'] == first['token'] + i
            and word['end'] == word['start'] + 1
            and word['lo'] == 0
            and word['written']
            and word['hi'] == len(raw[i])
            and word['spelling'] == raw[i]
            and word['written'] == tokens.get((word['line'], word['token']))
            and (i == len(raw) - 1 or raw[i] == word['written'])
            and word['match'] == 'exact'
            and not word['hit_marked']
            and word['line_no'] == word['external']
            and word['position'] == word['col']
            and word['form']
            and word['col_end'] == word['col'] + 1
            and key(word['form']) == key(word['written'])
            and word['kind'] == 'word'
            and word['pos'] == word['epos']
            and word['entry_id']
            and word['form_id']
        ):
            return False
        if db.execute(
            """SELECT 1 FROM tag_comparison WHERE analysis=?1 AND NOT agrees
                         UNION ALL SELECT 1 FROM sign_flag WHERE analysis=?1 LIMIT 1""",
            (word['id'],),
        ).fetchone():
            return False
        if any(other_fields(db, word['id'], 'both')):
            return False
    return last['base'] and boundaries(raw[-1], last['written'], last['cf'], last['norm'], last['morph'])


def phrase_reading(db, cur, words):
    """Use a PSU only if its independently supported local phrase has every member."""
    first, last = words[0], words[-1]
    span = Span(first['line'], first['start'], last['end'])
    hits = [dict(w, route='context', scope='part', first=i, stop=i + 1) for i, w in enumerate(words)]
    if not exact_sequence(span, hits):
        return
    ids = [w['id'] for w in words]
    psus = {
        row[0]
        for aid in ids
        for row in db.execute('SELECT compound FROM lex.constituent WHERE member=?', (aid,))
    }
    if len(psus) > 1:
        return
    whole = None
    for aid in psus:
        phrase = cur.execute(
            """
            SELECT a.id,a.kind,a.cf,a.gw,a.pos,a.epos,a.entry_id,o.start,o.end
            FROM occurrence o JOIN reading r ON r.occurrence=o.id JOIN lex.analysis a ON a.id=r.analysis
            WHERE r.part=0 AND a.id=? AND o.source=? AND o.line=? AND o.target IS NULL AND o.layer='both'
              AND o.category='place' AND o.method='phrase' AND o.status='supported' AND NOT o.marked
              AND a.kind='psu' AND a.entry_id IS NOT NULL""",
            (aid, first['source'], span.line),
        ).fetchone()
        members = [
            r[0]
            for r in db.execute(
                'SELECT member FROM lex.constituent WHERE compound=? ORDER BY position', (aid,)
            )
        ]
        if not phrase or not span.start <= phrase['start'] < phrase['end'] <= span.end:
            return
        lo, hi = phrase['start'] - span.start, phrase['end'] - span.start
        if members != ids[lo:hi]:
            return
        whole = phrase if lo == 0 and hi == len(words) else None
        hits.append(
            dict(
                phrase,
                route='context',
                scope='whole' if whole else 'part',
                first=lo,
                stop=hi,
                hit_marked=False,
            )
        )
    if first['category'] == 'institution':
        # Reuse the same class and guide checks on this independently verified sequence.
        result = institutions._decision(
            dict(resolution='context', marked=False, search_form=first['search_form']), span, hits
        )
    elif whole:
        result = ('phrase', 'supported', whole['cf'])
    else:
        result = places.sequence(span, hits)
    if result and result[1] == 'supported':
        parts = [(0 if a['scope'] == 'whole' else a['first'] + 1, a['id']) for a in hits]
        return span, 'base_phrase' if whole else 'base_components', result[2], parts


def group_matches(db):
    cur, groups = db.cursor(), db.cursor()
    cur.row_factory = groups.row_factory = sqlite3.Row
    for _, seq in groupby(groups.execute(GROUPS), lambda r: r['oid']):
        words = list(seq)
        if not exact_prefix(db, words):
            continue
        final = words[-1]
        witness = None
        if technical(final['spelling']) != technical(final['base']):
            example = (
                noun_witness(db, words)
                if final['pos'] == 'N'
                else variant(db, dict(final, raw=final['spelling']))
            )
            if not example:
                continue
            witness = (final['id'], example[0])
        evidence = phrase_reading(db, cur, words)
        if evidence:
            span, method, label, parts = evidence
            yield words[0], span, method, label, parts, witness


def attach_groups(db):
    """Retire an unowned same-category duplicate only after preserving all its readings."""
    for first, span, method, label, parts, witness in list(group_matches(db)):
        oid, tid, sid, kind = (first[k] for k in ('oid', 'target', 'source', 'category'))
        prior = db.execute(
            """
            SELECT id,category FROM occurrence WHERE source=? AND line=? AND start=? AND end=?""",
            (sid, *span),
        ).fetchall()
        remove, related = [], []
        for other, category in prior:
            safe = db.execute(
                """
                SELECT 1 FROM occurrence o WHERE id=? AND layer='both' AND target IS NULL AND NOT marked
                  AND ((status='supported' AND method='phrase') OR (status='candidate' AND method='extra_house'))
                  AND NOT EXISTS (SELECT 1 FROM anchor b WHERE b.occurrence=o.id)""",
                (other,),
            ).fetchone()
            readings = {
                tuple(r)
                for r in db.execute('SELECT part,analysis FROM reading WHERE occurrence=?', (other,))
            }
            if not safe or readings != set(parts):
                break
            (remove if category == kind else related).append(other)
        else:
            db.execute(
                """UPDATE occurrence SET line=?,start=?,end=?,method=?,status='supported',
                       marked=0,normalized=?,name_key=? WHERE id=?""",
                (*span, method, label, search_key(label), oid),
            )
            db.execute('DELETE FROM reading WHERE occurrence=?', (oid,))
            db.executemany('INSERT INTO reading VALUES(?,?,?)', ((oid, *r) for r in parts))
            if witness is not None:
                db.execute('INSERT OR IGNORE INTO base_witness VALUES(?,?)', witness)
            for other in remove:
                db.execute('DELETE FROM reading WHERE occurrence=?', (other,))
                db.execute('DELETE FROM occurrence WHERE id=?', (other,))
            for other in related:
                db.execute("INSERT INTO anchor VALUES(?,?,'contains')", (other, tid))
            # Only a child ending at the same actual character offset is inside.
            children = db.execute(
                """
                SELECT id,target FROM occurrence WHERE source=? AND layer='both' AND line=? AND start=? AND end=?
                  AND method IN ('base','attested_base','base_description') AND raw=? AND target IS NOT NULL""",
                (sid, span.line, span.end - 1, span.end, first['raw'].split()[-1]),
            )
            for child, child_tid in children:
                db.execute("INSERT INTO anchor VALUES(?,?,'contains')", (oid, child_tid))
                db.execute("INSERT INTO anchor VALUES(?,?,'inside')", (child, tid))

    # A damaged terminal piece can establish physical containment alone.
    # No reading or accounting assignment passes to the other occurrence.
    db.execute("""INSERT INTO anchor
    SELECT o.id, t.id, 'contains'
    FROM occurrence o JOIN occurrence m ON m.source=o.source
    JOIN lex.target t ON t.id=m.target JOIN lex.piece p ON p.target=t.id
    JOIN lex.alignment l ON l.id=p.alignment
    WHERE o.method='extra_house' AND o.status='candidate' AND o.layer='both'
      AND o.target IS NULL AND o.end=o.start+2 AND o.category='institution'
      AND m.layer='both' AND m.category='institution' AND m.line IS NULL
      AND t.location='exact' AND t.kind='mention' AND t.code='institution'
      AND p.position=0 AND p.line=o.line AND p.token=o.end-1
      AND p.start=0 AND p.end=length(t.expression) AND p.spelling=t.expression
      AND NOT EXISTS (SELECT 1 FROM lex.piece q WHERE q.target=t.id AND q.position>0)
      AND l.source=o.source AND l.line=p.line AND l.start=p.token AND l.end=o.end
      AND l.match='exact' AND substr(l.local_text,1,p.end+1)=p.spelling||'-'
      AND NOT EXISTS (SELECT 1 FROM anchor b WHERE b.occurrence=o.id AND b.target=t.id)""")
