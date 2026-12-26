"""Recheck reviewed links and their displayed passages against the original inputs."""
import argparse
import csv
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

from draw import align, lines, source, window

HERE = Path(__file__).parent
DIGEST = '1648fbff6e071ed72f70d079331f7dd961fda9e3203c0b79ecffee6935e15f77'


def load(name):
    with (HERE/name).open(encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def check(args):
    sample = load('review.csv')
    blanks, deletions = load('blank-review.csv'), load('deletion-review.csv')
    if (len(sample) != 138 or len({r['source'] for r in sample}) != 138
            or len(blanks) != 22 or len(deletions) != 21):
        raise ValueError('Unexpected review size')
    by_id = defaultdict(list)
    for row in sample + blanks + deletions:
        by_id[row['source']].append(row)
    checked = {}
    for sid, witness, text in source(args, by_id):
        matches = {(a.line,a.start): a for a in align(witness, text)}
        local = lines(witness)
        lw = [(str(l.number) + '.' + l.label, l.tokens) for l in local]
        rw = [(k.label, [w.frag or w.form for w in k.words]) for k in text.lines]
        for r in by_id[sid]:
            a = matches[int(r['line']), int(r['start'])]
            ext = text.lines[a.external]
            i = next(i for i, line in enumerate(local) if line.number == a.line)
            fields = (a.end, ext.ref, a.first, a.stop, a.basis, a.match, int(a.marked),
                      ' '.join(word.form for word in ext.words[a.first:a.stop]),
                      ' '.join(local[i].tokens[a.start:a.end]))
            if tuple(map(str, fields)) != tuple(r[k] for k in (
                    'end', 'oracc_line', 'first', 'stop', 'basis', 'match', 'marked', 'form', 'witness')):
                raise ValueError(f"{sid} line {a.line} changed")
            checked[sid, r['line'], r['start']] = (
                window(lw, i, a.start, a.end), window(rw, a.external, a.first, a.stop))
    if len(checked) != len(sample) + len(blanks) + len(deletions):
        raise ValueError('Missing or duplicated review coordinates')
    digest = hashlib.sha256()
    for r in sample:
        for side in checked[r['source'], r['line'], r['start']]:
            digest.update((side + '\n').encode())
    if digest.hexdigest() != DIGEST:
        raise ValueError('Passages changed since review')
    print('Passage digest', digest.hexdigest())
    print('Sample', Counter(r['judgment'] for r in sample))
    print('Blanks', Counter(r['judgment'] for r in blanks))
    print('Deletions', Counter(r['judgment'] for r in deletions))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--archive', type=Path, required=True)
    check(parser.parse_args())
