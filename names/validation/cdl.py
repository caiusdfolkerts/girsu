"""Audit supported occurrences against the source bytes and the original ePSD2 exports.

Read CDL directly, without the vocabulary importer's parser or alignment code.
Reuse the shared tokenization and transliteration conventions. Concordance is
a transmission check, not an estimate of correctness of the ancient reading.
"""

import argparse
import base64
import csv
import hashlib
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from itertools import groupby
from pathlib import Path
from zipfile import ZipFile

from girsu import Graph
from lexical.align import key, technical
from lexical.fields import lines
from lexical.snapshot import checksum

# Expand each PSU into its ordered members, keeping the whole phrase too.
# LEFT JOIN so a missing reading, alignment or component fails the audit.
READINGS = """
SELECT o.id, o.source, o.category, o.method, o.line, o.start, o.end, o.raw,
       o.status, coalesce(o.normalized,o.reported) normalized, r.part, a.source AS origin, a.kind, a.node, a.inst,
       a.cf, a.gw, a.pos, a.epos, a.sense, a.norm, a.base, a.morph, c.position, m.node AS member,
       b.witness, w.ref, w.form, w.line_ref, w.line_no, w.position AS col, l.line AS physical,
       l.start AS lo, l.end AS hi, l.match, variant.form AS alternate_form
FROM occurrence o LEFT JOIN reading r ON r.occurrence=o.id
LEFT JOIN lex.analysis a ON a.id=r.analysis
LEFT JOIN base_witness b ON b.analysis=a.id
LEFT JOIN lex.constituent c ON c.compound=a.id
LEFT JOIN lex.analysis m ON m.id=coalesce(c.member,a.id)
LEFT JOIN form_witness proof ON proof.occurrence=o.id AND proof.analysis=m.id
LEFT JOIN lex.analysis peer ON peer.id=proof.witness
LEFT JOIN lex.word variant ON variant.id=peer.word
LEFT JOIN lex.word w ON w.id=m.word
LEFT JOIN lex.alignment l ON l.id=w.alignment
WHERE o.status='supported' OR o.reported IS NOT NULL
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
    if row['status'] == 'supported':
        from names.authorities import marked

        require(not marked(node), 'missing sign-level editorial qualification')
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
        (
            row['match'] in ('exact', 'segmented')
            or (
                row['method'] == 'attested_variant'
                and row['match'] == 'conflict'
                and row['alternate_form']
            )
        )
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
    require(0 <= lo < hi <= len(local), 'bounds outside witness')
    if first['method'] in ('base', 'attested_base', 'base_description'):
        f = lemmas[first['node']]['f']
        require(len(rows) == hi - lo == 1 and first['match'] == 'exact', 'incomplete word')
        require(local[lo].startswith(first['raw'] + '-'), 'base not at cited prefix')
        if first['method'] != 'attested_base':
            require(technical(first['raw']) == technical(f['base']), 'wrong base')
        require(f['base'] == first['base'] and f['morph'] == first['morph'], 'base fields differ')
        require(
            f['morph'].startswith('~,') and first['norm'] == f['cf'] + f['morph'][1:],
            'inflection differs',
        )
    elif first['method'] in ('base_components', 'base_phrase'):
        parts = first['raw'].split()
        ordered = sorted((r for r in rows if r['kind'] == 'word'), key=lambda r: r['lo'])
        require(
            len(parts) == len(ordered) == hi - lo and len(parts) > 1, 'incomplete abbreviated phrase'
        )
        require(
            all(
                r['lo'] == lo + i and r['hi'] == lo + i + 1 and r['match'] == 'exact'
                for i, r in enumerate(ordered)
            ),
            'unaligned abbreviated phrase',
        )
        require(
            parts[:-1] == list(local[lo : hi - 1]) and local[hi - 1].startswith(parts[-1] + '-'),
            'wrong abbreviated phrase',
        )
        last = ordered[-1]
        f = lemmas[last['node']]['f']
        require(
            (last['witness'] or technical(parts[-1]) == technical(f['base']))
            and f['base'] == last['base']
            and f['morph'] == last['morph']
            and f['morph'].startswith('~,')
            and last['norm'] == f['cf'] + f['morph'][1:],
            'last base or inflection differs',
        )
    else:
        require(first['raw'].split() == list(local[lo:hi]), 'literal differs from witness')
    for row in rows:
        inspect(row, lemmas, phrases, external)
    whole = {r['cf'] for r in rows if r['part'] == 0}
    if whole:
        require(whole == {first['normalized']}, 'whole citation form differs')
    else:
        label = ' '.join(r['cf'] for r in rows if r['kind'] == 'word')
        require(
            first['category'] in ('institution', 'place')
            and first['method']
            in (
                'components',
                'segmented_components',
                'base_components',
                'attested_variant',
                'extra_house',
                'year_components',
            )
            and first['normalized'] == label,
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
    if first['method'] == 'attested_variant':
        changed = {(r['lo'], r['col'], r['alternate_form']) for r in rows if r['match'] == 'conflict'}
        require(len(changed) == 1 and len(forms) == hi - lo, 'more than one changed word')
        ((pos, col, alternate),) = changed
        require(
            pos == hi - 1
            and col == max(cols)
            and technical(forms[-1]) != technical(alternate)
            and technical(local[pos]) == technical(alternate),
            'incorrect variant witness',
        )
        forms[-1] = alternate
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


def check_bases(db, archives, projects):
    """For an alternate spelling verify its uninflected witness against raw CDL."""
    checked = 0
    by_source = {}
    for r in db.execute("""
        SELECT o.id, o.source, o.raw, a.base, a.entry_id, a.cf, a.pos, a.node,
               b.source AS donor, b.node AS other, b.entry_id AS entry, w.ref, w.form
        FROM occurrence o JOIN reading r ON r.occurrence=o.id
        JOIN lex.analysis a ON a.id=r.analysis LEFT JOIN base_witness x ON x.analysis=a.id
        LEFT JOIN lex.analysis b ON b.id=x.witness LEFT JOIN lex.word w ON w.id=b.word
        WHERE o.method='attested_base' OR (o.method IN ('base_phrase','base_components') AND r.part=o.end-o.start
           AND x.witness IS NOT NULL AND a.kind='word') ORDER BY b.source, o.id"""):
        sid = r['donor']
        require(sid and sid != r['source'] and r['entry'] == r['entry_id'], 'invalid base witness')
        if sid not in by_source:
            project, text_id = projects[sid]
            raw = archives[project].read(f'{project}/corpusjson/{text_id}.json')
            by_source = {sid: cdl(raw, text_id, project)[0]}
        node = by_source[sid][r['other']]
        f = node['f']
        require(node['ref'] == r['ref'] and f['form'] == r['form'], 'wrong base witness reference')
        require(technical(f['form']) == technical(r['raw'].split()[-1]), 'wrong attested writing')
        require(
            f['morph'] == '~'
            and (f.get('norm0') or f.get('norm')) == r['cf']
            and all(f[k] == r[k] for k in ('cf', 'base', 'pos')),
            'wrong citation or base',
        )
        checked += 1
    return checked


def check_variants(db, archives, projects, texts):
    """Recheck the complete corroborating passage as well as the changed word."""
    counts = Counter()
    for r in db.execute("""
        SELECT o.category,o.source,o.raw,o.normalized,a.node,a.entry_id,a.sense_id,
               b.source donor,b.node peer,b.entry_id peer_entry,b.sense_id peer_sense,
               e.line,e.start,e.end,e.normalized label,w.ref,w.form
        FROM occurrence o LEFT JOIN form_witness f ON f.occurrence=o.id
        LEFT JOIN occurrence e ON e.id=f.example LEFT JOIN lex.analysis a ON a.id=f.analysis
        LEFT JOIN lex.analysis b ON b.id=f.witness LEFT JOIN lex.word w ON w.id=b.word
        WHERE o.method='attested_variant' ORDER BY e.source,o.id"""):
        sid = r['donor']
        require(
            sid
            and sid != r['source']
            and r['normalized'] == r['label']
            and r['entry_id'] == r['peer_entry']
            and r['sense_id'] == r['peer_sense'],
            'wrong variant example',
        )
        local = next(ln.tokens for ln in lines(texts[sid]) if ln.number == r['line'])
        require(' '.join(local[r['start'] : r['end']]) == r['raw'], 'other spelling in witness')

        def word(source, node):
            project, text_id = projects[source]
            corpus = archives[project].read(f'{project}/corpusjson/{text_id}.json')
            return cdl(corpus, text_id, project)[0][node]

        a = word(r['source'], r['node'])['f']
        peer = word(sid, r['peer'])
        b = peer['f']
        require(
            peer['ref'] == r['ref'] and b['form'] == r['form'] and b['form'] != a['form'],
            'wrong variant example word',
        )
        require(
            all(a[k] == b[k] for k in ('cf', 'gw', 'sense', 'pos', 'epos', 'base', 'morph'))
            and (a.get('norm0') or a.get('norm')) == (b.get('norm0') or b.get('norm')),
            'different analyses of spelling variants',
        )
        counts[r['category']] += 1
    return counts


def audit(db, archives, examples=False):
    totals, samples = defaultdict(Counter), {}
    qualified = Counter()
    repeats, differences = defaultdict(Counter), []
    texts = dict(originals(db))
    projects = {
        s: (p, t)
        for s, p, t in db.execute("""
        SELECT source, json_extract(oracc,'$.project'), json_extract(oracc,'$.textid')
        FROM lex.document WHERE oracc IS NOT NULL""")
    }
    project_counts = Counter()
    for sid, group in groupby(db.execute(READINGS), lambda r: r['source']):
        project, text_id = projects[sid]
        raw = archives[project].read(f'{project}/corpusjson/{text_id}.json')
        lemmas, phrases, external = cdl(raw, text_id, project)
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
            if r['status'] != 'supported':
                qualified[category] += 1
                continue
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
        spelling_witnesses=check_variants(db, archives, projects, texts),
        checked=sum(sum(c.values()) for c in totals.values()),
        by_method=totals,
        conditional_by_method=qualified,
        projects=project_counts,
        attested_bases=check_bases(db, archives, projects),
        edited_without_neighbor=repeats,
        annotations=inventory(db),
    )
    if examples:
        result['examples'] = [samples[k][1] for k in sorted(samples)]
        result['order_differences'] = differences
    return result


def method_counts(methods, traced, reviews):
    """Keep default coverage, source checks across both views and masked cases separate."""
    counts = defaultdict(Counter)
    for row in methods:
        group = row['category'], row['method']
        counts[group][row['origin'] + '_' + row['status']] += row['occurrences']
        counts[group]['reported'] += row['conditional']
    for name, contexts in traced.items():
        group = tuple(name.split('/'))
        counts[group]['traced_union'] = sum(contexts.values())
        counts[group]['line_agrees'] = contexts.get('line', 0) + contexts.get('line+neighbor', 0)
        counts[group]['neighbor_only'] = contexts.get('edited+neighbor', 0)
        counts[group]['neither'] = contexts.get('edited', 0)
    for label, result in reviews.items():
        if '/' in label:
            _, category, method = label.split('/')
            bucket = counts[category, method]
            bucket['reviewed'] += result['total']
            bucket['transcription_agrees'] += result['transcription']
            bucket['decision_agrees'] += result['decision']
    return counts


def write_methods(index, traced, stream):
    from names.report import report
    from names.validation.reviews import check

    methods = report(index.db)['methods']
    counts = method_counts(methods, traced, check(index)['agreement'])
    columns = [
        f'{origin}_{status}'
        for origin in ('mention', 'text')
        for status in ('supported', 'candidate', 'conflict', 'unresolved')
    ]
    columns += [
        'reported',
        'traced_union',
        'line_agrees',
        'neighbor_only',
        'neither',
        'reviewed',
        'transcription_agrees',
        'decision_agrees',
    ]
    writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
    writer.writerow(['category', 'method', *columns])
    for group, results in sorted(counts.items()):
        writer.writerow([*group, *(results[c] for c in columns)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    parser.add_argument('--resources', type=Path, default=Path('oracc'))
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--examples', action='store_true', help='also draw contextual samples')
    output.add_argument('--tsv', action='store_true', help='summarize coverage and checks by method')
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
            result = audit(db, archives, args.examples)
    if args.tsv:
        from names.query import Index

        with Index(args.db, args.lexical) as index:
            write_methods(index, result['by_method'], sys.stdout)
    else:
        print(json.dumps(result, sort_keys=True, ensure_ascii=False))


if __name__ == '__main__':
    main()
