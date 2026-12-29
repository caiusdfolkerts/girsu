"""Reconcile the August 2022 CDLI CSV and ATF release against the corpus P IDs."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from io import TextIOWrapper
import json
from pathlib import Path
import re

from . import history_atf
from .history_io import ATF, CATALOGUE, open_source
from .history_fields import credits, descriptive, publications
from ..common import ROOT, atf_profile, compact, encode, p_number, read, write

P_REFERENCE = re.compile(r'\bP[0-9]{6,}\b')
REFERENCES = ('join_information', 'cdli_comments', 'object_remarks', 'text_remarks',
              'publication_history', 'author_remarks', 'seal_information', 'provenience_remarks')
BDTNS = re.compile(r'bdtns:([0-9]{6})(\s+dup\?)?')
SEAL = re.compile(r'S[0-9]{6}(?:[a-z]|\.[0-9]+)?')
COMPOSITE = re.compile(r'Q[0-9]{6}')
ARK = re.compile(r'21198/(?:zz[0-9a-z]{8}|z1[0-9a-z]{6})')
DIRECT = 'https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS='


def base_records(records):
    """Retain the October snapshot's labels and hashes, never its text."""
    result = {}
    for row in records:
        pid = p_number(row['id'])
        if pid in result:
            raise ValueError(f'Duplicate base ID {pid}')
        values = {k: row[k] for k in ('designation', 'museum_no', 'accession_no',
                  'excavation_no', 'seal_no', 'composite_no', 'dates_referenced',
                  'is_provenience_uncertain') if row.get(k)}
        inscription = row.get('inscription') or {}
        profile = inscription.get('profile') or atf_profile(inscription.get('atf') or '')
        values.update(
            collection='; '.join(c['collection']['collection'] for c in row.get('collections', [])),
            provenience=(row.get('provenience') or {}).get('provenience'),
            bdtns=[r['external_resource_key'] for r in row.get('external_resources', [])
                   if r['external_resource']['abbrev'] == 'BDTNS'],
            seal_id=[s['seal_no'].strip() for s in row.get('seals', []) if s['seal_no'] != 'S999999'],
            composite_id=[s['composite_no'] for s in row.get('composites', [])],
            numbered_sha256=profile.get('numbered_sha256'),
        )
        result[pid] = compact(values)
    return result


class Catalogue:
    """Collect exact source keys and inward pointers while streaming the full CSV."""

    def __init__(self, stream, wanted):
        self.rows = {}
        self.incoming = defaultdict(list)
        self.symbols = defaultdict(list)
        self.labels = defaultdict(list)
        self.all_ids = set()
        reader = csv.reader(stream, strict=True)
        header = next(reader)
        if len(set(header)) != len(header):
            raise ValueError('Duplicate CSV columns')
        pos = {k: header.index(k) for k in (*REFERENCES, 'id_text', 'object_type',
               'subgenre', 'seal_id', 'composite_id', 'museum_no', 'genre', 'id')}
        for n, cells in enumerate(reader, 2):
            if len(cells) != len(header):
                raise ValueError(f'Wrong column count at CSV record {n}')
            pid = p_number(cells[pos['id_text']])
            if pid in self.all_ids:
                raise ValueError(f'Duplicate CSV id_text for {pid}')
            self.all_ids.add(pid)
            self._symbols(pid, pos, cells)
            for field in REFERENCES:
                note = cells[pos[field]]
                if 'P' not in note or (pid in wanted and field != 'join_information'):
                    continue
                for target in sorted((set(P_REFERENCE.findall(note)) & wanted) - {pid}):
                    self.incoming[target].append(compact(dict(
                        source_record=pid, csv_record=n, source_field=field, evidence=note,
                        museum_no=cells[pos['museum_no']], flagged_fake=cells[pos['genre']] == 'fake (modern)' or None,
                    )))
            if pid in wanted:
                row = {k: v for k, v in zip(header, cells) if v.strip()}
                row['csv_record'] = n
                # Serialized storage avoids keeping hundreds of MB of strings resident.
                self.rows[pid] = encode(row)
                for key in ('designation', 'museum_no', 'external_id', 'ark_number'):
                    if value := row.get(key):
                        if key == 'external_id' and (key_match := BDTNS.fullmatch(value.strip())):
                            value = key_match[1]
                        scope = row.get('collection') if key == 'museum_no' else None
                        self.labels[(key, scope, value.strip())].append(pid)

    def _symbols(self, pid, pos, cells):
        symbol = cells[pos['seal_id']].strip()
        if cells[pos['object_type']] == 'seal (not impression)' and SEAL.fullmatch(symbol):
            self.symbols[symbol].append(pid)
        composite = cells[pos['composite_id']].strip()
        if cells[pos['subgenre']] == 'composite' and COMPOSITE.fullmatch(composite):
            self.symbols[composite].append(pid)

    def peers(self, pid, field, value, collection=None):
        return sorted(set(self.labels.get((field, collection, value.strip()), [])) - {pid})


def compare(row, base, issues):
    """Highlight revisions, preserving the old labels separately from the API."""
    newer, removed = {}, []
    for field in ('designation', 'museum_no', 'accession_no', 'excavation_no', 'collection',
                  'dates_referenced', 'provenience'):
        old, new = row.get(field, '').strip(), (base.get(field) or '').strip()
        if field == 'provenience':
            if old and old.endswith('?') != bool(base.get('is_provenience_uncertain')):
                newer['is_provenience_uncertain'] = bool(base.get('is_provenience_uncertain'))
            old = old.rstrip('? ').strip()
        if old != new:
            if new:
                newer[field] = new
            else:
                removed.append(field)
            if field == 'provenience' and old and new and not old.startswith('uncertain'):
                issues.append(dict(kind='history_provenience_difference',
                                   historical=row[field], base=new))
    return compact(dict(base_labels=newer, absent_from_base=removed))


def identifiers(pid, row, base, cat, details, issues):
    items = []
    if value := row.get('ark_number'):
        if not ARK.fullmatch(value):
            issues.append(dict(kind='history_ark_format', value=value))
        else:
            peers = cat.peers(pid, 'ark_number', value)
            if peers:
                issues.append(dict(kind='history_identifier_collision', scheme='ucla_ark',
                                   value=value, peers=peers))
            items.append(dict(scheme='ucla_ark', value=value, url='https://n2t.net/ark:/' + value,
                              resolver_status='unverified', legacy=True,
                              status='candidate' if peers else 'asserted'))
    if raw := row.get('external_id'):
        match = BDTNS.fullmatch(raw.strip())
        if not match:
            issues.append(dict(kind='history_unparsed_external_id', value=raw))
        else:
            value = match[1]
            peers = cat.peers(pid, 'external_id', value)
            others = base.get('bdtns', [])
            known = {m[1].zfill(6) for x in others
                     if (m := re.fullmatch(r'([0-9]{1,6})(?:\s+dup\?)?', x.strip()))}
            if peers:
                issues.append(dict(kind='history_identifier_collision', scheme='bdtns',
                                   value=value, peers=peers))
            if match[2]:
                issues.append(dict(kind='history_possible_duplicate', source_field='external_id', value=raw))
            if others and value not in known:
                issues.append(dict(kind='history_identifier_conflict', scheme='bdtns',
                                   historical=value, base=others))
            if not others:
                details['bdtns_absent_from_base'] = True
            items.append(dict(scheme='bdtns', value=value, url=DIRECT + value, source_value=raw,
                              status='candidate' if (peers or match[2] or (others and value not in known))
                              else 'asserted'))
    for label in details.pop('former_labels', []):
        items.append(dict(scheme='historical_inventory', **label))
    return items


def symbols(pid, row, base, cat, ids, details, issues):
    """A symbol can index a seal or composite, or refer to one on a different row."""
    edges = []
    for field, regex, scheme in [('seal_id', SEAL, 'cdli_seal'), ('composite_id', COMPOSITE, 'cdli_composite')]:
        note = row.get(field)
        if not note:
            continue
        seal = field == 'seal_id'
        standalone = (row.get('object_type') == 'seal (not impression)' if seal else
                      row.get('subgenre') == 'composite' or note == base.get('composite_no'))
        raw_parts = re.split(r',|\s+or\s+', note)
        parsed = set()
        for part in raw_parts:
            value = part.strip().rstrip(' ?')
            if not value or value in ('Sx', 'needed', 'S999999', 'Q999999'):
                details['markers'][field] = note
                continue
            if not regex.fullmatch(value):
                issues.append(dict(kind='history_unparsed_symbol', source_field=field, value=note))
                continue
            actual = cat.symbols.get(value, [])
            if len(actual) > 1:
                issues.append(dict(kind='history_identifier_collision', scheme=scheme, value=value,
                                   peers=sorted(set(actual) - {pid})))
            qualified = (' or ' in note or '?' in part or len(actual) > 1 or
                         seal and not standalone and re.search(
                         r'\?|uncertain|unsealed|illegible', row.get('seal_information', ''), re.I))
            status = 'candidate' if qualified else 'asserted'
            parsed.add(value)
            if standalone:
                ids.append(dict(scheme=scheme, value=value, source_value=note, status=status))
                continue
            target = actual[0] if len(actual) == 1 else value
            kind = ('impression_of' if seal else
                    'witness_of' if row.get('subgenre') == 'witness' else 'composite_reference')
            if target == pid:
                issues.append(dict(kind='history_symbol_self_reference', value=value))
                continue
            edges.append(compact(dict(kind=kind, target=target, source_field=field,
                target_scheme='cdli' if target != value else scheme, symbol=value,
                evidence=note, status=status if target != value else 'unresolved', identity_merge=False,
                candidates=sorted(actual) if len(actual) > 1 else None)))
        if not parsed:
            continue
        other = base.get('seal_no' if seal else 'composite_no') if standalone else base.get(field)
        known = {other} if isinstance(other, str) else set(other or [])
        if parsed != known:
            details.setdefault('symbol_changes', {})[field] = dict(historical=sorted(parsed), base=sorted(known))
            if known and not known.intersection(parsed):
                issues.append(dict(kind='history_symbol_disagreement', source_field=field,
                                   historical=note, base=sorted(known)))
                for edge in edges:
                    if edge['source_field'] == field:
                        edge['status'] = 'candidate'
    return edges


def pointers(pid, row, cat, details, issues):
    """Keep the original direction and source record of every documentary reference."""
    edges = []
    for field in REFERENCES:
        note = row.get(field, '')
        if not note:
            continue
        join = field == 'join_information'
        targets = set(P_REFERENCE.findall(note))
        if join:
            details[field] = note
            if pid in targets:
                details['join_role'] = 'lead' if ' lead' in note else 'self_reference'
            if not targets:
                details['join_basis'] = 'bibliographic_reference'
        for target in sorted(targets - {pid}):
            kind = ('lead_reference' if ' lead' in note else 'join_reference') if join else 'catalogue_cross_reference'
            status = 'asserted'
            if target not in cat.all_ids:
                issues.append(dict(kind='history_target_absent', source_field=field, target=target))
                status = 'unresolved'
            elif join and 'single entry' in note:
                issues.append(dict(kind='history_nonself_single_entry', source_field=field, target=target))
                status = 'candidate'
            elif re.search(r'possibly|perhaps|probably|appears to be', note, re.I):
                status = 'candidate'
            if pid == 'P102401' and target == 'P108398' and 'BM 13650+' in note:
                # The named inventory and P reference in this note disagree.
                issues.append(dict(kind='history_inconsistent_cross_reference', target=target, detail=note))
                status = 'candidate'
            edges.append(dict(kind=kind, source_field=field, evidence=note, target=target,
                              target_scheme='cdli', status=status, identity_merge=False))
    for ref in cat.incoming.get(pid, []):
        join = ref['source_field'] == 'join_information'
        status = 'candidate' if not join or 'single entry' in ref['evidence'] else 'asserted'
        if ref.get('flagged_fake'):
            status = 'unresolved'
            issues.append(dict(kind='history_join_source_flagged_fake', source_record=ref['source_record']))
        edges.append(dict(kind='incoming_join_reference' if join else 'incoming_catalogue_reference',
                          target=ref['source_record'], target_scheme='cdli', status=status,
                          identity_merge=False, **ref))
    return edges


def prepare(pid, cat, base, atf=None, conflicts=()):
    issues = list(conflicts)
    if pid not in cat.rows:
        if not atf:
            raise ValueError(f'No release evidence for {pid}')
        # An ATF member can exist without a catalogue row (P114364).
        issues.append(dict(kind='history_atf_without_catalogue'))
        item, resources = history_atf.resources(pid, {}, atf, {}, issues)
        return compact(dict(source='history', source_id=pid, status='asserted', basis='CDLI ATF header',
                            url=ATF.url, designation=atf.get('designation'), issues=issues,
                            resources=resources, details=dict(scope='historical', snapshot='2022-08', atf=item)))
    row = json.loads(cat.rows[pid])
    if p_number(row['id_text']) != pid:
        raise ValueError('Wrong historical CSV identifier')
    details = dict(scope='historical', snapshot='2022-08', markers={},
        csv_record=row['csv_record'], id_text=row['id_text'], id=row['id'], catalogue_url=CATALOGUE.url,
        comparison=compare(row, base, issues))
    designation, obj = descriptive(row, details, issues)
    for field, value in [('designation', designation), ('museum_no', obj.get('museum_no'))]:
        if value:
            peers = cat.peers(pid, field, value, row.get('collection') if field == 'museum_no' else None)
            if peers:
                issues.append(dict(kind='history_label_collision', source_field=field, value=value, peers=peers))
    ids = identifiers(pid, row, base, cat, details, issues)
    edges = symbols(pid, row, base, cat, ids, details, issues)
    edges.extend(pointers(pid, row, cat, details, issues))
    citations = publications(row, details, issues)
    details['credits'] = credits(row, details, issues)
    peers = cat.peers(pid, 'designation', atf['designation']) if atf and atf.get('designation') else []
    details['atf'], resources = history_atf.resources(
        pid, row, atf, details['credits'], issues, label_peers=peers)
    if not atf and details['credits'].get('atf_source'):
        details['atf_credit_without_release_member'] = True
    return compact(dict(source='history', source_id=pid, status='asserted', basis='CDLI CSV id_text',
                        url='https://cdli.earth/artifacts/' + str(int(row['id_text'])),
                        designation=designation, identifiers=ids, object=obj, publications=citations,
                        resources=resources, relations=edges, issues=issues, details=compact(details)))


def build(cdli_path, csv_path, atf_path):
    base = base_records(read(cdli_path))
    with open_source(csv_path) as data, TextIOWrapper(data, encoding='utf-8-sig', newline='') as stream:
        cat = Catalogue(stream, set(base))
    with open_source(atf_path) as stream:
        atf, conflicts = history_atf.observations(stream, base)
    print(f'{len(cat.rows)} of {len(base)} CSV hits, {len(atf)} ATF headers')
    for pid in sorted(cat.rows.keys() | atf.keys()):
        yield prepare(pid, cat, base[pid], atf.get(pid), conflicts.get(pid, ()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT/'inputs'/'cdli.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT/'evidence'/'history.jsonl.gz')
    parser.add_argument('--cache', type=Path, help='External cache for both release objects')
    parser.add_argument('--input', type=Path, help='Pinned cdli_cat.csv, raw or compressed')
    parser.add_argument('--atf', type=Path, help='Pinned cdliatf_unblocked.atf, raw or compressed')
    parser.add_argument('--fetch', action='store_true', help='Download missing files only')
    args = parser.parse_args()
    if not args.cache and not (args.input and args.atf):
        parser.error('Supply --cache or both --input and --atf')
    catalogue = CATALOGUE.obtain(args.input or args.cache/'cdli_cat.csv.gz', fetch=args.fetch)
    atf = ATF.obtain(args.atf or args.cache/'cdliatf_unblocked.atf.bz2', fetch=args.fetch)
    print(write(args.output, build(args.cdli, catalogue, atf)), 'historical rows')


if __name__ == '__main__':
    main()
