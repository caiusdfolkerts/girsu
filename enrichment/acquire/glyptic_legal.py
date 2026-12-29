"""Molina's six legal texts in the British Museum, Fs Pettinato 175–184."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, read, write
from .glyptic import Study, comparison, record, require_publication


MOLINA = Study(
    'cdli:52941', 'Fs Pettinato, 175–184', 'Some Neo-Sumerian Legal Texts in the British Museum',
    'Manuel Molina', '2004', 'https://www.academia.edu/10126758/'
    '_Some_Neo_Sumerian_Legal_Texts_in_the_British_Museum_en_H_Waetzoldt_ed_Von_Sumer_nach_Ebla_und_zur%C3%BCck_'
    'Festschrift_f%C3%BCr_Giovanni_Pettinato_zum_27_Sept_1999_gewidmet_von_Freunden_Kollegen_und_Sch%C3%BClern_'
    'Heidelberger_Studien_zum_Alten_Orient_9_Heidelberg_2004_pp_175_184')


class Text(NamedTuple):
    pid: str
    inventory: str
    accession: str
    pages: str
    date: str
    dimensions: tuple[int, int, int]
    subject: str
    preservation: str = ''


# Numbered editions include facing columns of text and translation.
# The copies at the end use a different page sequence.
ENTRIES = (
    Text('P211377', '22858', '97-5-11-4', '175–176', 'AS 3(?)/xi2–xi', (99, 71, 28),
         'Four partly preserved cases', 'Upper, lower and right edges missing. Most of the reverse is lost.'),
    Text('P211378', '22861', '97-5-11-7', '176–177', 'AS 3/xi2–xi', (83, 50, 27),
         'Disputed sale of a slave girl'),
    Text('P211379', '22871', '97-5-11-17', '177–178', 'SS 1 or 2', (89, 51, 26),
         'Repeated property claims over a store', 'Fragment. The author estimates a loss of 2–3 cm.'),
    Text('P211380', '23678', '98-2-15-60', '178–179', 'AS 8/iv', (128, 57, 30),
         'Debt servitude', 'Obverse badly damaged.'),
    Text('P200592', '23747', '98-2-15-129', '179–180', 'AS 3/xi2–xi', (88, 50, 26),
         'Claim to an estate and two enslaved women', 'Obverse difficult to read.'),
    Text('P211381', '25739', '98-2-16-793', '180–181', 'AS 8/xi', (50, 49, 21),
         'Verdict concerning a grant of land', 'More than half of the tablet is missing.'),
)


def check(entry, number, cdli, bm):
    page = 182 + (number - 1) // 2
    require_publication(cdli, MOLINA.key, f'p. {page}, {number}')
    obj = cdli['object']
    if obj['museum_no'].strip() != 'BM ' + entry.inventory.zfill(6):
        raise ValueError(f'Check CDLI inventory for {entry.pid}')
    year, month, day, seq = entry.accession.split('-')
    accession = f'18{year},{int(month):02d}{int(day):02d}.{seq}'
    if (bm['status'] != 'confirmed' or bm['object']['museum_no'] != entry.inventory
            or bm['object']['accession_no'] != accession):
        raise ValueError(f'Check BM registration for {entry.pid}')
    size = obj['dimensions']
    if size['unit'] != 'mm' or tuple(float(size[k]) for k in ('height', 'width', 'thickness')) != entry.dimensions:
        raise ValueError(f'Check published measurements for {entry.pid}')
    return page


def edition(entry, number, cdli, bm):
    page = check(entry, number, cdli, bm)
    locator = f'no. {number}, pp. {entry.pages}'
    copy = f'no. {number}, p. {page}'
    obj = compact(dict(museum_no='BM ' + entry.inventory, accession_no=entry.accession,
                       dimensions=' × '.join(map(str, entry.dimensions)) + ' mm',
                       preservation=entry.preservation))
    item = record(entry.pid, MOLINA, None, f'{locator}, copy p. {page}',
                  'Printed BM inventory, registration, dimensions and CDLI publication number',
                  object=obj, details=dict(
                      scope='tablet', topic=entry.subject, date_as_published=entry.date,
                      cdli_date=cdli['details']['dates_referenced'], museum_url=bm['url'],
                      edition_number=str(number), pages=entry.pages, copy_page=str(page)))
    item['source'] = 'glyptic_legal'
    item['publications'][0].update(type='edition', bdtns_work='B000923')
    link = dict(url=MOLINA.url, credit=MOLINA.authors, rights=MOLINA.rights)
    item['resources'] = [
        dict(link, kind='transliteration', locator=locator),
        dict(link, kind='translation', locator=locator, language='en'),
        dict(link, kind='hand_copy', locator=copy, face='obverse and reverse'),
    ]
    if number == 1:
        item['relations'] = [comparison(
            'P200592', 'restoration_basis',
            'Page 176 cites the commissioner in text 5 for restorations in text 1.',
            source_passages=['obverse ii 2″', 'reverse ii 5′'], target_passage='obverse 15')]
    if number == 4:
        item['details']['additional_date_in_text'] = 'Šulgi 36, reverse 2'
    if number in (1, 3):
        item['details']['dating_status'] = 'candidate'
    return item


def extract(cdli_path, bm_path):
    targets = {entry.pid for entry in ENTRIES}
    cdli = {r['source_id']: r for r in read(cdli_path) if r['source_id'] in targets}
    bm = {r['source_id']: r for r in read(bm_path) if r['source_id'] in targets}
    rows = [edition(e, n, cdli[e.pid], bm[e.pid]) for n, e in enumerate(ENTRIES, 1)]
    return sorted(rows, key=lambda row: row['source_id'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--bm', type=Path, default=ROOT / 'evidence/bm.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/glyptic_legal.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.cdli, args.bm)), 'legal editions')
