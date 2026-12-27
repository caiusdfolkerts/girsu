"""Publication checks for persons, watercourses and house expressions in dates."""

from lexical.align import technical
from lexical.fields import lines

from .resolve import search_key


def _year_clause(db, source, line, external, target, formula, position, head, name):
    """Check all the words in both editions, including any initial mu omitted by Girsu."""
    (witness,) = db.execute('SELECT witness FROM lex.document WHERE source=?', (source,)).fetchone()
    words = next(ln.tokens for ln in lines(witness) if ln.number == line)
    offset = int(not formula.startswith('mu '))
    if technical(' '.join(words)) != 'mu ' * offset + formula:
        return False
    rows = db.execute(
        """
        SELECT a.id, a.cf, a.gw, a.pos, w.form, w.position, l.local_text, h.first,
               a.kind='word' AND a.ftype='yn' AND a.pos=a.epos AND a.entry_id IS NOT NULL
               AND a.form_id IS NOT NULL AND l.match='exact' AND NOT l.marked
               AND l.line=? AND l.start=w.position AND l.end=l.start+1
               AND NOT EXISTS (SELECT 1 FROM sign_flag WHERE analysis=a.id)
               AND NOT EXISTS (SELECT 1 FROM tag_comparison WHERE analysis=a.id AND NOT agrees)
        FROM lex.word w LEFT JOIN lex.analysis a ON a.word=w.id
        LEFT JOIN lex.alignment l ON l.id=w.alignment
        LEFT JOIN lex.hit h ON h.analysis=a.id AND h.target=? AND h.route='context'
             AND NOT h.marked AND h.stop=h.first+1
        WHERE w.source=? AND w.line_no=? ORDER BY w.position""",
        (line, target, source, external),
    ).fetchall()
    if len(rows) != len(words) or not 1 <= position < len(rows):
        return False
    if rows[position - 1][0] != head or rows[position][0] != name:
        return False
    for i, (_, _, _, _, form, col, raw, part, clean) in enumerate(rows):
        if not (
            clean
            and col == i
            and words[i] == raw
            and technical(form) == technical(raw)
            and (i < offset or part == i - offset)
        ):
            return False
    return any(tuple(r[1:4]) == ('du', 'build', 'V/t') for r in rows)


def year_houses(db, index, examples):
    """Match the two-word expression within a checked date, never assign a building or a role."""
    rows = db.execute("""
        SELECT o.id,o.source,o.line,o.start,o.raw,head.id,n.id,n.cf,n.pos,w.line_no,t.id,
               t.expression,h.first,json_extract(d.catalogue,'$.date_of_origin')
        FROM occurrence o JOIN lex.document d ON d.source=o.source
        JOIN reading p ON p.occurrence=o.id AND p.part=1 JOIN lex.analysis head ON head.id=p.analysis
        JOIN reading r ON r.occurrence=o.id AND r.part=2 JOIN lex.analysis n ON n.id=r.analysis
        JOIN lex.word w ON w.id=n.word JOIN lex.hit h ON h.analysis=n.id AND h.route='context'
        JOIN lex.target t ON t.id=h.target AND t.source=o.source
        WHERE o.method='extra_house' AND o.status='candidate' AND NOT o.marked AND o.layer='both'
          AND o.end=o.start+2 AND head.cf='e' AND head.gw='house' AND head.pos='N'
          AND n.pos IN ('DN','SN','RN') AND t.kind='year_formula' AND t.code='calendar'
          AND NOT t.marked AND t.layer='both' AND t.resolution='context' AND t.location IN ('exact','localized')
          AND NOT EXISTS (SELECT 1 FROM anchor b WHERE b.occurrence=o.id)
          AND NOT EXISTS (SELECT 1 FROM lex.target y WHERE y.source=o.source
                           AND y.kind='year_formula' AND y.expression IS NOT t.expression)
        ORDER BY o.id,t.id""").fetchall()
    done = set()
    for oid, sid, line, start, raw, head, name, cf, pos, ext, tid, expression, k, date in rows:
        year = (date or '').partition(' - ')[0]
        formula = technical(expression or '')
        ref = index.get((pos, cf, year))
        if (
            oid in done
            or not ref
            or ref['status'] != 'supported'
            or (pos, cf, year, formula, k) not in examples
        ):
            continue
        if not k or technical(raw) != ' '.join(formula.split()[k - 1 : k + 1]):
            continue
        if not _year_clause(db, sid, line, ext, tid, formula, start + 1, head, name):
            continue
        done.add(oid)
        label = 'e ' + cf
        db.execute(
            """UPDATE occurrence SET status='supported',method='year_components',
                   normalized=?,name_key=? WHERE id=?""",
            (label, search_key(label), oid),
        )
        yield oid, 'year:' + year, 'CDLI, ' + ref['locator'] + ', ' + ref['note'], ref['url']


def year_names(db, catalogue, formulas):
    """Check selected PN and WN tokens in dates against the CDLI year names.

    A year at document level cannot distinguish several different dates on
    that tablet. Require one intact formula, including order and word offset.
    """
    index = {(r['pos'], r['cf'], r['year']): r for r in catalogue}
    examples = {(r['pos'], r['cf'], r['year'], r['expression'], int(r['position'])) for r in formulas}
    rows = db.execute("""
        SELECT o.id,a.pos,a.cf,json_extract(d.catalogue,'$.date_of_origin'),t.expression,h.first,
               max(t.marked OR h.marked OR h.stop!=h.first+1),count(DISTINCT h.first),
               (SELECT count(DISTINCT y.expression) FROM lex.target y WHERE y.source=o.source
                AND y.kind='year_formula' AND (o.layer='both' OR y.layer IN ('both',o.layer)))
        FROM occurrence o JOIN lex.document d ON d.source=o.source
        JOIN reading r ON r.occurrence=o.id AND r.part=0 JOIN lex.analysis a ON a.id=r.analysis
        JOIN lex.hit h ON h.analysis=a.id JOIN lex.target t ON t.id=h.target
        WHERE o.target IS NULL AND o.status='supported' AND a.pos IN ('PN','WN')
          AND t.kind='year_formula' AND h.route='context' AND (o.layer='both' OR t.layer IN ('both',o.layer))
        GROUP BY o.id ORDER BY o.id""").fetchall()
    for oid, pos, cf, date, formula, position, marked, n, forms in rows:
        year = (date or '').partition(' - ')[0]
        if (
            (pos, cf, year, technical(formula or ''), position) in examples
            and not marked
            and forms == n == 1
        ):
            ref = index[pos, cf, year]
            citation = 'CDLI, ' + ref['locator'] + ', ' + ref['note']
            yield oid, 'year:' + year, citation, ref['url']
            if ref['status'] == 'supported':
                continue
            status = 'conflict'
        elif pos == 'PN' or (pos, cf, year) in index:
            status = 'candidate'
        else:
            continue
        db.execute(
            """UPDATE occurrence SET status=?,method='year_formula', normalized=NULL,
                      name_key=NULL WHERE id=?""",
            (status, oid),
        )
    yield from year_houses(db, index, examples)
