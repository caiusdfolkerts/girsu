"""De Maaijer's Girsu texts, marking tools and published seal comparisons."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, read, write
from .glyptic import Study, comparison, impression, record, require_code, require_inventory, require_publication


MAAIJER = Study(
    'cdli:52982', 'Fs Veenhof, 301–324', 'Late Third Millennium Identifying Marks',
    'Remco de Maaijer', '2001', 'https://www.academia.edu/1789898/Late_Third_Millennium_Identifying_Marks')
OTHER_COPY = 'https://www.academia.edu/108246801/Late_Third_Millennium_Identifying_Marks'
COMPOSITE = 'P455839'
SEAL = 'S003129'


class Entry(NamedTuple):
    pid: str
    inventory: str
    registration: str
    pages: str
    date: str
    dimensions: str
    subject: str
    seal: str = ''
    seal_dimensions: str = ''


# The six Ur III entries are nos. 2–7. The first is a Sargonic
# text. The dimensions in brackets describe the legend only.
APPENDIX = (
    Entry('P200653', '23309', '1897,0514.23', '315–316', 'undated', '4.1 × 3.3 × 1.8',
          'Cattle recorded without a mark'),
    Entry('P211382', '21862a', '1896,0330.528.a', '316–317', 'Šulgi 46 or Amar-Suen 3',
          '4.0 × 3.6 × 2.0', 'Copper marking tool with the Anzud emblem', 'S008027', '2.1 × 1.6'),
    Entry('P211383', '27910', '1898,0711.175', '317–318', 'Šulgi 48, month II',
          '4.1 × 4.1 × 1.5', 'Three copper marking tools for sheep', 'S008097', '2.25 × 1.5'),
    Entry('P211384', '24230', '1898,0215.612', '318', 'Amar-Suen 4', '3.8 × 3.5 × 1.5',
          'Weighed copper marking tool'),
    Entry('P211385', '18154', '1894,1016.117', '318–319', 'Šū-Suen 1, month IV, day 24',
          '3.9 × 3.1 × 1.4', 'A sheep without a mark'),
    Entry('P211386', '27844', '1898,0711.109', '319–320', 'Ibbi-Suen 5, month VI',
          '5.8 × 4.4 × 1.2', 'Disputed ownership of a marked stallion', SEAL),
)

# Section 2.2, pp. 307–309. These references concern brands and their
# implements. Only the discussion of SNAT 247 specifically cites a seal.
MARKS = (
    ('P135697', 'cdli:42566', '124', 'p. 307, TUT 124, rev. ii 3′, n. 59',
     'Eight copper implements. De Maaijer reports a collation from a photograph.'),
    ('P130008', 'cdli:36935', '247', 'p. 307, SNAT 247, lines 1–2, n. 60',
     'Additional copper. Note 60 cites Fischer 1997, p. 107 n. 50 for the seal impression.'),
    ('P130014', 'cdli:36935', '253', 'p. 307, SNAT 253 = MVN 17, 95, line 1',
     'One copper marking implement.'),
    ('P112987', 'cdli:16269', '43', 'p. 307, Métal 8 = DAS 43, line 1',
     'Two copper marking implements.'),
    ('P135873', 'cdli:42566', '279', 'p. 307, TUT 279, line 1',
     'A copper marking implement associated with Ningirsu.'),
    ('P129907', 'cdli:36935', '146', 'pp. 307–308, SNAT 146, lines 1 and 6',
     'An animal transferred between households retained the mark of Urub.'),
    ('P132409', 'cdli:39298', '2816', 'p. 308, TCT 2, 2816, iv 8',
     'A she-ass bearing the mark of Ningirsu with no owner recorded.'),
    ('P136129', 'cdli:43123', '001', 'p. 308, UDT 1, line 20',
     'At least one copper implement in an estate inventory.'),
    ('P130012', 'cdli:36935', '251', 'p. 309, SNAT 251 = MVN 17, 33, lines 1–2, 4–5 and 7',
     'An agricultural tool list with marks associated with gods, a king and a household.'),
    ('P111506', 'cdli:18567', '6796', 'p. 309, ITT 5, 6796, lines 1–7',
     'An agricultural tool list with six named associations.'),
)

# Page 319, no. 7, seal commentary. No dates are silently modernized.
CARRIERS = (
    ('P124381', 'OMRO 66, 8', 'Šulgi 42, month VI', 'cdli:31756', 'p. 40 8'),
    ('P124382', 'OMRO 66, 9', 'Šulgi 44, month VI', 'cdli:31756', 'p. 40 9'),
    ('P320290', 'CBT 2, BM 23099+a', 'Šulgi 44, month VII', 'cdli:1660995', 'BM 023099+A (catalogue)'),
    ('P109921', 'HLC 1, 15, HLb 43', 'Šulgi 46', 'cdli:17304', 'HLC 043 (pl. 015)'),
    ('P116421', 'MVN 12, 159', 'Šulgi 46', 'cdli:23579', '159'),
    ('P500139', 'AO 4623 = CCO I T. 112', 'Šulgi 46', 'cdli:52976', '130-131'),
    ('P202300', 'CBT 2, BM 20945a', 'Šulgi 48, month VIII', None, None),
    ('P203973', 'BM 24905a', 'Šulgi 48, month IX', None, None),
    ('P116538', 'MVN 12, 276', 'Šulgi 48', 'cdli:23579', '276'),
)


def appendix(cdli, museum):
    for number, entry in enumerate(APPENDIX, 2):
        pid = entry.pid
        row = cdli[pid]
        mark = entry.inventory
        require_inventory(row, 'BM ' + mark.zfill(7 if mark.endswith('a') else 6))
        require_publication(row, MAAIJER.key, f'p. {entry.pages[:3]} {number}')
        bm = museum[pid]
        if (bm['status'] != 'confirmed' or bm['object']['museum_no'].replace(',', '') != mark
                or bm['object']['accession_no'] != entry.registration):
            raise ValueError(f'Check BM registration for {pid}')
        locator = f'Appendix no. {number}, pp. {entry.pages}'
        obj = dict(museum_no='BM ' + mark, dimensions=entry.dimensions + ' cm')
        details = dict(scope='tablet', topic=entry.subject, date_as_published=entry.date,
                       cdli_date=row['details']['dates_referenced'], museum_url=bm['url'])
        if entry.seal:
            links = [r for r in row.get('relations', ()) if r['kind'] == 'impression_of'
                     and r['symbol'] == entry.seal]
            if len(links) != 1:
                raise ValueError(f'Check impression of {entry.seal} at {pid}')
            details.update(cdli_link_id=links[0]['link_id'], seal_legend_edition=True)
        if entry.seal_dimensions:
            details['seal_legend_dimensions'] = entry.seal_dimensions + ' cm'
        if number == 3:
            details.update(dating_status='candidate', scope='unopened envelope')
            obj['preservation'] = 'Unopened case, n. 81'
        item = record(pid, MAAIJER, None, locator,
                      'Printed inventory and registration checked against BM and CDLI publication number',
                      object=obj, details=details)
        item['publications'][0].update(type='edition', bdtns_work='B000869')
        ref = dict(url=MAAIJER.url, credit=MAAIJER.authors, rights=MAAIJER.rights, locator=locator)
        item['resources'] = [dict(ref, kind='transliteration'), dict(ref, kind='translation', language='en')]
        if number == 7:
            item['details']['compared_carriers'] = [p for p, *_ in CARRIERS]
            item['details']['comparison_locator'] = 'p. 319, seal commentary'
        yield item


def tools(cdli):
    for pid, work, reference, locator, observation in MARKS:
        require_publication(cdli[pid], work, reference)
        if pid == 'P130012':
            require_publication(cdli[pid], 'cdli:26934', '33')
        if pid == 'P130014':
            require_publication(cdli[pid], 'cdli:26934', '95')
        if pid == 'P112987':
            require_publication(cdli[pid], 'cdli:20317', 'p. 283 8')
        item = record(pid, MAAIJER, None, locator, 'Unique numbered publication reference',
                      details=dict(scope='mark or marking tool', observation=observation))
        item['resources'] = [dict(kind='transliteration', url=MAAIJER.url,
                                  locator=locator, credit=MAAIJER.authors, rights=MAAIJER.rights,
                                  scope='excerpt')]
        if pid == 'P130008':
            link = impression(cdli[pid], 'S005962', 'P458672')
            item['details']['cdli_link_id'] = link['link_id']
            item['publications'].append(dict(
                key='cdli:1645075', designation='Fischer, BagM 28 (1997)',
                type='reported_reference', reference='p. 107 n. 50',
                reported_by=MAAIJER.key, reported_at='p. 307 n. 60', url=MAAIJER.url))
        if pid == 'P135697':
            item['details']['collation'] = 'Photograph, rev. ii 3′, DA rather than DU in the copy.'
        yield item


def comparisons(cdli, museum, delaporte):
    require_code(cdli[COMPOSITE], 'cdli_seal', SEAL)
    require_publication(cdli[COMPOSITE], 'cdli:99', 'T.112')
    source = impression(cdli['P211386'], SEAL, COMPOSITE)
    group = record(
        COMPOSITE, MAAIJER, None, 'pp. 319–320, no. 7, seal commentary',
        'Delaporte T. 112, nine cited carriers and the CDLI impression link for BM 27844',
        details=dict(scope='composite seal', cdli_seal_no=SEAL, printed_inventory='AO 4623',
                     compared_carriers=[p for p, *_ in CARRIERS], anchor_link_id=source['link_id']))
    yield group
    for pid, name, date, work, reference in CARRIERS:
        row = cdli[pid]
        if work:
            require_publication(row, work, reference)
        if pid == 'P500139' and delaporte['object']['museum_no'] != 'AO 4623':
            raise ValueError('Check Delaporte inventory for AO 4623')
        if pid in ('P202300', 'P203973', 'P320290'):
            require_inventory(row, 'BM ' + {'P202300': '020945', 'P203973': '024905',
                                           'P320290': '023099'}[pid])
            require_inventory(museum[pid], {'P202300': '20945,a', 'P203973': '24905,a',
                                           'P320290': '23099'}[pid])
        link = impression(row, SEAL, COMPOSITE)
        if not link.get('reciprocal'):
            raise ValueError(f'Check reciprocal link at {pid}')
        item = record(
            pid, MAAIJER, None, 'p. 319, no. 7, seal commentary, ' + name,
            'Published comparison and reciprocal CDLI links to S003129',
            details=dict(scope='impression on carrier', cited_as=name, date_as_published=date,
                         cdli_date=row['details']['dates_referenced'], cdli_link_id=link['link_id']),
            relations=[comparison('P211386', 'same_seal_report',
                                  'De Maaijer lists this impression with BM 27844, p. 319.',
                                  symbol=SEAL)])
        if pid in ['P124381', 'P124382']:
            item['issues'] = [dict(kind='date_disagreement',
                                   detail='The cited year differs from CDLI. Both dates are retained.')]
        if pid == 'P203973':
            item.update(status='candidate', basis='BM suffix in the study and museum record, absent from CDLI')
        if pid == 'P320290':
            item['details']['scope'] = 'compound inventory'
            item['issues'] = [dict(kind='component_suffix', detail='The printed citation carries +a. '
                                 'The catalogue reference includes +A, but the object number is unsuffixed.')]
        if pid == 'P500139':
            item['details']['inventory_basis'] = 'AO 4623 in Delaporte T. 112 and ePSD2. CDLI gives AO —.'
        yield item


def extract(directory):
    targets = ({entry.pid for entry in APPENDIX} | {p for p, *_ in MARKS}
               | {p for p, *_ in CARRIERS} | {COMPOSITE})
    cdli = {r['source_id']: r for r in read(directory / 'cdli.jsonl.gz') if r['source_id'] in targets}
    museum = {r['source_id']: r for r in read(directory / 'bm.jsonl.gz') if r['source_id'] in targets}
    match, = (r for r in read(directory / 'yale_delaporte.jsonl.gz') if r['source_id'] == 'P500139')
    rows = [*appendix(cdli, museum), *tools(cdli), *comparisons(cdli, museum, match)]
    for item in sorted(rows, key=lambda row: row['source_id']):
        item['source'] = 'glyptic_marks'
        item['details']['second_copy'] = OTHER_COPY
        yield item


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=ROOT / 'evidence')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/glyptic_marks.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.inputs)), 'mark and seal study observations')
