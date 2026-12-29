"""Cross-check catalogue seal codes and edition structure.

Counts describe source entries. They cannot establish the number of
physical seals, impressions or people. A placeholder is never a target.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

from ..common import ROOT, compact, read, write


def unique(path, *fields):
    records = {}
    for row in read(path):
        pid = row['source_id']
        if pid in records:
            raise ValueError(f'Duplicate {pid} in {path.name}')
        data = row.get('details', {})
        records[pid] = {k: data[k] for k in fields if k in data}
    return records


def observations(path):
    """Retain competing BDTNS associations and the original seal strings."""
    result = defaultdict(list)
    for row in read(path):
        data = row.get('details', {})
        code = data.get('seal')
        credit = [n for n, c in enumerate(data.get('contributors', ()))
                  if c['role'] in ('Transliteration of seal', 'Revision of seal')]
        if not code and not credit:
            continue
        if code and not re.fullmatch(r'N|S(?: \((?:[1-9]\d*\??|\?)\))?', code):
            raise ValueError(f'Check BDTNS seal code {code!r} in {row["source_id"]}')
        result[row['source_id']].append(compact(dict(
            url=row['url'], status=row['status'], code=code, seal_credit_indices=credit,
            sha256=data['sha256'], fetched=data['fetched'])))
    return result


def compare_counts(counts):
    """Compare only recorded counts. Missing inputs and zero sections differ."""
    if len(counts) < 2:
        return 'single_count'
    if len(set(counts.values())) == 1:
        return 'equal_counts'
    return 'different_counts'


def audit(pid, cdli, registered, section, edition, oracc, bdtns):
    data = cdli['details']
    links = [item for item in cdli.get('relations', ()) if item['kind'] == 'impression_of']
    unknown = data.get('unidentified_seal_links', [])
    if any(x.get('symbol') == 'S999999' or x.get('target') == 'P533185' for x in links):
        raise ValueError(f'Placeholder used as a seal at {pid}')
    if unknown and data.get('seal_placeholder') != {'artifact': 'P533185', 'seal_no': 'S999999'}:
        raise ValueError(f'Check unidentified link provenance at {pid}')
    label = cdli.get('object', {}).get('seal_information', '').strip().casefold()
    state = label if label in {'unsealed', 'sealed'} else None
    markers = section.get('sections', [])
    portions = [p for p in edition.get('portions', []) if p['role'] == 'seal_section']
    if section and section.get('registered_sha256') != registered.get('registered_sha256'):
        raise ValueError(f'Check registered SHA-256 for {pid}')
    if edition and edition.get('project') != oracc.get('edition_project'):
        raise ValueError(f'Check ORACC project for {pid}')
    positive = [b for b in bdtns if b.get('code', '').startswith('S')]
    has_credit = any(b.get('seal_credit_indices') for b in bdtns)
    # A bare N in BDTNS and a bare 'unsealed' in CDLI each have an existing
    # source record. A comparison is useful when there are two observations.
    if not (links or unknown or markers or portions or positive or has_credit or (state and bdtns)):
        return None

    details = dict(scope='cross_check', cdli_snapshot=data['snapshot'])
    if state:
        details['cdli_seal_information'] = state
    if links:
        details['identified_link_ids'] = [item['link_id'] for item in links]
    if unknown:
        details['unidentified_link_ids'] = unknown
    if bdtns:
        details['bdtns'] = sorted(bdtns, key=lambda x: x['url'])
    counts = {}
    if links or unknown:
        counts['cdli_links'] = len(links) + len(unknown)
    if 'atf' in registered:
        details['registered_sha256'] = registered['registered_sha256']
        details['registered_seal_sections'] = len(markers)
        details['registered_sections_with_forms'] = sum(bool(m['forms']) for m in markers)
        if markers:
            counts['registered'] = len(markers)
    elif markers:
        raise ValueError(f'Unexpected registered seal markers at {pid}')
    if oracc.get('edition_project'):
        details['oracc_project'] = oracc['edition_project']
        details['oracc_seal_sections'] = len(portions)
        details['oracc_sections_with_words'] = sum(bool(p['words']) for p in portions)
        if portions:
            counts['oracc'] = len(portions)
    elif portions:
        raise ValueError(f'Unexpected ORACC seal section at {pid}')

    # A parenthesized number is compared literally. A bare S is not
    # converted to 1. Neither uncertain codes nor competing associations
    # contribute a number.
    if len(bdtns) == 1 and bdtns[0]['status'] == 'confirmed':
        if match := re.fullmatch(r'S \(([2-9]|[1-9]\d+)\)', bdtns[0].get('code', '')):
            counts['bdtns_parenthesis'] = int(match[1])
    if counts:
        details['positive_counts'] = counts
        details['comparison'] = compare_counts(counts)

    issues = []
    if any(b.get('code') == 'N' for b in bdtns):
        if links or unknown or markers or portions or state == 'sealed' or has_credit:
            issues.append(dict(
                kind='seal_code_n_with_other_evidence', status='candidate',
                detail='BDTNS gives N alongside a seal reference, credit, link or section.'))
    if state == 'unsealed' and (links or unknown or markers or portions or positive):
        issues.append(dict(kind='unsealed_with_other_evidence', status='candidate',
                           detail='CDLI says unsealed alongside additional seal evidence.'))
    if links and unknown:
        issues.append(dict(kind='mixed_seal_links',
                           detail='The carrier has both identified and unidentified impression links.'))
    if details.get('comparison') == 'different_counts':
        issues.append(dict(kind='seal_counts_differ',
                           detail='Source counts differ. The units are links, sections or a printed number.'))
    if markers and portions:
        if details['registered_sections_with_forms'] != details['oracc_sections_with_words']:
            issues.append(dict(kind='seal_section_content_differs',
                               detail='Counts of seal sections containing forms or words differ.'))
    if positive and not (links or unknown):
        status = 'candidate' if all(b['status'] == 'candidate' for b in positive) else 'asserted'
        issues.append(dict(kind='seal_code_without_link',
                           status=status,
                           detail='A BDTNS S code has no CDLI impression link in this snapshot.'))
    if len(bdtns) > 1:
        issues.append(dict(kind='multiple_bdtns_codes', status='candidate',
                           detail='More than one BDTNS catalogue entry contributes to this comparison.'))
    only_candidate = bdtns and all(b['status'] == 'candidate' for b in bdtns)
    if only_candidate and not (links or unknown or markers or portions):
        status = 'candidate'
    else:
        status = 'asserted'
    return compact(dict(
        source='glyptic_flags', source_id=pid, url=cdli['url'], status=status,
        basis='Cross-check of seal and impression fields for the same P number',
        details=details, issues=issues))


def extract(directory):
    registered = unique(directory / 'girsu.jsonl.gz', 'atf', 'registered_sha256')
    section = unique(directory / 'seal_sections.jsonl.gz', 'sections', 'registered_sha256')
    edition = unique(directory / 'specialist_seals.jsonl.gz', 'portions', 'project')
    oracc = unique(directory / 'oracc.jsonl.gz', 'edition_project')
    bdtns = observations(directory / 'bdtns.jsonl.gz')
    tally = Counter()
    seen = set()
    for row in read(directory / 'cdli.jsonl.gz'):
        pid = row['source_id']
        if pid in seen:
            raise ValueError(f'Duplicate CDLI entry at {pid}')
        seen.add(pid)
        result = audit(pid, row, registered[pid], section.get(pid, {}), edition.get(pid, {}),
                       oracc.get(pid, {}), bdtns.get(pid, ()))
        if result:
            tally.update(r['kind'] for r in result.get('issues', ()))
            yield result
    if seen != set(registered) or not (set(section) | set(edition) | set(oracc) | set(bdtns)) <= seen:
        raise ValueError('Check the input corpus')
    print(tally)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=ROOT / 'evidence')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/glyptic_flags.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.inputs)), 'seal flag cross-checks')
