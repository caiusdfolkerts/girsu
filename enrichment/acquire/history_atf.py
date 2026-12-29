"""Structural evidence from the historical ATF release. No readings are exported."""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import re

from .history_io import ATF
from ..common import atf_profile, compact, line_translations, translated_markers

HEADER = re.compile(rb'^&\s*(P[0-9]{6,})(?=[=\s]|$)')
BM_NUMBER = re.compile(r'\bBM (\d{4,})')


def blocks(stream, wanted):
    """Emit complete, explicitly headed members with physical line and byte ranges.

    Read the numeric identifier all the way to its delimiter. A seven-digit
    out-of-scope header must never be treated as a six-digit one. An ampersand
    at column one ends a member, even if the next header is malformed.
    """
    pid = None
    data = bytearray()
    position = 0
    for line, raw in enumerate(stream, 1):
        if raw.startswith(b'&'):
            if pid:
                yield pid, start, first, bytes(data)
            data.clear()
            match = HEADER.match(raw)
            pid = match[1].decode('ascii') if match else None
            if pid not in wanted:
                pid = None
            first, start = line, position
        if pid:
            data.extend(raw)
        position += len(raw)
    if pid:
        yield pid, start, first, bytes(data)


def profile(pid, offset, first, raw):
    text = raw.decode('utf-8')
    data = atf_profile(text)
    if data.pop('headers', None) != [pid]:
        raise ValueError(f'ATF member boundary disagrees at {pid}')
    label = text.partition('\n')[0].partition('=')[2].strip()
    if not data['numbered_lines']:
        data['status_notes'] = [line.strip() for line in text.splitlines()
                                if line.lstrip().startswith('$')]
    last = first + raw.count(b'\n') - int(raw.endswith(b'\n'))
    return compact(dict(
        designation=label, line_first=first, line_last=last,
        byte_offset=offset, byte_length=len(raw), sha256=sha256(raw).hexdigest(),
        **line_translations(text), **data,
    ))


def observations(stream, base):
    """Never reassign a heading using the contents of another text."""
    seen, conflicts = {}, defaultdict(list)
    by_hash = defaultdict(list)
    for pid, row in base.items():
        if digest := row.get('numbered_sha256'):
            by_hash[digest].append(pid)
    for pid, offset, line, data in blocks(stream, base):
        if pid in seen:
            raise ValueError(f'Duplicate historical ATF heading for {pid}')
        entry = seen[pid] = profile(pid, offset, line, data)
        digest = entry.get('numbered_sha256')
        before = base[pid].get('numbered_sha256')
        if not digest:
            entry['comparison'] = 'no_numbered_lines'
        elif digest == before:
            entry['comparison'] = 'same_numbered_lines'
        else:
            entry['comparison'] = 'changed_numbered_lines' if before else 'no_numbered_lines_in_base'
            for other in sorted(by_hash.get(digest, ())):
                issue = dict(kind='history_numbered_lines_other_id',
                             historical_header=pid, base_id=other,
                             historical_label=entry.get('designation'),
                             base_label=base[other].get('designation'),
                             numbered_sha256=digest, line_first=line, identity_merge=False)
                # Same text is a warning, never positive evidence for a new ID.
                conflicts[pid].append(issue)
                conflicts[other].append(issue)
    return seen, conflicts


def resources(pid, row, observation, credits, issues, *, label_peers=()):
    """Credit strings alone do not prove that the bulk file contains a text."""
    if not observation:
        return {}, []
    item = observation.copy()
    item['url'] = ATF.url
    item['status'] = 'asserted'
    if item.get('designation') and row.get('designation') and item['designation'] != row['designation']:
        item['label_differs_from_csv'] = True
        if label_peers:
            issues.append(dict(kind='history_atf_label_collision', value=item['designation'],
                               peers=label_peers, identity_merge=False))
            item['status'] = 'candidate'
        museum = {int(n) for n in BM_NUMBER.findall(row.get('museum_no', ''))}
        heading = {int(n) for n in BM_NUMBER.findall(item['designation'])}
        if museum and heading and museum.isdisjoint(heading):
            issues.append(dict(kind='history_atf_inventory_conflict', heading=item['designation'],
                               museum_no=row['museum_no']))
            item['status'] = 'candidate'
    if row.get('atf_source', '').strip().lower() == 'no atf':
        issues.append(dict(kind='history_atf_marker_conflict', source_field='atf_source',
                           value=row['atf_source'], line_first=item['line_first']))
    if any(issue.get('historical_header') == pid
           for issue in issues if issue['kind'] == 'history_numbered_lines_other_id'):
        item['status'] = 'unresolved'
    if not item['numbered_lines'] or item['status'] == 'unresolved':
        return item, []
    # The URL locates the release. The byte range and header identify the member.
    where = dict(url=ATF.url, format='ATF', scope='historical', status=item['status'],
                 byte_offset=item['byte_offset'], byte_length=item['byte_length'],
                 line_first=item['line_first'], line_last=item['line_last'])
    partial = row.get('atf_source', '').strip().lower() == 'partial atf'
    kind = 'atf_metadata' if item.get('placeholders_only') else 'transliteration'
    linked = [compact(dict(kind=kind, numbered_lines=item['numbered_lines'],
                           extent='partial' if partial else None, credit=credits.get('atf_source'), **where))]
    if item.get('placeholders_only'):
        linked[0]['coverage'] = 'Only unreadable signs in the numbered lines'
    if languages := translated_markers(item):
        if row.get('translation_source', '').strip().lower().startswith('no translation'):
            issues.append(dict(kind='history_translation_marker_conflict',
                               source_field='translation_source', value=row['translation_source'],
                               line_first=item['line_first']))
        linked.append(compact(dict(kind='translation', languages=sorted(languages),
                                   markers=languages, placeholders=item.get('translation_placeholders'),
                                   credit=credits.get('translation_source'),
                                   extent='marked_lines', **where)))
    elif item.get('translation_placeholders'):
        issues.append(dict(kind='translation_placeholders', value=item['translation_placeholders'],
                           detail='Only placeholders occur on the archived translation lines.'))
    return item, linked
