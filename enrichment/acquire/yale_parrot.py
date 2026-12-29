"""Parrot, Tello (1948). Check excavation references, earlier catalogues and plates."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re

from ..common import ROOT, compact, read, write

PDF = 'https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf'
KEY = 'cdli:1775173'
GLYPTIQUE = 'cdli:1663095'
TITLE = 'Tello. Vingt campagnes de fouilles (1877–1933)'
AUTHOR = 'André Parrot'

# These are short descriptions of Parrot's groupings and the numbers in them.
# Keep the TP field series distinct from T. numbers in Delaporte. Even the
# spellings change within Tello, from T. in note 236 to TP in the discussion.
FIELD = (
    (116, 'n. 236, drinking scene in two registers', '222'),
    (116, 'n. 241, heroes fighting animals', '654'),
    (116, 'hero controlling animals', '55 621 1034 1448'),
    (254, 'presentation before a seated deity',
     '8 24 39 54 67 68 81 87 100 119 213 241 296 301 332 356 359 360 362 363 364 '
     '403 426 503 519 534 566 568 569 632 651 655 666 667 668 686 687 688 689 690 '
     '725 857 902 957 959 983 1004 1033 1035 1036 1043 1044 1045 1102 1134 1189 '
     '1209 1210 1271 1307 1321 1335 1434 1450 1460 1482 1547 1548'),
    (254, 'presentation before a standing deity', '25 88 103 506 570 614 734 769 1361 1569'),
    (255, 'presentation above geese', '69 1569 1270'),
    (255, 'presentation above scorpions', '1211'),
    (256, 'intercession before a seated deity', '11 38 57 136 214 335 533 568 1169 1170 1365 1442 1571'),
    (256, 'intercession before a standing deity', '858 1021 1264 1393'),
    (256, 'intercession above animals', '504 620 634 883 1106'),
    (257, 'Gilgamesh and Enkidu fighting one animal',
     '9 23 205 325 328 329 334 366 428 489 520 535 555 652 654 724 759 1020 1188 1433'),
    (257, 'Gilgamesh and Enkidu each fighting an animal', '120 126 1212 1614'),
    (257, 'Enkidu overpowering two animals, possibly Akkadian', '700'),
    (258, 'two worshippers and tree', '354 476 556 601 631 1412'),
    (258, 'seated figure before tree', '714'),
    (258, 'standing figure, tree and crescent on pole', '1333'),
    (258, 'warrior and rider approaching tree', '635'),
    (258, 'two figures and bull by tree', '327'),
    (258, 'tree worship and scorpion above geese, inscription in two columns', '1166'),
    (258, 'three figures approaching tree above geese, uninscribed', '538'),
    (258, 'decorative tree', '1211 1270 1482'),
    (258, 'boat, tree under canopy, rower and eagle', '300'),
    (260, 'triangular structures, garland and eagle', '735'),
    (260, 'triangular structures, ladder and eagle', '191'),
    (260, 'star, garland and goose', '137'),
    (260, 'worship of crescent, continued on p. 261', '982'),
    (261, 'sacrificial offerings', '505'),
    (261, 'worshipper among animals', '1447'),
    (261, 'worshipper and bird on pole', '532'),
    (261, 'deities and fire altar', '7'),
    (261, 'drinking from jar, Ur III date uncertain', '222'),
    (261, 'figure restraining bull', '121'),
    (261, 'deity holding scorpion', '1216'),
    (261, 'eagle filling the design', '45'),
    (261, 'opposing eagles', '333'),
    (261, 'swimming geese', '634 918 69 36 297 367 368 331 229 538 876 883 1615 1569 1270 1160'),
    (261, 'walking geese', '620'),
    (261, 'upper scorpion frieze', '36 331 1019 1126'),
    (261, 'lower scorpion frieze', '504 1211 917'),
    (261, 'possible ostriches', '558'),
    (262, 'eagle attacking two ibexes, crescent and tree', '604'),
    (262, 'eagle gripping animals on the ground', '10 361 427 927 964 1003'),
    (262, 'kneeling hunter with sword and lion', '55'),
    (262, 'two lions pierced with arrows', '37'),
    (262, 'lions pierced with arrows and tree', '103'),
    (262, 'two men attacking eagle', '365'),
    (262, 'possible vehicle and animal, eagle and crescent, possibly Akkadian or earlier', '56'),
    (262, 'mating scene, interpretation uncertain', '369'),
    (262, 'stamp seal with scorpion', '12 1220'),
    (262, 'stamp seal with drinking tube, possibly earlier', '825'),
    (262, 'stamp seal attributed to Jemdet Nasr', '763'),
)

# Label order on the photographic plates. Keep 66 as printed. The text
# cites plate XXIX for 666 and no correction to the number is assumed here.
PLATES = {
    'XXIX': (303, (356, 1210, 67, 651, 1209, 66, 361, 604, 10)),
    'XXX': (304, (137, 1569, 121, 36, 23, 69, 191, 37, 369, 652, 1042, 354, 327, 300, 532)),
}

# Historical references in the same chapter. A CCL reference can concern
# one impression shared by many carriers. ITT is cited by volume and item.
CCL = (
    (254, 'presentation', '112 203 204 205 207'),
    (255, 'presentation to Dungi', '185 186'),
    (255, 'presentation to Bur-Sin', '188'),
    (255, 'presentation to Gimil-Sin', '193 213'),
    (255, 'presentation to Ibi-Sin', '190'),
    (256, 'intercession before a deity', '225 226 227 228 224'),
    (256, 'intercession before a king', '220 223'),
    (256, 'intercession before Dungi', '215'),
    (256, 'intercession before Bur-Sin', '216'),
    (256, 'intercession before Gimil-Sin', '217 218 219'),
    (256, 'intercession before Ibi-Sin', '221'),
    (257, 'Gilgamesh and Enkidu fighting one animal', '41 48 72 73 74 192'),
    (257, 'Gilgamesh and Enkidu each fighting an animal', '42 66 67 71 72 79 80 82 198'),
    (257, 'Enkidu fighting an animal', '50 51 73'),
    (260, 'libation by Ur-dun', '109 110'),
    (261, 'double-headed eagle', '109 110'),
    (262, 'comparison with TP 369', '88'),
)
ITT = (
    (255, 'king wearing four tiers of horns', 5, '9882'),
    (255, 'grand vizier inscription', 5, '9748'),
    (256, 'intercession before a deity', 3, '5963'),
    (256, 'intercession before Bur-Sin', 2, '954'),
    (256, 'intercession before Bur-Sin', 5, '9705 9862'),
    (256, 'intercession before Gimil-Sin', 5, '9951 9912'),
    (256, 'intercession before Ibi-Sin', 5, '9962'),
    (257, 'Gilgamesh and Enkidu fighting one animal', 2, '3959 3936 4313'),
    (257, 'Gilgamesh and Enkidu fighting one animal', 3, '6633 6635 6643 6638 6648 6656 6658 6665'),
    (257, 'Gilgamesh and Enkidu fighting one animal', 5, '10031 10032 10034 10055'),
    (257, 'Gilgamesh with looped pole or flowing vase', 3, '6634 6646 6663 6664 6639 6662 5939 6642'),
    (257, 'Gilgamesh with looped pole or flowing vase', 5, '10080'),
    (261, 'double-headed eagle', 2, '3911'),
    (261, 'double-headed eagle', 3, '6631 6651 6954'),
    (261, 'lion-headed eagle', 2, '3942'),
    (261, 'lion-headed eagle', 5, '10015 10050'),
    (261, 'griffin', 3, '4790 6475'),
    (261, 'isolated recumbent lion', 3, '6641'),
    (261, 'isolated standing lion', 3, '6647'),
    (261, 'unidentified animals', 3, '5967 6645'),
)

EXTRA = {
    57: 'The interceding figure precedes the client.',
    136: 'The interceding figure precedes the client.',
    335: 'The worshippers flank the deity.',
    55: 'The seal is discussed in the earlier chapter too.',
    222: 'Parrot cites this cylinder both for an earlier drinking motif and as a possible Ur III example.',
    301: 'The Louvre labels this CCO T 301. Parrot cites it among 1931–1933 excavation finds.',
    331: 'The Louvre description of AO 15480 agrees on the registers. Its field number is T. 299. '
         'TP 36 also bears both motifs.',
    504: 'AO 15482 has scorpions below, in agreement with the printed list. The Louvre also reports '
         'T. 504 for AO 15481, which it describes as having geese below.',
    568: 'Parrot includes this number in both presentation and intercession lists.',
    666: 'The text cites plate XXIX. The photograph there is labelled 66. The image attribution is tentative.',
    1569: 'The text cites plate XXIX. The number is printed on plate XXX.',
}
RIGHTS = 'Link to the published scan only. Check reuse rights with the publisher.'


def scan(page):
    return f'{PDF}#page={page}'


def citation(reference, page, kind):
    return dict(key=KEY, designation='Tello Vingt Campagnes', year='1948', authors=AUTHOR, title=TITLE,
                type=kind, reference=reference, url=scan(page))


def row(pid, basis, details, publications, *, status='confirmed', resources=(), issues=()):
    return compact(dict(source='yale_parrot', source_id=pid, url=publications[0]['url'],
                        basis=basis, status=status, details=compact(details),
                        publications=publications, resources=list(resources), issues=list(issues)))


def groups(table):
    result = defaultdict(lambda: defaultdict(list))
    for page, scene, *labels in table:
        for label in labels[-1].split():
            number = (labels[0], int(label)) if len(labels) == 2 else int(label)
            result[number][page].append(scene)
    return result


def descriptions(pages, label):
    return [citation(f'p. {p}, {label}', p + (10 if p == 116 else 30), 'discussion')
            for p in sorted(pages)]


def plate(number, printed):
    for roman, (page, labels) in PLATES.items():
        if printed in labels:
            ref = f'pl. {roman}, label {printed}'
            if number != printed:
                ref += f' (possible TP {number})'
            item = citation(ref, page, 'illustration')
            photo = dict(kind='photo', url=scan(page), locator=ref,
                         face='seal impression', credit=AUTHOR + ', ' + TITLE + ' (1948)', rights=RIGHTS)
            if number != printed:
                item['status'] = photo['status'] = 'candidate'
            return item, photo
    raise ValueError(f'No plate label {printed}')


def field_entries(cdli, louvre):
    scenes = groups(FIELD)
    photos = {label for _, labels in PLATES.values() for label in labels}
    wanted = set(scenes) | photos
    field = {}
    direct = set()
    for pid, record in cdli.items():
        obj = record['object']
        match = re.fullmatch(r'T 0*(\d+)', obj.get('excavation_no', ''))
        if not match or int(match[1]) not in wanted:
            continue
        n = int(match[1])
        if (n in field or obj.get('provenience_id') != 88 or obj.get('collection_ids') not in ([647], [1100])
                or obj.get('artifact_type') not in ('Cylinder seal', 'Stamp seal')
                or not any(pub['key'] == GLYPTIQUE for pub in record.get('publications', ()))):
            raise ValueError(f'Check excavation identifier {n} on {pid}')
        field[n] = record
    for n, record in field.items():
        pid = record['source_id']
        obj = record['object']
        mark = obj['excavation_no']
        museum = louvre.get(pid, {})
        other = museum.get('object', {}).get('excavation_no')
        original = [pub['reference'] for pub in record.get('publications', ()) if pub['key'] == KEY]
        if original:
            if original != ['272, pl. 29']:
                raise ValueError(f'Check direct citation on {pid}')
            direct.add(n)
        pages = scenes.get(n, {})
        publications = descriptions(pages, f'TP {n}')
        resources = []
        if n in photos or n == 666:
            item, photo = plate(n, 66 if n == 666 else n)
            resources.append(photo)
            publications.append(item)
        issues = []
        status = 'confirmed'
        if other and int(re.fullmatch(r'T\.?\s*(\d+)', other)[1]) != n:
            if n != 331 or other != 'T. 299':
                raise ValueError(f'Field number mismatch on {pid}')
            status = 'candidate'
            issues.append(dict(kind='excavation_number_conflict', value=other,
                               detail=EXTRA[n], url=museum['url']))
        if n in {666, 1569}:
            issues.append(dict(kind='plate_label_conflict', detail=EXTRA[n], url=scan(284)))
        if n == 927:
            issues.append(dict(kind='field_number_reuse', url=scan(282),
                               detail='Parrot also cites TP 927 for a fish in frit on p. 252. '
                                      'The seal reference is on p. 262. The figurine is withheld.'))
        if n == 329:
            issues.append(dict(kind='field_number_reuse', url=scan(318),
                               detail='Parrot also cites TP 329 for a figurine of a warrior on p. 286. '
                                      'The combat seal reference is on p. 257.'))
        if n == 504:
            if other != 'T. 504' or louvre['P511422']['object']['excavation_no'] != 'T. 504':
                raise ValueError('Check duplicate Louvre excavation numbers')
            issues.append(dict(kind='duplicate_excavation_number', value=other,
                               detail=EXTRA[n], url=louvre['P511422']['url']))
        details = dict(role='excavated seal', field_no=f'TP {n}', cdli_field_no=mark,
                       louvre_field_no=other, museum_url=museum.get('url'),
                       motif_by_page={str(p): motifs for p, motifs in pages.items()},
                       note=EXTRA.get(n), direct_cdli_reference=original)
        yield row(pid, 'Tello field number and seal type in CDLI, with a 1954 Glyptique citation',
                  details, publications, resources=resources, status=status, issues=issues)
    if direct != set(PLATES['XXIX'][1]) - {66} or photos - set(field) != {66}:
        raise ValueError('Check Parrot plate coverage')


def ccl_entries(delaporte):
    scenes = groups(CCL)
    for reference in read(delaporte):
        data = reference['details']
        n = data.get('entry')
        role = data.get('role')
        if n not in scenes or role == 'seal comparison':
            continue
        part = data.get('part')
        if n == 221 and role == 'seal record' and part != 'C':
            continue
        label = f'Delaporte T. {n}' + (' C' if n == 221 else '')
        details = dict(role=role, printed_reference=label, catalogue_url=reference['url'],
                       catalogue_inventory=data['entry_inventory'], motif_by_page={
                           str(p): motifs for p, motifs in scenes[n].items()})
        if n == 221:
            details['scope'] = 'impression C only'
        if n == 88:
            details['scope'] = 'comparison only'
        if n == 192:
            details['scope'] = 'impression B, the combat scene'
        if n == 198:
            details['scope'] = 'impression B, the combat scene'
        if n in {109, 110}:
            details['note'] = ('Ur-dun is identified as the exorcist on the second cylinder. '
                               'Parrot distinguishes its legend from the first.')
        yield row(reference['source_id'], 'Printed Delaporte citation and checked CCL 1 concordance',
                  details, descriptions(scenes[n], label), status=reference['status'])


def itt_entries(cdli):
    scenes = groups(ITT)
    indexed = defaultdict(list)
    for record in cdli.values():
        obj = record['object']
        match = re.fullmatch(r'Ist L 0*(\d+)', obj.get('museum_no', ''))
        if match and obj.get('collection_ids') == [326]:
            indexed[int(match[1])].append(record)
    for (volume, number), pages in scenes.items():
        if number not in indexed:
            continue
        record, = indexed[number]
        pid = record['source_id']
        refs = {pub['designation'] for pub in record.get('publications', ())
                if pub.get('reference') == str(number)}
        label = f'ITT {volume}, {number}'
        status = 'confirmed'
        issues = []
        basis = 'ITT citation and matching Istanbul inventory in CDLI'
        if f'ITT {volume}' not in refs:
            if volume == 2 and 'TCTI 2' in refs:
                basis = 'Istanbul inventory and TCTI 2 item match the printed ITT number'
            elif pid == 'P111664' and refs == {'ITT 5'}:
                status = 'candidate'
                basis = 'Istanbul inventory matches the item number. The volume differs.'
                issues.append(dict(kind='volume_difference', detail='Parrot cites ITT III 6954. '
                                   'CDLI cites ITT 5, 6954.'))
            else:
                raise ValueError(f'Check ITT volume or inventory for {pid}')
        details = dict(role='impression on carrier', printed_reference=label,
                       cdli_inventory=record['object']['museum_no'],
                       motif_by_page={str(p): motifs for p, motifs in pages.items()})
        yield row(pid, basis, details, descriptions(pages, label), status=status, issues=issues)


def extract(cdli, louvre, delaporte):
    records = {r['source_id']: r for r in read(cdli)}
    museum = {r['source_id']: r for r in read(louvre) if r['status'] == 'confirmed'}
    rows = list(field_entries(records, museum))
    rows.extend(ccl_entries(delaporte))
    rows.extend(itt_entries(records))
    return sorted(rows, key=lambda r: (r['source_id'], r['publications'][0]['reference']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('cdli', 'louvre', 'yale_delaporte'):
        parser.add_argument('--' + name, type=Path, default=ROOT / f'evidence/{name}.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/yale_parrot.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.cdli, args.louvre, args.yale_delaporte)), 'Parrot references')
