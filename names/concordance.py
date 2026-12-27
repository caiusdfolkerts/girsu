"""Write a separate CC BY-SA 4.0 spelling concordance to Veldhuis's Ur III lists.

The list rows are comparisons, never analyses of a particular Girsu passage.
"""

import argparse
import csv
import gzip
import io
import json
import os
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

from lexical.align import key, readable, technical
from lexical.build import ROOT
from lexical.snapshot import checksum

REVISION = '6c297e34a6de8c123c873ae6072f272d35603b6b'
BASE = f'https://github.com/niekveldhuis/UrIII-names/blob/{REVISION}/'
SOURCES = {
    'automatic': (
        'output/UrIII-Names.csv',
        '9a18f3bbe7650399a63212932ca0717d263a8a36e2291a8fa50c01aef20c0b8e',
    ),
    'drehem': (
        'edited/Ur 03 PD PNs.atf',
        'be60530108415bfa1b75dd996b3c281c770646c9d8d3688020021a25d993a782',
    ),
    'initial_a': (
        'edited/Ur 03 PNs beginning A.atf',
        '19bc09c68fdd99442a9b74712f96d76c99ffa21709ecbc85a5ddd16699718c3a',
    ),
}
FIELDS = (
    'technical',
    'changes',
    'source',
    'line',
    'number',
    'writing',
    'raw_label',
    'citation',
    'pos',
    'notes',
    'key_rows',
    'key_labels',
    'url',
    'license',
)

# Read capitals before technical() turns e.g. Š into the two letters SZ.
# Preserve uppercase signs such as UR, DUN and KA, including after {d}.
INITIAL = re.compile(r'(^|\{d\})([A-ZŠṢṬḪŊ])(?![A-ZŠṢṬḪŊ])')


def publication_rows(path, edited):
    """Keep the original file line, printed number, writing, label and notes."""
    quoting = csv.QUOTE_NONE if edited else csv.QUOTE_MINIMAL
    with path.open(encoding='utf-8-sig', newline='') as stream:
        lines = csv.reader(stream, delimiter='\t', quoting=quoting)
        header = next((r for r in lines if r and not r[0].startswith(('&', '#'))), ())
        if 'Transliteration' not in header:
            raise ValueError(f'Unexpected header in {path}')
        for row in lines:
            if not row or row[0].startswith('$'):
                continue
            number, form, *fields = row
            label, *notes = [field for field in fields if field]
            yield lines.line_num, number, form, label, notes


def edited_form(form):
    """The six BDTNS ASCII replacements in the Veldhuis notebook."""
    for old, new in (('c', 'š'), ('C', 'Š'), ('ty', 'ṭ'), ('TY', 'Ṭ'), ('sy', 'ṣ'), ('SY', 'Ṣ')):
        form = form.replace(old, new)
    return form


def spellings(form, edited):
    """Keep the supplied capitals as one option and record each permitted change."""
    word = edited_form(form) if edited else form
    options = {word: ['bdtns'] if word != form else []}
    for m in INITIAL.finditer(word):
        i = m.start(2)
        change = 'after_d' if i else 'initial'
        for value, steps in list(options.items()):
            options[value[:i] + value[i].lower() + value[i + 1 :]] = [*steps, change]
    for value, steps in options.items():
        k = technical(value)
        if value != k:
            steps.append('technical')
        yield k, '+'.join(steps) or 'literal'


def matches(source, path, wanted):
    filename, digest = SOURCES[source]
    if checksum(path) != digest:
        raise ValueError(f'Expected {filename} from revision {REVISION}')
    edited = source != 'automatic'
    for line, number, form, label, notes in publication_rows(path, edited):
        ignored = source == 'initial_a' and int(number) <= 28
        if ignored:
            notes.insert(0, '$ (ll. 0-28 temporarily ignored)')
        parsed = re.fullmatch(r'(.+?)\[\]([A-Z]+)(?:\s+(.+))?', label.strip())
        cf, pos = '', ''
        if parsed and not ignored:
            cf, pos, inline = parsed.groups()
            if inline:
                notes.insert(0, inline)
        for k, changes in spellings(form, edited):
            if k in wanted:
                yield dict(
                    technical=k,
                    changes=changes,
                    source=source,
                    line=line,
                    number=number,
                    writing=form,
                    raw_label=label,
                    citation=cf,
                    pos=pos,
                    notes=' | '.join(notes),
                    url=f'{BASE}{quote(filename)}#L{line}',
                    license='https://creativecommons.org/licenses/by-sa/4.0/',
                )


def collect(db, paths):
    # Consider the union of views. The overlap statistic uses only default
    # supported personal mentions, including bases, whose display has a dot.
    wanted = set()
    dotted = Counter()
    for raw, n in db.execute("""
        SELECT raw, sum(CASE WHEN category='person' AND layer!='canonical' AND target IS NOT NULL
            AND status='supported' AND instr(normalized,'.')>0 THEN 1 ELSE 0 END)
        FROM occurrence WHERE marked=0 AND raw IS NOT NULL GROUP BY raw"""):
        k = technical(raw)
        if readable(raw) and key(raw) == k:
            wanted.add(k)
            if n:
                dotted[k] += n

    groups = defaultdict(list)
    for source in SOURCES:
        for row in matches(source, paths[source], wanted):
            groups[row['technical']].append(row)
    stats = Counter(dotted_mentions=sum(dotted.values()), keys=len(groups))
    records = []
    for k in sorted(groups):
        group = groups[k]
        labels = {r['raw_label'] for r in group}
        stats['dotted_shared'] += dotted[k]
        if len(labels) > 1:
            stats['dotted_several_labels'] += dotted[k]
        edited = [r for r in group if r['source'] != 'automatic']
        if edited:
            stats['dotted_edited'] += dotted[k]
        undotted = [r for r in group if r['pos'] in ('PN', 'RN') and '.' not in r['citation']]
        if undotted:
            stats['dotted_with_undotted_pn_or_rn'] += dotted[k]
            if any(r['source'] != 'automatic' for r in undotted):
                stats['dotted_with_undotted_edited_pn_or_rn'] += dotted[k]
        for row in group:
            stats[row['source']] += 1
            row.update(key_rows=len(group), key_labels=len(labels))
            records.append(row)
    return records, stats


def write(path, records):
    if path.is_symlink() or path.resolve().is_relative_to((ROOT / 'data').resolve()):
        raise ValueError('Choose a separate output outside the source data')
    if not path.name.endswith(('.tsv', '.tsv.gz')):
        raise ValueError('Choose a separate .tsv or .tsv.gz output')
    if path.exists():
        load(path)  # Replace only an existing concordance.
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=FIELDS, delimiter='\t', lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    data = text.getvalue().encode('utf-8')
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
    try:
        if path.name.endswith('.tsv.gz'):
            data = gzip.compress(data, mtime=0)
        pending.write_bytes(data)
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def load(path):
    """Read an optional comparison file without adding its rows to the index."""
    by_key = defaultdict(list)
    opener = gzip.open if Path(path).suffix == '.gz' else open
    with opener(path, 'rt', encoding='utf-8', newline='') as stream:
        table = csv.DictReader(stream, delimiter='\t')
        if tuple(table.fieldnames or ()) != FIELDS:
            raise ValueError(f'Unexpected publication concordance header in {path}')
        for row in table:
            if row['source'] not in SOURCES or not row['technical']:
                raise ValueError(f'Unknown source or empty writing in {path}')
            by_key[row['technical']].append(row)
    return dict(by_key)


def lookup(by_key, label, source):
    if by_key is None:
        raise ValueError('Specify --lists to search the separate publication concordance')
    if source is not None and source not in SOURCES:
        raise ValueError(f'Unknown list {source}')
    for writing, group in by_key.items():
        if any(
            (source is None or r['source'] == source)
            and (label is None or label in (r['raw_label'], r['writing'], r['citation']))
            for r in group
        ):
            yield writing


def main():
    from .query import Index

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    for source in SOURCES:
        parser.add_argument('--' + source.replace('_', '-'), type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with Index(args.db, args.lexical) as index:
        records, stats = collect(index.db, vars(args))
    write(args.output, records)
    print(json.dumps(stats, sort_keys=True))


if __name__ == '__main__':
    main()
