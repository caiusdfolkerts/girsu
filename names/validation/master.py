"""Check ePSD2 master name forms against the Ur III glossary at the same word.

The two releases share annotations. Agreement checks the dictionary link,
not the correctness of a reading or the identity of a person or place.
"""

import argparse
import json
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from lexical.build import ROOT, check_binding, read_only
from lexical.oracc import PROJECT
from names import build
from names.authorities import attestations
from names.resolve import CATEGORY


def compare(db, resources, examples=False, names=None):
    by_ref, ambiguous = {}, {}
    for namespace in ('epsd2', 'qpn'):
        by_ref[namespace], spellings = attestations(db, resources, namespace)
        ambiguous[namespace] = {f: names for f, names in spellings.items() if len(names) > 1}
    result = summarize(by_ref['epsd2'], by_ref['qpn'], ambiguous, examples)
    if names:
        with closing(read_only(names)) as index:
            result['database'] = verify(db, index, by_ref, examples)
    return result


def check_rows(label, expected, actual):
    if expected != actual:
        missing, extra = expected - actual, actual - expected
        raise ValueError(
            f'{label}: {len(missing)} missing {sorted(missing)[:1]}, '
            f'{len(extra)} unexpected {sorted(extra)[:1]}'
        )


def glossary_ids(db, namespace):
    """Reconstruct qualified IDs from the original entries, independent of master_link."""
    ids = {}
    for pos, raw in db.execute('SELECT pos,raw_json FROM lex_entry WHERE namespace=?', (namespace,)):
        if pos not in CATEGORY and pos != 'TN':
            continue
        entry = json.loads(raw)
        if namespace == 'epsd2' and not entry.get('oid'):
            continue
        for form in entry['forms']:
            key = entry['headword'], form['n']
            if key in ids:
                raise ValueError(f'Ambiguous {namespace} form ID for {key}')
            ids[key] = (f'{namespace}:{entry["id"]}', f'{namespace}:{form["id"]}')
    rows = db.execute(
        """
        SELECT e.headword,f.form,e.entry_id,f.form_id FROM lex_entry e JOIN lex_form f USING(entry_id)
        WHERE e.namespace=? AND (e.namespace='qpn' OR e.oid=e.source_id)""",
        (namespace,),
    )
    expected = {(*key, *identifiers) for key, identifiers in ids.items()}
    actual = {row for row in rows if row[:2] in ids}
    check_rows(namespace, expected, actual)
    return ids


def verify(db, index, by_ref, examples):
    """Check both complete sidecar tables, including missing and unexpected rows."""
    meta = build.metadata(index)
    if meta['binding']['lexical'] != build.binding(check_binding(db, ROOT))['lexical']:
        raise ValueError('The names database uses a different lexical index')
    local, master = (glossary_ids(db, namespace) for namespace in ('qpn', 'epsd2'))
    shared = local.keys() & master.keys()
    pairs = defaultdict(set)
    for key in shared:
        pairs[local[key][0], master[key][0]].add(key[1])
    links = {(entry, peer, min(forms)) for (entry, peer), forms in pairs.items()}
    check_rows('master_link', links, set(index.execute('SELECT entry_id,peer,shared FROM master_link')))

    refs = {
        ref: next(iter(values))
        for ref, values in by_ref['epsd2'].items()
        if len(values) == 1 and values == by_ref['qpn'].get(ref)
    }
    words, found, differing = set(), set(), []
    # A word's display form may differ from both glossaries. Verify the form
    # IDs through the shared spelling and report such differences separately.
    rows = db.execute(
        """
        SELECT a.id,w.ref,w.form,a.entry_id,a.form_id,a.cf||'['||a.gw||']'||a.pos,f.form
        FROM analysis a JOIN word w ON w.id=a.word AND w.source=a.source
        JOIN document d ON d.source=a.source JOIN lex_form f ON f.form_id=a.form_id
        WHERE a.kind='word' AND a.entry_id LIKE 'qpn:%' AND json_extract(d.oracc,'$.project')=?
        ORDER BY w.ref""",
        (PROJECT,),
    )
    for aid, ref, written, entry, form, headword, spelling in rows:
        key = headword, spelling
        if refs.get(ref) != key or local.get(key) != (entry, form):
            continue
        found.add(ref)
        words.add((aid, master[key][1]))
        if written != spelling:
            differing.append([ref, headword, written, spelling])
    check_rows('glossary references', set(refs), found)
    stored = set(index.execute('SELECT analysis,form_id FROM master_word'))
    check_rows('master_word', words if meta['master_instances'] else set(), stored)
    summary = {
        'master_link': len(links),
        'shared_forms': len(shared),
        'master_word': len(stored),
        'word_form_differences': len(differing),
    }
    if examples:
        summary['examples'] = differing[:10]
    return summary


def summarize(master, local, ambiguous, examples):
    counts = Counter(exact=0, master_only=0, multiple_readings=0, disagree=0)
    alternatives = {name: Counter() for name in ambiguous}
    classes, sample = Counter(), {}
    for ref, readings in sorted(master.items()):
        other = local.get(ref, set())
        if not other:
            outcome = 'master_only'
        elif len(readings) != 1 or len(other) != 1:
            outcome = 'multiple_readings'
        elif readings != other:
            outcome = 'disagree'
        else:
            outcome = 'exact'
            ((headword, spelling),) = readings
            pos = headword.rsplit(']', 1)[-1]
            classes[pos] += 1
            for name, spellings in ambiguous.items():
                if spelling in spellings:
                    alternatives[name][pos] += 1
                    key = f'{name}_{pos}'
                    if examples and key not in sample:
                        others = sorted(spellings[spelling] - {headword})
                        sample[key] = [ref, headword, spelling, others]
        counts[outcome] += 1
        if examples and outcome != 'exact':
            sample.setdefault(outcome, [ref, sorted(readings), sorted(other)])
    result = {
        'master': len(master),
        'qpn': len(local),
        'comparison': counts,
        'exact_by_class': classes,
        'exact_with_alternatives': alternatives,
    }
    if examples:
        result['examples'] = sample
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, help='Also verify the generated names database')
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    parser.add_argument('--resources', type=Path, required=True)
    parser.add_argument('--examples', action='store_true')
    args = parser.parse_args()
    with closing(read_only(args.lexical)) as db:
        print(
            json.dumps(compare(db, args.resources, args.examples, args.db), indent=2, ensure_ascii=False)
        )
