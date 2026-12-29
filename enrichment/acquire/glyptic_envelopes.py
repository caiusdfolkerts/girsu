"""Fiette on the sealed grain receipt, and Tsouparopoulou on Namnine-hedu."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess

from ..common import ROOT, read, sha, write
from .glyptic import (NABU_RIGHTS, SEPOA, Study, comparison, impression, record,
                      require_code, require_inventory, require_publication)


FIETTE = Study(
    'cdli:230887', 'NABU 2018/60', 'Une enveloppe fermée d’Ur III d’une collection privée',
    'Baptiste Fiette', '2018', SEPOA + '2023/04/NABU-2018-3.pdf', rights=NABU_RIGHTS)
PRINCESS = Study(
    'cdli:1650159', 'JCS 60, 7–13', 'Namnine-Hedu, Yet Another Ur III Princess',
    'Christina Tsouparopoulou', '2008',
    'https://www.academia.edu/503148/Namnine_Hedu_Yet_Another_Ur_III_Princess',
    '10.1086/jcs25608618')
RECEIPT = 'P512843'
COMPOSITE = 'P458550'
SEAL = 'S005840'


def check_cache(cache):
    path = cache / 'NABU-2018-3.pdf'
    if sha(path) != '5f55a5ad1ce9474b61c774c7003691c37f47f202bfa53090aaa39bd33b1d7ffd':
        raise ValueError('Check NABU 2018/3 version')
    pages = subprocess.check_output(['pdftotext', '-layout', path, '-']).decode().split('\f')
    for num, marks in (
        (10, ['120 gur', '3,7 x 4,5 cm', 'Dugazida', 'Ur-Lamma']),
        (12, ['MVN 5 206', 'ITT 3 4901', 'MVN 12 94', 'PPAC 5 1216', 'TUT 263']),
        (13, ['Chalendar', 'Jacquet', 'BM 27803a', 'p. 84 no 26']),
    ):
        text = ' '.join(pages[num - 1].split())
        if not all(mark in text for mark in marks):
            raise ValueError(f'Check NABU 2018/3, PDF page {num}')
    images = subprocess.check_output(['pdfimages', '-f', '11', '-l', '11', '-list', path]).decode()
    if not any(line.split()[:5] == ['11', '0', 'image', '1373', '2014'] for line in images.splitlines()):
        raise ValueError('Check photograph on printed page 101')


def receipt(cdli):
    row = cdli[RECEIPT]
    require_inventory(row, 'Anonymous 512843')
    require_publication(row, FIETTE.key, None)
    size = row['object']['dimensions']
    if (size['unit'], float(size['width']), float(size['height'])) != ('mm', 37, 45):
        raise ValueError('Check published envelope dimensions')
    if row['details']['dates_referenced'] != 'Amar-Suen.07.02.00':
        raise ValueError('Check receipt date')
    link = impression(row, SEAL, COMPOSITE)
    require_code(cdli[COMPOSITE], 'cdli_seal', SEAL)
    require_publication(cdli[COMPOSITE], 'cdli:1652454', '084 no. 26')
    item = record(
        RECEIPT, FIETTE, 10, 'pp. 100–103, no. 60',
        'Unique CDLI citation, date, dimensions and named impression link',
        object=dict(artifact_type='closed envelope', collection='Private collection',
                    dimensions='3.7 × 4.5 cm', provenience='Girsu'),
        details=dict(scope='envelope and impression', date_as_published='Amar-Sin 7, month II',
                     date_bce_as_published='2040', subject='Grain receipt', quantity_royal_gur=120,
                     source_person='Dugazida', intermediary='Umani', seal_owner='Ur-Lamma, son of Arad-mu',
                     recipient_proposal='Ur-Lamma', recipient_status='candidate',
                     qualification='The envelope does not name the recipient. The author proposes the sealer.',
                     cdli_link_id=link['link_id'], seal_legend_edition=True))
    item['publications'][0]['type'] = 'edition'
    item['resources'] = [
        dict(kind='transliteration', url=FIETTE.at(10), locator='p. 100, envelope and seal',
             credit=FIETTE.authors, rights=FIETTE.rights),
        dict(kind='translation', url=FIETTE.at(10), locator='p. 100, envelope and seal',
             credit=FIETTE.authors, rights=FIETTE.rights, language='fr'),
        dict(kind='photo', url=FIETTE.at(11), locator='p. 101', face='envelope, multiple views',
             credit='V. Chalendar and A. Jacquet', rights='Link only. See credits on p. 103.'),
    ]
    item['relations'] = [
        comparison('P133127', 'same_archive_report', 'Fiette assigns the two closed envelopes to one archive.'),
        comparison('P116356', 'transaction_parallel', 'Fiette compares the grain receipts and their seals.')]
    yield item
    yield record(
        COMPOSITE, FIETTE, 10, 'p. 100, seal description and p. 103 nn. 2–3',
        'Fischer ZA 82 no. 26 and reciprocal CDLI links on three cited carriers',
        details=dict(scope='composite seal', described_impression=RECEIPT, seal_owner='Ur-Lamma, son of Arad-mu',
                     legend_columns=[2, 1], scene='Contest', motifs=['deity and ibex',
                     'warrior deity and human-headed bull attacking a lion'],
                     earlier_drawings=['Pinches 1915, Berens no. 26', 'Fischer 1992, ZA 82 p. 84 no. 26']))
    for pid, key, ref, loc, name in (
        ('P105737', 'cdli:13235', '026', 'p. 103 n. 2', 'Berens 26'),
        ('P116356', 'cdli:23579', '94', 'p. 102 and p. 103 n. 3', 'MVN 12, 94'),
    ):
        require_publication(cdli[pid], key, ref)
        carrier = impression(cdli[pid], SEAL, COMPOSITE)
        yield record(pid, FIETTE, 13 if pid == 'P105737' else 12, loc + ', ' + name,
                     'Exact publication and reciprocal CDLI impression link',
                     details=dict(scope='impression on carrier', cdli_link_id=carrier['link_id']),
                     relations=[comparison(RECEIPT, 'same_seal_report',
                                           'Fiette cites the earlier impression of this seal.', symbol=SEAL)])


def witnesses(cdli):
    for pid, key, reference, name, comment in (
        ('P114426', 'cdli:21545', '206', 'MVN 5, 206',
         'A different seal of Ur-Lamma with a presentation scene. Fiette cites Sollberger, pl. 46.'),
        ('P111027', 'cdli:18242', '4901', 'ITT 3, 4901',
         'One of two carriers cited for a third, aniconic seal.'),
        ('P141835', 'cdli:111260', '4', 'UNT 4',
         'One of two carriers cited for a third, aniconic seal.'),
        ('P133128', 'cdli:39298', '3932', 'TCTI 2, 3932',
         'Cited for the office of temple administrator.'),
        ('P114698', 'cdli:21834', '245', 'MVN 6, 245',
         'Cited for the office of temple administrator.'),
        ('P108814', 'cdli:16269', '17', 'DAS 17',
         'Cited for the office of temple administrator.'),
        ('P133408', 'cdli:39298', '4247', 'TCTI 2, 4247',
         'Cited for the office of temple administrator.'),
        ('P116762', 'cdli:23579', '500', 'MVN 12, 500',
         'The author proposes a fuller title for the official.'),
        ('P145725', 'cdli:39028', '220', 'TCS 1, 220',
         'A different father’s name complicates the identification of the official.'),
        ('P379247', 'cdli:110505', '1216', 'PPAC 5, 1216',
         'Receipt of hides from Dugazida by Ur-Lamma.'),
        ('P133127', 'cdli:39298', '3931', 'TCTI 2, 3931',
         'A closed envelope for 420 royal gur of grain bearing Dugazida’s seal.'),
        ('P135857', 'cdli:42566', '263', 'TUT 263',
         'A comparison for the association of Dugazida with the temple of Ningishzida.'),
        ('P206065', 'cdli:110505', '673', 'PPAC 5, 673',
         'A comparison for Umani as intermediary, with uncertain personal identification.'),
        ('P379683', 'cdli:110505', '1330', 'PPAC 5, 1330',
         'A comparison for Umani as intermediary, with uncertain personal identification.'),
    ):
        row = cdli[pid]
        require_publication(row, key, reference)
        item = record(pid, FIETTE, 12, 'p. 102, ' + name, 'Unique numbered publication reference',
                      details=dict(scope='comparison', observation=comment, compared_receipt=RECEIPT))
        if pid == 'P133127':
            item['relations'] = [comparison(
                RECEIPT, 'same_archive_report', 'Fiette assigns the two closed envelopes to one archive.')]
            item['resources'] = [dict(kind='transliteration', url=FIETTE.at(12), locator='p. 102, seal legend',
                                     credit=FIETTE.authors, rights=FIETTE.rights, scope='seal legend only'),
                                 dict(kind='translation', url=FIETTE.at(12), locator='p. 102, seal legend',
                                      credit=FIETTE.authors, rights=FIETTE.rights, scope='seal legend only',
                                      language='fr')]
        if pid == 'P114426':
            # The article distinguishes scenes on these carriers, whereas
            # CDLI reuses one code. The comparison remains unresolved.
            link = impression(row, 'S004994', 'P457704')
            item['issues'] = [dict(kind='seal_scope_disagreement', detail=(
                'The presentation scene and the aniconic seal are distinct in Fiette. '
                'CDLI records S004994 here and on ITT 3, 4901 and UNT 4.'))]
            item['details']['cdli_link_id'] = link['link_id']
        if pid in ('P111027', 'P141835'):
            item['details']['cdli_link_id'] = impression(row, 'S004994', 'P457704')['link_id']
            item['relations'] = [comparison(
                'P141835' if pid == 'P111027' else 'P111027',
                'same_seal_report', 'Fiette cites both carriers for the aniconic seal.', symbol='S004994')]
        yield item


def provenience(cdli, museum, oracc):
    pid = 'P205333'
    require_inventory(cdli[pid], 'BM 027803')
    require_inventory(museum[pid], '27803,a')
    require_inventory(oracc[pid], 'BM 027803a')
    link = impression(cdli[pid], 'S005045', 'P478007')
    yield record(
        pid, FIETTE, 13, 'p. 103 n. 7, CBT 3 BM 27803a',
        'Suffixed museum and ePSD2 inventory, with an unsuffixed CDLI record',
        object=dict(provenience='Umma'), details=dict(
            scope='provenience reassessment', cited_inventory='BM 27803a',
            cited_seal='S000401', cdli_link_id=link['link_id'], cdli_seal_no='S005045'),
        issues=[dict(kind='provenience_disagreement', detail='Fiette argues for Umma. CDLI gives Girsu.'),
                dict(kind='seal_code_disagreement', detail='Fiette refers to S000401. '
                     'The CDLI link on the unsuffixed inventory points to S005045.'),
                dict(kind='component_suffix', detail='The museum catalogue association remains a candidate.')])
    require_publication(cdli['P500371'], 'cdli:220595', '233')
    yield record('P500371', FIETTE, 13, 'p. 103 n. 8, CTPSM 1, 233', 'Unique publication reference',
                 details=dict(scope='onomastic comparison', cited_name='Umani'))


def princess(cdli):
    require_inventory(cdli['P318721'], 'BM 019254')
    require_publication(cdli['P318721'], PRINCESS.key, 'JCS 60, 12')
    require_inventory(cdli['P107085'], 'BM 020776')
    require_publication(cdli['P107085'], 'cdli:14388', '206')
    for pid, locator, comment in (
        ('P318721', 'p. 12, BM 19254, nn. 22–23',
         'The author considers a possible identification with the princess and credits Molina’s collation.'),
        ('P107085', 'p. 12, BM 020776, nn. 19–21',
         'The author distinguishes the woman here from the princess and qualifies the suggested year.'),
    ):
        item = record(pid, PRINCESS, None, locator,
                      'Printed British Museum inventory and CDLI publication reference',
                      details=dict(scope='onomastic comparison', observation=comment,
                                   related_seal_carriers=['BM 115807', 'Kyoto 18']))
        if pid == 'P107085':
            item['resources'] = [dict(kind='translation', url=PRINCESS.url, locator='p. 12, BM 020776',
                                      language='en', credit='Anonymous reviewer, cited by C. Tsouparopoulou',
                                      rights=PRINCESS.rights)]
        yield item


def extract(directory):
    targets = {RECEIPT, COMPOSITE, 'P105737', 'P116356', 'P114426', 'P111027', 'P141835',
               'P133128', 'P114698', 'P108814', 'P133408', 'P116762', 'P145725', 'P379247',
               'P133127', 'P135857', 'P206065', 'P379683', 'P205333', 'P500371', 'P318721', 'P107085'}
    cdli = {r['source_id']: r for r in read(directory / 'cdli.jsonl.gz') if r['source_id'] in targets}
    museum = {r['source_id']: r for r in read(directory / 'bm.jsonl.gz') if r['source_id'] == 'P205333'}
    oracc = {r['source_id']: r for r in read(directory / 'oracc.jsonl.gz') if r['source_id'] == 'P205333'}
    rows = [*receipt(cdli), *witnesses(cdli), *provenience(cdli, museum, oracc), *princess(cdli)]
    for item in sorted(rows, key=lambda row: row['source_id']):
        item['source'] = 'glyptic_envelopes'
        if item['source_id'] == 'P205333':
            item['status'] = 'candidate'
        yield item


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=ROOT / 'evidence')
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/glyptic_envelopes.jsonl.gz')
    args = parser.parse_args()
    if args.cache:
        check_cache(args.cache)
    print(write(args.output, extract(args.inputs)), 'envelope and seal study observations')
