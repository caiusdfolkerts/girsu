"""Audit publication, witness and archive links independently of CDLI retirements.

Optional inputs are Földi & Molina, CDLB 2023:3, pp. 16–36 (PDF via pdftotext or HTML),
a CDLI metadata CSV and artifact pages named Pxxxxxx.html. Omitted checks stay visible.
"""

import argparse
import csv
import json
import re
import subprocess
from collections import Counter, defaultdict
from contextlib import closing
from html import unescape
from pathlib import Path

from lexical.align import align
from lexical.build import ARCHIVES, read_only
from lexical.oracc import OraccArchive
from lexical.snapshot import checksum

TABLE = Path(__file__).resolve().parents[1] / 'nisaba.tsv'
TITLE = re.compile(r'Nisaba 33, (\d{4})')
MUSEUM = re.compile(r'PUL Ex (\d+)(A\+B)?')
# Joined texts (n. 1), unrelated Ex 299a (n. 32), and local review cases.
EXCLUDE = {829, 830, 863, 1126, 1129}
WITHHOLD = {463, 585, 862}


def retirement(path):
    body = path.read_text(encoding='utf-8')
    match = re.search(r'<tr\s+id="related_retired_artifacts">(.*?)</tr>', body, flags=re.S)
    if match:
        plain = unescape(re.sub(r'<[^>]+>', ' ', match[1]))
        row = re.fullmatch(r'CDLI number (P\d{6}) (P\d{6}) \(retired\)', ' '.join(plain.split()))
        if row:
            return row.groups()
    raise ValueError(f'No single CDLI retirement in {path}')


def check(db, arc, rows, pdf=None, cdli=None):
    revision = db.execute("SELECT value FROM metadata WHERE name='name_sources'").fetchone()
    expected = {}
    if pdf:
        text = subprocess.check_output(['pdftotext', '-layout', str(pdf), '-'], text=True)
        pages = [' '.join(p.split()) for p in text.split('\f')]
    local, titles, museums = defaultdict(list), defaultdict(list), defaultdict(list)
    sources = set()
    for sid, witness, ref in db.execute('SELECT source,witness,oracc FROM document'):
        sources.add(sid)
        code, sep, title = witness.splitlines()[0].partition('=')
        number = TITLE.fullmatch(title.strip())
        if sep and number and code.strip() == '&' + sid:
            local[int(number[1])].append((sid, witness, json.loads(ref)['textid'] if ref else None))
    for ext, cat in arc.catalogue.items():
        number = TITLE.fullmatch(cat.get('primary_publication', ''))
        if number:
            titles[int(number[1])].append(ext)
        museums[cat.get('museum_no', '')].append(ext)

    seen = set()
    different_retirements = []
    counts = Counter(publications=0, withheld=0, pdf_checked=0, retirement_links=0, cdli_checked=0)
    for r in rows:
        number, page = int(r['number']), int(r['page'])
        published = MUSEUM.fullmatch(r['museum'])
        if number in seen or number in EXCLUDE or not published or not 1 <= page <= 42:
            raise ValueError(f'Unexpected publication record for Nisaba 33, {number}')
        seen.add(number)
        ((sid, witness, linked),) = local[number]
        (ext,) = titles[number]
        if revision and number not in WITHHOLD:
            expected[sid] = ext
        cat = arc.catalogue[ext]
        museum = f'PUL Ex {int(published[1]):04d}'
        has_envelope = '@envelope' in witness.splitlines()
        if (
            sid != r['source']
            or ext != r['text_id']
            or ext in sources
            or sid in arc.text_ids
            or linked != expected.get(sid)
            or cat['id_text'] != ext
            or cat['period'] != 'Ur III'
            or cat['museum_no'] != museum
            or museums[museum] != [ext]
            or cat['designation'] != f'{museum} = Nisaba 33, {number:04d}'
            or cat['provenience'] != ('Puzriš-Dagan' if number == 585 else 'Girsu')
            or has_envelope != (bool(published[2]) or number == 806)
            or cat['object_type'] != ('tablet & envelope' if has_envelope or number == 862 else 'tablet')
        ):
            raise ValueError(f'Publication mismatch for Nisaba 33, {number}')
        lines = {
            link.line
            for link in align(witness, arc.text(ext))
            if link.match == 'exact' and not link.marked
        }
        if len(lines) < 2 and number != 463:
            raise ValueError(f'Insufficient independent aligned lines for {sid}')
        counts['publications'] += 1
        counts['withheld'] += number in WITHHOLD
        if pdf:
            museum_pattern = re.escape(r['museum']).replace(r'\+', r'\s*\+\s*')
            pattern = rf'Nisaba 33,\s*{number}\s*\[\s*{museum_pattern}\s*\]'
            if len(re.findall(pattern, pages[page - 1])) != 1:
                raise ValueError(f'Check Nisaba 33, {number} on PDF page {page}')
            counts['pdf_checked'] += 1
        if bool(r['cdli']) != (number not in (585, 779)):
            raise ValueError(f'Check the CDLI retirement status for {sid}')
        if r['cdli']:
            if r['cdli'] != f'https://cdli.earth/artifacts/{sid[1:]}':
                raise ValueError(f'Unexpected CDLI URL for {sid}')
            counts['retirement_links'] += 1
            if cdli and (path := cdli / f'{sid}.html').is_file():
                if retirement(path) != (sid, ext):
                    raise ValueError(f'CDLI identifiers disagree for {sid}')
                counts['cdli_checked'] += 1
        elif cdli and (path := cdli / f'{sid}.html').is_file():
            current, retired = retirement(path)
            if current != sid or retired != {585: 'P517759', 779: 'P517955'}[number]:
                raise ValueError(f'Unexpected CDLI page for {sid}')
            if retired != ext:
                different_retirements.append(dict(source=sid, edition=ext, retired=retired))
    if len(seen) != 331 or not WITHHOLD <= seen:
        raise ValueError('Incomplete Nisaba 33 concordance')
    if revision and json.loads(revision[0])['links'] != expected:
        raise ValueError('Unexpected Nisaba 33 edition mapping')
    counts['imported'] = len(expected)
    counts['cdli_unchecked'] = counts['retirement_links'] - counts['cdli_checked']
    return dict(counts, different_retirements=different_retirements)


def publication_links(path, rows):
    """Test the additional artifact links in the HTML edition of CDLB 2023:3."""
    text = path.read_text(encoding='utf-8')
    pattern = (
        r'<a href="https?://cdli\.(?:ucla\.edu|earth)/(P\d{6})">'
        r'Nisaba 33, (\d+)</a> \[(PUL Ex \d+(?:A\+B)?)\]'
    )
    links = defaultdict(list)
    for sid, number, museum in re.findall(pattern, text):
        links[number].append((sid, museum))
    matched, differences = 0, []
    for row in rows:
        number = row['number']
        if links[number] == [(row['source'], row['museum'])]:
            matched += 1
        elif (
            number == '585'
            and links[number] == [('P362380', 'PUL Ex 930')]
            and links['584'] == [('P362379', 'PUL Ex 929')]
        ):
            differences.append(dict(local=row['source'], linked='P362380', number=number))
        else:
            raise ValueError(f'Check the HTML concordance for Nisaba 33, {number}')
    return dict(matched=matched, differences=differences)


def catalogue(path, rows):
    """Match current CDLI records, preserving their publication role and exceptions."""
    artifacts, museums, publications = defaultdict(list), defaultdict(list), defaultdict(list)
    columns = ('publications_key', 'publications_type', 'publications_exact_ref')
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for record in csv.DictReader(stream):
            sid = f'P{int(record["artifact_id"]):06d}'
            artifacts[sid].append(record)
            museums[record['museum_no']].append(sid)
            keys, roles, refs = [record[k].split('; ') for k in columns]
            if 'Ozaki2020Nisaba33' in keys:
                for key, role, number in zip(keys, roles, refs, strict=True):
                    if key == 'Ozaki2020Nisaba33':
                        publications[number].append((sid, role))

    counts = Counter(primary=0, history=0, matched=0)
    missing, alternatives, uncertain, differences = [], [], [], []
    for row in rows:
        sid, number = row['source'], row['number']
        museum = f'PUL Ex {int(MUSEUM.fullmatch(row["museum"])[1]):04d}'
        if not artifacts[sid]:
            missing.append(sid)
            continue
        if (
            len(artifacts[sid]) != 1
            or museums[museum] != [sid]
            or len(publications[number]) != 1
            or publications[number][0][0] != sid
        ):
            alternatives.append((sid, museums[museum], publications[number]))
            continue
        record = artifacts[sid][0]
        if (
            any(
                record[field] != '0'
                for field in (
                    'retired',
                    'is_provenience_uncertain',
                    'is_period_uncertain',
                    'is_artifact_type_uncertain',
                    'is_artifact_fake',
                )
            )
            or record['redirect_artifact_id']
        ):
            uncertain.append(sid)
            continue
        if record['designation'] != f'Nisaba 33, {int(number)}':
            differences.append((sid, record['designation']))
            if number != '585' or record['designation'] != 'Nisaba 33, 584':
                raise ValueError(f'Unexpected CDLI designation for {sid}')
        role = publications[number][0][1]
        pair = row['museum'].endswith('A+B') or number == '806'
        kind = 'envelope' if number == '862' else 'tablet & envelope' if pair else 'tablet'
        if (
            role not in ('primary', 'history')
            or record['provenience'] != 'Girsu (mod. Tello)'
            or record['period'] != 'Ur III (ca. 2100-2000 BC)'
            or record['artifact_type'] != kind
        ):
            raise ValueError(f'Unexpected CDLI metadata for {sid}')
        counts[role] += 1
        counts['matched'] += 1
    return dict(
        counts,
        missing=missing,
        alternatives=alternatives,
        uncertain=uncertain,
        designation_differences=differences,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexical', required=True, type=Path)
    parser.add_argument('--archive', required=True, type=Path, help='epsd2-admin-ur3.zip')
    parser.add_argument('--table', type=Path, default=TABLE)
    parser.add_argument('--pdf', type=Path)
    parser.add_argument('--html', type=Path, help='CDLB 2023:3 HTML edition')
    parser.add_argument('--cdli', type=Path, help='Directory of Pxxxxxx.html snapshots')
    parser.add_argument('--catalogue', type=Path, help='Current CDLI metadata CSV')
    args = parser.parse_args()
    if checksum(args.archive) != ARCHIVES['epsd2-admin-ur3.zip']:
        raise ValueError('Unexpected ePSD2 Ur III archive')
    with (
        closing(read_only(args.lexical)) as db,
        OraccArchive(args.archive) as arc,
        args.table.open(encoding='utf-8', newline='') as stream,
    ):
        rows = list(csv.DictReader(stream, delimiter='\t'))
        result = check(db, arc, rows, args.pdf, args.cdli)
        if args.html:
            result['html'] = publication_links(args.html, rows)
        if args.catalogue:
            result['catalogue'] = catalogue(args.catalogue, rows)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
