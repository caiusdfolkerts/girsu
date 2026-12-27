"""Audit two-spelling correspondences against OGSL and the Ur III exports.

Run alongside the CDL audit, which checks the local witnesses and word spans.
Here both complete spellings need their own positive evidence in the glossary.
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from contextlib import closing
from io import BufferedReader
from itertools import groupby
from pathlib import Path
from zipfile import ZipFile

from lexical.align import technical
from lexical.build import ARCHIVES, read_only
from lexical.oracc import PROJECT, _glossary
from lexical.query import rows
from lexical.snapshot import checksum
from names.authorities import instances
from names.validation.cdl import cdl

READINGS = """
    WITH passages(oid) AS (SELECT occurrence FROM form_witness UNION SELECT example FROM form_witness)
    SELECT p.oid,a.id,a.entry_id,a.sense_id,a.form_id,a.kind,a.cf||'['||a.gw||']'||a.pos head,
           a.source,a.node,a.inst,a.sig,a.norm,w.ref,w.form,l.local_text,v.signs
    FROM passages p JOIN reading r ON r.occurrence=p.oid JOIN lex.analysis a ON a.id=r.analysis
    LEFT JOIN lex.word w ON w.id=a.word LEFT JOIN lex.alignment l ON l.id=w.alignment
    LEFT JOIN lex.variant v ON v.analysis=a.id
    ORDER BY p.oid,r.part"""


def require(ok, label):
    if not ok:
        raise ValueError(f'Bad spelling evidence at {label}')


def passages(db):
    result = {}
    for oid, parts in groupby(rows(db, READINGS), lambda r: r['oid']):
        group = [dict(p) for p in parts]
        if group[0]['kind'] == 'psu':
            require(len(group) == 3, oid)
            whole, left, right = group
            whole.update(
                ref=left['ref'] + '+' + right['ref'],
                form=left['form'] + ' ' + right['form'],
                norm=right['norm'],
            )
        require(all(w['kind'] == 'word' for w in group[-2:]), oid)
        result[oid] = group
    return result


def inventory(path):
    with ZipFile(path) as archive:
        data = json.loads(archive.read('ogsl/ogsl-sl.json'))
    require(data['project'] == 'ogsl', path)
    values = defaultdict(set)
    for sign, record in data['signs'].items():
        values[technical(sign)].add(sign)
        for value in record.get('values', ()):
            values[technical(value)].add(sign)
    return values


def equation(values, local, external, recorded):
    """Compare complete words, preserving every separator and determinative."""
    left, right = (re.split(r'([-{}])', technical(s)) for s in (local, external))
    require(len(left) == len(right), local)
    differences = [(x, y) for x, y in zip(left, right, strict=True) if x != y]
    require(len(differences) == 1, local)
    ((x, y),) = differences
    require(values.get(x) and values.get(x) == values.get(y) and len(values[x]) == 1, local)
    (sign,) = values[x]
    require(json.loads(recorded) == [[x, y, sign]], local)
    return sign


def compare(db, groups, values):
    expected = {
        oid for (oid,) in db.execute("SELECT id FROM occurrence WHERE method='attested_variant'")
    }
    counts = Counter()
    psus = 0
    for oid, aid, example, witness in db.execute(
        'SELECT occurrence,analysis,example,witness FROM form_witness'
    ):
        require(oid in expected, oid)
        expected.remove(oid)
        target, peer = groups[oid], groups[example]
        a, b = target[-1], peer[-1]
        require((a['id'], b['id']) == (aid, witness) and len(target) == len(peer), oid)
        require(a['source'] != b['source'], oid)
        attestation = db.execute(
            'SELECT sense,local_form,external_form FROM lex.attestation WHERE analysis=?', (aid,)
        ).fetchall()
        require(attestation == [(a['sense_id'], b['form_id'], a['form_id'])], oid)
        require(technical(a['local_text']) == technical(b['form']), oid)
        counts[equation(values, a['local_text'], a['form'], a['signs'])] += 1
        for x, y in zip(target, peer, strict=True):
            require(all(x[k] == y[k] for k in ('kind', 'entry_id', 'sense_id', 'norm')), oid)
            if x is a or x['kind'] == 'psu':
                require(x['entry_id'].startswith('qpn:') and x['form_id'] != y['form_id'], oid)
            else:
                require(x['form_id'] == y['form_id'], oid)
        psus += target[0]['kind'] == 'psu'
    require(not expected, sorted(expected))
    return counts, psus


def check_links(package, groups):
    """Require one whole ordered PSU, with no competing links to its words."""
    by_text = defaultdict(list)
    for group in groups.values():
        if group[0]['kind'] == 'psu':
            by_text[group[1]['ref'].partition('.')[0]].append(group)
    for text, phrases in by_text.items():
        raw = package.read(f'{PROJECT}/corpusjson/{text}.json')
        lemmas, links, _ = cdl(raw, text, PROJECT)
        usage = Counter(link['xlink_href'] for psu in links.values() for link in psu['links'])
        for whole, left, right in phrases:
            psu = links[whole['node']]
            require((psu['sig'], psu['xlink_title']) == (whole['sig'], whole['inst']), whole['ref'])
            expected = [('elt', '#' + w['node']) for w in (left, right)]
            require(
                [(link['xlink_role'], link['xlink_href']) for link in psu['links']] == expected,
                whole['ref'],
            )
            for word in (left, right):
                require(
                    usage['#' + word['node']] == 1 and lemmas[word['node']]['ref'] == word['ref'],
                    word['ref'],
                )


def positive(item):
    return int(item.get('icount') or 0) > 0


def membership(entry, citation):
    """Check individual form rows, including their own instance-list pointers."""
    fid = citation['form_id'].partition(':')[2]
    forms = [f for f in entry['forms'] if f['id'] == fid and positive(f)]
    require(len(forms) == 1 and forms[0]['n'] == citation['form'], citation['ref'])
    for field, expected in (
        ('senses', citation['sense_id'].partition(':')[2]),
        ('norms', citation['norm']),
    ):
        matches = []
        for item in entry.get(field, ()):
            for child in item.get('forms', ()):
                if child['ref'] == fid:
                    require(positive(item) and positive(child), citation['ref'])
                    require(child['xis'] == forms[0]['xis'], citation['ref'])
                    matches.append(item['id'] if field == 'senses' else item['n'])
        require(matches == [expected], citation['ref'])


def glossary(package, name, citations, spellings):
    """Scan all spellings, then resolve the original inverted instance lists."""
    ns = name + ':'
    wanted = defaultdict(list)
    for r in citations:
        if r['entry_id'].startswith(ns):
            wanted[r['entry_id']].append(r)
    sources = {r['ref'].partition('.')[0] for r in citations}
    tags = defaultdict(set)
    member = f'{PROJECT}/gloss-{name}.json'
    with package.open(member) as f:
        stream = _glossary(f)
        require(next(stream)['project'] == PROJECT, member)
        for e in stream:
            entry = ns + e['id']
            for form in e.get('forms', ()):
                spelling = technical(form['n'])
                if spelling in spellings:
                    spellings[spelling].append(ns + form['id'])
            if name == 'qpn' and entry in wanted:
                for r in wanted[entry]:
                    membership(e, r)
            # Include competing entries, even if they are absent from our readings.
            for field in ('forms', 'senses', 'norms'):
                for item in e.get(field, ()):
                    if positive(item):
                        value = (entry, item['n']) if field == 'norms' else ns + item['id']
                        if field == 'forms':
                            value = (entry, e['headword'], value, item['n'])
                        tags[item['xis']].add((field, value))
    with BufferedReader(package.open(member), 1 << 20) as f:
        index = instances(f, tags, sources)
    for records in wanted.values():
        for r in records:
            expected = {
                ('forms', (r['entry_id'], r['head'], r['form_id'], r['form'])),
                ('senses', r['sense_id']),
                ('norms', (r['entry_id'], r['norm'])),
            }
            require(index.get(r['ref']) == expected, r['ref'])


def audit(db, resources):
    for name in ('ogsl.zip', 'epsd2-admin-ur3.zip'):
        require(checksum(resources / name) == ARCHIVES[name], name)
    groups = passages(db)
    counts, psus = compare(db, groups, inventory(resources / 'ogsl.zip'))
    citations = [r for group in groups.values() for r in group]
    spellings = {technical(r['form']): [] for r in citations if r['entry_id'].startswith('qpn:')}
    with ZipFile(resources / 'epsd2-admin-ur3.zip') as archive:
        check_links(archive, groups)
        for ns in ('qpn', 'sux'):
            glossary(archive, ns, citations, spellings)
    for r in citations:
        if r['entry_id'].startswith('qpn:'):
            require(spellings[technical(r['form'])] == [r['form_id']], r['ref'])
    refs = {(r['kind'], r['ref']) for r in citations}
    return dict(
        by_sign=counts,
        passages=len(groups),
        psu_pairs=psus,
        distinct_references=Counter(kind for kind, _ in refs),
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    parser.add_argument('--resources', type=Path, required=True)
    args = parser.parse_args()
    with closing(read_only(args.db)) as db:
        db.execute('ATTACH DATABASE ? AS lex', (args.lexical.resolve().as_uri() + '?mode=ro',))
        print(json.dumps(audit(db, args.resources), sort_keys=True, ensure_ascii=False))
