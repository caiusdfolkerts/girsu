"""Index explicit documentary pointers from the packaged source details, offline."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import PID, ROOT, compact, read, status_of, write

# These fields name a counterpart in a particular study. A citation for a
# name, title or comparison does not imply a parallel text or a shared seal.
COMPARISONS = {
    'europe_budapest': ('comparative_object', None),
    'europe_cambridge_citations': ('compared_with', 'comparison'),
    'europe_cripps': ('compared_with', 'topic'),
    'glyptic_envelopes': ('compared_receipt', 'observation'),
    'paris_labels': ('compared_record', 'topic'),
    'paris_publications': ('compared_grain_receipts', None),
}


def observations(dataset, row, ids):
    pid = row['source_id']
    details = row.get('details', {})

    def edge(kind, target, pointer, status='asserted', scheme='cdli', **fields):
        if scheme == 'cdli' and (target == pid or target not in ids):
            raise ValueError(f'Check {dataset} {pid} {pointer} → {target}')
        fields.setdefault('url', row['url'])
        return compact(dict(kind=kind, target=target, target_scheme=scheme, identity_merge=False,
                            source_dataset=dataset,
                            source_pointer='/details/' + pointer, status=status, **fields))

    if dataset == 'american_oracc':
        identifiers = {i['value']: i for i in row.get('identifiers', ()) if i['scheme'] == 'oracc'}
        for i, item in enumerate(details.get('concordances', ())):
            key = item['oracc_key']
            suffix = key.rsplit('/', 1)[-1]
            if not PID.fullmatch(suffix) or suffix == pid or identifiers[key]['url'] != item['url']:
                raise ValueError(f'Check alternate ORACC key {key} for {pid}')
            kind = 'alternate_edition_key' if item.get('member') else 'alternate_catalogue_key'
            yield edge(kind, key, f'concordances/{i}/oracc_key', status_of(row, identifiers[key]),
                       scheme='oracc', target_designation=item.get('designation'),
                       target_inventory=item.get('museum_no'), url=item['url'], basis=row['basis'])
    elif dataset == 'bdtns':
        linked = details.get('linked_p_ids', ())
        for i, target in enumerate(linked):
            if target == pid or target not in ids:
                continue
            bid, = [a['value'] for a in row['identifiers'] if a['scheme'] == 'bdtns']
            kind = 'shared_bdtns_record' if pid in linked else 'competing_bdtns_reference'
            yield edge(kind, target, f'linked_p_ids/{i}', 'candidate', bid=bid, basis=row['basis'])
    else:
        field, topic = COMPARISONS[dataset]
        if field in details:
            pub, = row['publications']
            value = details[field]
            targets = enumerate(value) if isinstance(value, list) else [(None, value)]
            for i, target in targets:
                pointer = field if i is None else f'{field}/{i}'
                yield edge('cited_comparison', target, pointer, status_of(row, pub),
                           reported_by=pub['key'], reference=pub['reference'], topic=details.get(topic))
        if dataset == 'paris_publications' and 'shared_formula' in details:
            # Group membership only. Use each explicitly enumerated list, never
            # compute additional associations through a third member.
            members = details['shared_formula']['members']
            if pid not in members:
                raise ValueError(f'Check cited group for {pid}')
            pub, = row['publications']
            for i, target in enumerate(members):
                if target != pid:
                    yield edge('shared_formula_group', target, f'shared_formula/members/{i}',
                               reported_by=pub['key'], reference=pub['reference'], scope='group')


def records(directory):
    ids = {row['source_id'] for row in read(directory / 'girsu.jsonl.gz')}
    for dataset in sorted((*COMPARISONS, 'american_oracc', 'bdtns')):
        for line, row in enumerate(read(directory / f'{dataset}.jsonl.gz'), 1):
            links = list(observations(dataset, row, ids))
            if links:
                scope = row['details']['scope'] if dataset == 'american_oracc' else (
                    'cross_check' if dataset == 'bdtns' else 'comparison')
                yield dict(source='documentary', source_id=row['source_id'], status=row['status'],
                           url=row['url'], relations=links,
                           details=dict(scope=scope, dataset=dataset, input_line=line))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=ROOT / 'evidence')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/documentary.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, records(args.inputs)), 'documentary relation records')
