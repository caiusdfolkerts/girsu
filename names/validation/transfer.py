"""Leave out the whole tablet when testing Ur III personal name spellings.

Compare archive entry IDs. A match measures agreement with an annotation,
including on marked passages. It cannot certify a reading or identify a person.
The dictionaries include the test texts and are used only to count collisions.
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from lexical.align import key, readable
from lexical.query import rows
from names.query import Index
from names.resolve import CLASSES

# Test every unambiguous whole-word alignment, including words the edition
# analyses as e.g. common nouns. Only supported exact mentions supply names.
REFERENCES = """
SELECT o.source, t.key, o.marked, o.method, o.status, a.entry_id, a.pos, a.cf, a.base, w.ref
FROM occurrence o JOIN target t ON t.id=o.target
JOIN hit h ON h.target=t.id JOIN analysis a ON a.id=h.analysis
LEFT JOIN word w ON a.word=w.id LEFT JOIN alignment l ON l.id=w.alignment
WHERE o.category='person' AND o.layer!='canonical' AND h.scope='whole' AND h.route='context'
GROUP BY o.id HAVING count(*)=1 AND a.kind='word' AND l.match='exact'
AND (a.entry_id GLOB 'qpn:*' OR a.entry_id GLOB 'sux:*')
"""

WORDS = """
SELECT l.local_text, a.entry_id, w.source
FROM analysis a JOIN word w ON a.word=w.id JOIN alignment l ON l.id=w.alignment
WHERE a.kind='word' AND l.match='exact' AND l.marked=0
AND (a.entry_id GLOB 'qpn:*' OR a.entry_id GLOB 'sux:*')
"""


def donor(r):
    return r['status'] == 'supported' and r['method'] == 'exact' and not r['marked']


def elsewhere(entries, source):
    """Count distinct other tablets per entry. Exclude all repetitions on this one."""
    return {e: n for e, sources in entries.items() if (n := len(sources) - (source in sources))}


def dictionaries(db, frequencies):
    forms = defaultdict(set)
    for k, ns, head, cf, pos in db.execute("""
        SELECT f.key,e.namespace,e.headword,e.cf,e.pos FROM lex_form f
        JOIN lex_entry e ON e.entry_id=f.entry_id WHERE e.namespace IN ('qpn','sux','epsd2')"""):
        if k in frequencies:
            forms[k].add((ns, head, cf, pos))
    result = defaultdict(Counter)
    for k, n in frequencies.items():
        for inventory in ('ur3', 'combined'):
            entries = [
                (h, cf, p) for ns, h, cf, p in forms[k] if ns != 'epsd2' or inventory == 'combined'
            ]
            names = [(h, cf) for h, cf, p in entries if p in CLASSES['person']]
            for label, collision in (
                ('multiple_headwords', len({h for h, _ in names}) > 1),
                ('multiple_citations', len({cf for _, cf in names}) > 1),
                ('other_pos', len(names) < len(entries)),
            ):
                if collision:
                    result[f'{inventory}/{label}'].update(keys=1, mentions=n)
    return result


def compare(db):
    references = list(rows(db, REFERENCES))
    exact, base, words = (defaultdict(lambda: defaultdict(set)) for _ in range(3))
    frequencies = Counter()
    for r in references:
        if donor(r):
            exact[r['key']][r['entry_id']].add(r['source'])
            frequencies[r['key']] += 1
            if r['base'] and readable(r['base']):
                base[key(r['base'])][r['entry_id']].add(r['source'])
    for text, entry, source in db.execute(WORDS):
        if (k := key(text)) in exact:
            words[k][entry].add(source)

    counts = defaultdict(Counter)
    spellings = defaultdict(set)
    errors = []
    for r in references:
        k, s = r['key'], r['source']
        full = elsewhere(exact[k], s)
        strict = (
            len(full) == 1
            and next(iter(full.values())) >= 2
            and elsewhere(words[k], s).keys() <= full.keys()
        )
        groups = ['all']
        if donor(r):
            groups.append('supported')
            if '.' in r['cf']:
                groups.append('dotted')
        if r['marked']:
            groups.append('marked')
            if r['method'] == 'exact' and r['status'] == 'candidate':
                groups.append('marked_candidate')
        for method, choices in (
            ('full', full),
            ('strict', full if strict else {}),
            ('base_only', {} if full else elsewhere(base[k], s)),
        ):
            if len(choices) != 1:
                outcome = 'multiple' if choices else 'abstain'
            elif r['entry_id'] in choices:
                outcome = 'same'
            else:
                outcome = 'other_entry' if r['pos'] in CLASSES['person'] else 'other_pos'
                if method == 'strict':
                    errors.append((r['ref'], r['entry_id'], next(iter(choices))))
            for group in groups:
                label = f'{group}/{method}'
                counts[label].update(['mentions', outcome])
                spellings[label, 'keys'].add(k)
                if len(choices) == 1:
                    counts[label]['unique'] += 1
                    spellings[label, 'unique_keys'].add(k)
    for (label, metric), values in spellings.items():
        counts[label][metric] = len(values)
    return {
        'held_out': counts,
        'strict_disagreements': sorted(errors),
        'supported_dictionary_collisions': dictionaries(db, frequencies),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    args = parser.parse_args()
    with Index(args.db, args.lexical) as index:
        print(json.dumps(compare(index.db), sort_keys=True))
