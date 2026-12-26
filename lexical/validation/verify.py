"""Recheck reviewed links and their displayed passages against the original inputs."""
import argparse
import csv
import hashlib
from collections import Counter
from pathlib import Path

from draw import align, lines, source, window

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, default=Path('.'))
parser.add_argument('--archive', type=Path, required=True)
parser.add_argument('--review', type=Path, default=Path(__file__).with_name('review.csv'))
args = parser.parse_args()
with args.review.open(encoding='utf-8') as stream:
    rows = list(csv.DictReader(stream))
by_id = {r['source']: r for r in rows}
if len(rows) != 138 or len(by_id) != 138:
    raise ValueError('Expected 138 distinct sources')
checked = {}
for sid, witness, text in source(args, by_id):
    r = by_id[sid]
    matches = [a for a in align(witness, text) if (a.line, a.start) == (int(r['line']), int(r['start']))]
    if len(matches) != 1:
        raise ValueError(f'{sid} missing or ambiguous match')
    a = matches[0]
    ext = text.lines[a.external]
    local = lines(witness)
    i = next(i for i, l in enumerate(local) if l.number == a.line)
    fields = (a.end, ext.ref, a.first, a.stop, a.basis, a.match, int(a.marked),
              ' '.join(ext_word.form for ext_word in ext.words[a.first:a.stop]),
              ' '.join(local[i].tokens[a.start:a.end]))
    if tuple(map(str, fields)) != tuple(r[k] for k in (
            'end', 'oracc_line', 'first', 'stop', 'basis', 'match', 'marked', 'form', 'witness')):
        raise ValueError(f'{sid} changed')
    lw = [(str(l.number) + '.' + l.label, l.tokens) for l in local]
    rw = [(k.label, [w.frag or w.form for w in k.words]) for k in text.lines]
    checked[sid] = (window(lw, i, a.start, a.end), window(rw, a.external, a.first, a.stop))
digest = hashlib.sha256()
for sid in by_id:
    for side in checked[sid]:
        digest.update((side + '\n').encode())
if digest.hexdigest() != '815923c689cb0b07a9079524a58db4b35abf0e3480ed701f58c9d6f738e246d0':
    raise ValueError('Passages changed since review')
print('Passage digest', digest.hexdigest())
print(Counter(r['judgment'] for r in rows))
