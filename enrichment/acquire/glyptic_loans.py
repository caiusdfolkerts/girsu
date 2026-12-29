"""Item-level observations from Notizia 2022, tables 10 and 11.

The transcribed table fields are independent of later catalogue snapshots.
Only a printed Seal or Royal seal label supplies a legend classification.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
import subprocess

from ..common import ROOT, compact, read, sha, write
from .glyptic import Study, comparison, record, require_inventory, require_publication


NOTIZIA = Study(
    'za:112:2:154', 'ZA 112/2, 154–183',
    'Institutional Lending Practices in the Ur III Period (ca. 2110–2003 BCE): '
    'the še ur₅-ra-Loans from Ĝirsu-Lagaš', 'Palmiro Notizia', '2022',
    'https://d-nb.info/1273769201/34', '10.1515/za-2022-0001',
    '© 2022 Palmiro Notizia, published by De Gruyter. CC BY 4.0 '
    'https://creativecommons.org/licenses/by/4.0/')
DIGEST = 'b6510dec48e063da6178f67506a2c66109680bc24fab7b68901faa283362deb1'

# P, printed page, date, item, barley column, explicit seal label,
# collation marker, CDLI work and exact CDLI reference.
TABLES = (
    ('P202317', 174, 'Š 48', 'BM 20994a = SEL 34–36, p. 263 no. 2', '51.4.0', 'named', '-', 'cdli:53560', '263 no. 02\xa0'),
    ('P202613', 174, 'Š 48', 'BM 21296 = SEL 34–36, p. 264 no. 3', '88.0.0', '-', '-', 'cdli:53560', '264 no. 03\xa0'),
    ('P320170', 174, 'Š 48', 'BM 22950 = SEL 34–36, p. 265 no. 4', '11.1.0', '-', '-', 'cdli:53560', '265 no. 04'),
    ('P116532', 174, 'Š 48', 'MVN 12, 270', '4.4.0', '-', 'yes', 'cdli:23579', '270'),
    ('P203915', 174, 'Š 48', 'PPAC 5, 701', '0.3.0 0.2.0 0.2.0 2.0.0 1.0.0 0.2.0 2.1.0 (7.0.0)', '-', '-', 'cdli:110505', '701'),
    ('P375207', 174, 'Š 48 ii', 'Nisaba 18, 109', '4.2.4', '-', '-', 'cdli:137939', '109'),
    ('P355920', 174, 'Š 48 v', 'Nisaba 13, 5', '3.0.3 4.3.3 5.0.0 4.2.0 4.1.0 4.1.0 2.1.3 6.1.3 6.1.3 9.1.0 (49.3.3)', 'named', '-', 'cdli:137799', '5'),
    ('P202272', 175, 'Š 48 vii', 'BM 20858a = SEL 34–36, p. 265 no. 5', '48.0.0', 'named', '-', 'cdli:53560', '265 no. 05'),
    ('P109943', 175, 'Š 48 ix', 'HLC 1, 65', '5.4.0', 'illegible', '-', 'cdli:17304', 'HLC 065 (pl. 023)'),
    ('P361926', 175, 'Š 48 ix', 'Nisaba 33, 896', '6.0.0', 'named', '-', 'cdli:234847', '896'),
    ('P116556', 175, 'Š 48 ix', 'MVN 12, 294', '6.0.0', 'royal', '-', 'cdli:23579', '294'),
    ('P375283', 175, 'Š 48 ix', 'Nisaba 18, 112', '4.0.0', '-', '-', 'cdli:137939', '112'),
    ('P116051', 175, 'Š 48 x', 'MVN 11, 37', '1.0.0', 'named', '-', 'cdli:23330', '37'),
    ('P116558', 175, 'Š 48 x', 'MVN 12, 296', '2.0.0 2.0.0 (4.0.0)', '-', '-', 'cdli:23579', '296'),
    ('P116562', 175, 'Š 48 x', 'MVN 12, 300', '3.0.0', 'named', 'yes', 'cdli:23579', '300'),
    ('P361875', 175, 'Š 48 x', 'Nisaba 33, 844', '9.1.0', 'named', '-', 'cdli:234847', '844'),
    ('P361924', 176, 'Š 48 x', 'Nisaba 33, 894', '9.3.0', 'illegible', '-', 'cdli:234847', '894'),
    ('P116566', 176, 'Š 48 xi', 'MVN 12, 304', '51.4.0', '-', '-', 'cdli:23579', '304'),
    ('P116571', 176, 'Š 48 xi', 'MVN 12, 309', '[x]+4.0.0', '-', '-', 'cdli:23579', '309'),
    ('P100859', 176, 'Š 48 xidiri', 'Amherst 21', '6.0.0', 'named', '-', 'cdli:8213', '021'),
    ('P203991', 176, 'Š 48 xidiri', 'BM 21033 = SEL 34–36, p. 266 no. 6', '46.4.0', '-', '-', 'cdli:53560', '266 no. 06'),
    ('P481058', 176, 'Š 48 xidiri', 'LAOS 1, 15', '3.3.0', '-', '-', 'cdli:207178', '15'),
    ('P116572', 176, 'Š 48 xidiri', 'MVN 12, 310', '17.3.0', 'named', 'yes', 'cdli:23579', '310'),
    ('P203993', 176, 'Š 48 xidiri', 'Nisaba 10, 50', '45.0.0', 'named', '-', 'cdli:111214', '50'),
    ('P321148', 176, 'Š 48 xidiri', 'Nisaba 10, 91', '16.3.0', '-', 'yes', 'cdli:111214', '91'),
    ('P380324', 176, 'Š 48 xidiri', 'PPAC 5, 1609', '23.1.0', '-', '-', 'cdli:110505', '1609'),
    ('P131425', 177, 'Š 48 xidiri', 'SAT 1, 317', '11.2.0', '-', 'yes', 'cdli:38258', '317'),
    ('P131428', 177, 'Š 48 xidiri', 'SAT 1, 320', '8.0.0', '-', '-', 'cdli:38258', '320'),
    ('P131443', 177, 'Š 48 xidiri', 'SAT 1, 338', '5.0.0', 'named', '-', 'cdli:38258', '338'),
    ('P134289', 177, 'Š 48 xidiri', 'TLB 3, 148', '6.0.0', 'named', '-', 'cdli:110387', '148'),
    ('P122979', 177, 'AS 1', 'CUSAS 16, 137', '0.2.0 0.2.0 (0.4.0)', '-', '-', 'cdli:172553', '137'),
    ('P123084', 177, 'AS 1', 'CUSAS 16, 138', '91.2.3', '-', '-', 'cdli:172553', '138'),
    ('P116595', 177, 'AS 1 v–vi', 'MVN 12, 333', '3.3.4 5 sila₃', '-', '-', 'cdli:23579', '333'),
    ('P380347', 178, 'AS 1 vii', 'PPAC 5, 1618', '0.1.0', '-', '-', 'cdli:110505', '1618'),
    ('P381311', 178, 'AS 1 ix', 'BM 85421a = SEL 34–36, p. 266 no. 7', '1.3.0', 'named', '-', 'cdli:53560', '266 no. 07'),
    ('P381418', 178, 'AS 1 ix', 'BM 85647 = SEL 34–36, p. 267 no. 8', '61.0.0', '-', '-', 'cdli:53560', '267 no. 08'),
    ('P500249', 178, 'AS 1 ix', 'CTPSM 1, 58', '122.0.0', '-', '-', 'cdli:220595', '58'),
    ('P116603', 178, 'AS 1 ix', 'MVN 12, 341', '58.1.2', 'named', '-', 'cdli:23579', '341'),
    ('P116604', 178, 'AS 1 ix', 'MVN 12, 342', '128.4.2', 'named', '-', 'cdli:23579', '342'),
    ('P374567', 178, 'AS 1 ix', 'Nisaba 18, 118', '3.0.0', '-', '-', 'cdli:137939', '118'),
    ('P122885', 178, 'AS 1 ix', 'NYPL 347', '8.0.0', 'named', '-', 'cdli:29986', '347'),
    ('P380356', 179, 'AS 1 ix', 'PPAC 5, 1620', '[…] […] 22.2.2', '-', '-', 'cdli:110505', '1620'),
    ('P131438', 179, 'AS 1 ix', 'SAT 1, 332', '1.1.0', 'named', '-', 'cdli:38258', '332'),
    ('P100895', 179, 'AS 1 x', 'Amherst 57', '0.3.0 0.2.0 0.3.0 0.3.0 (2.1.0)', 'named', '-', 'cdli:8213', '057'),
    ('P104567', 179, 'AS 1 x', 'AUCT 3, 356', '0.2.0 0.2.0 (0.4.0)', 'named', '-', 'cdli:11774', '356'),
    ('P320122', 179, 'AS 1 x', 'BM 22900 = SEL 34–36, p. 267 no. 9', '7.3.4', 'named', '-', 'cdli:53560', '267 no. 09'),
    ('P204225', 179, 'AS 1 x', 'BM 25960 = SEL 34–36, p. 268 no. 10', '1.0.0', 'named', '-', 'cdli:53560', '268 no. 10'),
    ('P204233', 179, 'AS 1 x', 'BPOA 1, 67', '2.1.0', 'named', '-', 'cdli:110425', '67'),
    ('P108457', 179, 'AS 1 x', 'CT 3, 19 BM 14604', '6.0.0', '-', '-', 'cdli:15906', 'pl. 19, BM 014604'),
    ('P500250', 179, 'AS 1 x', 'CTPSM 1, 59', '0.2.0', '-', '-', 'cdli:220595', '59'),
    ('P123020', 180, 'AS 1 x', 'CUSAS 16, 136', '0.3.0', '-', '-', 'cdli:172553', '136'),
    ('P109942', 180, 'AS 1 x', 'HLC 1, 64', '0.2.0', 'named', '-', 'cdli:17304', 'HLC 064 (pl. 039)'),
    ('P116149', 180, 'AS 1 x', 'MVN 11, 136', '26.4.0', '-', '-', 'cdli:23330', '136'),
    ('P118327', 180, 'AS 1 x', 'MVN 15, 47', '14.0.0', '-', '-', 'cdli:25571', '47'),
    ('P321090', 180, 'AS 1 x', 'Nisaba 10, 5', '(3.2.0)', 'named', '-', 'cdli:111214', '5'),
    ('P321137', 180, 'AS 1 x', 'Nisaba 10, 32', '5.1.0', '-', '-', 'cdli:111214', '32'),
    ('P204217', 180, 'AS 1 x', 'Nisaba 10, 35', '90.0.0', '-', '-', 'cdli:111214', '35'),
    ('P204218', 180, 'AS 1 x', 'Nisaba 10, 38', '(1.0.0)', '-', '-', 'cdli:111214', '38'),
    ('P204219', 180, 'AS 1 x', 'Nisaba 10, 42', '0.2.0', '-', '-', 'cdli:111214', '42'),
    ('P204228', 181, 'AS 1 x', 'Nisaba 10, 66', '1.0.0', 'named', 'yes', 'cdli:111214', '66'),
    ('P321140', 181, 'AS 1 x', 'Nisaba 10, 86', '0.2.0 0.2.0 0.2.0 (1.1.0)', '-', '-', 'cdli:111214', '86'),
    ('P355923', 181, 'AS 1 x', 'Nisaba 13, 8', '0.2.0 0.3.0 (1.0.0)', 'named', '-', 'cdli:137799', '8'),
    ('P355936', 181, 'AS 1 x', 'Nisaba 13, 21', '0.2.0', 'named', '-', 'cdli:137799', '21'),
    ('P355947', 181, 'AS 1 x', 'Nisaba 13, 32', '1.0.0', 'named', '-', 'cdli:137799', '32'),
    ('P355957', 181, 'AS 1 x', 'Nisaba 13, 42', '0.2.0', 'named', '-', 'cdli:137799', '42'),
    ('P374615', 181, 'AS 1 x', 'Nisaba 18, 119', '(3.4.0)', 'named', '-', 'cdli:137939', '119'),
    ('P361886', 182, 'AS 1 x', 'Nisaba 33, 855', '40.0.0', 'illegible', '-', 'cdli:234847', '855'),
    ('P378524', 182, 'AS 1 x', 'PPAC 5, 939', '1.2.0', '-', '-', 'cdli:110505', '939'),
    ('P378937', 182, 'AS 1 x', 'PPAC 5, 1105', '0.2.0', 'illegible', '-', 'cdli:110505', '1105'),
    ('P380249', 182, 'AS 1 x', 'PPAC 5, 1582', '0.2.0 0.2.0 (0.4.0)', 'named', '-', 'cdli:110505', '1582'),
    ('P131127', 182, 'AS 1 x', 'SAT 1, 17', '4.1.0', '-', '-', 'cdli:38258', '17'),
    ('P131430', 182, 'AS 1 x', 'SAT 1, 323=324', '0.3.0 0.3.0 0.2.0 (1.3.0)', 'named', 'yes', 'cdli:38258', '323 & 324'),
    ('P131432', 182, 'AS 1 x', 'SAT 1, 326', '0.2.0', 'named', '-', 'cdli:38258', '326'),
    ('P131434', 182, 'AS 1 x', 'SAT 1, 328', '3.1.4', 'named', '-', 'cdli:38258', '328'),
    ('P131436', 182, 'AS 1 x', 'SAT 1, 330', '0.2.0', 'named', 'yes', 'cdli:38258', '330'),
    ('P131437', 183, 'AS 1 x', 'SAT 1, 331', '0.2.0', 'named', '-', 'cdli:38258', '331'),
    ('P131439', 183, 'AS 1 x', 'SAT 1, 333=334', '0.2.0', 'named', 'yes', 'cdli:38258', '333 & 334'),
    ('P131440', 183, 'AS 1 x', 'SAT 1, 335', '0.2.0', '-', '-', 'cdli:38258', '335'),
    ('P131441', 183, 'AS 1 x', 'SAT 1, 336', '0.4.0 0.3.0 0.2.0 0.2.0 (2.1.0)', 'named', '-', 'cdli:38258', '336'),
    ('P204295', 183, 'AS 1 xi', 'BM 28345 = SEL 34–36, p. 268 no. 11', '5.3.0', '-', '-', 'cdli:53560', '268 no. 11'),
    ('P321092', 183, 'AS 1 xi', 'Nisaba 10, 7', '0.3.0', '-', '-', 'cdli:111214', '7'),
    ('P204296', 183, 'AS 1 xi', 'Nisaba 10, 82', '10.3.0', '-', '-', 'cdli:111214', '82'),
    ('P204294', 183, 'AS 1 xi', 'PPAC 5, 589', '15.0.0', '-', '-', 'cdli:110505', '589'),
)

MONTHS = {'ii': '02', 'v': '05', 'v–vi': '05,06', 'vii': '07', 'ix': '09',
          'x': '10', 'xi': '11', 'xidiri': '11d'}


def check_cache(cache):
    path = cache / 'notizia.pdf'
    if sha(path) != DIGEST:
        raise ValueError('Check the version of Notizia 2022')
    pages = subprocess.check_output(['pdftotext', '-layout', path, '-']).decode().split('\f')
    for pid, page, date, label, barley, seal, collated, *_ in TABLES:
        lines = pages[page - 154].splitlines()
        item = label.split(' 34–36')[0]
        starts = [i for i, line in enumerate(lines) if line.rstrip().endswith(item)]
        if len(starts) != 1:
            raise ValueError(f'Check page {page}, {pid}')
        first = starts[0]
        stop = next((i for i in range(first + 1, len(lines))
                     if re.search(r'(?:Š 48|AS 1)(?: [ivx]+(?:diri)?)? +\S', lines[i])), len(lines))
        block = ' '.join(' '.join(lines[first:stop]).split())
        observed = ('royal' if 'Royal seal:' in block else 'illegible' if 'Seal: illegible' in block
                    else 'named' if 'Seal:' in block else '-')
        if observed != seal or ('(collated)' in block) != (collated == 'yes'):
            raise ValueError(f'Check the seal and collation labels for {pid}')
        if date.split(' v–vi')[0] not in block or ('v–vi' in date and 'v–vi' not in block):
            raise ValueError(f'Check the date for {pid}')
        header = next(line for line in lines if line.startswith('Storage facility'))
        column = ' '.join(line[header.index('Barley'):header.index('Provider')]
                          for line in lines[first:stop])
        column = ' '.join(column.split()).replace('s i l a₃', 'sila₃')
        if barley not in column.replace('(k i š i b PN) ', ''):
            raise ValueError(f'Check the barley column for {pid}')


def check_date(date, catalog_date):
    """Compare explicit year and month fields, preserving intercalation."""
    year, month = date[:4], date[5:]
    expected = {'Š 48': 'Šulgi.48', 'AS 1': 'Amar-Suen.01'}[year]
    parts = re.findall(r'([^. ,]+\.\d{2})\.(\d{2}d?)\.', catalog_date)
    if not parts:
        return 'unavailable'
    if any(y != expected for y, _ in parts):
        return 'year_disagreement'
    if not month:
        return 'year_only'
    if any(m == '00' for _, m in parts):
        return 'year_only'
    if sorted(m for _, m in parts) != MONTHS[month].split(','):
        return 'month_disagreement'
    return 'year_and_month'


def context(item, pid):
    details = item['details']
    issues = item.setdefault('issues', [])
    if pid in ('P202317', 'P116566'):
        other = 'P116566' if pid == 'P202317' else 'P202317'
        details['discussion'] = NOTIZIA.at(9)
        item['relations'] = [comparison(
            other, 'loan_comparison',
            'p. 162 and n. 17. The author distinguishes two transactions with matching quantities '
            'and recipient groups, allowing the possibility of two administrative stages.')]
        if pid == 'P202317':
            details.update(carrier='tablet and fragment of clay envelope', sealing_official='Abbakala')
            issues.append(dict(kind='carrier_description',
                               detail='Notizia describes a fragment of the envelope. '
                                      'CDLI describes an unopened envelope.'))
    elif pid == 'P202613':
        details.update(discussion=NOTIZIA.at(9), carrier='envelope lost',
                       sealing_official='Lugal-zuluḫu', seal_evidence='p. 162 discussion')
    elif pid == 'P116051':
        details.update(discussion=NOTIZIA.at(11), sealing_official='Ur-Ninmug',
                       recipient='Ur-Enlila', beneficiary='Ur-Bagara')
    elif pid == 'P116556':
        details.update(discussion=NOTIZIA.at(12), sealing_official='Bau-ibgul')
    elif pid in ('P122885', 'P131434'):
        other = 'P131434' if pid == 'P122885' else 'P122885'
        details.update(discussion=NOTIZIA.at(11), sealing_official='Zina')
        item['relations'] = [comparison(
            other, 'reported_common_sealer', 'p. 164 names Zina as the official sealing both receipts.')]
        if pid == 'P131434':
            issues.append(dict(kind='date_disagreement',
                               detail='Page 164 gives month ix. Table 11 and CDLI give month x.'))
    elif pid == 'P204225':
        issues.append(dict(kind='date_disagreement',
                           detail='Note 39 gives month ix. Table 11 and CDLI give month x.'))
    if not issues:
        del item['issues']


def extract(path):
    ids = {row[0] for row in TABLES}
    cdli = {r['source_id']: r for r in read(path) if r['source_id'] in ids}
    if len(ids) != len(TABLES) or cdli.keys() != ids:
        raise ValueError('Check the 83 loan carriers')
    for pid, page, date, label, barley, seal, collated, key, reference in sorted(TABLES):
        row = cdli[pid]
        require_publication(row, key, reference)
        table = 10 if date.startswith('Š') else 11
        basis = 'Unique publication and item number'
        issues = []
        if m := re.search(r'BM (\d+)(a?)', label):
            inventory = 'BM ' + m[1].zfill(6)
            require_inventory(row, inventory)
            basis = 'British Museum inventory and exact publication entry'
            if m[2]:
                issues.append(dict(
                    kind='inventory_suffix', status='candidate',
                    detail=f'The cited inventory ends in a. CDLI gives {inventory}. '
                           'The publication anchor identifies the record.'))
        catalog_date = row['details'].get('dates_referenced', '')
        result = check_date(date, catalog_date)
        if result.endswith('disagreement'):
            issues.append(dict(kind='date_disagreement',
                               detail=f'Table {table} gives {date}. CDLI gives {catalog_date}.'))
        item = record(
            pid, NOTIZIA, page - 153, f'Table {table}, p. {page}, {label}', basis,
            details=compact(dict(
                scope='institutional barley loan', table=table, cited_as=label, date_as_published=date,
                barley_as_printed=barley, legend_label=seal if seal != '-' else None,
                collation_marked=True if collated == 'yes' else None, cdli_date=catalog_date,
                date_comparison=result, cdli_work=key, cdli_reference=reference, pdf_sha256=DIGEST)),
            issues=issues)
        item['source'] = 'glyptic_loans'
        context(item, pid)
        yield item


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/glyptic_loans.jsonl.gz')
    args = parser.parse_args()
    if args.cache:
        check_cache(args.cache)
    rows = list(extract(args.cdli))
    print(write(args.output, rows), 'loan records')
    print(Counter(r['details']['date_comparison'] for r in rows))
