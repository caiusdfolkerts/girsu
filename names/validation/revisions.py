"""Verify an ePSD2 comparison snapshot against local copies of the cited HTML pages."""

import argparse
import csv
import re
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

from lexical.align import technical
from lexical.snapshot import checksum

PROJECT = 'epsd2/admin/ur3'
TITLE = re.compile(r"([^[]+)\[([^/]+)/[^\]]+\]([A-Z]+)'([A-Z]+)\$")


def check(rows, folder):
    validated = Counter()
    seen = set()
    for r in rows:
        ref = r['ref']
        source, line, _ = ref.split('.')
        path = folder / (source + '.html')
        if ref in seen or r['url'] != f'https://oracc.museum.upenn.edu/{PROJECT}/{source}':
            raise ValueError(f'Unexpected record or URL at {ref}')
        seen.add(ref)
        if checksum(path) != r['sha256']:
            raise ValueError(f'Different page bytes for {source}. Check this edition independently.')
        tree = ElementTree.parse(path)
        (tr,) = tree.findall(f'.//{{*}}tr[@id="{source}.{line}"]')
        (word,) = tr.findall(f'.//{{*}}span[@id="{ref}"]')
        title = word.attrib['title']
        sig = word.find('{*}a').attrib['data-wsig']
        raw, analysis = sig.split('=', 1)
        if technical(raw) != technical(f'☣@{PROJECT}%sux:' + r['form']) or analysis != title.replace(
            "'", '´'
        ):
            raise ValueError(f'Word signature mismatch at {ref}')
        fields = tuple(r[k] for k in ('web_cf', 'web_gw', 'web_pos', 'web_epos'))
        if not (match := TITLE.match(title)) or match.groups() != fields:
            raise ValueError(f'Analysis mismatch at {ref}')
        validated[fields[0]] += 1
    return validated


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('table', type=Path)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    with args.table.open(encoding='utf-8', newline='') as stream:
        counts = check(csv.DictReader(stream, delimiter='\t'), args.folder)
        print(f'{sum(counts.values())} checked', dict(counts))
