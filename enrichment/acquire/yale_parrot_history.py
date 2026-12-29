"""Published references in Parrot's history of Lagash, pp. 220–232."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re

from ..common import ROOT, read, write
from .yale_parrot import AUTHOR, RIGHTS, TITLE, citation, row, scan

# These are Parrot's groupings and historical names. A list under a reign
# describes the scope of his discussion, which can include texts with more
# than one date. It does not replace the date on a particular edition.
REFERENCES = (
    (220, 'Ur-abba and the year name about movement from below to above', 'RTC', '261 263'),
    (220, 'n. 326, reference for Ur-abba', 'AO', '3331'),
    (220, 'Ur-abba and the year name for the temple of Ninsun', 'RTC', '265'),
    (220, 'n. 330, foundation nails found in 1932 in disturbed soil', 'AO', '15304 15305 15306'),
    (221, 'n. 334, seal E, royal title of Dungi', 'AO', '4164'),
    (221, 'n. 334, seal D, royal title of Dungi', 'RTC', '417'),
    (221, 'n. 334, seal F, royal title of Dungi', 'RTC', '418'),
    (221, 'n. 341, foundation nail found in 1932', 'AO', '15302'),
    (221, 'n. 342, years of Dungi', 'CT', '12912 12934 12939'),
    (222, 'n. 348, dedication to Dungi', 'AO', '4198'),
    (222, 'n. 349, dedication to Dungi', 'RTC', '417'),
    (222, 'n. 350, dedication to Dungi', 'AO', '4164'),
    (222, 'n. 351, dedication to Dungi', 'RTC', '418'),
    (222, 'n. 351, dedication to Dungi', 'ITT 4', '7217 7241'),
    (222, 'n. 352, dedication to Dungi', 'AO', '4359'),
    (222, 'n. 353, dedication to Dungi', 'ITT 4', '7218 7475'),
    (222, 'n. 357, TP 1218, excavation of 1932–1933', 'AO', '16651'),
    (222, 'Lukani, impression of the scribe Ur-Nanshe', 'RTC', '422'),
    (222, 'Lukani, impression of the scribe Lu-Uru', 'RTC', '423'),
    (222, 'Lukani, impression of the scribe Dudu', 'AO', '4201'),
    (223, 'Lukani, impression of the granary keeper Ur-Lama', 'ITT 4', '7220'),
    (223, 'TP 1459, stone tablet dedicated to Inanna, excavation of 1933', 'AO', '16650'),
    (223, 'n. 359, Abbakalla and Lukani', 'ITT 2', '4312'),
    (223, 'n. 359, comparison for Lukani', 'ITT 3', '6250'),
    (223, 'Luandul in the 27th and 28th years of Dungi', 'TUT', '121'),
    (223, 'Ur-Lama I, presentation scene of the scribe Mani', 'ITT 4', '7494'),
    (223, 'Ur-Lama I, animal combat on the seal of the scribe Ur-Bau', 'ITT', '7152'),
    (223, 'Ur-Lama I, presentation scene of Utubara', 'AO', '4237'),
    (223, 'Ur-Lama I, presentation scene of the scribe Lu-Ningirsu', 'AO', '4224 4226'),
    (223, 'Ur-Lama I, intercession before Dungi', 'MIO', '7217'),
    (223, 'Ur-Lama I, presentation scene of the scribe Urnigingar', 'RTC', '420 421'),
    (223, 'other mentions of Ur-Lama I', 'RTC', '288 299'),
    (223, 'other mentions of Ur-Lama I', 'ITT 4', '7006 7011 7162 7214 7264'),
    (223, 'other mentions of Ur-Lama I', 'HLC 1', '149'),
    (223, 'Alla, impression of Ur-Ninmar', 'RTC', '424'),
    (223, 'Alla, impression of Ur-Ninmar', 'ITT', '7226'),
    (223, 'other mentions of Alla', 'RTC', '414'),
    (223, 'other mentions of Alla', 'ITT 2', '1010'),
    (223, 'other mentions of Alla', 'ITT 4', '7564 7569'),
    (223, 'other mentions of Alla', 'CT 9', '13657 18367'),
    (223, 'other mentions of Alla', 'TUT', '155'),
    (223, 'Ur-Nanshe, taken to be the son of Alla', 'ITT 4', '7850'),
    (224, 'possible evidence for Bazi', 'TUT', '16'),
    (224, 'Ur-Lama II under Dungi', 'RTC', '289'),
    (224, 'Ur-Lama II under Bûr-Sin', 'RTC', '291 292 296'),
    (224, 'Ur-Lama II under Dungi', 'ITT 2', '3272 936 759 923'),
    (224, 'Ur-Lama II under Bûr-Sin', 'ITT 2', '752 3516'),
    (224, 'Ur-Lama II under Bûr-Sin', 'ITT 3', '6437'),
    (224, 'Ur-Lama II under Dungi', 'CT', '14612 12231 19024 21340 13138 18346 14308'),
    (224, 'additional references under Ur-Lama II', 'CT', '12913 18933'),
    (224, 'Ur-Lama II under Dungi', 'TUT', '13 26'),
    (224, 'Ur-Lama II under Bûr-Sin', 'TUT', '60'),
    (224, 'Ur-Lama II', 'HLC 1', '309'),
    (224, 'seal of Ur-Lama dedicated to Dungi', 'ITT 4', '7241'),
    (224, 'seals of scribes dedicated to Ur-Lama', 'ITT 4', '7165 7237 7270 7478'),
    (224, 'Ur-Bau, son of Ur-Lama', 'TUT', '126'),
    (224, 'Lugalsiggid, another son of Ur-Lama', 'HLC 1', '220'),
    (225, 'n. 369, impression of Urshaggamu', 'RTC', '425'),
    (225, 'n. 371, impression of Ur-Adad (?)', 'ITT', '954'),
    (225, 'Bûr-Sin year 1', 'RTC', '291 292'),
    (225, 'Bûr-Sin year 1', 'ITT 4', '7095 7436 7575 7915'),
    (225, 'Bûr-Sin year 2', 'RTC', '297'),
    (225, 'Bûr-Sin year 2', 'ITT 4', '7292 7299 7307'),
    (225, 'Bûr-Sin year 3', 'RTC', '296 412'),
    (225, 'Bûr-Sin year 3', 'ITT', '7383'),
    (225, 'Bûr-Sin year 4', 'ITT 4', '7661'),
    (225, 'Bûr-Sin year 5', 'RTC', '298'),
    (225, 'Bûr-Sin year 5', 'ITT', '7731'),
    (225, 'Bûr-Sin year 7', 'RTC', '310'),
    (225, 'Bûr-Sin year 7', 'ITT', '7857'),
    (225, 'Bûr-Sin year 8', 'RTC', '303 308 313 380 425 426'),
    (225, 'Bûr-Sin year 8', 'ITT', '7249 7659 7930 7952'),
    (225, 'Bûr-Sin year 9', 'RTC', '300 308 427'),
    (225, 'Bûr-Sin year 9', 'ITT', '7036 7148 7228 7881 7937'),
    (225, 'Shara-kam, fifth year of Bûr-Sin', 'RTC', '298'),
    (225, 'Shara-kam, fifth year of Bûr-Sin', 'ITT 2', '805 3519'),
    (226, 'Abbamu, sixth year of Bûr-Sin', 'HLC 1', '361'),
    (226, 'Arad-mu at the transition to Gimil-Sin', 'ITT 3', '6359 6950'),
    (226, 'Arad-mu, comparison', 'ITT', '6798 10001'),
    (226, 'Arad-mu, comparison', 'RTC', '428'),
    (226, 'n. 377, year name for the western wall', 'ITT 2', '3772'),
    (226, 'n. 377, year name for the western wall', 'CT 3', '14608 16370'),
    (227, 'n. 380, impression of Urdunpae', 'AO', '4198'),
    (227, 'n. 381, impression of Arad-Nannar', 'RTC', '429'),
    (228, 'Arad-Nannar, seal legend and intercession scene', 'RTC', '430'),
    (228, 'Arad-Nannar, comparison', 'ITT 2', '994 866'),
    (228, 'Arad-Nannar, second impression and variant legend', 'RTC', '429'),
    (228, 'Arad-Nannar, impression', 'ITT 5', '6772'),
    (228, 'n. 391, offerings to Gudea', 'ITT 2', '761 791'),
    (228, 'n. 392, governor of Girsu', 'RTC', '428'),
    (228, 'n. 393, impression and the question of Gudea’s identity', 'ITT 2', '4216'),
    (228, 'n. 394, dedication to Gudea', 'ITT 5', '9827'),
    (228, 'n. 395, dedications to Gudea', 'ITT 2', '839 858'),
    (228, 'n. 397, offerings to Gudea', 'ITT 5', '1023'),
    (229, 'n. 398, divine determinative for Gudea', 'ITT 2', '761 791'),
    (229, 'n. 399, cult of Gudea', 'ITT', '761 791 804 822 875 955 959 964 967 973 985 1019'),
    (229, 'n. 399, cult of Gudea', 'ITT 5', '6739 6823 6927'),
    (229, 'n. 399, presentation to seated Gudea', 'ITT 5', '9935 10018 10059'),
    (229, 'n. 403, offerings to Gimil-Sin', 'ITT', '6777'),
    (229, 'Gimil-Sin year 1', 'RTC', '293 308 310 312 317 319 320 381'),
    (229, 'Gimil-Sin year 1', 'AO', '12165'),
    (229, 'Gimil-Sin year 2', 'RTC', '308'),
    (229, 'Gimil-Sin year 3', 'RTC', '415'),
    (229, 'Gimil-Sin year 4, loan of silver', 'AO', '12995'),
    (229, 'Gimil-Sin year 5', 'RTC', '428'),
    (229, 'Gimil-Sin year 6', 'RTC', '295 302 307'),
    (229, 'Gimil-Sin year 6', 'MIO', '866'),
    (229, 'Gimil-Sin year 7', 'RTC', '411'),
    (229, 'Gimil-Sin year 7, barley receipt', 'AO', '13018'),
    (229, 'Gimil-Sin year 8, purchase of an enslaved person', 'AO', '13019'),
    (229, 'Gimil-Sin year 9', 'RTC', '309 429'),
    (229, 'Gimil-Sin year 9', 'AO', '12993 12990'),
    (230, 'n. 407, Arad-Nannar under Ibi-Sin', 'MIO', '937'),
    (230, 'n. 407, Arad-Nannar under Ibi-Sin', 'ITT 5', '9614'),
    (230, 'n. 408, impression of Arad-Nannar in year 3 of Ibi-Sin', 'AO', '12989'),
    (232, 'n. 416, impressions of Lu-Ningirsu and Lu-x', 'RTC', '431'),
    (232, 'n. 417, impression of Iskunea', 'ITT', '976'),
    (232, 'n. 419, possible date under Ibi-Sin', 'ITT', '998'),
    (232, 'Ibi-Sin year 1, barley receipt', 'AO', '12988'),
    (232, 'Ibi-Sin year 3, payments and seal of Arad-Nannar', 'AO', '12989'),
    (299, 'offerings in the temple of Utu', 'ITT 2', '630 833'),
    (326, 'Gadd, A Sumerian Reading Book, XXVI', 'RTC', '289'),
    (326, 'Gadd, A Sumerian Reading Book, XXVII', 'ITT 2', '920'),
)

# Explicitly recorded rather than silently updating the printed year lists.
DISAGREEMENTS = {
    'P128463': 'RTC 310 is listed in both Bûr-Sin year 7 and Gimil-Sin year 1. CDLI gives Amar-Suen year 7.',
    'P110631': 'Parrot cites ITT II 761 for Gimil-Sin year 1. CDLI gives Ibbi-Suen year 1.',
    'P110231': 'Parrot places Abbamu in Bûr-Sin year 6. CDLI dates HLC 361 to Amar-Suen year 5.',
    'P111660': 'Parrot gives ITT III 6950. CDLI gives ITT 5, 6950.',
    'P110892': 'Parrot gives ITT V 1023. CDLI gives ITT 2, 1023.',
    'P115087': 'Parrot cites ITT 7857. CDLI gives ITT 4, 7857 but inventory Ist L 07797.',
    'P114567': 'Parrot lists ITT IV 7095 under Bûr-Sin year 1. CDLI gives Šulgi year 42 and Amar-Suen year 6.',
    'P114991': 'Parrot lists ITT IV 7661 under Bûr-Sin year 4. CDLI gives Šulgi year 9.',
    'P115159': 'Parrot lists ITT 7881 under Bûr-Sin year 9. CDLI gives Amar-Suen year 4.',
    'P135694': 'Parrot discusses Luandul in Dungi years 27–28. CDLI dates TUT 121 to Amar-Suen year 9.',
    'P128442': 'Parrot cites RTC 289 and ITT II 759 separately. CDLI gives both on this record.',
    'P226961': 'Parrot includes AO 15306 in a group of parallels. CDLI gives a different RIME text '
               'number from AO 15304 and AO 15305.',
}


def catalogues(records):
    # CT identifiers are museum numbers, not sequential publication numbers.
    # MIO and ITT use a common inventory. Keep the volume as a separate check.
    lookup = defaultdict(list)
    for r in records:
        obj = r['object']
        museum = obj.get('museum_no', '')
        if obj.get('collection_ids') == [647] and re.fullmatch(r'AO \d+', museum):
            lookup['AO', int(museum[3:])].append(r)
        if museum.startswith('BM ') and re.fullmatch(r'BM \d+', museum):
            lookup['CT', int(museum[3:])].append(r)
        for pub in r.get('publications', ()):
            name, ref = pub['designation'], pub.get('reference', '')
            if name in ('RTC', 'TUT') and ref.isdigit():
                lookup[name, int(ref)].append(r)
            if name == 'HLC' and (match := re.match(r'HLC (\d+) ', ref)):
                lookup['HLC', int(match[1])].append(r)
            if re.fullmatch(r'ITT [2-5]', name) and ref.isdigit():
                lookup['ITT', int(ref)].append(r)
    return lookup


def check(lookup, series, number):
    family = series.split()[0].replace('MIO', 'ITT')
    if (family, number) not in lookup:
        raise ValueError(f'No match for {series} {number}')
    record, = lookup[family, number]
    obj = record['object']
    if family in ('CT', 'ITT'):
        expected = 'BM' if family == 'CT' else 'Ist L'
        width = 6 if family == 'CT' else 5
        if not obj['museum_no'].startswith(f'{expected} {number:0{width}d}') and record['source_id'] != 'P115087':
            raise ValueError(f'Check inventory for {series} {number}')
        if ' ' in series and not any(p['designation'] == series for p in record['publications']):
            if record['source_id'] not in {'P111660', 'P110892'}:
                raise ValueError(f'Check volume for {series} {number}')
    return record


def linked_figure(item, prefix, page, label, kind, scope, status='confirmed'):
    reference = f'{prefix}, {label}'
    resource = dict(kind=kind, url=scan(page), locator=reference, scope=scope,
                    credit=AUTHOR + ', ' + TITLE + ' (1948)', rights=RIGHTS, status=status)
    item.setdefault('resources', []).append(resource)
    publication = citation(reference, page, 'illustration')
    publication['status'] = status
    item['publications'].append(publication)


def illustrations(item, museums):
    pid = item['source_id']
    if pid in ('P226962', 'P226963'):
        field = '1459' if pid == 'P226962' else '1218'
        museum = museums[pid]
        if ('T ' + field not in museum['object']['excavation_no'] or
                museum['object']['museum_no'] != item['details']['cdli_inventory']):
            raise ValueError(f'Check field reference for {pid}')
        item['details'].update(field_no='TP ' + field, museum_url=museum['url'],
                               museum_field_no=museum['object']['excavation_no'])
        item['publications'].append(citation('p. 358, addendum, AO ' +
                                             item['details']['cdli_inventory'][3:], 392, 'discussion'))
        if pid == 'P226962':
            linked_figure(item, 'pl. XXII', 200, 'b and c', 'photo', 'foundation tablet')
            item['details']['translation_credit'] = 'Jean Nougayrol'
            item['resources'].append(dict(kind='translation', url=scan(253), locator='p. 223',
                                          language='fr', credit='Jean Nougayrol', rights=RIGHTS))
            if 'Gudea' not in museum['object']['description']:
                raise ValueError('Check Louvre description for AO 16650')
            item['issues'] = [dict(kind='dedication_difference', url=museum['url'],
                                   detail='Parrot credits Nammahnidu and names Inanna. The Louvre '
                                          'description names Gudea and Ningirsu. The field and '
                                          'inventory numbers coincide.')]
        else:
            item['details']['dedication'] = 'For the life of a king of Ur, addressed to an unidentified deity.'
            item['details']['note'] = 'The addendum cites Nougayrol, RA 41 (1947).'
    if pid == 'P127283':
        linked_figure(item, 'fig. 43', 231, 'e', 'drawing', 'seal impression')
        item['details']['note'] = 'The text on p. 228 calls this Pl. 43, e. The drawing is figure 43.'
    if pid == 'P128571':
        item['issues'] = [dict(kind='illustration_reference_conflict', url=scan(231),
                               detail='Parrot cites fig. 43 h for the intercession scene. Figure 43 '
                                      'has only a–g. The drawing at b is a possible parallel.')]
        linked_figure(item, 'fig. 43', 231, 'b', 'drawing', 'possible seal impression', 'candidate')


def sculpture(records, museums):
    for pid, inventory, reference, page in (
            ('P226530', 'AO 36', 'p. 222, n. 354', 252),
            ('P234639', 'AO 58', 'p. 173, fig. 35g', 193),
            ('P498052', 'AO 153', 'p. 196', 224)):
        museum = museums[pid]
        if (museum['object']['museum_no'] != inventory or not any(
                'Parrot' in p.get('citation', '') and p.get('reference') == reference
                for p in museum['publications'])):
            raise ValueError(f'Check Parrot locator at {pid}')
        details = dict(role='sculpture', museum_inventory=inventory, museum_url=museum['url'],
                       cdli_inventory=records[pid]['object']['museum_no'])
        item = row(pid, 'Louvre identifies the item and cites the exact printed passage.',
                   details, [citation(reference, page, 'discussion')])
        item['source'] = 'yale_parrot_history'
        if pid == 'P226530':
            item['details'].update(scope='Louvre upper fragment only', description='Torso carrying a kid, '
                                   'with traces of inscription. Parrot cites Découvertes p. 156.')
        elif pid == 'P498052':
            item['details'].update(material_as_published='bluish marble', dimensions_as_published='6 × 17 cm',
                                   description='Lion on a dish fragment with a dedication on the rim.',
                                   classification='Gudea or Ur III', reference_note='n. 231, Découvertes p. 232 '
                                   'and Catalogue p. 159')
            item['issues'] = [dict(kind='material_difference',
                                   detail='Parrot calls the stone marble, as does the Louvre. '
                                          'CDLI records clay. See also the 2016 stone study.')]
        else:
            item['details'].update(material_as_published='alabaster', dimensions_as_published='11 × 10 cm',
                                   findspot='Under the paving of the palace courtyard',
                                   description='Divine couple, tentatively Ningirsu and Bau.',
                                   classification='Parrot places the relief in the Gudea section.')
            linked_figure(item, 'fig. 35', 195, 'g', 'drawing', 'relief fragment')
            item['issues'] = [dict(kind='material_difference',
                                   detail='Parrot gives alabaster. The Louvre qualifies this reading. '
                                          'CDLI gives limestone.')]
        yield item


def entries(records, museums):
    lookup = catalogues(records.values())
    lookup['RTC', 418] = lookup['AO', 3547]
    for family, number, pid in [('ITT', 759, 'P128442'), ('ITT', 6250, 'P502001'),
                                ('ITT', 9614, 'P142597')]:
        r = records[pid]
        if pid == 'P128442':
            if not any(p['designation'] == 'ITT 2' and p['reference'] == '759'
                       for p in r['publications']):
                raise ValueError('Check ITT II 759')
        elif r['object']['museum_no'] != f'Ist L {number:05d}':
            raise ValueError(f'Check {pid}')
        lookup[family, number] = [r]
    observations = defaultdict(list)
    for page, topic, series, numbers in REFERENCES:
        for value in numbers.split():
            number = int(value)
            if (series, number) in {('ITT 2', 759), ('ITT 3', 6250), ('ITT 5', 9614)}:
                record, = lookup['ITT', number]
            else:
                record = check(lookup, series, number)
            label = f'{series} {number}'
            if series == 'HLC 1':
                label = f'HLC I {number}'
            if series == 'TUT':
                label = f'TT {number}'
            if number == 10059:
                label += ' b'
            if number == 7165:
                label += ' b'
            observations[record['source_id']].append((page, topic, label))
    for pid, matches in observations.items():
        record = records[pid]
        publications = []
        details = dict(role='historical citation', cdli_inventory=record['object'].get('museum_no'),
                       cdli_dates=record['details'].get('dates_referenced'), references=[])
        for page, topic, label in matches:
            pub = citation(f'p. {page}, {label}', page + (30 if page < 299 else 34), 'discussion')
            if pub not in publications:
                publications.append(pub)
            details['references'].append(dict(page=page, cited_as=label, topic=topic))
        issues = []
        status = 'confirmed'
        if pid in DISAGREEMENTS:
            issues.append(dict(kind='reference_comparison', detail=DISAGREEMENTS[pid]))
        if pid in {'P111660', 'P110892', 'P115087'}:
            status = 'candidate'
        if pid == 'P128571':
            details['scope'] = 'RTC 418 within the combined CDLI citation RTC 418–419'
        if pid in {'P145700', 'P110880'}:
            details['scope'] = 'the cited Istanbul component of a combined record'
        basis = 'Cited publication number or museum inventory matched to CDLI'
        if pid in {'P502001', 'P142597'}:
            basis = 'Istanbul inventory matches the printed number. CDLI gives another edition.'
            status = 'asserted'
        if pid == 'P128442':
            basis = 'Both printed citations occur on the same CDLI record'
        item = row(pid, basis, details, publications, status=status, issues=issues)
        item['source'] = 'yale_parrot_history'
        illustrations(item, museums)
        yield item


def extract(cdli, louvre):
    records = {r['source_id']: r for r in read(cdli)}
    museums = {r['source_id']: r for r in read(louvre)
               if r['source_id'] in {'P226530', 'P234639', 'P226962', 'P226963', 'P498052'}}
    return sorted([*entries(records, museums), *sculpture(records, museums)], key=lambda r: r['source_id'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--louvre', type=Path, default=ROOT / 'evidence/louvre.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/yale_parrot_history.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.cdli, args.louvre)), 'Parrot historical references')
