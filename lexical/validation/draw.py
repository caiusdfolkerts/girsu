"""Redraw the occurrence review from Girsu and the ePSD2 admin/ur3 archive.

Judgments in review.csv are separate from the reproducible passage selection.
"""
import argparse
import base64
import csv
import hashlib
import sys
from collections import Counter, defaultdict
from pathlib import Path

from lexical import fields, oracc
from lexical.align import align, key

QUOTA = {
    'siki#-bi': 3, 'siki-gi': 3, 'siki mug': 3, 'sze-bi': 3, 'udu': 3, 'GAN2': 3,
    'displaced_repeat': 12, 'token_shift': 12, 'line_shift': 12,
    'changed_number': 12, 'bracketed': 12, 'edge': 12, 'segmented': 12,
    'copy': 12, 'marked': 12, 'parallel': 12,
}


def source(args, only=None):
    from girsu import Graph
    witnesses = {}
    for row in Graph(args.root).rows('originals'):
        sid = row['source_id']
        if only is not None and sid not in only:
            continue
        raw = base64.b64decode(row['original_bytes_b64'], validate=True)
        if hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError(f'Bad original for {sid}')
        witnesses[sid, row['sha256']] = raw
    with oracc.OraccArchive(args.archive) as archive:
        for row in Graph(args.root).rows('records'):
            sid = row['source_id']
            if not row['current'] or (only is not None and sid not in only):
                continue
            text = archive.text(sid)
            if text and text.lines:
                yield sid, witnesses[sid, row['original_hash']].decode(), text


def groups(a, local, external, i, reps):
    words = local.tokens
    form = ' '.join(words[a.start:a.end])
    s = key(form)
    if form == 'siki#-bi':
        yield form
    if s in ('siki-gi', 'sze-bi', 'udu', 'GAN2'):
        yield s
    if s == 'siki mug' or (s == 'mug' and a.start and key(words[a.start-1]) == 'siki'):
        yield 'siki mug'
    if a.basis == 'run' and reps > 1 and (i != a.external or local.label != external.n):
        yield 'displaced_repeat'
    if a.start != a.first:
        yield 'token_shift'
    if i != a.external:
        yield 'line_shift'
    if a.basis == 'renumbered' and local.label != external.n:
        yield 'changed_number'
    if a.basis in ('bracketed', 'edge'):
        yield a.basis
    if a.match == 'segmented':
        yield a.match
    if 'seal ' in external.label or external.label.startswith('env '):
        yield 'copy'
    if a.marked:
        yield 'marked'
    if a.basis == 'parallel' and a.match == 'exact' and not a.marked:
        yield 'parallel'


def lines(witness):
    return [l for l in fields.lines(witness) if l.label and l.tokens]


def draw(args):
    pool = defaultdict(dict)
    for sid, witness, text in source(args):
        local = lines(witness)
        idx = {l.number: i for i, l in enumerate(local)}
        sig = ['-'.join(map(key, l.tokens)) for l in local]
        reps = Counter(sig)
        for a in align(witness, text):
            if a.match not in ('exact', 'segmented'):
                continue
            i = idx[a.line]
            l, r = local[i], text.lines[a.external]
            for group in groups(a, l, r, i, reps[sig[i]]):
                seed = f'girsu-v1|{group}|{sid}|{a.line}|{a.start}'
                rank = hashlib.sha256(seed.encode()).digest()
                if sid not in pool[group] or rank < pool[group][sid][0]:
                    pool[group][sid] = (rank, a)
    used = {}
    for group, n in QUOTA.items():
        ranked = sorted((rank, sid, a) for sid, (rank, a) in pool[group].items() if sid not in used)
        print(group, len(pool[group]), len(ranked), file=sys.stderr)
        for _, sid, a in ranked[:n]:
            used[sid] = (group, a)
    return used


def window(rows, p, start, end):
    out = []
    for i in range(max(p-1, 0), min(p+2, len(rows))):
        label, words = rows[i]
        words = list(words)
        if i == p:
            words[start:end] = ['⟦' + ' '.join(words[start:end]) + '⟧']
        out.append(label + ' ' + ' '.join(words))
    return ' / '.join(out)


def write(args, selected):
    output = {}
    for sid, witness, text in source(args, selected):
        group, a = selected[sid]
        left = lines(witness)
        i = next(i for i, l in enumerate(left) if l.number == a.line)
        right = text.lines
        r = right[a.external]
        lw = [(str(l.number) + '.' + l.label, l.tokens) for l in left]
        rw = [(k.label, [w.frag or w.form for w in k.words]) for k in right]
        output[sid] = (group, sid, a.line, a.start, a.end, ' '.join(left[i].tokens[a.start:a.end]),
                       r.ref, a.first, a.stop, ' '.join(w.form for w in r.words[a.first:a.stop]),
                       a.basis, a.match, int(a.marked), window(lw, i, a.start, a.end),
                       window(rw, a.external, a.first, a.stop))
        if len(output) == len(selected):
            break
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('id group source line start end witness oracc_line first stop form basis match marked left right'.split())
    for k, sid in enumerate(selected, 1):
        writer.writerow((k, *output[sid]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--archive', type=Path, required=True)
    args = parser.parse_args()
    write(args, draw(args))
