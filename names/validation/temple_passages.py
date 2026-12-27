"""Recheck the George, Borrelli and Li citations against Girsu and the ePSD2 archive."""

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile

from girsu import Graph
from lexical.fields import lines
from names.validation.cdl import cdl, require

# Published short titles, ePSD2 catalogue titles and museum inventory numbers.
EDITIONS = {
    'HLC 2 2': ('HLC 2 002 (pl. 52)', 'OIM A 31676'),
    'HSS 4 54': ('HSS 04 054', 'SM 1899.02.023'),
    'HSS 4 145': ('HSS 04 145', 'SM 1904.06.053'),
    'ITT 695': ('ITT 2 00695', 'L. 00695'),
    'ITT 3 5280': ('ITT 3 05280', 'L. 05280'),
    'MVN VI 93': ('MVN 06 093', 'L. 07094'),
    'MVN VI 98': ('MVN 06 098', 'L. 07099'),
    'MVN VI 115': ('MVN 06 115', 'L. 07116'),
    'MVN VI 142': ('MVN 06 142', 'L. 07145'),
    'MVN VI 143': ('MVN 06 143', 'L. 07146'),
    'MVN VI 272': ('MVN 06 272', 'L. 07279'),
    'MVN VI 301': ('MVN 06 301', 'L. 07310'),
    'MVN VI 302': ('MVN 06 302', 'L. 07311'),
    'MVN VII 335': ('MVN 07 335', 'L. 07937'),
    'TCTI 1 00627': ('TCTI 1 00627', 'L. 00627'),
    'WMAH 277': ('WMAH 277', None),
    'WMAH 287': ('WMAH 287', None),
    'MVN 06 255': ('MVN 06 255', 'L. 07262'),
    'MVN 06 289': ('MVN 06 289', 'L. 07298'),
    'TLB 3 145': ('TLB 3 145', 'LB 2490'),
}
HEADERS = {
    'HLC 2 2': 'HLC 002 (pl. 052)',
    'TCTI 1 00627': 'ITT 2 00627',
    'WMAH 277': 'MVN 02 277',
    'WMAH 287': 'MVN 02 287',
    'TLB 3 145': 'TLB 03 145',
}


def check_locator(row, witness, catalogue):
    sid, locator = row['source'], row['locator'].replace(', compare ', ' ')
    (short,) = (title for title in EDITIONS if ', ' + title + ' ' in locator)
    edition, museum = EDITIONS[short]
    require(museum == catalogue.get('museum_no'), row)
    require(edition in catalogue['primary_publication'].split(' = '), row)
    title = HEADERS.get(short, edition)
    if museum is None:
        require(title in catalogue['primary_publication'].split(' = '), row)
    require(witness.splitlines()[0].strip().replace(',', '') == f'&{sid} = {title}', row)
    location = locator.partition(', ' + short + ' ')[2].split(',')[0]
    side, column, label = re.fullmatch(r'(?:(obv|rev)\. )?(?:(i{1,2}) )?(\d+)′?', location).groups()
    # George leaves the face implicit for MVN VI 302. CDLI primes the
    # surviving obverse lines in the fragmentary witnesses.
    if short == 'MVN VI 302' and side is None:
        side = 'obv'
    if side == 'obv' and short in ('MVN VI 301', 'MVN VI 302', 'WMAH 287'):
        label += "'"
    face, col = None, 0
    for line in lines(witness):
        if line.tokens[:1] in (('@obverse',), ('@reverse',)):
            face, col = line.tokens[0][1:4], 0
        elif line.tokens[:1] == ('@column',):
            col = int(line.tokens[1])
        if line.number == int(row['line']):
            require((face, col) == (side, len(column or '')), row)
            require(line.label == label, row)
            require(' '.join(line.tokens[int(row['start']) : int(row['end'])]) == row['raw'], row)
            return
    raise ValueError(row)


def verify(db, archive, tables):
    project, graph = 'epsd2/admin/ur3', Graph()
    catalogue = json.loads(archive.read(project + '/catalogue.json'))['members']
    counts, seen, documents = Counter(), set(), {}
    for study in ('george', 'borrelli', 'li'):
        with (tables / (study + '.tsv')).open(encoding='utf-8', newline='') as stream:
            for row in csv.DictReader(stream, delimiter='\t'):
                sid = row['source']
                if sid not in documents:
                    (witness,) = db.execute(
                        'SELECT witness FROM lex.document WHERE source=?', (sid,)
                    ).fetchone()
                    views = graph.record(sid), graph.evidence_record(sid)
                    for record in views:
                        doc = record['document']
                        require(
                            doc['source_id'] == sid
                            and hashlib.sha256(witness.encode()).hexdigest()
                            == doc['source_version']['sha256'],
                            row,
                        )
                    raw = archive.read(f'{project}/corpusjson/{sid}.json')
                    documents[sid] = witness, views, cdl(raw, sid, project)[0]
                witness, views, lemmas = documents[sid]
                check_locator(row, witness, catalogue[sid])
                (hit,) = db.execute(
                    """
                    SELECT o.id,t.pointer,t.owner,b.citation,b.reader_label FROM occurrence o
                    JOIN bibliography b ON b.occurrence=o.id LEFT JOIN lex.target t ON o.target=t.id
                    WHERE o.source=:source AND o.line=:line AND o.start=:start AND o.end=:end
                      AND o.raw=:raw AND o.category=:category AND o.layer='both' AND b.code=:code""",
                    row,
                )
                oid, pointer, owner, citation, label = hit
                require(row['locator'] in citation and label == row['reader_label'], row)
                require((oid, study) not in seen, row)
                seen.add((oid, study))
                if owner:
                    for record in views:
                        mention = record['mentions'][int(pointer.split('/')[2])]
                        require((mention['id'], mention['literal']) == (owner, row['raw']), row)
                        evidence = {e['id']: e['spans'] for e in record['document']['evidence']}
                        require(
                            any(
                                s['line'] == int(row['line'])
                                for e in mention['evidence']
                                for s in evidence[e]
                            ),
                            row,
                        )
                words = db.execute(
                    """
                    SELECT a.node,w.ref,l.line,l.start,l.end,w.form,a.cf,a.gw,a.pos FROM reading r
                    JOIN lex.analysis a ON r.analysis=a.id JOIN lex.word w ON w.id=a.word
                    JOIN lex.alignment l ON w.alignment=l.id WHERE r.occurrence=?""",
                    (oid,),
                ).fetchall()
                require(row['ref'] in {word[1] for word in words}, row)
                covered = {(n, i) for _, _, n, lo, hi, *_ in words for i in range(lo, hi)}
                expected = range(int(row['start']), int(row['end']))
                require(covered == {(int(row['line']), i) for i in expected}, row)
                for node, ref, _, _, _, *fields in words:
                    published = lemmas[node]
                    require(
                        ref == published['ref']
                        and fields == [published['f'].get(k, '') for k in ('form', 'cf', 'gw', 'pos')],
                        row,
                    )
                counts[study] += 1
    return dict(counts, documents=len(documents), occurrences=len({oid for oid, _ in seen}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('db', 'lexical', 'archive'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--tables', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('ATTACH ? AS lex', (args.lexical.resolve().as_uri() + '?mode=ro',))
        with ZipFile(args.archive) as source:
            print(verify(db, source, args.tables))
