"""Recheck whole year clauses in raw ePSD2 and both Girsu views, beyond the two-word CDL check."""

import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile

from girsu import Graph
from lexical.align import technical
from lexical.fields import lines
from lexical.snapshot import documents
from names.validation.cdl import cdl, require
from names.validation.gdl import flags


def formulas(tables):
    with (tables / 'years.tsv').open(encoding='utf-8', newline='') as stream:
        index = {
            (r['pos'], r['cf'], r['year']): r['url']
            for r in csv.DictReader(stream, delimiter='\t')
            if r['status'] == 'supported' and r['pos'] in ('DN', 'SN', 'RN')
        }
    with (tables / 'year-formulas.tsv').open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t')
        next(rows)
        return {
            (pos, cf, year, clause, int(i)): index[pos, cf, year]
            for pos, cf, year, clause, i in rows
            if (pos, cf, year) in index
        }


def check_record(record, line):
    doc = record['document']
    dates = {d['id']: d for d in doc['dates'] if d.get('year_formula')}
    (formula,) = {technical(d['year_formula']) for d in dates.values()}
    evidence = {e['id']: e['spans'] for e in doc['evidence']}
    require(
        any(
            s['line'] == line.number for d in dates.values() for e in d['evidence'] for s in evidence[e]
        ),
        line,
    )
    for q in record['qualifications']:
        if q['support'] in ('ambiguous', 'unresolved'):
            require(
                not any(
                    t.get('record_id') in dates and t.get('field') in ('/year_formula', '')
                    for t in q.get('targets') or ()
                ),
                line,
            )
    offset = int(not formula.startswith('mu '))
    require(technical(' '.join(line.tokens[offset:])) == formula, line)
    return formula, offset


def verify(db, archive, tables):
    project, approved = 'epsd2/admin/ur3', formulas(tables)
    catalogue = json.loads(archive.read(project + '/catalogue.json'))['members']
    selected, counts, seen = defaultdict(list), Counter(), set()
    for sid, oid, n, start, end, raw, label in db.execute("""
        SELECT source,id,line,start,end,raw,normalized FROM occurrence
        WHERE method='year_components' ORDER BY source,id"""):
        selected[sid].append((oid, n, start, end, raw, label))
    for doc in documents(Graph().root):
        sid = doc.source
        if sid not in selected:
            continue
        counts['documents'] += 1
        year = catalogue[sid]['date_of_origin'].partition(' - ')[0]
        data = archive.read(f'{project}/corpusjson/{sid}.json')
        lemmas, _, external = cdl(data, sid, project)
        by_ref = defaultdict(list)
        for node in lemmas.values():
            by_ref[node['ref']].append(node)
        text = {ln.number: ln for ln in lines(doc.witness)}
        for oid, n, start, end, raw, label in selected.pop(sid):
            line = text[n]
            require(line.label and line.tokens[0] == 'mu' and end == start + 2, oid)
            require(' '.join(line.tokens[start:end]) == raw, oid)
            require(not db.execute('SELECT 1 FROM anchor WHERE occurrence=?', (oid,)).fetchone(), oid)
            head, tail = db.execute(
                """
                SELECT w.line_no,w.position,w.ref FROM reading r JOIN lex.analysis a ON r.analysis=a.id
                JOIN lex.word w ON w.id=a.word WHERE r.occurrence=? ORDER BY r.part""",
                (oid,),
            )
            require(head[0] == tail[0] and (head[1], tail[1]) == (start, start + 1), oid)
            words = external[head[0]][1]
            require([ref for ref, _ in words[start:end]] == [head[2], tail[2]], oid)
            entries = []
            for token, (ref, form) in zip(line.tokens, words, strict=True):
                (node,) = by_ref[ref]
                require(node['ftype'] == 'yn' and technical(form) == technical(token), ref)
                require(
                    not any(flags(node)) and not set('?!#*<>[]').intersection(node.get('frag', '')), ref
                )
                f = node['f']
                entries.append((f['cf'], f['gw'], f['pos']))
                counts['words'] += 1
            require(('du', 'build', 'V/t') in entries and entries[start] == ('e', 'house', 'N'), oid)
            cf, _, pos = entries[start + 1]
            require(label == 'e ' + cf, oid)
            formula, offset = check_record(doc.default, line)
            require(check_record(doc.canonical, line) == (formula, offset), oid)
            signature = pos, cf, year, formula, start + 1 - offset
            (citation,) = db.execute(
                "SELECT code,url FROM bibliography WHERE occurrence=? AND code LIKE 'year:%'", (oid,)
            )
            require(tuple(citation) == ('year:' + year, approved[signature]), oid)
            counts[cf] += 1
            seen.add(signature)
    require(not selected, 'missing document')
    return dict(counts, signatures=len(seen))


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
