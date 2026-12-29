"""Concordances in Culbertson 2009, Appendix 1, and Molina 2026.

The TSVs are indexes of bibliographic facts with CDLI witnesses checked at
build time. They include out-of-scope readings with empty P columns. No
record is created for such readings. No inscription text is compared.
"""
from __future__ import annotations

from collections import defaultdict
import csv
from pathlib import Path
import re

from .cdli import artifact
from .reported_works import apply_review, legal_article
from .relations_ast_index import url as ast_url
from ..common import compact

HERE = Path(__file__).parent
CULBERTSON = 'bdtns:B006333'
MOLINA = 'bdtns:B007499'
THESIS = 'https://hdl.handle.net/2027.42/64591'
DOI = '10.13173/9783447124522.265'
CHAPTER = 'https://doi.org/' + DOI
VOLUME = 'https://www.academia.edu/172605798/Keilschriftrecht_zwischen_Theorie_und_Praxis'
RETRIEVED = '2026-12-26'
LEGAL = re.compile(r'\bNSGU (\d+)([a-g]?(?:(?:, |–)[a-g])?\??)')
NG = 52942
LICENSE = 'CC BY-SA 4.0, original material only'
THESIS_TITLE = 'Dispute Resolution in the Provincial Courts of the Third Dynasty of Ur'
CHAPTER_TITLE = 'The Laws of Ur-Namma and the Neo-Sumerian Legal Practice'


def table(name):
    with (HERE/f'relations_{name}.tsv').open(encoding='utf-8', newline='') as f:
        for i, record in enumerate(csv.DictReader(f, delimiter='\t'), 2):
            if None in record or None in record.values():
                raise ValueError(f'Bad columns at {name} line {i}')
            yield i, record


def page(s):
    return ('pp. ' if '–' in s else 'p. ') + s


def witness(cat, pid, key, required):
    field = next((f for f in cat.by_id[pid] if f.name == key and f.value == required), None)
    if not field:
        raise ValueError(f'Recheck {pid} {key} {required!r}')
    return field


def ng_index(cat):
    index = {}
    for pid, row in cat.by_id.items():
        for f in row:
            if f.publication_id == NG and f.name == 'publications.exact_reference':
                match = re.fullmatch(r'(\d+)(?: \(= UM 26\))?', f.value)
                if not match or int(match[1]) in index:
                    raise ValueError(f'Review NG 2 locator {pid} {f.value!r}')
                index[int(match[1])] = pid, f
    return index


# The keys identify works. They do not authenticate the page or text number
# assigned to a tablet in a secondary source. Published variants of the year
# stay in year_as_cited. The unqualified Di-tilla references deliberately do
# not inherit the work key for the separately cited article in RevSem 11.
WORKS = {
    'ITT 2': ('Genouillac', 50), 'ITT 2/1': ('Genouillac', 50),
    'ITT 1/2': ('Genouillac', None), 'ITT 3/2': ('Genouillac', 71),
    'ITT 4': ('Genouillac', None), 'ITT 5': ('Genouillac', 143),
    'TCTI 1': ('Lafont and Yıldız', 976), 'TCTI 2': ('Lafont and Yıldız', 814),
    'RTC': ('Thureau-Dangin', 30), 'RCT': ('Thureau-Dangin', None),
    'DAS': ('Lafont', 633), 'JCS 8': ('Crawford', 307), 'RT 22': ('Scheil', 26),
    'Di-tilla': ('Virolleaud', None), 'RevSem 11': ('Virolleaud', 33),
    'Babyloniaca 3': ('Pelagaud', 52), 'Babloniaca 3': ('Pelagaud', None),
    'Babyloniaca 1': ('Pelagaud', None), 'RJM': ('Lafont', 864),
    'Slavery': ('Siegel', 7505), 'Ley más antigua': ('Molina', 856),
    'Mercer': ('Mercer', None), 'Mendelsohn': ('Mendelsohn', None),
    'RA 7': ('Genouillac', None), 'RA 8': ('Genouillac', None),
    'RA VIII': ('Genouillac', None), 'RA 10': ('Thureau-Dangin', None),
    'RA 57': ('Lambert', None), 'RA XLII': ('Dossin', None),
    'Florilegium': ('Thureau-Dangin', None), 'TEL?': ('Virolleaud and Lambert', None),
    'TEL': ('Virolleaud and Lambert', 414), 'Erbrecht': ('Klíma', None),
    'JCS 5': ('Klíma', None), 'Care of the Elderly': ('Wilcke', 867),
    'AOAT 25': ('Sollberger', 498), 'FS Greenfield': ('Sigrist', 804),
    'Abrégé de Grammaire Sumérienne': ('Jestin', None), 'ZA NF XI': ('Falkenstein', None),
    'ZA NF 45': ('Falkenstein', 1200), 'AOr 18/2': (None, None),
    'AOr 18/3': ('Koschaker', None), 'Rechtsvergleichende Studien': ('Koschaker', None),
    'Huwelijkssluiting': ('David', None), 'Adoption': ('David', None),
    'TUAT NF 1': ('Neumann', 6190), 'ASJ 1': ("Oh'e", 1018),
    'BBVO 10': ('Englund', 722), 'Legal Symbolism': ('Malul', None),
    'AoF 23': ('Neumann', 1009), 'C(shin)L': ('Deimel', None),
    'ZA 35': ('Koschaker', None), 'L’affranchissement': ('Szlechter', None),
    'Schussklauseln': ('San Nicolò', None), 'Schlußklauseln': ('San Nicolò', None),
    'AHDO 3': ('Dossin', None), 'JAOS 89': ('Greengus', 7486),
    'ZA 60': ('Sauren', 435), 'HLC': ('Barton', None),
    'OBO 160/3': ('Sallaberger', 840), 'Interdependence': ('Neumann', 6386),
    'TUT': ('Reisner', 28), 'SVS 1/1': ('Pettinato', 973),
    'Money-Lending Practices': ('Steinkeller', 916), 'TMHC NF 1-2': ('Pohl', 235),
    'ZA 53': ('Çiğ and Kızılyay', 350), 'AOAT 240': ('Krecher', 5698),
    'Sale Documents': ('Steinkeller', 720), 'ASJ': ('Maekawa', None),
}


def reported(entry, ref, at, line):
    name = ref['work']
    if name == 'ASJ 2':
        author, key = ("Oh'e", 1023) if entry == 131 else ('Maeda', 1210)
    else:
        author, key = WORKS[name]
    if ref['status'] not in ('asserted', 'candidate'):
        raise ValueError(f'Invalid reference status on line {line}')
    result = compact(dict(
        key=f'bdtns:B{key:06d}' if key else None, designation=name,
        reference=ref['reference'], authors=author, year_as_cited=ref['year_as_cited'],
        year='1996' if name == 'TCTI 2' else None,
        year_disagreement=True if name == 'TCTI 2' and ref['year_as_cited'] == '1989' else None,
        type='reported_reference', status=ref['status'], reported_by=CULBERTSON, reported_at=at,
        url=f'https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts=B{key:06d}' if key else None,
        index_line=line))
    result.update(legal_article(name, ref['reference'], ref['year_as_cited']))
    value = ref['reference']
    if name == 'ITT 2/1' and (entry, value) in {
            (79, '21'), (207, '45'), (213, '45f'), (35, '46'),
            (87, '47'), (107, '47'), (88, '47')}:
        result.update(reference='pp. 45–46' if value == '45f' else f'p. {value}',
                      source_reference=value, locator_basis='Page checked against the entry in ITT II/1')
    if name == 'ITT 5' and entry == 8 and value == '15':
        result.update(reference_status='candidate',
                      locator_status='Untyped locator. The appendix heading gives ITT 5 6836.')
    return result


# Each alternative is an independently catalogued object. The first three
# split entries carry two competing assignments for the central locator.
# The other notes concern *one* identifier or a sub-reference in an entry
# whose NG 2 and inventory or other edition otherwise agree.
SPLIT = {46, 126, 200}
CONFLICTS = {
    46: ('P111307', 'Ist L 06416',
         'The heading gives L 06416. CDLI NG 2 no. 46 is on L 06410. Molina n. 49 gives ITT 3, 6416.'),
    126: ('P128460', 'Ist L 00734',
          'L 00734, ITT 2 734 and RTC 307 differ from the NG 2 assignment to RTC 295, L 00733. '
          'Molina n. 23 and ¶9 give RTC 295.'),
    200: ('P110250', 'OIM A32035',
          'A 31810 and HLC 143 pl. 18 differ from HLb 381 and Maeda p. 223. '
          'Molina nn. 51 and 88 give HLC 381 pl. 143 for NSGU 200b and 200c.'),
    52: ('P111346', 'Ist L 06537', 'The publication list gives 6537. The heading and NG 2 point to 6538.'),
    83: ('P110954', 'Ist L 03514', 'TCTI 2 3514 differs from L 03541 in the heading.'),
    94: ('P111533', 'Ist L 06825', 'The heading pairs L 06835 with ITT 5 6825. The publication list gives 6835.'),
    101: ('P110954', 'Ist L 03514', 'The questioned TEL 111 e in the list occurs on another CDLI record.'),
    119: ('P111391', 'Ist L 06586', 'The heading pairs L 06586 with ITT 3/2 6585. CDLI and Molina n. 60 give 6585.'),
    155: ('P502217', 'Ist L 06507', 'The heading pairs L 06507 with ITT 3/2 6597. CDLI assigns NG 2 to 6597.'),
    159: ('P111660', 'Ist L 06950', 'The list refers to 6950, a separate CDLI record. The heading gives 6947.'),
}
DISCREPANCIES = {
    1: 'The heading gives JCS 7. The publication list and CDLI give JCS 8.',
    17: 'Culbertson reports that Molina 2000 p. 140 no. 30 lists NSGU 15 in error.',
    20: 'The stated L 00759 differs from the incomplete AO number in CDLI. RTC 289 and ITT 2 759 agree.',
    25: 'The list gives ITT 5 6483. The heading and CDLI give 6843.',
    34: 'The heading omits the number after NSGU. The entry number, inventory and ITT number agree.',
    37: 'CDLI describes AOAT 25 no. 4 and Fs Greenfield no. 2 as parallels. See P101746 and Molina n. 49.',
    82: 'The publication list questions the addition of 6513. The heading includes it.',
    86: 'The list cites Babyloniaca 1. Check the volume before use.',
    109: 'The heading questions L 09009. The CDLI inventory is unspecified. Babyloniaca 3 no. 19 agrees.',
    148: 'The list gives ITT 4. The heading and CDLI give ITT 5.',
    175: 'The list gives TCTI 1 2802. The CDLI reference is TCTI 2 2802.',
    216: 'Only the entry heading and date are available before the indexed text ends.',
}


def relation(kind, target, status, evidence, reference, **extra):
    return dict(kind=kind, target_scheme='cdli', target=target, url=artifact(target),
                identity_merge=False, status=status, evidence=evidence, reference=reference, **extra)


def culbertson(cat, ng):
    additional = defaultdict(list)
    for line, ref in table('references'):
        additional[int(ref['entry'])].append((line, ref))
    rows = {}
    seen = set()
    for line, rec in table('culbertson'):
        idx = int(rec['entry'])
        if idx in seen or idx > 216 or rec['printed_number'] != ('' if idx == 34 else str(idx)):
            raise ValueError(f'Check Culbertson entry {idx}')
        seen.add(idx)
        target = rec['ng2_witness']
        if not target:
            if idx not in (91, 186) or idx in ng:
                raise ValueError(f'Revisit NG 2 no. {idx}')
            continue
        pid, source_ref = ng[idx]
        if pid != target:
            raise ValueError(f'Changed NG 2 witness for entry {idx}')
        museum = witness(cat, pid, 'museum_no', rec['museum_no'])
        witness(cat, pid, 'designation', rec['designation'])
        desc = rec['heading_ids']
        at = f"Appendix 1, {page(rec['pages'])}, entry {idx}"
        peers = [pid]
        if idx in CONFLICTS:
            alt, inv, reason = CONFLICTS[idx]
            witness(cat, alt, 'museum_no', inv)
            if idx in SPLIT:
                peers.append(alt)
        for obj in peers:
            status = 'candidate' if idx in SPLIT else 'asserted'
            issues, links = [], []
            if idx in CONFLICTS:
                other = pid if obj == alt else alt
                issues.append(dict(kind='legal_locator_disagreement', detail=reason, target=other))
                links.append(relation('competing_edition_reference', other, 'candidate', desc, at,
                                      target_inventory=cat.lookup(other, 'museum_no')))
            if idx in DISCREPANCIES:
                issues.append(dict(kind='appendix_caution', detail=DISCREPANCIES[idx]))
            if idx in (15, 205):
                # The two indexes disagree on a locator, not necessarily
                # on the document itself. Leave both reports in place.
                if idx == 15:
                    work, locator, pdf_page = 1649082, 'no. 4', 8469
                    message = ('Culbertson and CDLI give RJM no. 4. The AST BDTNS entry 002834 '
                               'gives p. 42 no. 1. Its 038116 gives p. 44 no. 4 for P145896.')
                    witness(cat, 'P145896', 'museum_no', 'BM 022867')
                    links.append(relation('competing_edition_reference', 'P145896', 'candidate',
                        'RJM no. 4', at, other_reference='AST BDTNS 038116, PDF p. 21903',
                        other_url=ast_url('bdtns', page=21903)))
                else:
                    work, locator, pdf_page = 1647904, 'p. 48', 8422
                    message = ('Culbertson and AST BDTNS 002673 cite Wilcke, Care of the Elderly, '
                               'p. 51. CDLI gives p. 48. Both pages may require checking.')
                f, = [f for f in cat.by_id[pid] if f.publication_id == work and f.value == locator]
                issues.append(dict(kind='reported_locator_difference', detail=message,
                    url=ast_url('bdtns', page=pdf_page), **f.cite()))
            if idx in (33, 34):
                other = 67 - idx
                links.append(relation('related_legal_record', ng[other][0], 'asserted',
                                      f'Entry {idx} refers to entry {other}', at))
            if idx == 37:
                witness(cat, 'P101746', 'publications.exact_reference', '612-613, no. 2')
                links.append(relation('parallel_edition_reference', 'P101746', 'candidate',
                                      'AOAT 25 no. 4 and Fs Greenfield no. 2', at))
            pubs = [dict(key=CULBERTSON, title=THESIS_TITLE, authors='Laura E. Culbertson',
                         year='2009', type='cataloguing', reference=at, status=status, url=THESIS)]
            pubs.extend(reported(idx, ref, at, i) for i, ref in additional[idx])
            for pub in pubs:
                apply_review('relations_culbertson', obj, pub)
            basis = 'NG 2 publication locator and reviewed appendix identifiers'
            if obj != pid:
                basis = 'Competing appendix identifier, NG 2 locator assigned elsewhere'
            if obj in rows:
                raise ValueError(f'Second Culbertson entry at {obj}')
            rows[obj] = compact(dict(
                source='relations_culbertson', source_id=obj, status=status, url=THESIS,
                basis=basis, publications=pubs, issues=issues, relations=links,
                details=compact(dict(
                    index_line=line, reference=at, entry=idx, siglum=rec['siglum'],
                    printed_number=rec['printed_number'], heading_ids=desc, accessed=RETRIEVED,
                    cdli_ng2=dict(source_id=pid, museum_no=museum.value, **source_ref.cite()),
                    cdli_inventory=cat.lookup(obj, 'museum_no'),
                    alternative_assignment=obj != pid, rights='Bibliographic facts only'))))
    if additional.keys() - seen:
        raise ValueError('Unattached references')
    yield from (rows[p] for p in sorted(rows))


def chapter_pub(loc, name, status='asserted', edition=False):
    return dict(key=MOLINA, designation='Keilschriftrecht', reference=loc, cited_as=name,
                title=CHAPTER_TITLE, authors='Manuel Molina', doi=DOI, year='2026',
                type='edition' if edition else 'study', url=CHAPTER, status=status)


def resource(kind, loc, name, **extra):
    return dict(kind=kind, url=CHAPTER, reference=loc, cited_as=name, key=MOLINA,
                status='asserted', credit='Manuel Molina', rights=LICENSE, **extra)


PARALLELS = {
    ('n. 39', 'P134582'): ('P332629', 'ZA 053, 061 06', 'asserted',
        'TMH NF 1–2, 271 = NSGU 209 // ZA 53, 61 no. 6'),
    ('n. 88', 'P142552'): ('P500221', 'ZA 053, 075 17b', 'asserted',
        'ZA 53, 75 no. 17a // ZA 53, 75 no. 17b'),
}
MOLINA_DIFFERENCES = {
    'P142552': 'CDLI has unlettered no. 17. BDTNS and ePSD2 specify 17a, distinct from 17b.',
    'P101746': 'The AOAT page differs from CDLI. The exact Fs Greenfield locator controls the match.',
    'P101747': 'The AOAT page differs from CDLI. The exact Fs Greenfield locator controls the match.',
    'P101745': 'The AOAT page differs from CDLI. The exact Fs Greenfield locator controls the match.',
    'P129971': 'The AOAT page differs from CDLI. The SNAT 210 reference controls the match.',
    'P133617': 'The RevSem page differs from CDLI. The TÉL number controls the match.',
}


def molina(cat, ng):
    out = {}
    for line, rec in table('molina'):
        pid = rec['p_id']
        if not pid:
            continue
        witness(cat, pid, 'designation', rec['cdli_designation'])
        cited, locator = rec['cited_as'], rec['locator']
        at = page(rec['pages'])+', '+locator
        is_edition = locator == 'Appendix, Text 2'
        is_translation = locator.startswith('¶') or is_edition
        # A bare NSGU 200 at n. 23 is associated only through the more
        # precise HLC 381 citations at nn. 51 and 88.
        vessels = cited == 'BCT 1, 134' and at == 'p. 289, n. 81'
        status = 'candidate' if '?' in cited or cited == 'NSGU 200' or vessels else 'asserted'
        data = out.setdefault(pid, dict(
            source='relations_molina', source_id=pid, status=status, url=CHAPTER,
            basis='Reviewed published designation or numbered edition',
            publications=[], resources=[], relations=[], issues=[],
            details=dict(cdli_designation=rec['cdli_designation'], rights=LICENSE,
                         accessed='2026-12-29', volume_url=VOLUME, citations=[])))
        if status == 'asserted':
            data['status'] = 'asserted'
        if len(data['publications']) == 0 and pid in MOLINA_DIFFERENCES:
            data['issues'].append(dict(kind='edition_locator_difference', detail=MOLINA_DIFFERENCES[pid]))
        citation = dict(index_line=line, cited_as=cited, reference=at, status=status)
        if vessels:
            data['issues'].append(dict(kind='edition_locator_difference',
                detail='Molina 2026, p. 289 n. 81 cites BCT 1, 134 for a price of vessels. '
                       'The registered edition of BCT 1, 134 concerns textiles and labour. '
                       'The intended tablet remains uncertain.', reference=at))
        if cited == 'BPOA 1, 786':
            witness(cat, pid, 'museum_no', 'BM 107073')
            data['object'] = dict(provenience='Umma')
        if cited == 'ZA 53, 90 no. 26' and at == 'p. 281, n. 54':
            # The note and the volume index agree on the edition. Its Ni
            # is independent of the Girsu provenience in the CDLI record.
            witness(cat, pid, 'museum_no', 'Ist L 11062')
            data['object'] = dict(provenience='Nippur')
            citation.update(provenience_as_cited='Ni', volume_index='ZA 53, 90 Nr. 26')
        if cited == 'BM 18844 (unpubl.)':
            witness(cat, pid, 'museum_no', 'BM 018844')
            data['object'] = dict(provenience='Ĝirsu')
        if match := LEGAL.search(cited):
            number = int(match[1])
            target, field = ng[number]
            citation['ng2'] = compact(dict(source_id=target, **field.cite(),
                                            subdivision=match[2].rstrip('?')))
            if target != pid:
                if number not in (46, 200) or CONFLICTS[number][0] != pid:
                    raise ValueError(f'Review Molina citation at {at}')
                if not any(i['kind'] == 'legal_locator_disagreement' for i in data['issues']):
                    data['issues'].append(dict(kind='legal_locator_disagreement',
                        detail=f'Molina assigns NSGU {number} to an edition whose CDLI record lacks the NG 2 '
                               f'locator. CDLI links it to {target}.', target=target))
                if not cited.startswith('NSGU '):
                    data['relations'].append(relation('competing_edition_reference', target,
                        'candidate', cited, at, target_link_id=field.link_id))
            if number == 126 and not data['issues']:
                data['issues'].append(dict(kind='legal_locator_disagreement',
                    detail='RTC 295 agrees with CDLI NG 2 no. 126. Culbertson entry 126 cites RTC 307.',
                    target='P128460'))
        if pid in ('P101744', 'P101749'):
            # Both AOAT pages have two CDLI candidates. The older BDTNS
            # edition in AST supplies the item number and BM inventory.
            bid, number, inv, sheet = {
                'P101744': ('018372', 'AOAT 25 437 02', 'BM 015350', 914),
                'P101749': ('018377', 'AOAT 25 442 07', 'BM 015839', 916),
            }[pid]
            witness(cat, pid, 'museum_no', inv)
            if bid not in cat.bdtns.get(pid, ()):
                raise ValueError(f'Check AST identifier for {pid}')
            data['basis'] = 'AOAT 25 page and text number matched through AST BDTNS and the BM inventory'
            data['details']['numbering_witness'] = dict(
                source='relations_ast_bdtns', identifier=bid, designation=number,
                inventory_reference='CBT 2, '+inv, pdf_page=sheet, url=ast_url('bdtns', page=sheet))
        if pid in ('P142552', 'P500221'):
            mark, suffix = ('11004', '17a') if pid == 'P142552' else ('11067', '17b')
            witness(cat, pid, 'museum_no', 'Ist L '+mark)
            data['basis'] = 'ZA 53 p. 75, lettered item and inventory in ePSD2'
            data['details']['numbering_witness'] = dict(
                source='oracc', designation='ZA 53, p. 75 no. '+suffix+' = L. '+mark,
                url='https://oracc.museum.upenn.edu/epsd2/admin/ur3/'+pid)
            if pid == 'P142552':
                if '013832' not in cat.bdtns.get(pid, ()):
                    raise ValueError(f'Check BDTNS identifier for {pid}')
                data['details']['bdtns_numbering'] = dict(
                    source='bdtns', identifier='013832', designation='ZA 53, p. 75 no. 17a',
                    url='https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=013832')
        if pid == 'P295467':
            field = witness(cat, pid, 'publications.exact_reference', '528')
            if field.publication_id != 1660071:
                raise ValueError('Check McNeil, Messenger Texts')
            citation['edition'] = field.cite()
        if pair := PARALLELS.get((locator, pid)):
            other, label, link_status, evidence = pair
            witness(cat, other, 'designation', label)
            data['relations'].append(relation('parallel', other, link_status, evidence, at))
        data['details']['citations'].append(citation)
        data['publications'].append(chapter_pub(at, cited, status, is_edition))
        if is_translation:
            # Several numbered cases are excerpts from the same tablet.
            # The face and line numbers follow the cited edition.
            kind = 'translation_excerpt' if re.search(r'\b(?:obv|rev)\. ', cited) else 'translation'
            data['resources'].append(resource(kind, at, cited, language='en'))
        if at == 'p. 305, §2.7.3' and cited == 'CT 7, pl. 49 BM 19775 obv. 9':
            witness(cat, pid, 'museum_no', 'BM 019775')
            data['resources'].append(resource('transliteration_excerpt', at, cited))
            data['resources'].append(resource('translation_excerpt', at, cited, language='en'))
        if is_edition:
            witness(cat, pid, 'museum_no', 'BM 095539')
            witness(cat, pid, 'accession_no', '1901-10-12, 1192')
            if pid != 'P375914' or cat.bdtns.get(pid) != {'067371'}:
                raise ValueError('Check BM 95539, BDTNS 067371')
            data['basis'] = 'British Museum number, accession and BDTNS ID agree with Appendix Text 2'
            data['status'] = 'confirmed'
            data['object'] = dict(museum_no='BM 95539', accession_no='1901-10-12-1192',
                                  provenience='Ĝirsu')
            data['details']['date_as_cited'] = 'Šu-Suen 8'
            data['resources'].append(resource('transliteration', 'p. 312, Appendix, Text 2', cited))
            b_url = 'https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=067371'
            data['identifiers'] = [dict(scheme='bdtns', value='067371', url=b_url, status='confirmed')]
            data['resources'].append(dict(
                kind='hand_copy', url=b_url, reference='BDTNS 067371', reported_by=MOLINA,
                reported_at='p. 312, Appendix, Text 2', status='asserted', verification='reported',
                rights='See BDTNS and the source credit. Image not reproduced.'))
    for pid in sorted(out):
        yield compact(out[pid])


def studies(cat):
    ng = ng_index(cat)
    yield 'relations_culbertson', culbertson(cat, ng)
    yield 'relations_molina', molina(cat, ng)
