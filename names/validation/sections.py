"""Audit occurrence-specific, complete-section comparisons against the pinned Ur III export."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from contextlib import closing
from itertools import groupby
from pathlib import Path
from zipfile import ZipFile

from lexical.align import _layout, editorial, readable, technical
from lexical.build import ARCHIVES, read_only
from lexical.oracc import PROJECT, _nodes, parse_text
from lexical.snapshot import checksum
from names.validation.cdl import require
from names.validation.gdl import flags

BINDING = """
SELECT DISTINCT t.id,d.witness FROM target t JOIN document d ON d.source=t.source
JOIN piece p ON p.target=t.id JOIN hit h ON h.target=t.id JOIN analysis f ON f.id=h.analysis
JOIN word w ON w.source=t.source AND w.ref=:ref JOIN analysis a ON a.word=w.id
WHERE t.source=:source AND d.original=:original AND json_extract(d.oracc,'$.project')=:project
 AND t.owner=:owner AND t.kind='mention' AND t.code=:category AND t.expression=:raw AND NOT t.marked
 AND p.position=0 AND p.line=:line AND p.token=:start AND p.spelling=:raw AND p.alignment IS NULL
 AND h.scope='whole' AND h.route=:match AND f.kind='form' AND f.entry_id=:entry_id
 AND w.alignment IS NULL AND a.node=:node AND a.entry_id=f.entry_id
 AND NOT EXISTS (SELECT 1 FROM alignment l WHERE l.source=t.source AND l.line=p.line)
"""


def medium(label):
    seal = re.search(r'\bseal (\d+)', label)
    return label.startswith('env '), seal and seal[1]


def section(media, ordinal):
    for _, group in groupby(range(len(media)), media.__getitem__):
        block = list(group)
        if ordinal in block:
            return block
    raise ValueError(f'No section contains line {ordinal}')


def check(row, db, raw):
    ref = row['ref']
    match = {'spelling': 'dictionary', 'ambiguous': 'ambiguous'}[row['method']]
    ((_, witness),) = db.execute(BINDING, dict(row, project=PROJECT, match=match))
    require(hashlib.sha256(witness.encode()).hexdigest() == row['original'], ref)
    require(hashlib.sha256(raw).hexdigest() == row['document_sha256'], ref)
    document = json.loads(raw)
    require((document['project'], document['textid']) == (PROJECT, row['source']), ref)
    local, layout = _layout(witness)
    text = parse_text(document)
    remote = text.lines
    i = next(i for i, line in enumerate(local) if line.number == int(row['line']))
    j, col = int(row['line_no']), int(row['position'])
    require(
        (int(row['start']), int(row['end'])) == (col, col + 1) and local[i].tokens[col] == row['raw'],
        ref,
    )
    word = remote[j].words[col]
    (a,) = word.analyses
    require(
        (word.ref, word.form, word.frag, remote[j].label, a.id)
        == (ref, row['form'], row['frag'], row['label'], row['node']),
        ref,
    )
    require(all(row[k] == getattr(a, k) for k in ('cf', 'gw', 'pos', 'epos', 'base', 'morph')), ref)
    require(row['norm'] == (a.norm0 or a.raw['f'].get('norm', '')) and not list(flags(a.raw)), ref)
    require(not any(a.id in c.member_ids for c in text.compounds), ref)
    left = section([s[:2] for s in layout], i)
    right = section([medium(line.label) for line in remote], j)
    require(left.index(i) == right.index(j), ref)
    require(row['local_section'] == ','.join(str(local[k].number) for k in left), ref)
    require(row['external_section'] == ','.join(remote[k].ref for k in right), ref)
    source = [tuple(map(technical, line.tokens)) for line in local]
    target = [tuple(technical(w.frag or w.form) for w in line.words) for line in remote]
    block = [source[k] for k in left]
    require(
        block
        == [target[k] for k in right]
        == [tuple(technical(w.form) for w in remote[k].words) for k in right],
        ref,
    )
    for seq in (source, target):
        require(sum(seq[k : k + len(block)] == block for k in range(len(seq))) == 1, ref)
    require(all(line and not any(editorial(line)) and all(map(readable, line)) for line in block), ref)
    env, seal, _ = layout[i]
    other_env, other_seal = medium(remote[j].label)
    labels = all(local[line].label == remote[r].n for line, r in zip(left, right, strict=True))
    if row['route'] == 'unlabelled_seal':
        require(seal and labels and len(remote) == len(block) >= 2 and len(set(block)) > 1, ref)
        require(all(line.n == str(k + 1) for k, line in enumerate(remote)), ref)
        require(
            not any(
                d.get('ref') or d.get('label') or d.get('subtype')
                for d in _nodes(document)
                if d.get('type') in ('object', 'surface', 'column')
            ),
            ref,
        )
        return
    require(seal == other_seal, ref)
    for line, r in zip(left, right, strict=True):
        face = (
            f'seal {seal}'
            if seal
            else {'@obverse': 'o', '@reverse': 'r', '@surface a': 'a'}[layout[line][2]]
        )
        require(remote[r].label.removeprefix('env ').startswith(face + ' '), ref)
    if env == other_env:
        require(
            row['route'] == 'same_medium'
            and labels
            and (len(block) > 1 or len(local) == len(remote) == 1),
            ref,
        )
    else:
        require(row['route'] == 'medium_disagreement' and len(block) >= 2, ref)


def audit(table, lexical, archive):
    require(checksum(archive) == ARCHIVES['epsd2-admin-ur3.zip'], 'wrong Ur III archive')
    seen, counts = set(), Counter()
    with (
        closing(read_only(lexical)) as db,
        ZipFile(archive) as data,
        table.open(encoding='utf-8') as stream,
    ):
        for row in csv.DictReader(stream, delimiter='\t'):
            require(row['ref'] not in seen, row['ref'])
            seen.add(row['ref'])
            check(row, db, data.read(f'{PROJECT}/corpusjson/{row["source"]}.json'))
            counts[row['route']] += 1
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--table', type=Path, default=Path(__file__).parents[1] / 'sections.tsv')
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    parser.add_argument('--archive', type=Path, default=Path('resources/epsd2-admin-ur3.zip'))
    args = parser.parse_args()
    print(dict(audit(args.table, args.lexical, args.archive)))
