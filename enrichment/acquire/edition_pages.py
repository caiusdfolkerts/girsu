"""Reproduce the checked printed-page and passage links without copying scans."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import re

from ..common import PID, ROOT, compact, read, sha, write


TABLE = Path(__file__).with_suffix('.tsv')
RT18 = 'https://archive.org/download/recueildetravaux18masp/recueildetravaux18masp_bw.pdf'
DIGEST = '87a7adb5cc25afed0ec650eda58105b0406fa800ee93119743edfae93f76f494'
CREDIT = 'V. Scheil, RT 18 (1896), Harold B. Lee Library scan via the Internet Archive'
RIGHTS = 'Historical edition. See https://archive.org/details/recueildetravaux18masp for the scan.'
REVIEW = 'https://epub.ub.uni-muenchen.de/6413/1/6413.pdf#page=7'
CALENDAR = ('https://epub.ub.uni-muenchen.de/27703/1/'
            'Sallaberger_Walther_Der_kultische_Kalender_der_Ur_III-Zeit.pdf#page=66')

# The 1992 and 1993 concordances are separate evidence in the Istanbul tables.
ZA = {
    'P110631': 'ITT II/1 761', 'P110661': 'TCTI 1 791', 'P110825': 'ITT II/1 955',
    'P110827': 'ITT II/1 957', 'P110829': 'ITT II/1 959', 'P110837': 'ITT II/1 967',
    'P110843': 'TCTI 1 973', 'P110855': 'TCTI 1 985',
}
DIFFERENCES = {
    'different_text': ('publication_text_conflict',
        'RT 18 p. 66 middle text concerns offerings. Sallaberger points from the historical '
        'ITT II/1 no. 761 to TCTI 1 no. 791 (P110661). See also P128363. The passage '
        'cannot be assigned to the barley payment transcribed on P110631.'),
    'volume_numbers': ('edition_number_conflict',
        'The published concordance equates ITT II/1 no. 761 with TCTI 1 no. 791. '
        'Scheil’s second line reads three units against two in the CDLI transliteration '
        'for P110661. Compare P128363. The inventory assignment is a separate question.'),
    'same_passage': ('edition_number_conflict',
        'This same passage is also assigned to TCTI 1 no. 791 (P110661) by Sallaberger. '
        'P110631 has a competing reference but a different text.'),
    'missing_line': ('printed_omission',
        'Line 6 is absent in Scheil, as both CDLI and Sallaberger indicate.'),
    'amount_five': ('printed_reading_difference',
        'The continuation on p. 68 shows five units where the first line of the '
        'reverse in CDLI has four.'),
    'amount_four': ('printed_reading_difference',
        'Scheil prints four units of dub-dub flour on p. 66. The CDLI transliteration '
        'has five in reverse line 3.'),
    'page_71': ('publication_locator_difference',
        'The seal appears on p. 71. CDLI gives p. 72.'),
    'page_70': ('publication_locator_difference',
        'Scheil prints the month list on p. 70 n. 1. CDLI gives p. 73.'),
    'two_seals': ('multiple_seal_legends',
        'CDLI groups both seals here. The printed pair alone does not establish a shared tablet.'),
}


def entries():
    with TABLE.open(encoding='utf-8') as f:
        yield from csv.DictReader(f, delimiter='\t')


def checked_pages(pages):
    parts = pages.split('–')
    if len(parts) > 2 or not all(p.isdecimal() for p in parts):
        raise ValueError(f'Bad page span {pages}')
    first, last = int(parts[0]), int(parts[-1])
    if not 65 <= first <= last <= 74:
        raise ValueError(f'Outside RT 18 article texts {pages}')
    return list(range(first,last+1))


def page_url(page):
    return RT18+'#page='+str(page+10)


def anchors(rows, cdli):
    wanted = {r['source_id'] for r in rows}
    seen = set()
    for rec in cdli:
        if rec['source_id'] in wanted:
            for pub in rec.get('publications',()):
                seen.add((rec['source_id'],str(pub['link_id']),pub['key'],pub.get('reference')))
    for r in rows:
        key = tuple(r[k] for k in ('source_id','link_id','cdli_key','cdli_reference'))
        if key not in seen:
            raise ValueError(f'Changed or missing CDLI anchor {key}')


def evidence(r):
    pid, note = r['source_id'], r['issue']
    if not PID.fullmatch(pid) or r['edition'] != 'RT18' or not r['portion'] or not r['check']:
        raise ValueError(f'Invalid reviewed entry {pid}')
    if r['cdli_key'] != ('cdli:1648545' if pid=='P110661' else 'cdli:1648784'):
        raise ValueError(f'Unexpected publication for {pid}')
    pages = checked_pages(r['pages'])
    translated = checked_pages(r['translated']) if r['translated'] else []
    if not set(translated).issubset(pages):
        raise ValueError(f'Translation outside assigned pages {pid}')
    ref = ('pp. ' if len(pages)>1 else 'p. ')+r['pages']+', '+r['portion']
    status = 'candidate' if note=='different_text' else 'confirmed'
    work = 'bdtns:B000008'
    url = page_url(pages[0])
    resources = []
    issues = []
    links = []
    if note in DIFFERENCES:
        kind, detail = DIFFERENCES[note]
        issues.append(dict(kind=kind,detail=detail))
    elif note in ('seal','tablet'):
        links.append(dict(kind='seal_on_tablet' if note=='seal' else 'tablet_with_seal',
                          target='P128387' if note=='seal' else 'P128377',
                          evidence='Scheil, RT 18 p. 73, prose between the tablet and the two-column seal',
                          url=page_url(73)))
    elif note:
        raise ValueError(f'Unknown review code {note}')
    details = dict(cdli_link_id=int(r['link_id']),cdli_key=r['cdli_key'],cdli_reference=r['cdli_reference'],
                   scan_sha256=DIGEST, pages=pages, scan_pages=[p+10 for p in pages],
                   check=r['check'], print_format='typeset cuneiform',
                   numbering='Item labels are retrospective. Locate by printed page and position.')
    if pid in ZA:
        details['concordance'] = dict(url=REVIEW,reference='ZA 82 (1992), p. 138',entry=ZA[pid])
    if note in ('different_text','same_passage','volume_numbers'):
        details['cross_check'] = dict(url=CALENDAR,reference='Sallaberger 1993, II, p. 58, table 28 n. a')
    if status=='confirmed':
        for p in pages:
            resources.append(dict(kind='edition_scan', work=work, url=page_url(p), printed_page=p,
                                  credit=CREDIT, rights=RIGHTS))
        for p in translated:
            resources.append(dict(kind='translation', work=work, url=page_url(p), printed_page=p,
                                  coverage='seal only' if pid=='P128378' else 'published passage',
                                  language='French', credit=CREDIT, rights=RIGHTS))
    pub = dict(key=work, designation='RT 18, '+ref, reference=ref, url=url, type='edition',
               year='1896', authors='Scheil, V.', key_status='confirmed',
               key_basis='printed author and article title, volume XVIII cover and year')
    if note=='different_text':
        pub['type'] = 'disputed reference'
    return compact(dict(source='edition_pages',source_id=pid,url=url,status=status,
                        basis=('CDLI reference checked against printed passage' if pid!='P110661'
                               else 'TCTI 1 number and explicit concordance checked against printed passage'),
                        publications=[pub],resources=resources,issues=issues,relations=links,details=details))


def build(cdli, pdf=None):
    if pdf and sha(pdf) != DIGEST:
        raise ValueError('Different RT 18 scan. Check page locations before rebuilding.')
    rows = list(entries())
    anchors(rows,cdli)
    if len({r['source_id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate RT 18 source row')
    return sorted(map(evidence,rows),key=lambda r:r['source_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli',type=Path,default=ROOT/'evidence'/'cdli.jsonl.gz')
    parser.add_argument('--output',type=Path,default=ROOT/'evidence'/'edition_pages.jsonl.gz')
    parser.add_argument('--pdf',type=Path,help='optional original RT 18 scan to check by hash')
    args = parser.parse_args()
    rows = build(read(args.cdli),args.pdf)
    print('RT 18 links',write(args.output,rows))


if __name__ == '__main__':
    main()
