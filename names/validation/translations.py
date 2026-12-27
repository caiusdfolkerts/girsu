"""Recheck curated comparisons against local source lines, ORACC references and optional CDLI pages."""

import argparse
import csv
import hashlib
import html
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

TABLE = Path(__file__).resolve().parents[1] / 'translations.tsv'


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def cdli_lines(path):
    """Match complete adjacent lines in the public HTML, ignoring markup and whitespace."""
    parts = re.split(r'<br\s*/?>', path.read_text(encoding='utf-8'), flags=re.I)
    lines = [' '.join(html.unescape(re.sub('<[^>]*>', '', s)).split()) for s in parts]
    return Counter(zip(lines[:-1], lines[1:], strict=True))


def occurrence(db, row):
    """Use a stable span and local owner, including a null owner for supplementary words."""
    hits = db.execute(
        """
        SELECT o.id FROM occurrence o LEFT JOIN lex.target t ON t.id=o.target
        WHERE o.source=:source AND o.line=:line AND o.start=:start AND o.end=:end
          AND o.raw=:raw AND o.category=:category AND o.layer!='canonical'
          AND t.owner IS nullif(:owner,'')""",
        row,
    ).fetchall()
    if len(hits) != 1:
        raise ValueError(f'{row["code"]}: expected one occurrence, found {len(hits)}')
    oid = hits[0][0]
    # Expand a phrase into its individual words and remove duplicate component links.
    refs = db.execute(
        """
        SELECT DISTINCT w.ref,w.line_no,w.position FROM reading r
        JOIN lex.analysis a ON a.id=r.analysis
        LEFT JOIN lex.constituent c ON c.compound=a.id AND a.kind='psu'
        LEFT JOIN lex.analysis m ON m.id=c.member
        JOIN lex.word w ON w.id=coalesce(a.word,m.word)
        WHERE r.occurrence=? ORDER BY w.line_no,w.position""",
        (oid,),
    )
    if [r[0] for r in refs] != row['refs'].split():
        raise ValueError(f'{row["code"]}: ORACC word references differ')
    return oid


def verify(db, table=TABLE, pages=None):
    counts = Counter()
    seen = set()
    last_source = None
    with table.open(encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f, delimiter='\t'):
            source = row['source']
            if source != last_source:
                (witness,) = db.execute(
                    'SELECT witness FROM lex.document WHERE source=?', (source,)
                ).fetchone()
                lines = witness.splitlines()
                if pages:
                    published = cdli_lines(pages / (source[1:] + '.html'))
                last_source = source
            i = int(row['line'])
            written, translation = lines[i - 1 : i + 1]
            if not (
                translation.startswith(('#tr.en:', '#tr.de:'))
                and digest(written) == row['line_sha256']
                and digest(translation) == row['translation_sha256']
            ):
                raise ValueError(f'{row["code"]}: local evidence changed')
            if pages:
                pair = (' '.join(written.split()), ' '.join(translation[4:].split()))
                if published[pair] != 1:
                    raise ValueError(f'{row["code"]}: CDLI line pair not unique or changed')
            if row['reader_label'] not in translation and not (
                row['reader_label'] == 'Kubātum'
                and row['citation'].startswith('Weiershäuser, ')
                and source in ('P107136', 'P115808')
            ):
                raise ValueError(f'{row["code"]}: label differs from translation')
            oid = occurrence(db, row)
            if oid in seen:
                raise ValueError(f'{row["code"]}: duplicate control')
            seen.add(oid)
            counts[row['assessment']] += 1
    return counts


def published(db, table=TABLE):
    """Recheck the linked sources, spelling comparisons and restricted control set.

    An article is a different rendering of the same anchor. Its printed
    label must be reviewed at the cited page, not copied from the translation.
    """

    def by_code(path):
        with path.open(encoding='utf-8', newline='') as stream:
            data = list(csv.DictReader(stream, delimiter='\t'))
        result = {r['code']: r for r in data}
        if len(result) != len(data):
            raise ValueError(f'{path.name}: duplicate code')
        return result

    texts = by_code(table)
    articles = by_code(table.with_name('published-readings.tsv'))
    for code, row in articles.items():
        original = texts[code.replace('article:', 'translation:', 1)]
        changed = {k for k in row if row[k] != original[k]}
        if changed != {'code', 'citation', 'url', 'reader_label', 'note'}:
            raise ValueError(f'{code}: article anchor differs from translation')
    expected = set()
    for code, row in (texts | articles).items():
        expected.add((occurrence(db, row), code, row['reader_label'] or None))
    actual = set(
        db.execute("""SELECT occurrence,code,reader_label FROM bibliography
                            WHERE code LIKE 'article:%' OR code LIKE 'translation:%'""")
    )
    if expected != actual:
        raise ValueError(f'{len(expected ^ actual)} different publication labels or addresses')

    restricted = set((Path(__file__).with_name('translation-parallels.txt')).read_text().splitlines())
    eligible = {
        code
        for code, r in (texts | articles).items()
        if r['category'] == 'person' and r['assessment'] == 'alternate' and r['reader_label']
    }
    if not restricted <= eligible:
        raise ValueError('Missing control label')
    rows = db.execute("""
        SELECT p.occurrence,p.code,p.example,o.layer,
               s.layer='both' AND o.raw=s.raw AND o.source!=s.source
               AND o.status='supported' AND s.status='supported'
               AND o.method='exact' AND s.method='exact' AND instr(a.cf,'.')>0 AND a.pos='PN'
               AND (a.cf,a.pos,a.entry_id,a.sense_id,a.form_id,a.base,a.morph,a.norm,w.form)
                 = (z.cf,z.pos,z.entry_id,z.sense_id,z.form_id,z.base,z.morph,z.norm,v.form)
               AND min(length(a.entry_id),length(a.sense_id),length(a.form_id),
                       length(a.base),length(a.morph),length(a.norm),length(w.form))>0 AS agrees
        FROM parallel p JOIN occurrence o ON o.id=p.occurrence JOIN occurrence s ON s.id=p.example
        JOIN reading r ON r.occurrence=o.id AND r.part=0 JOIN lex.analysis a ON a.id=r.analysis
        JOIN lex.word w ON w.id=a.word JOIN reading t ON t.occurrence=s.id AND t.part=0
        JOIN lex.analysis z ON z.id=t.analysis JOIN lex.word v ON v.id=z.word""")
    checked = 0
    all_mentions, controls = set(), set()
    for oid, code, example, layer, agrees in rows:
        if code not in eligible or not agrees:
            raise ValueError(f'{oid}: invalid parallel {example} ({code})')
        checked += 1
        if layer != 'canonical':
            all_mentions.add(oid)
            if code in restricted:
                controls.add(oid)
    if checked != db.execute('SELECT count(*) FROM parallel').fetchone()[0]:
        raise ValueError('Missing or duplicated evidence for a parallel')
    return dict(
        translations=len(texts),
        articles=len(articles),
        documents=len({r['source'] for r in texts.values()}),
        parallels=checked,
        default_mentions=len(all_mentions),
        restricted_labels=len(restricted),
        restricted_mentions=len(controls),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--lexical', type=Path, required=True)
    parser.add_argument('--table', type=Path, default=TABLE)
    parser.add_argument(
        '--published', action='store_true', help='also verify the built citations and comparisons'
    )
    parser.add_argument(
        '--pages', type=Path, help='Optional directory with CDLI files such as 111240.html'
    )
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('ATTACH ? AS lex', (args.lexical.resolve().as_uri() + '?mode=ro',))
        counts = verify(db, args.table, args.pages)
        result = dict(checked=sum(counts.values()), assessments=counts)
        if args.published:
            result.update(published(db, args.table))
        print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
