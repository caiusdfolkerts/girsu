"""Reproduce the supplemental editorial flags from the three pinned ePSD2 exports.

The CDL lemma 'frag' often omits ?, ! and * even though the corresponding
sign in f.gdl is flagged. Preserve the sign and the original JSON key.
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from zipfile import ZipFile

from lexical.build import ARCHIVES, PROJECTS
from lexical.snapshot import checksum
from names.authorities import MARKS, signs
from names.authorities import sign_flags as flags

HEADER = ('project', 'ref', 'node', 'form', 'sign', 'flag')


def collect(resources):
    markers = tuple(f'"{flag}"'.encode() for flag in MARKS)
    for archive, project in sorted(PROJECTS.items()):
        path = resources / archive
        if checksum(path) != ARCHIVES[archive]:
            raise ValueError(f'Unexpected ORACC archive {archive}')
        with ZipFile(path) as data:
            for name in sorted(data.namelist()):
                if name.startswith(f'{project}/corpusjson/') and name.endswith('.json'):
                    raw = data.read(name)
                    if not any(marker in raw for marker in markers):
                        continue
                    text = json.loads(raw)
                    if text['project'] != project:
                        raise ValueError(f'Wrong project in {name}')
                    for node in signs(text.get('cdl', [])):
                        if node.get('node') == 'l':
                            for flag in flags(node):
                                yield project, *flag


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resources', required=True, type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
    writer.writerow(HEADER)
    writer.writerows(sorted(set(collect(args.resources))))


if __name__ == '__main__':
    main()
