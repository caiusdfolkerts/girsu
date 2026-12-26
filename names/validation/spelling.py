"""Hide contextual annotations and test retrieval by whole spelling alone.

The glossaries include these texts. This measures ambiguity and agreement with
the source annotations, not accuracy on independent data or person identity.
"""

import argparse
import json
from collections import Counter, defaultdict
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from lexical.build import ROOT, check_binding, read_only
from names.resolve import CLASSES

# Do not condition on successful name classification. Include e.g. a Girsu
# person whose ORACC word has a verbal analysis. Exclude ambiguous gold labels.
CONTEXTS = """
SELECT t.code, a.kind, t.key, a.entry_id
FROM current_target t JOIN hit h ON t.id=h.target JOIN analysis a ON h.analysis=a.id
WHERE t.kind='mention' AND t.code IN ('person','place','deity','institution')
AND a.entry_id NOT LIKE 'epsd2/%' AND t.marked=0 AND h.scope='whole' AND h.route='context'
GROUP BY t.id HAVING count(*)=1 AND a.entry_id IS NOT NULL AND t.key IS NOT NULL
"""


def compare(db):
    classes = {**CLASSES, 'institution': ('TN',)}

    @lru_cache(maxsize=16384)
    def lookup(key):
        return list(
            db.execute(
                """
            SELECT DISTINCT e.entry_id, e.pos FROM lex_form f
            JOIN lex_entry e ON e.entry_id=f.entry_id WHERE e.namespace IN ('qpn','sux','epsd2') AND f.key=?""",
                (key,),
            )
        )

    counts = defaultdict(Counter)
    for code, kind, key, answer in db.execute(CONTEXTS):
        for inventory in ('ur3', 'combined'):
            readings = [
                (eid, pos)
                for eid, pos in lookup(key)
                if inventory == 'combined' or not eid.startswith('epsd2:')
            ]
            choices = {eid for eid, pos in readings if pos in classes[code]}
            other = any(pos not in classes[code] for eid, pos in readings)
            method = 'none' if not choices else 'single' if len(choices) == 1 else 'multiple'
            group = counts[f'{code}/{kind}/{inventory}/{method}']
            group['mentions'] += 1
            group['other_pos'] += int(other)
            group['includes_context_entry'] += int(answer in choices)
            group['includes_context_entry_and_no_other_pos'] += int(answer in choices and not other)
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    args = parser.parse_args()
    with closing(read_only(args.lexical)) as db:
        check_binding(db, ROOT)
        print(json.dumps(compare(db), sort_keys=True))
