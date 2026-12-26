"""Audit supported occurrences against the source bytes and the original ePSD2 exports.

Read CDL directly, without the vocabulary importer's parser or alignment code.
Reuse the shared tokenization and transliteration conventions. Concordance is
a transmission check, not an estimate of correctness of the ancient reading.
"""

import argparse
import base64
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from itertools import groupby
from pathlib import Path
from zipfile import ZipFile

from girsu import Graph
from lexical.align import key
from lexical.fields import lines
from lexical.snapshot import checksum

# Expand each PSU into its ordered members, keeping the whole phrase too.
# LEFT JOIN so a missing reading, alignment or component fails the audit.
READINGS = """
SELECT o.id, o.source, o.category, o.method, o.line, o.start, o.end, o.raw,
       o.normalized, r.part, a.source AS origin, a.kind, a.node, a.inst,
       a.cf, a.gw, a.pos, a.epos, a.sense, a.norm, c.position, m.node AS member,
       w.ref, w.form, w.line_ref, w.line_no, w.position AS col, l.line AS physical,
       l.start AS lo, l.end AS hi, l.match
FROM occurrence o LEFT JOIN reading r ON r.occurrence=o.id
LEFT JOIN lex.analysis a ON a.id=r.analysis
LEFT JOIN lex.constituent c ON c.compound=a.id
LEFT JOIN lex.analysis m ON m.id=coalesce(c.member,a.id)
LEFT JOIN lex.word w ON w.id=m.word
LEFT JOIN lex.alignment l ON l.id=w.alignment
WHERE o.status='supported'
ORDER BY o.source, o.id, r.part, r.analysis, c.position
"""


def require(test, label):
    if not test:
        raise ValueError(label)


def originals(db):
    """Match the version actually cited by the record, not another CDLI copy."""
    bound = {
        sid: (version, sha)
        for sid, version, sha in db.execute('SELECT source, version, original FROM lex.document')
    }
    current = {
        row['source_id']: (row['version_hash'], row['original_hash'])
        for row in Graph().rows('records')
        if row['current']
    }
    require(bound == current, 'stale document bindings')
    for row in Graph().rows('originals'):
        sid = row['source_id']
        if sid in current and current[sid][1] == row['sha256']:
            raw = base64.b64decode(row['original_bytes_b64'], validate=True)
            require(hashlib.sha256(raw).hexdigest() == row['sha256'], f'Bad original {sid}')
            yield sid, raw.decode()


def cdl(raw, sid, project):
    """Index raw line boundaries, unique written words, lemmata and links."""
    lemmas, phrases, external = {}, {}, []

    # In this corpus line-start and lemma objects are ordered leaves of CDL.
    def visit(node):
        if node.get('type') == 'line-start':
            external.append((node['ref'], {}))
        elif node.get('node') == 'l':
            words = external[-1][1]
            words.setdefault(node['ref'], node['f']['form'])
            lemmas[node['id']] = node
        elif node.get('xlink_role') == 'psu':
            phrases[node['id']] = node
        return node

    doc = json.loads(raw, object_hook=visit)
    require((doc['textid'], doc['project']) == (sid, project), 'wrong CDL document')
    return lemmas, phrases, [(ref, list(words.items())) for ref, words in external]


def inspect(row, lemmas, phrases, external):
    """Trace one name or component to an actual ORACC word or phrase link."""
    require(row['source'] == row['origin'], 'cross-document or missing reading')
    node = lemmas[row['member']]
    if row['kind'] == 'word':
        f = node['f']
        require(row['node'] == node['id'], 'wrong lemma')
        require(
            all(row[k] == f.get(k, '') for k in ('cf', 'gw', 'pos', 'epos', 'sense')),
            'lemma fields differ',
        )
        require(row['norm'] == (f.get('norm0') or f.get('norm', '')), 'norm differs')
    else:
        require(row['kind'] == 'psu', 'unsupported analysis kind')
        phrase = phrases[row['node']]
        title = f"{row['cf']}[{row['gw']}//{row['sense']}]{row['pos']}'{row['epos']}"
        require(phrase['xlink_title'] == row['inst'] == title, 'phrase title differs')
        link = phrase['links'][row['position']]
        require(link['xlink_href'] == '#' + node['id'], 'wrong phrase member')
    require(row['ref'] == node['ref'], 'word reference differs')
    line_ref, words = external[row['line_no']]
    require(
        line_ref == row['line_ref'] and words[row['col']] == (row['ref'], row['form']),
        'wrong word or position',
    )
    require(
        row['match'] in ('exact', 'segmented')
        and row['physical'] == row['line']
        and row['start'] <= row['lo'] < row['hi'] <= row['end'],
        'unbound span',
    )


def sequence(words):
    return '-'.join(map(key, words))


def ordinal(lines, line, start, end):
    """Occurrence number and frequency of this complete spelling within one edition."""
    wanted = tuple(map(key, lines[line][start:end]))
    matches = [
        (i, j)
        for i, words in enumerate(lines)
        for j in range(len(words) - len(wanted) + 1)
        if tuple(map(key, words[j : j + len(wanted)])) == wanted
    ]
    return matches.index((line, start)) + 1, len(matches)


def check(rows, witness, external, lemmas, phrases):
    first = rows[0]
    line, lo, hi = first['line'], first['start'], first['end']
    i, local = witness[line]
    require(
        0 <= lo < hi <= len(local) and first['raw'].split() == list(local[lo:hi]),
        'literal differs from witness',
    )
    for row in rows:
        inspect(row, lemmas, phrases, external)
    whole = {r['cf'] for r in rows if r['part'] == 0}
    if whole:
        require(whole == {first['normalized']}, 'whole citation form differs')
    else:
        label = ' '.join(r['cf'] for r in rows if r['kind'] == 'word')
        require(
            first['category'] == 'institution' and first['normalized'] == label,
            'component sequence differs',
        )
    for node in {r['node'] for r in rows if r['kind'] == 'psu'}:
        seen = {r['position'] for r in rows if r['node'] == node}
        require(seen == set(range(len(phrases[node]['links']))), 'missing phrase member')
    covered = {k for r in rows for k in range(r['lo'], r['hi'])}
    require(covered == set(range(lo, hi)), 'partial local coverage')
    j = first['line_no']
    cols = {r['col'] for r in rows}
    require(
        all(r['line_no'] == j for r in rows) and len(cols) == max(cols) - min(cols) + 1,
        'noncontiguous external words',
    )
    forms = [external[j][1][k][1] for k in sorted(cols)]
    require(sequence(local[lo:hi]) == sequence(forms), 'external spelling differs')
    return i, j


def inventory(db):
    """Count from the annotation side, once per external analysis in the current view."""
    return [
        dict(row)
        for row in db.execute("""
        WITH classified AS (
          SELECT a.id, a.pos,
            CASE WHEN a.kind='psu' THEN 'phrase' WHEN l.id IS NULL THEN 'unaligned'
                 WHEN l.match!='exact' THEN l.match WHEN l.marked THEN 'marked'
                 ELSE 'exact' END AS alignment_type,
            max(CASE WHEN o.status='supported' AND r.part=0 THEN 3
                     WHEN o.status='supported' THEN 2
                     WHEN o.id IS NOT NULL THEN 1 ELSE 0 END) AS use_level
          FROM lex.analysis a LEFT JOIN lex.word w ON a.word=w.id
          LEFT JOIN lex.alignment l ON l.id=w.alignment
          LEFT JOIN reading r ON r.analysis=a.id
          LEFT JOIN occurrence o ON o.id=r.occurrence AND o.layer!='canonical'
          WHERE a.kind IN ('word','psu')
            AND a.pos IN ('PN','RN','GN','AN','FN','SN','WN','TN','DN','QN')
          GROUP BY a.id)
        SELECT alignment_type, pos, count(*) total,
            sum(use_level=3) supported_whole, sum(use_level=2) supported_component,
            sum(use_level=1) open, sum(use_level=0) outside
        FROM classified GROUP BY 1,2 ORDER BY 1,2""")
    ]


def audit(db, archives, examples=False):
    totals, samples = defaultdict(Counter), {}
    repeats, differences = defaultdict(Counter), []
    texts = dict(originals(db))
    projects = dict(db.execute("SELECT source, json_extract(oracc,'$.project') FROM lex.document"))
    project_counts = Counter()
    for sid, group in groupby(db.execute(READINGS), lambda r: r['source']):
        project = projects[sid]
        raw = archives[project].read(f'{project}/corpusjson/{sid}.json')
        lemmas, phrases, external = cdl(raw, sid, project)
        numbered = [ln for ln in lines(texts[sid]) if ln.label and ln.tokens]
        witness = {ln.number: (i, ln.tokens) for i, ln in enumerate(numbered)}
        left = [ln.tokens for ln in numbered]
        right = [[form for ref, form in words] for _, words in external]
        for ident, readings in groupby(group, lambda r: r['id']):
            rows = list(readings)
            try:
                i, j = check(rows, witness, external, lemmas, phrases)
            except (TypeError, KeyError, ValueError, IndexError) as exc:
                raise ValueError(f'{sid} occurrence {ident}: {exc}') from exc
            r = rows[0]
            category = r['category'] + '/' + r['method']
            # A full-line comparison and comparison of adjacent numbered lines
            # are separate diagnostics. Do not equate edited context with error.
            match = sequence(left[i]) == sequence(right[j])
            nearby = any(
                0 <= i + d < len(left)
                and 0 <= j + d < len(right)
                and sequence(left[i + d]) == sequence(right[j + d])
                for d in (-1, 1)
            )
            group_name = ('line' if match else 'edited') + ('+neighbor' if nearby else '')
            totals[category][group_name] += 1
            project_counts[project] += 1
            if not match and not nearby:
                # With no matching full line nearby, independently check the
                # order of repeated spellings in each edition. Never use a
                # spelling count to reassign an occurrence.
                local = ordinal(left, i, r['start'], r['end'])
                cols = [row['col'] for row in rows]
                other = ordinal(right, j, min(cols), max(cols) + 1)
                if local[1] != other[1]:
                    result = 'different_count'
                elif local[0] != other[0]:
                    result = 'different_order'
                else:
                    result = 'unique' if local[1] == 1 else 'same_order'
                repeats[category][result] += 1
                if examples and local != other:
                    differences.append(
                        dict(
                            source=sid,
                            line=r['line'],
                            start=r['start'],
                            ref=r['ref'],
                            category=category,
                            witness=local,
                            oracc=other,
                        )
                    )
            if examples:
                rank = hashlib.sha256(f'{sid}|{r["line"]}|{r["start"]}|{category}'.encode()).digest()
                bucket = category, group_name
                if bucket not in samples or samples[bucket][0] > rank:
                    samples[bucket] = (
                        rank,
                        dict(
                            source=sid,
                            line=r['line'],
                            start=r['start'],
                            raw=r['raw'],
                            normalized=r['normalized'],
                            category=category,
                            context=group_name,
                            nodes=list(dict.fromkeys(x['node'] for x in rows)),
                            local=left[max(0, i - 1) : i + 2],
                            external=right[max(0, j - 1) : j + 2],
                        ),
                    )
    require(totals, 'no supported readings')
    result = dict(
        checked=sum(sum(c.values()) for c in totals.values()),
        by_method=totals,
        projects=project_counts,
        edited_without_neighbor=repeats,
        annotations=inventory(db),
    )
    if examples:
        result['examples'] = [samples[k][1] for k in sorted(samples)]
        result['order_differences'] = differences
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    parser.add_argument('--resources', type=Path, default=Path('oracc'))
    parser.add_argument('--examples', action='store_true', help='also draw contextual samples')
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('ATTACH DATABASE ? AS lex', (args.lexical.resolve().as_uri() + '?mode=ro',))
        db.row_factory = sqlite3.Row
        meta = db.execute("SELECT value FROM lex.metadata WHERE name='binding'").fetchone()[0]
        with ExitStack() as stack:
            archives = {}
            for name, digest in json.loads(meta)['archives'].items():
                if name.startswith('epsd2-admin-'):
                    path = args.resources / name
                    require(checksum(path) == digest, f'wrong ORACC archive {name}')
                    project = path.stem.replace('-', '/')
                    archives[project] = stack.enter_context(ZipFile(path))
            print(json.dumps(audit(db, archives, args.examples), sort_keys=True, ensure_ascii=False))


if __name__ == '__main__':
    main()
