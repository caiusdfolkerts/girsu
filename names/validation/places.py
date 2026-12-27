"""Hide whole geographical phrases and compare citation strings.

The words come from the same ORACC annotation as the phrase. Agreement
measures string recovery on known phrases, not independent accuracy,
geographical identity, or a QPN classification for a new expression.
"""

import argparse
import json
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from lexical.query import rows
from names.institutions import facility_word
from names.places import sequence
from names.query import Index
from names.resolve import CLASSES, WORD_SPAN_SQL, Span

# Read all original hits again. Keeping only the final sidecar readings
# could hide alternatives that would have prevented a sequence match.
CONTEXTS = f"""
SELECT o.id occurrence,o.source,t.owner,o.raw,o.line local_line,o.start lo,o.end hi,o.method,
       h.route,h.scope,h.first,h.stop,h.marked hit_marked,a.id,a.cf,a.gw,a.pos,a.epos,
       a.kind,a.entry_id,l.match,w.line_no,w.position,w.ref,c.agrees,{WORD_SPAN_SQL}
FROM occurrence o JOIN target t ON t.id=o.target
JOIN hit h ON h.target=t.id JOIN analysis a ON a.id=h.analysis
LEFT JOIN word w ON a.word=w.id LEFT JOIN alignment l ON l.id=w.alignment
LEFT JOIN tag_comparison c ON c.analysis=a.id
WHERE o.category='place' AND o.layer!='canonical' AND o.status='supported'
  AND o.method IN ('phrase','components','segmented_components','description','segmented_description')
  AND t.resolution='context' AND h.route NOT GLOB 'mtaac_*'
ORDER BY o.id,h.first,h.stop,w.position,a.id
"""


def compare(db):
    production = defaultdict(Counter)
    head_types = defaultdict(Counter)
    matrix = defaultdict(Counter)
    totals = defaultdict(Counter)
    examples = defaultdict(list)
    for _, hits in groupby(rows(db, CONTEXTS), lambda r: r['occurrence']):
        readings = list(hits)
        first = readings[0]
        words = [a for a in readings if a['kind'] == 'word' and a['route'] == 'context']
        head = words[0] if words else None
        label = f'{head["cf"]}[{head["gw"]}]{head["pos"]}' if head else 'no_word'
        if first['method'] != 'phrase':
            kind = 'facility' if facility_word(head) else head['pos']
            head_types[first['method']][kind] += 1
            production[first['method']][label] += 1
            continue

        (whole,) = [a for a in readings if a['scope'] == 'whole' and a['route'] == 'context']
        if whole['kind'] != 'psu' or whole['pos'] not in CLASSES['place']:
            raise ValueError(f'Unexpected geographical phrase on {first["source"]}')
        parts = [a for a in readings if a['id'] != whole['id']]
        span = Span(first['local_line'], first['lo'], first['hi'])
        result = sequence(span, parts)
        method = (
            'segmented_components' if any(a['match'] == 'segmented' for a in words) else 'components'
        )
        predicted = result[2] if result else None
        if predicted is None:
            outcome = 'abstain'
            reason = result[0] if result else 'no_sequence'
        else:
            outcome = 'same' if predicted == whole['cf'] else 'different'
            reason = None if outcome == 'same' else 'different'
        # A manual disagreement on a member vetoes a proposed sequence.
        # It does not by itself contradict a directly annotated whole PSU.
        veto = predicted is not None and any(a['agrees'] == 0 for a in parts)
        for group in (totals[method], matrix[f'{method}/{whole["pos"]}/{label}']):
            group.update(('mentions', outcome))
            after = 'abstain' if veto else outcome
            group[f'after_manual_{after}'] += 1
            if veto:
                group['manual_veto'] += 1
        if veto:
            reason = 'manual_veto'
        if reason and len(examples[reason]) < 5:
            examples[reason].append(
                dict(
                    source=first['source'],
                    owner=first['owner'],
                    raw=first['raw'],
                    refs=[a['ref'] for a in words],
                    pos=whole['pos'],
                    whole=whole['cf'],
                    components=predicted,
                )
            )
    return {
        'scope': __doc__,
        'supported_by_head_type': head_types,
        'supported_by_first_word': production,
        'masked': totals,
        'masked_by_method_class_first_word': matrix,
        'examples': examples,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    args = parser.parse_args()
    with Index(args.db, args.lexical) as index:
        print(json.dumps(compare(index.db), sort_keys=True))
