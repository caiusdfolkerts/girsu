"""Rebuild the reviewed Civil index. No network or original texts in the output."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path
import re
import subprocess

from ..common import PID, ROOT, compact, read, sha, write


HERE = Path(__file__).parent
KEY = 'handle:2445/129686'
HANDLE = 'https://hdl.handle.net/2445/129686'
PDF = 'https://diposit.ub.edu/server/api/core/bitstreams/b0f1337d-8a4d-45fd-be59-80eb808612c3/content'
DIGEST = '96c39a01df7cbf93794f6c79a16285ee18df6f37f72c91bc94a02e24666a9af7'
TITLE = 'Studies in Sumerian Civilization. Selected Writings of Miguel Civil'
CITATION = ('Civil, Miguel, '+TITLE+', ed. Lluís Feliu, Barcino. Monographica Orientalia 7, '
            'Barcelona, Edicions de la Universitat de Barcelona, 2017')
VOLUME = dict(key=KEY, title=TITLE, year='2017', authors='Miguel Civil', editors='Lluís Feliu',
              citation=CITATION, isbn='978-84-9168-237-0', url=HANDLE)
RIGHTS = 'CC BY-NC-ND 3.0 Unported. See the notice on PDF page 6.'
ETANA = 'https://etana.org/sites/default/files/coretexts/17060.pdf'
CHICAGO = 'https://isac-assets.s3.amazonaws.com/isac-publications/'
# Offsets and individual printed page readings were checked in these scans.
SCANS = {
    'I.5': ('as20.pdf', 14, '.qwVIfdMPXj9kNvYV3BoDcxluFq3jP86',
            '0ce97196e9a676789f0163a224bef8dc189ad74dce66e0e93ed9cb43a0275a17'),
    'II.4': ('oppenheim_studies.pdf', 8, 'BnaS9VR5ulwBGkzxQu7Vena5A79UOA4W',
             '346cbb7480e0e6e28b6071632dbcc065fb8ec256f727709018a85fc844c776c5'),
    'II.6': ('as16.pdf', 8, 'nZaWVA4p1hGybhl0KDE1.z8EBGrXiVpQ',
             'd98f1529b0f811028030fac99bf84659580f1aa393526a05be00821cdea7a66d'),
}

# An exact citation to an article can coexist with ambiguity about which
# tablet it mentions. These alternatives are separate candidate observations.
CANDIDATES = {'Harvard', 'HLC379', 'A32030', 'HSS154', 'ITT6341'}
HLC_DIFFERENCE = ('Civil combines HLC 379 (pl. 2) with A 32030. CDLI assigns HLC 379 to '
                  'OIM A32033 (P110248) and OIM A32030 to HLC 375 (P110245).')
REVIEWS = {
    'Harvard': ('inventory_abbreviation',
                'H 6375 may be the Harvard accession 06375. The CDLI record has no MCS 3 link.'),
    'HLC379': ('edition_inventory_conflict', HLC_DIFFERENCE),
    'A32030': ('edition_inventory_conflict', HLC_DIFFERENCE),
    'HSS154': ('abbreviated_locator',
               'The number 154 follows the HSS 4/2 citation without repeating the work or item label.'),
    'ITT6341': ('edition_not_cross_checked',
                'Civil cites ITT 3/2 no. 6341. CDLI gives TCTI 3 no. 06341 and Ist L 06341.'),
    'ITTpart': ('edition_part_conflict',
                'Civil uses ITT 2/2 here for no. 892. The edition places no. 892 in ITT II/1, pp. 36–39.'),
    'ITT211': ('edition_label_conflict',
               'The reprint gives ITT 211 924 beside NSGU 213. CDLI lists ITT 2 no. 924 and NG 2 no. 213.'),
    'StOr': ('publication_locator_difference',
             'Civil gives StOr 46 p. 45. CDLI records 044 for the article on the same BM number.'),
    'JAOS': ('publication_locator_difference',
             'Civil gives JAOS 33 p. 30 with an exclamation mark. CDLI has 028 3 for Rochester 151.'),
}
PLATES = {
    'CT42': ('CT 7 42', '17759', 43),
    'CT17': ('CT 7, 17', '12942', 18),
    'CT718': ('CT 718', '12946', 19),
}


def page_url(page):
    return PDF+'#page='+str(int(page)+14)


def printed_range(value):
    if not re.fullmatch(r'[1-9]\d*(?:-[1-9]\d*)?', value):
        raise ValueError(f'Bad page locator {value!r}')
    first, _, last = value.partition('-')
    if int(first) > int(last or first):
        raise ValueError(f'Reversed page range {value!r}')
    return range(int(first), int(last or first)+1)


def table(name):
    with (HERE/name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def verify_file(path, digest):
    if sha(path) != digest:
        raise ValueError(f'New or incomplete PDF {path.name}. Review the locators against this edition.')


def reprint_pages(pdf):
    """Use the identified public reprint for a local page-by-page cross-check."""
    verify_file(pdf, DIGEST)
    data = subprocess.check_output(['pdftotext', '-layout', str(pdf), '-']).decode('utf-8')
    pages = data.split('\f')
    if len(pages) < 730:
        raise ValueError('Missing reprint pages')
    return {i:' '.join(pages[i+13].split()) for i in range(1,716)}


def checked_chapters(chapters, text=None):
    by_page = {}
    seen = set()
    for c in chapters:
        name = c['chapter']
        span = printed_range(c['reprint_pages'])
        printed_range(c['pages'])
        if name in seen or not re.fullmatch(r'I{1,3}\.\d+', name) or not c['title']:
            raise ValueError(f'Invalid chapter {name!r}')
        seen.add(name)
        if c['key'] and not re.fullmatch(r'bdtns:B\d{6}|ocb:KEI\d{8}|doi:10\.\d+/\d+', c['key']):
            raise ValueError(f'Unexpected publication key in {name}')
        if text is not None:
            opening = text[span.start]
            if (not opening.startswith(name+' '+c['title']+'*')
                    or c['pages'] not in opening or c['year'] not in opening
                    or '(2017) '+c['reprint_pages'] not in opening):
                raise ValueError(f'Chapter header or source note changed in {name}')
        for page in span:
            if page in by_page:
                raise ValueError(f'Overlapping chapter ranges at {page}')
            by_page[page] = c
    return by_page


def check_cdli(rows, records):
    """Require the reviewed P, its inventory and its exact, unique citation."""
    requested = {r['source_id'] for r in rows}
    keys = {(r['cdli_key'], r['cdli_reference']) for r in rows if r['cdli_key']}
    seen = defaultdict(list)
    inventories = {}
    for record in records:
        pid = record['source_id']
        if pid in requested:
            if pid in inventories:
                raise ValueError(f'Duplicate CDLI record {pid}')
            inventories[pid] = record.get('object', {})
        for pub in record.get('publications', ()):
            key = pub.get('key'), pub.get('reference')
            if key in keys:
                seen[key].append((pid, pub['designation'], str(pub['link_id'])))
    for r in rows:
        pid = r['source_id']
        if not PID.fullmatch(pid) or pid not in inventories:
            raise ValueError(f'Bad or absent source identifier {pid}')
        inv = inventories[pid]
        if (not r['cdli_museum'] or r['cdli_museum'] != inv.get('museum_no')
                or (r['cdli_accession'] and r['cdli_accession'] != inv.get('accession_no'))):
            raise ValueError(f'Inventory changed for {pid}')
        if r['cdli_key']:
            key = r['cdli_key'], r['cdli_reference']
            if seen[key] != [(pid, r['cdli_designation'], r['cdli_link_id'])]:
                raise ValueError(f'Absent, changed or ambiguous CDLI citation for {pid} {key}')
        elif r['review'] == 'Harvard':
            if not r['cdli_accession'].startswith('06375 ') or 'H 6375' not in r['item']:
                raise ValueError(f'Unverified accession for {pid}')
        else:
            # Only exact inventory references within the named collections.
            match = re.fullmatch(r'(?:OIM )?(A|BM) ?0*(\d+)', r['cdli_museum'])
            if not match or not re.search(r'\b'+match[1]+' '+match[2]+r'\b', r['item']):
                raise ValueError(f'Unverified inventory-only match for {pid}')


def review_issue(code):
    if code in PLATES:
        label, number, plate = PLATES[code]
        return dict(kind='publication_locator_conflict',
                    detail=f'Civil gives {label}. King’s 1899 CT 7 scan shows BM {number} on plate {plate}.',
                    url=ETANA+'#page='+str(plate+4))
    if code in REVIEWS:
        kind, detail = REVIEWS[code]
        return dict(kind=kind, detail=detail)
    if code not in ('', 'superscript', 'TU'):
        raise ValueError(f'Unknown review code {code!r}')


def observation(r, chapter, text=None):
    span = printed_range(r['pages'])
    name = chapter['chapter']
    place, item, code = r['place'], r['item'], r['review']
    marker = r['page_marker'] or item
    if not item or (text is not None and marker not in text[span.start]):
        raise ValueError(f'Unverified {name} p. {span.start} locator {marker!r}')
    if span[-1] not in printed_range(chapter['reprint_pages']):
        raise ValueError(f'Locator extends beyond {name}')
    loc = ('pp. ' if len(span)>1 else 'p. ')+r['pages'].replace('-', '–')
    if place:
        loc += ', '+place
    anchor = compact(dict(museum_no=r['cdli_museum'], accession_no=r['cdli_accession'],
                          key=r['cdli_key'], designation=r['cdli_designation'],
                          link_id=int(r['cdli_link_id']) if r['cdli_link_id'] else None,
                          reference=r['cdli_reference']))
    reason = 'CDLI work and item or plate' if r['cdli_key'] else 'museum inventory'
    if code in ('Harvard', 'ITT6341', 'A32030'):
        reason = 'inventory correspondence requiring review'
    elif code == 'TU':
        reason = 'TU in II.8, corresponding Reisner item, column or line'
    elif code == 'superscript':
        reason = 'superscript 4 in Telloh 164 identifies subitem 04'
    elif code in PLATES or code == 'StOr':
        reason = 'same museum inventory despite locator difference'
    detail = compact(dict(chapter=name, reference=loc, item=item, url=page_url(span.start),
                          status='candidate' if code in CANDIDATES else 'confirmed', basis=reason,
                          cdli=anchor, review=code))
    if r['original_page']:
        page = int(r['original_page'])
        if name not in SCANS or page not in printed_range(chapter['pages']):
            raise ValueError(f'Unverified original page in {name}')
        filename, offset, version, digest = SCANS[name]
        url = CHICAGO+filename+'?VersionId='+version+'#page='+str(page+offset)
        detail['original'] = dict(page=page, url=url, sha256=digest)
    elif name in SCANS:
        raise ValueError(f'Missing original page in {name}')
    return detail


def publications(chapter, locators):
    """Distinguish a read passage from a reference mediated by its reprint."""
    name, title = chapter['chapter'], chapter['title']
    candidate = any(a['status'] == 'candidate' for a in locators)
    status = 'candidate' if candidate else 'confirmed'
    checked = name in SCANS
    label = name+', '+' · '.join(a['reference']+' ('+a['item']+')' for a in locators)
    original_key = chapter['key']
    key_ns, _, native = original_key.partition(':')
    origin = chapter['container']
    year, pages = chapter['year'], chapter['pages'].replace('-', '–')
    # The 2017 source note uses the copyright year. AS 20 explicitly
    # distinguishes copyright 1975 from publication in 1976 (p. iv).
    issued = '1976' if name == 'I.5' else year
    reference = '2017 reprint, '+label
    if checked:
        reference = ' · '.join('p. '+str(a['original']['page'])+' ('+a['item']+')' for a in locators)
    old = compact(dict(
        key=original_key, key_status=status if original_key else None,
        key_basis='article title, author, container, year and pages' if original_key else None,
        type='citation' if checked else 'reported_reference',
        status=status if checked or candidate else 'asserted',
        authors='Miguel Civil', year=issued, year_as_cited=year if year != issued else None,
        title=title, container=origin, pages=pages,
        designation=title, citation=f'Civil, Miguel, “{title}”, {origin} ({issued}), pp. {pages}',
        doi=native if key_ns == 'doi' else None, reference=reference,
        reported_by=KEY, reported_at=label, source_url=locators[0]['url'],
        url=locators[0]['original']['url'] if checked else chapter['url'] or locators[0]['url'],
        work_url=chapter['url'] if checked else None,
        locator_source='original scan' if checked else '2017 reprint',
    ))
    if name == 'II.12':
        old['plates'] = 'V*–VI*'
    reprint = compact(dict(
        VOLUME, type='reprint', chapter=name, chapter_title=title, original_key=original_key,
        chapter_pages=chapter['reprint_pages'].replace('-', '–'),
        designation='Civil 2017, '+name+', '+title, reference=label,
        status=status, key_status=status, key_basis='repository handle for this volume',
        url=locators[0]['url'], work_url=HANDLE,
    ))
    return [old, reprint]


def assemble(rows, chapters, records, text=None):
    by_page = checked_chapters(chapters, text)
    check_cdli(rows, records)
    grouped = defaultdict(dict)
    for r in rows:
        page = printed_range(r['pages']).start
        if page not in by_page:
            raise ValueError(f'No article for printed page {page}')
        chapter = by_page[page]
        name = chapter['chapter']
        obs = observation(r, chapter, text)
        _, observations = grouped[r['source_id']].setdefault(name, (chapter, []))
        if obs in observations:
            raise ValueError(f'Repeated citation at {page}')
        observations.append(obs)
    for pid, articles in sorted(grouped.items()):
        publications_for_pid, details, issues, resources = [], [], [], []
        for chapter, occurrences in articles.values():
            publications_for_pid.extend(publications(chapter, occurrences))
            details.extend(occurrences)
            for o in occurrences:
                issue = review_issue(o.get('review',''))
                if issue and issue not in issues:
                    issues.append(issue)
                if o['chapter'] in ('I.14', 'II.21') and 'Appendix' in o['reference']:
                    resources.append(dict(kind='transliteration', url=o['url'], credit='Miguel Civil',
                                          status=o['status'], reference=o['reference'], rights=RIGHTS))
        yield compact(dict(
            source='civil', source_id=pid, url=HANDLE,
            status='candidate' if all(o['status']=='candidate' for o in details) else 'confirmed',
            basis='Reviewed reprint references and CDLI edition, plate or inventory anchors',
            publications=publications_for_pid, resources=resources, issues=issues,
            details=dict(accessed='2026-12-26', sha256=DIGEST, observations=details,
                         citation=CITATION, rights=RIGHTS, source_pdf=PDF),
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT/'evidence/cdli.jsonl.gz',
                        help='CDLI evidence, already scoped to Girsu')
    parser.add_argument('--output', type=Path, default=ROOT/'evidence/civil.jsonl.gz')
    parser.add_argument('--pdf', type=Path, help='Optionally check the public 2017 edition with pdftotext')
    parser.add_argument('--scans', type=Path, help='Optionally check hashes of the privately consulted scans')
    args = parser.parse_args()
    rows = table('civil_reviewed.tsv')
    if args.scans:
        for name, _, _, digest in SCANS.values():
            verify_file(args.scans/name, digest)
        verify_file(args.scans/'CT7.pdf', '43865446c592ab7b1d7ef27f2e1c9b10b8072acba3cf8f2a34aaa6b0072229d7')
    text = reprint_pages(args.pdf) if args.pdf else None
    evidence = list(assemble(rows, table('civil_chapters.tsv'), read(args.cdli), text))
    print(write(args.output, evidence), 'P IDs,', len(rows), 'locators,',
          sum(r['status']=='candidate' for r in evidence), 'candidate P IDs')


if __name__ == '__main__':
    main()
