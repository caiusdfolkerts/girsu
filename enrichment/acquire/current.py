"""Materialize the latest scoped CDLI metadata for external concordances.

Never copy a redirect destination's identifiers onto the earlier P number.
Write raw API-shaped NDJSON (with the privacy-preserving inscription profile)
so source adapters also work against future updates.
"""
from pathlib import Path
import argparse

from .cdli_inputs import snapshots
from ..common import ROOT, read, write


def prepare(inputs, output, evidence, hints=None):
    seen = set()
    changed = {}
    def rows():
        for pid, old, updated in snapshots(inputs):
            if pid in seen:
                raise ValueError(f'Overlapping input for {pid}')
            seen.add(pid)
            if updated and not updated.get('inscription'):
                def ebl_keys(record):
                    return {x['external_resource_key'] for x in (record or {}).get('external_resources', [])
                            if x.get('external_resource_id') == 254}
                for key in ebl_keys(updated) - ebl_keys(old):
                    changed[(pid, key)] = 'cdli-update'
            yield updated or old
    print(write(output, rows()), 'scoped records')
    if hints:
        links = {x['source_id']: {i['value'] for i in x['identifiers'] if i['scheme'] == 'ebl'}
                 for x in read(evidence/'cdli.jsonl.gz')}
        for row in read(evidence/'factgrid.jsonl.gz'):
            pid = row['source_id']
            if pid not in seen or row.get('status') not in ('confirmed', 'asserted'):
                continue
            for item in row.get('identifiers', []):
                if item['scheme']=='ebl' and item['value'] not in links.get(pid, ()):
                    changed[(pid, item['value'])] = 'factgrid'
        hints.parent.mkdir(parents=True, exist_ok=True)
        hints.write_text(''.join(f'{pid}\t{key}\t{kind}\n' for (pid,key),kind in sorted(changed.items())))
        print(len(changed), 'eBL leads to prioritize, subject to independent confirmation')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=ROOT/'inputs')
    parser.add_argument('--evidence', type=Path, default=ROOT/'evidence')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--priority', type=Path)
    args = parser.parse_args()
    prepare(args.inputs, args.output, args.evidence, args.priority)
