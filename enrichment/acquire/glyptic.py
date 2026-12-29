"""Reviewed glyptic studies with publication, inventory and seal anchors.

The unit is the cited record. A comparison is not a join, and the
inscription on a seal is not a positive test for a matching impression.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
from typing import NamedTuple

from ..common import ROOT, compact, read, sha, write


class Study(NamedTuple):
    key: str
    designation: str
    title: str
    authors: str
    year: str
    url: str
    doi: str = ''
    rights: str = 'Copyright. Link only.'

    def at(self, page):
        return f'{self.url}#page={page}' if page else self.url


SEPOA = 'https://sepoa.fr/wp/wp-content/uploads/'
NABU_RIGHTS = 'Individual author rights. Link only. https://sepoa.fr/nabu/'
DAHL = Study(
    'avar:3:2:2851', 'AVAR 3/2, 195–256', 'Where Have All the Ur III Seals Gone?',
    'Jacob L. Dahl', '2024', 'https://www.avarjournal.com/avar/article/download/2851/2073/9303',
    '10.33182/aijls.v3i2.2851', '© 2023 Jacob L. Dahl. CC BY-NC-ND 4.0. Link only.')
WAETZOLDT = Study(
    'nabu:1989:079', 'NABU 1989/79', 'Original eines Siegels und dessen Abrollung',
    'Hartmut Waetzoldt', '1989', SEPOA + '2023/04/NABU-1989-3.pdf', rights=NABU_RIGHTS)
OWEN = Study(
    'nabu:2019:092', 'NABU 2019/92', 'On the Seal of Aba-kala, son of Ur-mes',
    'David I. Owen', '2019', SEPOA + '2023/04/NABU-2019-4.pdf', rights=NABU_RIGHTS)
MOLINA = Study(
    'nabu:2026:104', 'NABU 2026/104', 'En marge du projet KIŠIB, 3 : Burgul-Seals in the Ur III period',
    'Manuel Molina', '2026', SEPOA + '2026/10/NABU-2026-3.pdf', rights=NABU_RIGHTS)
VERDERAME = Study(
    'nabu:2006:054', 'NABU 2006/54', 'Le leggende dei sigilli neo-sumerici della collezione Kist',
    'Lorenzo Verderame', '2006', SEPOA + '2023/04/NABU-2006-3.pdf', rights=NABU_RIGHTS)
KLEIN = Study(
    'cdli:205140', 'BiOr 70/5–6, 609–632',
    'Sundry Early Mesopotamian Artifacts with Votive Inscriptions from a Private Collection',
    'Jacob Klein and Ori Brenner', '2013', 'https://www.academia.edu/37182283/BIOR700506_Klein_Brenner_pdf',
    '10.2143/BIOR.70.5.3013234')
LEIDEN = Study(
    'bior:75:leiden', 'BiOr 75/3–4, 283–286', 'Two Ur III texts in the De Liagre Böhl collection at Leiden',
    'D. J. M. Ngan-Tillard and R. de Boer', '2018',
    'https://repository.tudelft.nl/file/File_26c5bc24-6909-4b0d-9b5b-6ff254ef372f',
    '10.2143/BIOR.75.3.3285888')
DELFT = Study(
    'tudelft:outlook:2018:07', 'Delft Outlook, July 2018', 'Cuneiform in a scanner',
    'Jos Wassink', '2018', 'https://www.tudelft.nl/en/delft-outlook/articles/cuneiform-in-a-scanner/')
PATTERSON = Study(
    'penn:2018:patterson', 'University of Pennsylvania dissertation',
    'Elements of the Neo-Sumerian Military', 'Daniel William Patterson', '2018',
    'https://www.academia.edu/38149336/Patterson_2018_Elements_of_the_Neo_Sumerian_Military_pdf')


# The PDF page precedes the printed locator in each check. Source PDFs
# remain outside the deposit. The identifiers also serve as review anchors.
CHECKS = {
    'avar.pdf': (
        '3e76ccb5b45523310951c4cef3edee3cc70f34b212b31a4de96964a1ca582659',
        {6: ('P492207', 'P474625', 'S007848'), 7: ('confirm Waetzoldt',),
         31: ('P465346', 'P477993'), 32: ('P430635',),
         51: ('P109373', 'P108776', 'S001607', 'S001608', 'S001609', 'P473152'),
         54: ('P477993', 'S012061'), 55: ('P119663', 'S005723'), 58: ('P474633',)}),
    'NABU-1989-3.pdf': (
        '416b218a24609e4b2c39a1200f7a58793a59f568fccb8106cc1e8702ccc2440a',
        {23: ('T. 155', 'Nr. 382', 'Eva Braun')}),
    'NABU-2019-4.pdf': (
        'ff73d8e82ab2b70249da0637e4efa68a63c65c1661626f68da8524ad760d6c52',
        {12: ('Aba-kala',), 13: ('P145897', '038117', 'S001532', '616')}),
    'NABU-2026-3.pdf': (
        'e28f1e4ef5194397fc42c6eb258041ba261acf8b1424e5edccf518f6c65c2b69',
        {36: ('Sale Documents no. 125 (BDTNS 031635)', 'Uncertain provenance: BDTNS 209283'),
         37: ('tentative',)}),
    'NABU-2006-3.pdf': (
        '952292c8a0c422ca7583d0886f6ac5e04cfb9cbf7ce90d6a59278bad0296474b',
        {2: ('TCTI 1, 721', 'iv 6')}),
}


def check_cache(cache):
    """Verify anchors and collect *all* BDTNS numbers from Molina's note."""
    numbers = set()
    for name, (digest, marks) in CHECKS.items():
        path = cache / name
        if sha(path) != digest:
            raise ValueError(f'Check version of {name}')
        pages = subprocess.check_output(['pdftotext', '-layout', path, '-']).decode().split('\f')
        if name == 'NABU-2026-3.pdf':
            article = ' '.join(' '.join(pages[35:38]).split())
            note = article.split('104) En marge', 1)[1].split('105) En marge', 1)[0]
            numbers = set(re.findall(r'\bBDTNS (\d{6})\b', note))
            if len(numbers) != 57:
                raise ValueError('Check the BDTNS number list in NABU 2026/104')
        for page, anchors in marks.items():
            body = ' '.join(pages[page - 1].split())
            if not all(anchor in body for anchor in anchors):
                raise ValueError(f'Check locators in {name}, page {page}')
    return numbers


def require_inventory(row, inventory):
    if row.get('object', {}).get('museum_no') != inventory:
        raise ValueError(f'Check inventory for {row["source_id"]}')


def require_code(row, scheme, value):
    if not any((i['scheme'], i['value']) == (scheme, value) for i in row.get('identifiers', ())):
        raise ValueError(f'Check {scheme} {value} for {row["source_id"]}')


def require_publication(row, key, reference):
    if not any((p['key'], p.get('reference')) == (key, reference) for p in row.get('publications', ())):
        raise ValueError(f'Check {key} {reference} for {row["source_id"]}')


def impression(row, symbol, target):
    links = [r for r in row.get('relations', ()) if r['kind'] == 'impression_of'
             and r.get('symbol') == symbol and r['target'] == target]
    if len(links) != 1 or symbol == 'S999999' or target == 'P533185':
        raise ValueError(f'Check impression {row["source_id"]}, {symbol}, {target}')
    return links[0]


def publication(study, page, reference, kind='study'):
    return compact(dict(
        key=study.key, designation=study.designation, title=study.title, authors=study.authors,
        year=study.year, url=study.at(page), reference=reference, type=kind, doi=study.doi,
        rights=study.rights))


def record(pid, study, page, reference, basis, **fields):
    return dict(source='glyptic', source_id=pid, url=study.at(page), status='confirmed',
                basis=basis, publications=[publication(study, page, reference)], **fields)


def comparison(target, kind, evidence, status='asserted', in_scope=True, **details):
    return dict(kind=kind, target=target, target_scheme='cdli', target_in_corpus=in_scope,
                identity_merge=False, evidence=evidence, status=status, **details)


def dahl(cdli):
    for pid, page, locator, symbol, inventory, scope in (
        ('P465346', 31, 'p. 225 n. 139', 'S006502', 'Brenner 004', 'physical seal'),
        ('P430635', 32, 'p. 226 n. 140', 'S000539', None, 'seal known from impressions'),
        ('P474633', 58, 'pp. 251–252, WAS II 391', 'S007856', 'BM 089187', 'physical seal'),
    ):
        row = cdli[pid]
        require_code(row, 'cdli_seal', symbol)
        if inventory:
            require_inventory(row, inventory)
        detail = dict(scope=scope, cdli_seal_no=symbol)
        if pid == 'P465346':
            detail['classification'] = 'ARAD₂-zu seal'
        elif pid == 'P430635':
            detail['classification'] = 'in-na-ba (royal gift) seal'
        else:
            require_publication(row, 'cdli:1662824', '391')
            detail.update(period_proposal='Ur III', dating_status='candidate')
        yield record(pid, DAHL, page, locator, 'Printed P number checked against the seal record',
                     details=detail)

    for pid, symbol, owner in (
        ('P454317', 'S001607', 'Ig-gu-u₂'),
        ('P454318', 'S001608', 'Lu₂-Nanna'),
        ('P454319', 'S001609', 'Wa-wa'),
    ):
        require_code(cdli[pid], 'cdli_seal', symbol)
        yield record(pid, DAHL, 51, 'p. 245, comparison with Buchanan 1966 no. 466',
                     'Exact unsuffixed seal code', details=dict(
                         scope='composite seal', cdli_seal_no=symbol, owner_as_reported=owner,
                         inscription_lines=4, compared_seal='P473152',
                         comparison='No exact fit for the proposed name in the surviving traces.',
                         qualification='The article does not assign individual carriers to this code.'))

    for pid, inventory, target, symbol, scene, explanation in (
        ('P108776', 'NMC 05407', 'P537550', 'S001608.1', 'Presentation',
         'Dahl excludes a match because the scenes differ.'),
        ('P109373', 'AO 12989', 'P537551', 'S001608.2', 'Adoration',
         'The scene prompted comparison, but Dahl rules out an exact match on inspection.'),
    ):
        require_inventory(cdli[pid], inventory)
        link = impression(cdli[pid], symbol, target)
        yield record(pid, DAHL, 51, 'p. 245, comparison with Buchanan 1966 no. 466',
                     'Printed P number and museum inventory', details=dict(
                         scope='impression on carrier', cdli_seal_no=symbol, scene=scene,
                         cdli_link_id=link['link_id'], compared_seal='P473152',
                         compared_seal_no='S006897', comparison=explanation),
                     relations=[comparison('P473152', 'rejected_seal_match', explanation,
                                           in_scope=False, compared_object='Buchanan 1966 no. 466')])

    # The author explicitly discusses the two scene types and different
    # dedications. The description on the carrier also names the seal ID.
    require_inventory(cdli['P477993'], 'YBC 09685')
    require_inventory(cdli['P119663'], 'BM 012266')
    require_code(cdli['P477993'], 'cdli_seal', 'S012061')
    require_code(cdli['P458433'], 'cdli_seal', 'S005723')
    impression(cdli['P119663'], 'S005723', 'P458433')
    for pid, scope, scene, dedication, compared in (
        ('P477993', 'physical seal', 'Presentation', 'Gudea', 'P119663'),
        ('P119663', 'impression on carrier', 'Adoration', 'Šulgi', 'P477993'),
        ('P458433', 'composite seal', 'Adoration', 'Šulgi', 'P477993'),
    ):
        detail = dict(scope=scope, scene=scene, dedication=dedication,
                      compared_record=compared, compared_name='Sipa-Ningirsuke-ipa')
        if pid == 'P477993':
            detail.update(period_proposal='pre-Ur III', dating_status='candidate')
        yield record(pid, DAHL, 54 if pid == 'P477993' else 55, 'pp. 248–249, ENES 538 and BM 012266',
                     'Printed P number or explicit seal code checked against CDLI', details=detail,
                     relations=[comparison(compared, 'seal_comparison',
                                           'Dahl compares the names and distinguishes the scenes and dedications.')])

    pid = 'P492207'
    require_inventory(cdli[pid], 'AO 04213')
    require_publication(cdli[pid], 'cdli:99', 'T.155')
    link = impression(cdli[pid], 'S007848', 'P474625')
    if link.get('target_museum_no') != 'BM 018830':
        raise ValueError('Check the inventory of the reported physical seal')
    result = record(
        pid, DAHL, 6, 'pp. 200–201, match 1, nn. 22–28',
        'P number, AO inventory, Delaporte entry and CDLI impression link',
        details=dict(scope='envelope impression', carrier='AO 04213', envelope_state='unopened',
                     physical_seal='BM 018830', physical_seal_no='S007848', cdli_link_id=link['link_id'],
                     earlier_check='Eva Braun compared the Louvre impression with Collon’s published seal.',
                     subsequent_check='Dahl reports comparing images of the two objects.',
                     earlier_objection='Hallo lacked an image of the carrier. Mayr accepted Waetzoldt’s attribution.'),
        relations=[comparison('P474625', 'physical_seal_match',
                              'Waetzoldt 1989/79 and Dahl 2024, match 1', in_scope=False,
                              inventory='BM 018830', symbol='S007848')])
    result['publications'].append(publication(WAETZOLDT, 23, 'p. 55, no. 79, T. 155 and WAS II 382'))
    yield result


def molina_numbers(bdtns, numbers=None):
    # Include the whole list, even the entries outside the Girsu heading.
    # CDLI does not always carry the reverse BDTNS link.
    expected = {'031635': 'P129981', '209283': 'P423472'}
    matches = {}
    for row in read(bdtns):
        if row['status'] != 'confirmed':
            continue
        for item in row.get('identifiers', ()):
            if item['scheme'] != 'bdtns' or item['value'] not in (numbers or expected):
                continue
            number = item['value']
            if number in matches:
                raise ValueError(f'Ambiguous BDTNS number in NABU 2026/104: {number}')
            matches[number] = row['source_id']
            require_publication(row, 'bdtns:B007746', '104')
    if matches != expected:
        raise ValueError(f'Review the in-corpus references in NABU 2026/104: {matches}')
    return matches


def short_notes(cdli, sales):
    pid = 'P145897'
    require_code(cdli[pid], 'bdtns', '038117')
    require_publication(cdli[pid], 'cdli:52241', '616 5')
    result = record(
        pid, OWEN, 13, 'pp. 164–165, no. 92, Studies Greenfield 616, lines 1–23',
        'Printed P number, BDTNS number and publication page',
        details=dict(scope='tablet', seal_discussed='S001532', reported_seal_owner='Aba-kala, son of Ur-mes',
                     role='maškim', role_locator='line 14', impression_reported=False,
                     qualification='Owen proposes a personal connection from the name and patronymic. '
                                   'The photograph illustrates the separate seal.'))
    result['resources'] = [dict(kind='transliteration', url=OWEN.at(13), locator='p. 165, lines 1–23',
                               credit=OWEN.authors, rights=OWEN.rights)]
    yield result

    pid = sales['031635']
    require_code(cdli[pid], 'bdtns', '031635')
    require_publication(cdli[pid], 'cdli:52983', 'no. 125')
    link = impression(cdli[pid], 'S005308', 'P458018')
    yield record(
        pid, MOLINA, 36, 'p. 180, no. 104, Sale Documents, Girsu',
        'BDTNS identifier and FAOS 17 item number', details=dict(
            scope='impression on sale document', cited_as='Sale Documents no. 125',
            bdtns='031635', classification='burgul (ad hoc) seal', classification_status='candidate',
            cdli_link_id=link['link_id'], qualification='The impression might omit part of the design. '
            'Manufacture for the particular transaction remains uncertain.', qualification_url=MOLINA.at(37)))

    pid = sales['209283']
    require_inventory(cdli[pid], 'Alderfer 01')
    yield record(
        pid, MOLINA, 36, 'p. 180, no. 104, Sale Documents, Uncertain provenance',
        'Printed BDTNS number, matching sale document and seal reference in BDTNS', details=dict(
            scope='impression on sale document', bdtns='209283',
            classification='burgul (ad hoc) seal', classification_status='candidate',
            qualification='Molina lists this sale among those of uncertain provenance. '
            'The identification of an ad hoc seal remains tentative.', qualification_url=MOLINA.at(37)))

    pid = 'P110590'
    require_publication(cdli[pid], 'cdli:1648545', '721')
    yield record(
        pid, VERDERAME, 2, 'p. 54 n. 7, TCTI 1, 721, reverse iv 6',
        'Unique TCTI 1 number and Girsu attribution', details=dict(
            scope='onomastic comparison', compared_seal='Kist 163',
            qualification='The author cites a name on the tablet as a parallel for a reading of the seal.'))


def brenner(cdli):
    pid = 'P465346'
    require_inventory(cdli[pid], 'Brenner 004')
    require_code(cdli[pid], 'cdli_seal', 'S006502')
    require_publication(cdli[pid], 'cdli:205140', '613-614, 621-622, 626-628 no. 04')
    item = record(
        pid, KLEIN, None, 'A4, 613–614, fig. 4a, 621–622, C4, 626–628',
        'Exact numbered publication and collection inventory',
        object=dict(artifact_type='cylinder seal', museum_no='Brenner 004',
                    dimensions='32 × 19 mm', material='green stone, possibly chlorite',
                    preservation='Very good. The middle of the inscription is worn.'),
        details=dict(scope='physical seal', inscription_lines=8, scene='Presentation',
                     motifs=['lion standard', 'two goddesses wearing necklaces'],
                     dedication='Šū-Suen', attribution='Gudea, son of Gu-dudu',
                     title_reading_status='candidate', examination='Stereomicroscopy and computed tomography',
                     drilling='Two bore openings, slightly misaligned', ct_credit='Inbal Biton, Weizmann Institute',
                     bore_diameters_mm=[[4.5, 3.7], [4.4, 3.4]], bore_locator='C4, n. 40'))
    item['resources'] = [
        dict(kind='photo', url=KLEIN.url, locator='fig. 4a', credit='Ori Brenner', rights=KLEIN.rights),
        dict(kind='transliteration', url=KLEIN.url, locator='A4, 613–614', credit=KLEIN.authors,
             rights=KLEIN.rights),
        dict(kind='translation', url=KLEIN.url, locator='A4, 613–614', credit=KLEIN.authors,
             language='en', rights=KLEIN.rights),
    ]
    return item


def leiden(cdli):
    for pid, inventory, seal, target, page, date, details in (
        ('P525001', 'LB 2640', 'S004342', 'P457052', 2, 'Amar-Suen 4',
         dict(seal_owner='Ur-Abba', seal_owner_occupation='scribe', subject='sesame receipt',
              envelope_quantity_l=15280, inner_quantities_l=[11050, 4230])),
        ('P525003', 'LB 2720', 'S006439', 'P464068', 3, 'Šulgi 27, month XII',
         dict(seal_owner='Ur-Babi', seal_user='Aba-lugal-mugin', subject='barley receipt',
              envelope_quantity_l=900, inner_quantities_l=[900])),
    ):
        row = cdli[pid]
        require_inventory(row, inventory)
        if not any('de Liagre Böhl' in name for name in row['object']['collection']):
            raise ValueError(f'Check Leiden collection for {pid}')
        link = impression(row, seal, target)
        detail = dict(scope='envelope and inner tablet', cdli_link_id=link['link_id'],
                      scene='Introduction before a seated deity', date_as_published=date,
                      cdli_date=row['details'].get('dates_referenced'), **details)
        item = record(pid, LEIDEN, page, inventory + ', pp. 284–286' if page == 3 else inventory + ', p. 284',
                      'Exact inventory in the De Liagre Böhl collection', details=compact(detail))
        if page == 3:
            if detail['cdli_date'] != 'Šulgi.48.11.00':
                raise ValueError('Check date of LB 2720')
            item['issues'] = [
                dict(kind='date_disagreement', detail='BiOr gives Šulgi 27, month XII. CDLI gives Šulgi.48.11.00.'),
                dict(kind='carrier_description', detail='BiOr describes an envelope and inner tablet. '
                     'The CDLI object type is tablet.'),
                dict(kind='seal_reading', detail='The published seal reading differs from the registered ATF. '
                     'The published reading leaves much of the second and third lines undeciphered.'),
            ]
        else:
            item['publications'].append(publication(DELFT, None, 'Scan procedure and fresh sesame receipt'))
            item['details']['scan_report'] = dict(
                url=DELFT.url, status='candidate', method='X-ray micro-CT',
                basis='The report mentions the same collection, parties and quantities, without an inventory.',
                duration_minutes=90, xray_recordings=1140, resolution_um=30, dataset_gb=8.2)
            item['resources'] = [dict(
                kind='photo', url=DELFT.url, status='candidate', credit='Sam Rentmeester',
                locator='Photographs of the scanner and reconstruction process', rights=DELFT.rights)]
        yield item


def military(cdli):
    """Keep title comparisons on the carrier and the legend separate."""
    for pid, key, ref, symbol, target, tablet, seal, locator in (
        ('P108833', 'cdli:16269', '41', 'S003999', 'P456709',
         'lu2-kiĝ2-gi4-a lugal', 'lu2-kas4', 'p. 491, Girsu, DAS 41, and p. 493 n. 1426'),
        ('P131140', 'cdli:38258', '31', 'S004232', 'P456942',
         'lu2-ĝištukul', 'lu2-kas4', 'p. 494, table 53, SAT 1, 31'),
        ('P133094', 'cdli:39298', '3898', 'S006081', 'P458791',
         'šakkan6', 'lu2-kas4', 'p. 494, table 53, TCTI 2, 3898'),
        ('P133055', 'cdli:39298', '3859', 'S004223', 'P456933',
         'lu2-ĝištukul', 'aga3-us2 lugal', 'p. 324, table 34, and pp. 523–524, TCTI 2, 3859'),
    ):
        row = cdli[pid]
        require_publication(row, key, ref)
        link = impression(row, symbol, target)
        item = record(
            pid, PATTERSON, None, locator, 'Printed P number and numbered publication',
            details=dict(scope='title comparison', tablet_title=tablet, legend_title=seal,
                         cdli_link_id=link['link_id']))
        if pid == 'P133055':
            item['details']['reading_note'] = 'The discussion on p. 524 gives the shorter aga3-us2.'
            item['resources'] = [dict(kind=kind, url=PATTERSON.url, credit=PATTERSON.authors,
                                     rights=PATTERSON.rights, locator='pp. 523–524, TCTI 2, 3859')
                                 for kind in ('transliteration', 'translation')]
        yield item

    pid = 'P108504'
    require_publication(cdli[pid], 'cdli:15969', 'pl. 16, BM 017765')
    yield record(
        pid, PATTERSON, None, 'p. 524, CT 7, pl. 16, col. i 1–4',
        'Printed P number and plate number', details=dict(
            scope='documentary reference', seal_reference='Governor of Girsu',
            qualification='The discussion cites approval in the text and a conveyance by Šu-Enlila. '
                          'The cited passage does not identify a physical impression.'),
        resources=[dict(kind=kind, url=PATTERSON.url, locator='p. 524, col. i 1–4',
                        credit=PATTERSON.authors, rights=PATTERSON.rights)
                   for kind in ('transliteration_excerpt', 'translation_excerpt')])

    pid = 'P131349'
    require_publication(cdli[pid], 'cdli:38258', '240')
    link = impression(cdli[pid], 'S004704', 'P457414')
    if cdli[pid]['details'].get('dates_referenced') != 'Šulgi.36.06.00 (Reichskalender)':
        raise ValueError(f'Check catalogue date for {pid}')
    yield record(
        pid, PATTERSON, None, 'p. 234 n. 740, SAT 1, 240',
        'Printed P number and SAT 1 item number',
        details=dict(scope='seal-based dating argument', cdli_link_id=link['link_id'],
                     seal_owner='Ur-Šugalama, son of Dada', seal_owner_occupation='scribe',
                     date_proposal='Amar-Suen 9', dating_status='candidate',
                     argument='The author dates the other impressions to Šu-Suen 3 through Ibbi-Suen 9. '
                              'He favors the later of two readings of the year name.'),
        issues=[dict(kind='date_disagreement', status='candidate',
                     detail='Patterson proposes Amar-Suen 9. CDLI gives Šulgi 36, month VI.')])


def extract(path, bdtns=ROOT / 'evidence/bdtns.jsonl.gz', numbers=None):
    sales = molina_numbers(bdtns, numbers)
    targets = {
        'P465346', 'P430635', 'P474633', 'P454317', 'P454318', 'P454319', 'P108776', 'P109373',
        'P477993', 'P119663', 'P458433', 'P492207', 'P145897', *sales.values(), 'P110590',
        'P525001', 'P525003', 'P108833', 'P131140', 'P133094', 'P133055', 'P108504', 'P131349',
    }
    cdli = {r['source_id']: r for r in read(path) if r['source_id'] in targets}
    rows = [*dahl(cdli), *short_notes(cdli, sales), brenner(cdli), *leiden(cdli), *military(cdli)]
    return sorted(rows, key=lambda row: (row['source_id'], row['publications'][0]['key']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--bdtns', type=Path, default=ROOT / 'evidence/bdtns.jsonl.gz')
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/glyptic.jsonl.gz')
    args = parser.parse_args()
    numbers = check_cache(args.cache) if args.cache else None
    print(write(args.output, extract(args.cdli, args.bdtns, numbers)), 'glyptic observations')
