"""Audit a deterministic sample of field → slice → CDL → glossary paths.

Deliberately bypass the extractor, line aligner, CDL parser and resolver.
This checks references and transcription. It cannot adjudicate a reading.
"""
import argparse
from collections import defaultdict
from contextlib import ExitStack
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote
from zipfile import ZipFile

from girsu import Graph, resolve_pointer
from lexical.align import key
from lexical.build import ARCHIVES, PROJECTS
from lexical.query import Index
from lexical.snapshot import checksum

STRATA = ('psu', 'title', 'attribute', 'participant', 'action', 'purpose', 'unit',
          'year_formula', 'relation_label', 'relation_value', 'mention', 'item', 'multiline')


def draw(db):
    pool = defaultdict(dict)
    for sid, pointer, kind, code, psu, multiline in db.execute("""
        SELECT t.source,t.pointer,t.kind,t.code,max(a.kind='psu'),
               t.location='localized' AND instr(t.expression,char(10))>0 FROM current_target t
        JOIN hit h ON t.id=h.target JOIN analysis a ON a.id=h.analysis
        WHERE h.route='context' GROUP BY t.id
    """):
        groups = ['title' if code == 'title' else kind.split('.')[0]]
        if psu:
            groups.append('psu')
        if multiline:
            groups.append('multiline')
        for stratum in groups:
            if stratum in STRATA:
                rank = sha256(f'field-v1|{stratum}|{sid}|{pointer}'.encode()).digest()
                if sid not in pool[stratum] or rank < pool[stratum][sid][0]:
                    pool[stratum][sid] = rank, pointer
    chosen = {}
    for group in STRATA:
        ranked = sorted((rank, sid, p) for sid, (rank, p) in pool[group].items() if sid not in chosen)
        if len(ranked) < 12:
            raise ValueError(f'Too few examples for {group}')
        for _, sid, pointer in ranked[:12]:
            chosen[sid] = group, pointer
    # Also exercise at least one contextual field from each of the ten
    # supplementary ePSD2 texts, without duplicating any sampled source.
    for sid, meta in db.execute('SELECT source,oracc FROM document WHERE oracc IS NOT NULL'):
        project = json.loads(meta)['project']
        if project == 'epsd2/admin/ur3' or sid in chosen:
            continue
        row = db.execute("""SELECT pointer FROM current_target t
            WHERE source=? AND EXISTS (SELECT 1 FROM hit h WHERE h.target=t.id AND h.route='context')
            ORDER BY pointer LIMIT 1""", (sid,)).fetchone()
        if row:
            chosen[sid] = project, row[0]
    return chosen


def nodes(root):
    yield root
    for child in root.get('cdl', ()):
        yield from nodes(child)


def audit(index, graph, archives, sid, pointer, group):
    def require(ok, message):
        if not ok:
            raise ValueError(f'{sid} {pointer} {message}')

    detail = index.inspect(sid, pointer)
    target = detail['target']
    record = graph.record(sid)
    value = resolve_pointer(record, pointer)
    require(value == target['value'] == detail['research']['value'], 'field')
    raw = graph._source_original(record)
    require(sha256(raw).hexdigest() == target['original'], 'source')
    text = raw.decode().splitlines()
    anchors = {ev['id']: ev['spans'] for ev in record['document']['evidence']}
    selected = set()
    for ref, spans in detail['anchors'].items():
        require(anchors[ref] == spans, 'anchor')
        for s in spans:
            selected.update((s['line'], i, s.get('character_start', 0), s.get('character_end'))
                            for i in range(s['token_start'], s['token_end']))
    spellings = []
    for p in detail['pieces']:
        n, i, start, end = (p[k] for k in ('line','token','start','end'))
        line = re.sub(r"^\s*\d+[a-zA-Z'′?]*\.\s*", '', text[n-1])
        token = re.split(r'[ \t]+', line.strip())[i]
        require((n,i,start,end) in selected or
                ((n,i,0,None) in selected and start == 0 and end == len(token)), 'slice')
        require(token[start:end] == p['spelling'], 'spelling')
        spellings.append(p['spelling'])
    decoded = unquote(value[4:]) if value.startswith('atf:') else value
    require(' '.join(decoded.split()) == ' '.join(spellings), 'expression')

    project = detail['oracc']['project']
    doc = json.loads(archives[project].read(f'{project}/corpusjson/{sid}.json'))
    require(doc['textid'] == sid and doc['project']==project, 'CDL id')
    words = {n['id']: n for n in nodes(doc) if n.get('node') == 'l'}
    phrases = {l['id']: l for n in nodes(doc) for l in n.get('linkbase', [])}
    refs, senses = [], []
    for r in detail['readings']:
        if r['route'] != 'context':
            continue
        if r['kind'] == 'word':
            node = words[r['node']]
            f = node['f']
            require(r['ref'] == node['ref'] and r['written'] == f['form'], 'word ref')
            require(all(r[k] == f.get(k,'') for k in
                        ('cf','gw','pos','sense','epos','morph','base','cont')), 'analysis')
            refs.append(r['ref'])
        else:
            require(r['kind'] == 'psu', 'unexpected compound in this release')
            psu = phrases[r['node']]
            require([m['node'] for m in r['members']] ==
                    [l['xlink_href'].lstrip('#') for l in psu['links']], 'PSU members')
            require(r['inst'] == psu['xlink_title'], 'PSU title')
        # Proper names can omit a zero-valued gw or mng in the glossary.
        # The full official sense title preserves those zeros.
        title = r['inst'] if r['kind'] == 'psu' else (
            f"{r['cf']}[{r['gw']}//{r['sense']}]{r['pos']}'{r['epos']}")
        row = index.db.execute('SELECT title FROM lex_sense WHERE entry_id=? AND sense_id=?',
                               (r['entry_id'], r['sense_id'])).fetchone()
        require(row == (title,), 'sense')
        senses.append(r['sense_id'])

    aligned = defaultdict(list)
    for link in detail['alignments']:
        aligned[link['id']].append(link)
    for ref in refs:
        link, = [l for l in detail['alignments'] if l['ref'] == ref]
        full = [p for p in detail['pieces'] if p['alignment'] == link['id']]
        require(len(full) == link['end']-link['start'], 'incomplete group')
        left = '-'.join(key(p['spelling']) for p in full)
        right = '-'.join(key(l['form']) for l in aligned[link['id']])
        require(left == right, 'group spelling')
    require(refs and senses, 'empty sample')
    return group, sid, pointer, target['expression'], target['location'], target['resolution'], \
        target['marked'], ' '.join(refs), ' '.join(senses)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--resources', type=Path, required=True)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('stratum source pointer expression location resolution marked refs senses'.split())
    with Index(args.db) as index, ExitStack() as stack:
        archives = {}
        for name, project in PROJECTS.items():
            path = args.resources / name
            if checksum(path) != ARCHIVES[name]:
                raise ValueError(f'Wrong release for {project}')
            archives[project] = stack.enter_context(ZipFile(path))
        graph = Graph()
        for sid, (group, pointer) in sorted(draw(index.db).items()):
            writer.writerow(audit(index, graph, archives, sid, pointer, group))


if __name__ == '__main__':
    main()
