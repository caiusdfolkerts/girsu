"""Reconcile CDLI's contextual documentary links without conflating records.

Run with python3 -m enrichment.acquire.relations. No network access.
All documentary evidence comes from comment fields, literal identifiers,
publication numbers or the separately attributed studies. No ATF
or content matching is involved.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re

from .cdli import artifact
from .cdli_inputs import snapshots
from .relations_notes import LINKS, P_NOTES, SHARED_EDITION, SM_COMPARISONS, SPANS
from ..common import ROOT, compact, p_number, sha, write

# Do not parse S003076a as S003076 or part of 1909.5.212 as a P number.
P_NUMBER = re.compile(r'P[0-9]{6}(?![0-9])')
SYMBOL = re.compile(r'\bS[0-9]{6}[a-z]?\b')
NO_ASSIGNMENT = 'unresolved'
TOP = ('designation', 'museum_no', 'accession_no', 'excavation_no', 'cdli_comments',
       'artifact_comments', 'artifact_type_comments', 'condition_description',
       'artifact_preservation', 'seal_information', 'provenience_comments',
       'period_comments', 'elevation', 'has_fragments', 'dates_referenced', 'height',
       'width', 'thickness', 'accounting_period', 'is_provenience_uncertain')
NESTED = {'genres': ('comments',), 'publications': ('publication_comments', 'exact_reference')}
PUBLICATION = 'publications.publication_comments'
GENRE = 'genres.comments'


@dataclass(frozen=True)
class Field:
    name: str
    pointer: str
    value: str | bool
    link_id: int | None = None
    publication_id: int | None = None
    publication: str | None = None

    def cite(self, excerpt=None):
        """Keep exact, case-sensitive excerpts recoverable without a fuzzy search."""
        if excerpt is None:
            excerpt = self.value
        if excerpt != self.value and excerpt not in self.value:
            raise ValueError(f'Bad source excerpt in {self.pointer}')
        return compact(dict(source_field=self.name, source_pointer=self.pointer, evidence=excerpt,
                            link_id=self.link_id, publication_id=self.publication_id,
                            publication=self.publication))


def fields(row):
    for k in TOP:
        val = row.get(k)
        if val:
            yield Field(k, '/'+k, val)
    if row.get('is_provenience_uncertain') and (name := (row.get('provenience') or {}).get('provenience')):
        yield Field('provenience.provenience', '/provenience/provenience', name)
    for k, keys in NESTED.items():
        for i, link in enumerate(row.get(k, [])):
            for key in keys:
                if val := (link.get(key) or '').strip():
                    yield Field(k+'.'+key, f'/{k}/{i}/{key}', val, link.get('id'),
                                link.get('publication_id'), link.get('publication', {}).get('designation'))
    for i, link in enumerate(row.get('publications', [])):
        if link.get('publication_id') == 1653404:
            pub = link['publication']
            yield Field('publications.publication.title', f'/publications/{i}/publication/title',
                        pub['title'], link['id'], link['publication_id'], pub.get('designation'))


class Catalogue:
    def __init__(self, triples):
        self.by_id = {}
        self.current = set()
        self.seals = defaultdict(set)
        self.by_inventory = defaultdict(set)
        self.by_designation = defaultdict(set)
        self.types = {}
        self.owners = {}
        self.bdtns = {}
        self.bm = {}
        self.out = {}
        for pid, old, found in triples:
            row = found or old
            if pid in self.by_id or not row or pid != p_number(row['id']):
                raise ValueError(f'Unknown or repeated CDLI observation for {pid}')
            self.by_id[pid] = list(fields(row))
            self.types[pid] = row.get('artifact_type', {}).get('artifact_type')
            self.owners[pid] = tuple(sorted(x['collection_id'] for x in row.get('collections', [])))
            bids = {x['external_resource_key'] for x in row.get('external_resources', [])
                    if x['external_resource']['abbrev'] == 'BDTNS'}
            if bids:
                self.bdtns[pid] = bids
            bm = {x['external_resource_key'] for x in row.get('external_resources', [])
                  if x['external_resource']['abbrev'] == 'BM'}
            if bm:
                self.bm[pid] = bm
            if found:
                self.current.add(pid)
            for name, mapping in [('museum_no', self.by_inventory), ('designation', self.by_designation)]:
                value = (row.get(name) or '').strip()
                if re.search(r'[0-9]', value):
                    mapping[value].add(pid)
            if value := row.get('seal_no'):
                self.seals[value].add(pid)
            for x in row.get('seals', []):
                if (seal := x.get('seal') or {}).get('id') and x.get('seal_no') != 'S999999':
                    self.seals[x['seal_no']].add(p_number(seal['id']))

    def item(self, pid):
        if pid not in self.out:
            obs = 'update' if pid in self.current else 'base'
            self.out[pid] = dict(source='relations', source_id=pid, url=artifact(pid),
                                 status='asserted', basis='CDLI catalogue metadata and cited locators',
                                 details=compact(dict(snapshot=obs, scope='historical' if obs == 'base' else None)))
        return self.out[pid]

    def note(self, pid, section, data):
        self.item(pid)['details'].setdefault(section, []).append(data)

    def issue(self, pid, kind, detail, **extra):
        self.item(pid).setdefault('issues', []).append(dict(kind=kind, detail=detail, **extra))

    def lookup(self, pid, name):
        return next((x.value for x in self.by_id.get(pid, ()) if x.name == name), None)

    def resolve(self, src, inv):
        # No global normalization or partial number match. Restrict museum
        # shorthand to the same collection(s) and a single full inventory.
        obj = self.by_inventory.get(inv, ())
        if len(obj) == 1:
            dst, = obj
            if self.owners[src] and self.owners[src] == self.owners[dst]:
                return dst
        return None

    def relation(self, pid, field, kind, target, status='asserted', *, scheme=None,
                 excerpt=None, target_field=None, **extra):
        if pid == target:
            raise ValueError(f'Attempted self edge in {pid}: {field.pointer}')
        is_p = bool(P_NUMBER.fullmatch(target))
        if not scheme:
            scheme = 'cdli' if is_p else 'inventory'
        if is_p and target not in self.by_id and scheme == 'cdli':
            status = NO_ASSIGNMENT
        rel = compact(dict(
            kind=kind, target=target, target_scheme=scheme, status=status,
            identity_merge=False, url=artifact(target) if is_p else None,
            target_in_corpus=(target in self.by_id) if is_p else None,
            target_snapshot=('update' if target in self.current else 'base')
            if target in self.by_id else None,
            target_field=target_field.pointer if target_field else None,
            target_value=target_field.value if target_field else None,
            target_link_id=target_field.link_id if target_field else None,
            **field.cite(excerpt), **extra))
        self.item(pid).setdefault('relations', []).append(rel)

    def rows(self):
        for pid, row in sorted(self.out.items()):
            # A bare candidate in a review row should not count as an
            # asserted association. Descriptive observations remain distinct.
            statuses = {r['status'] for r in row.get('relations', [])}
            for section in row['details'].values():
                if isinstance(section, list):
                    statuses.update(item.get('status', 'asserted') for item in section)
            if statuses and 'asserted' not in statuses:
                row['status'] = 'candidate' if 'candidate' in statuses else NO_ASSIGNMENT
            yield row


def p_notes(cat, pid, field):
    if field.name in ('designation', 'museum_no', 'accession_no') or not isinstance(field.value, str):
        return
    # Some comments repeat the lead identifier without a separator.
    for q in dict.fromkeys(P_NUMBER.findall(field.value)):
        if q == pid:
            continue
        anchor, kind, status = P_NOTES.get(pid, ('', 'unclassified_reference', NO_ASSIGNMENT))
        if anchor not in field.value:
            kind, status = 'unclassified_reference', NO_ASSIGNMENT
        if kind in ('misplaced_reference', 'unclassified_reference', 'unexplained_reference'):
            cat.issue(pid, kind, 'The field gives a P number without specifying the relationship.',
                      target=q, source_pointer=field.pointer)
        if pid == 'P102401':
            cat.issue(pid, 'inventory_pid_disagreement',
                      'The cited P number carries BM 018042. The cited BM 13650+ points to P108388.',
                      candidates=['P108398', 'P108388'])
        if pid in ('P202053', 'P497995'):
            cat.issue(pid, 'opposing_copy_directions',
                      'Each note describes its own tablet as a possible copy of the other.', target=q)
        if q not in cat.by_id:
            cat.issue(pid, 'p_outside_snapshot', 'No observation of the referenced P number in this corpus.', target=q)
        cat.relation(pid, field, kind, q, status, passage_pairs=SPANS.get(pid),
                     basis='explicit P number', symbol='S007848' if pid == 'P492207' else None)


def seal_notes(cat, pid, field):
    if field.name not in ('seal_information', 'cdli_comments'):
        return
    if field.name == 'seal_information' and cat.lookup(pid, 'cdli_comments') == field.value:
        return
    for symbol in dict.fromkeys(SYMBOL.findall(field.value)):
        text = field.value.casefold()
        if 'owner' in text:
            kind = 'same_seal_owner'
        elif 'same seal' in text or 'identifies this as' in text:
            kind = 'seal_identification'
        elif text.startswith('or '):
            kind = 'alternative_seal'
        elif 'cf.' in text and not text.startswith(symbol.casefold()):
            kind = 'seal_comparison'
        else:
            kind = 'proposed_seal'
        tentative = kind in ('alternative_seal', 'proposed_seal', 'seal_identification')
        if kind == 'same_seal_owner' and ('?' in text or 'probably' in text):
            tentative = True
        matches = cat.seals.get(symbol, set())
        if len(matches) == 1 and pid not in matches:
            target, = matches
            scheme = 'cdli'
            status = 'candidate' if tentative else 'asserted'
        else:
            target, scheme, status = symbol, 'cdli_seal', NO_ASSIGNMENT
        cat.relation(pid, field, kind, target, status, scheme=scheme, symbol=symbol,
                     basis='exact seal symbol', matches=sorted(matches) if len(matches) > 1 else None)


def reviewed_notes(cat):
    for pid, anchor, kind, target, witness, status in LINKS:
        if pid not in cat.by_id:
            continue
        matches = [f for f in cat.by_id[pid] if f.name not in ('museum_no', 'designation', 'accession_no',
                   'publications.exact_reference') and isinstance(f.value, str) and anchor in f.value]
        if not matches:
            raise ValueError(f'Changed source note for {pid}: {anchor!r}')
        # A note may occur in both artifact and publication fields.
        field = matches[0]
        if target.startswith('P') and P_NUMBER.fullmatch(target):
            peer = next((f for f in cat.by_id.get(target, ()) if f.value == witness
                         or (f.publication and f.publication + ' | ' + f.value == witness)), None)
            if not peer:
                raise ValueError(f'Changed target witness {pid} → {target}: {witness!r}')
            scheme = 'cdli'
        else:
            peer = None
            scheme = 'inventory' if target.startswith(('BM ', 'AO ', 'LB ', 'UT ', 'SM ')) else 'edition'
        if pid == 'P388391' and not (field.publication == 'MVN 5'
                                    and any(f.link_id == field.link_id and f.value == '166' for f in cat.by_id[pid])):
            raise ValueError('Recheck the numbered duplicate in MVN 5')
        cat.relation(pid, field, kind, target, status, scheme=scheme, target_field=peer,
                     excerpt=anchor if len(field.value) > 170 else None,
                     passage_pairs=SPANS.get(pid), basis='reviewed catalogue reference')
    for pid, (anchor, numbers) in SM_COMPARISONS.items():
        if pid not in cat.by_id:
            continue
        field = next((f for f in cat.by_id[pid] if f.name == GENRE and anchor in f.value), None)
        if not field or not cat.lookup(pid, 'museum_no').startswith('SM 1909.05.'):
            raise ValueError(f'Recheck SM comparison in {pid}')
        for number in numbers:
            value = f'SM 1909.05.{number:03d}'
            dst = cat.resolve(pid, value)
            cat.relation(pid, field, 'comparison', dst or value, 'asserted' if dst else NO_ASSIGNMENT,
                         excerpt=anchor, museum_no=value, basis='SM 1909.05 series in catalogue comment')


def collisions(cat, outside):
    """Report identifier overlaps, independently of text or object identity."""
    for name, values, kind in [('museum_no', cat.by_inventory, 'shared_inventory'),
                                ('designation', cat.by_designation, 'shared_designation')]:
        for value, ids in values.items():
            if len(ids) < 2:
                continue
            for src in sorted(ids):
                for dst in sorted(ids - {src}):
                    if name == 'museum_no' and cat.owners[src] != cat.owners[dst]:
                        continue
                    f = next(f for f in cat.by_id[src] if f.name == name)
                    peer = next(f for f in cat.by_id[dst] if f.name == name)
                    cat.relation(src, f, kind, dst, 'candidate', target_field=peer,
                                 basis='exact field overlap only')
    for entry in outside:
        m, d = entry.get('museum_no', ''), entry.get('designation', '')
        for pid in sorted(cat.by_inventory.get(m, set()) & cat.by_designation.get(d, set())):
            f = next(f for f in cat.by_id[pid] if f.name == 'museum_no')
            cat.relation(pid, f, 'shared_inventory_and_designation', p_number(entry['id']),
                         'candidate', basis='matching out-of-scope search result',
                         counterpart=entry, counterpart_source='cdli-update.json#/outside')
    for publication_id, number, a, b in SHARED_EDITION:
        if a not in cat.by_id or b not in cat.by_id:
            continue
        for pid, target in ((a,b), (b,a)):
            def ref(p):
                return next((f for f in cat.by_id[p] if f.publication_id == publication_id
                            and f.name == 'publications.exact_reference' and f.value == number), None)
            field, peer = ref(pid), ref(target)
            if not field or not peer:
                raise ValueError(f'Recheck common locator {a}, {b} in publication {publication_id}')
            cat.relation(pid, field, 'shared_edition_locator', target, 'candidate',
                         target_field=peer, basis='matching publication ID and exact reference')


SM_ACCESSION = re.compile(r'(?:(\d{5}) )?\(SM catalogue: (\d{4})\)')


def sm_accessions(cat):
    """Keep the object and catalogue registers independent, even when both occur."""
    numbers = defaultdict(list)
    for pid, row in cat.by_id.items():
        if not (cat.lookup(pid, 'museum_no') or '').startswith('SM '):
            continue
        for field in row:
            if field.name == 'accession_no':
                for m in SM_ACCESSION.finditer(field.value):
                    for kind, token in zip(('sm_accession', 'sm_catalogue'), m.groups()):
                        if token:
                            numbers[(cat.owners[pid], kind, token)].append((pid, field, m[0]))
    for (owners, kind, token), group in sorted(numbers.items()):
        if not owners or len(group) < 2:
            continue
        for pid, field, entry in sorted(group, key=lambda x: x[0]):
            for other, peer, target_entry in sorted(group, key=lambda x: x[0]):
                if other != pid:
                    cat.relation(pid, field, 'shared_'+kind, other, 'candidate',
                                 target_field=peer, excerpt=entry, target_entry=target_entry,
                                 register_number=token, basis='same SM register and collection')


# Headings of catalogue notes containing inventory shorthand. These regexes
# only apply inside a British Museum record and never match an isolated number.
BM_REFS = (
    ('duplicate', r'\bduplicate (?:of )?(?:BM )?'),
    ('joined_to', r'\bJoined to (?:BM )?'),
    ('joined_to', r'; \+ '),
    ('sign_comparison', r'\bsame sign in tablet '),
    ('catalogue_comparison', r'\b(?:cf\.? |Record similar to )'),
)
BM_NUMBER = re.compile(r'\bBM [0-9]{5,6}')
BM_CASE = re.compile(r'\bCase [o0]f (\d{5,6})(?!\d)', re.I)
CASE_CITATION = re.compile(r'^BM (\d{5,6})\+A(?: \(catalogue\))?$')


def bm_notes(cat, pid, field):
    museum = cat.lookup(pid, 'museum_no') or ''
    if not BM_NUMBER.match(museum):
        return
    if field.name == 'publications.exact_reference' and CASE_CITATION.match(field.value):
        cat.note(pid, 'case_references', dict(kind='catalogue_plus_a', **field.cite()))
    if field.name != GENRE:
        return
    text = field.value
    if m := BM_CASE.search(text):
        value = f'BM {int(m[1]):06d}'
        # A sub-entry "A: Case of ..." often refers to the tablet already
        # described under this very P number. It is not a second P target.
        if value in museum and (re.search(re.escape(value) + r'\b', museum) or text.startswith('A:')):
            cat.note(pid, 'case_references', dict(kind='case_of_listed_tablet', museum_no=value,
                                                 **field.cite(m[0])))
        else:
            target = cat.resolve(pid, value)
            status = 'asserted' if target else NO_ASSIGNMENT
            if 'A: Case of ' in text and value not in museum:
                cat.issue(pid, 'case_number_mismatch', 'The case reference differs from the inventory number.',
                          value=value, museum_no=museum)
                status = 'candidate' if target else NO_ASSIGNMENT
            cat.relation(pid, field, 'case_of', target or value, status, excerpt=m[0], museum_no=value)
    if '/ Case:' in text:
        segment = text[text.index('/ Case:'):].split(' (CBT')[0]
        if re.search(r'altered|variant', segment, re.I):
            subtype = 'case_text_variant'
        elif 'Date only' in segment:
            subtype = 'case_date_only'
        elif re.search(r'same|corresponding', segment, re.I):
            subtype = 'case_comparison'
        else:
            subtype = 'case_description'
        cat.note(pid, 'case_references', dict(kind=subtype, **field.cite(segment)))
    for kind, prefix in BM_REFS:
        for m in re.finditer(prefix + r'(\d{5,6}[a-z]?)(?!\w)', text, re.I):
            suffix = m[1][-1] if m[1][-1].isalpha() else ''
            value = 'BM ' + m[1].removesuffix(suffix).zfill(6) + suffix
            target = cat.resolve(pid, value)
            # P318337 carries a bare inventory, though CBT 2 identifies its
            # suffixed case. Require the exact case locator on the same row.
            if suffix.lower() == 'a' and not target:
                base = cat.resolve(pid, value[:-1])
                if base and any(f.name == 'publications.exact_reference' and f.value.startswith(
                        value[:-1] + '+A') for f in cat.by_id[base]):
                    target = base
            if target == pid:
                continue
            cat.relation(pid, field, kind, target or value, 'asserted' if target else NO_ASSIGNMENT,
                         excerpt=m[0].strip(), museum_no=value, basis='BM number in catalogue comment')


# Ampersands, bare and parenthesized pluses are kept separate. Even an
# unqualified plus need not mean a physical join (e.g. tablet and envelope).
SEPARATOR = re.compile(r'\s*(\(\+\)|\(&|\(and|[+&])\s*')
PREFIX = re.compile(r'^(Ist L |LB |JRL )\d+$')
CAST_LABEL = re.compile(r' \(casts?\)$')
JOIN_COMMENT = re.compile(r'\bjoin\b', re.I)
TCTI_PART = re.compile(r'\+\s*L\.\s*(\d{4,5})')
CASE_PAIR = re.compile(r'(?:[Ss]ealed envel\. \+ tabl\.?|tablilla y envoltorio)')

# Deliberately reviewed shorthand only. "P 00921" is a museum series in the
# inventory statement and never expanded to a CDLI P number.
SHORTHAND = {
    ('P102769', 'b'): 'MH 124/24b',
    ('P141892', 'b'): 'BM 013000b',
    ('P234827', 'c'): 'KM 89003c',
    ('P234876', 'b'): 'KM 89087b',
    ('P500988', 'L00243'): 'Ist L 00243',
    ('P122731', '006 ?)'): 'NYPLC 006',
}
REVIEW_COMPONENT = {
    'P121373': ('BM 088807',),  # See Firth's narrower 2015 list.
    'P206913': ('BM 025102A',),
    'P110780': ('Ist L 28665',),
    'P127604': ('EBKT x',),
}


def inventory_parts(pid, value):
    """Preserve each occurrence. No presumed pairing across separate fields."""
    parts = SEPARATOR.split(value.strip())
    if len(parts) == 1:
        return
    prefix = PREFIX.fullmatch(parts[0])
    for i, raw in enumerate(parts[::2]):
        connective = parts[2*i-1] if i else None
        name = CAST_LABEL.sub('', raw).removesuffix(' ?)').strip()
        status = 'asserted'
        if re.fullmatch(r'frags?\.|\?', raw) or not raw:
            status = NO_ASSIGNMENT
        elif '?' in raw or connective == '(+)' or raw in REVIEW_COMPONENT.get(pid, ()):
            status = 'candidate'
        expansion = SHORTHAND.get((pid, raw))
        if raw.isdigit() and prefix:
            expansion = prefix[1] + raw
        if expansion:
            name = expansion
        yield compact(dict(ordinal=i+1, raw=raw, name=name, connective=connective, status=status,
                           expanded_from=raw if expansion else None))


def inventory(cat, pid, f):
    items = list(inventory_parts(pid, f.value))
    if not items:
        return
    cat.note(pid, 'inventory_groups', dict(**f.cite(), artifact_type=cat.types[pid], parts=items))
    seen = set()
    for part in items:
        key = part.get('name')
        if not key:
            cat.issue(pid, 'open_inventory_list', 'The inventory field ends with a separator.')
            continue
        if key in seen:
            cat.issue(pid, 'repeated_inventory_component',
                      'The same inventory occurs more than once in the expression.', value=key)
            continue
        seen.add(key)
        if part['status'] == NO_ASSIGNMENT:
            cat.issue(pid, 'unnumbered_fragment', 'Fragment designation without an inventory number.', value=key)
            continue
        kind = 'listed_inventory'
        if pid == 'P248966' or (pid == 'P374120' and key.startswith('UM ')):
            kind = 'cast_reference'
        elif pid == 'P374322':
            kind = 'cast_group_inventory'
        cat.relation(pid, f, kind, key, part['status'], scheme='inventory',
                     ordinal=part['ordinal'], connective=part.get('connective'),
                     expanded_from=part.get('expanded_from'))
        # A second P record can itself carry a member of this group. A
        # component overlap is not an alias for the whole compound.
        dst = cat.resolve(pid, key)
        if dst and dst != pid:
            cat.relation(pid, f, 'shared_inventory_component', dst, 'candidate', museum_no=key)
    if pid == 'P206913':
        cat.issue(pid, 'different_case_numbers', 'The paired numbers differ before the letter suffix.')
    if pid == 'P500988':
        cat.issue(pid, 'mixed_inventory_series',
                  'The compound inventory ends with P 00921. Keep the museum designation literal.')
    if pid == 'P374120':
        cat.relation(pid, f, 'possible_original', 'BM 093287', 'candidate',
                     basis='Two UM casts are identified separately by the NATN reference.')


def designations(cat, pid, field):
    name, v = field.name, field.value
    if name == 'designation' and re.search(r'[&+=]', v):
        if v == cat.lookup(pid, 'museum_no'):
            return
        if pid in ('P109902', 'P110027'):  # two plates of one edition
            return
        if '=' in v:
            kind = 'equated_designations'
        elif '+' in v:
            kind = 'plus_designation'
        else:
            kind = 'multiple_designations'
        data = dict(kind=kind, status='candidate' if '?' in v else 'asserted', **field.cite())
        cat.note(pid, 'edition_expressions', data)
        if re.search(r'\+\s*\?', v):
            cat.issue(pid, 'unknown_join_partner', 'No counterpart named after the plus.', value=v)
        elif v.endswith('&'):
            cat.issue(pid, 'open_edition_list', 'The designation ends with an ampersand.')
    if name == 'accession_no' and re.search(r'[&+=]', v):
        cat.note(pid, 'accession_expressions', dict(**field.cite(),
                 status='candidate' if '?' in v or '(+)' in v else 'asserted'))
    if name == PUBLICATION:
        if CASE_PAIR.search(v):
            cat.note(pid, 'case_references', dict(kind='tablet_and_envelope', **field.cite()))
        if JOIN_COMMENT.search(v):
            cat.note(pid, 'join_statements', dict(kind='publication_join', **field.cite(),
                     status='candidate' if 'to join' in v else 'asserted'))
        if pid == 'P121373' and 'Erm 04119' in v:
            cat.note(pid, 'cast_notes', dict(kind='inventory_in_edition', **field.cite()))
        if 'cast' in v.casefold():
            cat.note(pid, 'cast_notes', dict(kind='cast_statement', **field.cite()))
        if 'fake ?' in v:
            cat.note(pid, 'cast_notes', dict(kind='authenticity_question', status='candidate', **field.cite()))
    if name in (PUBLICATION, 'publications.exact_reference') and (field.publication or '').startswith('TCTI'):
        for m in TCTI_PART.finditer(v):
            value = 'Ist L ' + m[1].zfill(5)
            parts = list(inventory_parts(pid, cat.lookup(pid, 'museum_no') or ''))
            listed = any(x.get('name') == value for x in parts)
            cat.relation(pid, field, 'edition_join_reference', value, 'asserted' if listed else 'candidate',
                         scheme='inventory', in_inventory_field=listed, raw=m[0])
            if not listed:
                cat.issue(pid, 'unmatched_edition_component',
                          'The publication locator includes a number absent from the inventory field.',
                          value=value, source_pointer=field.pointer)
    if name == 'publications.exact_reference' and (field.publication or '').startswith(('TCTI', 'ITT ')):
        if '+' in v:
            cat.note(pid, 'edition_expressions', dict(kind='plus_reference', **field.cite()))
    if name == 'publications.exact_reference' and pid == 'P248966' and 'Bod A' in v:
        cat.issue(pid, 'cast_plate_discrepancy',
                  'The designation cites plate 179 for Bod A 01. The publication fields refer to plate 181.',
                  **field.cite())


# Preserve what was observed, not a reconstruction or a judgment on the
# presence of an independently catalogued object. Categories can coexist.
FRAGMENT = re.compile(r'\b(?:fragment(?:ary|s)?|frags?|frgts?)\b', re.I)
TABLET_PORTION = re.compile(r'\b(?:part|piece|portion) of (?:an? |the )?(?:[\w/ .-]{0,20})\b(?:tablet|envelop[e]?)\b', re.I)
GLUED = re.compile(r'\b(?:glued|reattached)\b', re.I)
MULTIPLE = re.compile(r'\b(?:2|3|two|three|many|several) (?:pieces|parts|fragments|bits)\b', re.I)
ATTACHED = re.compile(r'\b(?:attached|adhering|stuck to)\b', re.I)
DETACHED = re.compile(r'\b(?:detached|others loose|in small plastic bag)\b', re.I)
VISIBLE = re.compile(r'\b(?:partially visible|tablet shows through)\b', re.I)
CAST = re.compile(r'\bcasts?\b', re.I)
GABA = re.compile(r'\bgaba-ri\b', re.I)
COPY = re.compile(r'\b(?:copy (?:\(gaba-ri\) )?of (?:the |a )?tablet|duplicate of a record)\b', re.I)
PIECES = ('artifact_comments', 'artifact_type_comments', 'condition_description',
          'artifact_preservation', GENRE, 'cdli_comments', PUBLICATION, 'publications.exact_reference')
CASE_MARKERS = (
    ('unopened', r'\b(?:potentially )?(?:unopened (?:envelope|case)|case unopened)\b(?: *\?)?'),
    ('unbroken', r'\b(?:unbroken envelope|unboken tablet case)\b'),
    ('partially_opened', r'\bpartially opened envelope\b'),
    ('tablet_inside', r'\b(?:tablet in (?:case|envelope)|case \+ tablet inside|case w/ tablet inside)\b'),
    ('envelope_only', r'\b(?:envelope (?:fragment )?only|fragment of envelope only|frag\. of case only)\b'),
    ('case_damage', r'\bcase badly disintegrated\b'),
    ('obscured', r'\bobscured (?:by|to) (?:attached half )?(?:envelope|case)\b'),
    ('edition_part', r'\bSAT 1, 24 is probably envelope\b'),
)
CASE_MARKERS = [(k, re.compile(v, re.I)) for k, v in CASE_MARKERS]
MEASURE = re.compile(
    r'(?:(?P<part>case|envelope(?: \(fragment\))?|envleope|fragment|tablet|small chunk about|'
    r'additional measurements):? +)?'
    r'(?P<values>\d+(?:\.\d+)?(?: *x *\d+(?:\.\d+)?){1,2})(?: *(?P<unit>cm|mm))?', re.I)


def case_notes(cat, pid, f):
    """Case and tablet conditions are source observations, with no inference about ATF."""
    for kind, marker in CASE_MARKERS:
        if m := marker.search(f.value):
            uncertain = re.search(r'probably|potentially|\?', m[0], re.I)
            cat.note(pid, 'case_references', dict(kind=kind, status='candidate' if uncertain else 'asserted',
                                                **f.cite(m[0])))
    if f.name not in ('artifact_comments', 'artifact_type_comments', 'condition_description'):
        return
    for match in MEASURE.finditer(f.value):
        # Preserve source order and leave units blank if absent. Fields for
        # columns and line counts in publication and genre comments stay out.
        part = match['part']
        data = compact(dict(
            part=part, values=re.split(r' *x *', match['values']), unit=match['unit'],
            status='candidate' if part == 'envleope' else 'asserted', **f.cite(match[0])))
        cat.note(pid, 'supplementary_dimensions', data)


def fragment_notes(cat, pid, field):
    name, value = field.name, field.value
    if name == 'has_fragments':
        cat.note(pid, 'physical_observations', dict(kind='fragments_flag', **field.cite()))
        return
    if name not in PIECES:
        return
    if name == 'artifact_type_comments' and cat.lookup(pid, 'artifact_comments') == value:
        return
    case_notes(cat, pid, field)
    if name == GENRE:
        for kind, marker in [('gaba_ri', GABA), ('copy_without_number', COPY)]:
            if m := marker.search(value):
                cat.note(pid, 'documentary_markers', dict(kind=kind, counterpart='unresolved', **field.cite(m[0])))
        if 'forgery?' in value.lower():
            cat.note(pid, 'cast_notes', dict(kind='authenticity_question', status='candidate', **field.cite()))
    if name not in (PUBLICATION, 'publications.exact_reference') and CAST.search(value):
        anchor = 'Forgery (cast from a mould of an Ur III tablet)' if pid == 'P203866' else None
        cat.note(pid, 'cast_notes', dict(kind='cast_statement', **field.cite(anchor)))
        if pid in ('P203866','P423400','P423401'):
            cat.issue(pid, 'cast_original_unidentified', 'The cast note gives no original inventory.')
    if pid == 'P121373' and name == 'cdli_comments' and 'most likely original' in value:
        cat.relation(pid, field, 'possible_original', 'UM 29-15-953', 'candidate')
    kinds = []
    for kind, pattern in [('fragment_mention', FRAGMENT), ('portion_description', TABLET_PORTION),
                          ('reassembled', GLUED), ('several_pieces', MULTIPLE),
                          ('attached', ATTACHED), ('detached', DETACHED), ('tablet_visible', VISIBLE)]:
        if pattern.search(value):
            kinds.append(kind)
    if 'fragment' in value and 'missing' in value:
        kinds.append('loss_mentioned')
    if 'w/o associated tablet' in value:
        kinds.append('tablet_absent')
    if 'of 2 different tablets joined' in value:
        kinds.append('joined_from_different_tablets')
        cat.issue(pid, 'nonmatching_halves', 'The source reports an obverse and reverse from different tablets.')
    if 'second piece in the box not from the same tablet' in value:
        kinds.append('unrelated_piece')
        cat.issue(pid, 'unrelated_piece', 'The second piece is expressly excluded from this tablet.')
    if 'part of same tablet as BM' in value:
        kinds.append('same_tablet_statement')
    if 'envelope to this tablet' in value and 'b & c' in value:
        kinds.append('envelope_records')
        cat.issue(pid, 'envelope_references_unresolved', 'The b and c records lack separate P numbers here.')
    if kinds:
        excerpt = value
        if len(value) > 160:
            patterns = (FRAGMENT, TABLET_PORTION, GLUED, MULTIPLE, ATTACHED, DETACHED, VISIBLE,
                        re.compile('second piece|part of same tablet'))
            locs = [m.start() for rx in patterns if (m := rx.search(value))]
            if locs:
                start = max(0, min(locs)-18)
                excerpt = value[start:max(start+120, max(locs)+50)]
        cat.note(pid, 'physical_observations', dict(kinds=kinds, **field.cite(excerpt)))


def build(triples, outside=()):
    cat = Catalogue(triples)
    for pid, row in cat.by_id.items():
        for f in row:
            if f.name == 'museum_no':
                inventory(cat, pid, f)
            if f.name in ('designation', 'accession_no', PUBLICATION, 'publications.exact_reference'):
                designations(cat, pid, f)
            if f.name in (GENRE, 'publications.exact_reference'):
                bm_notes(cat, pid, f)
            p_notes(cat, pid, f)
            seal_notes(cat, pid, f)
            fragment_notes(cat, pid, f)
    reviewed_notes(cat)
    collisions(cat, outside)
    sm_accessions(cat)
    return cat


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=ROOT/'inputs')
    parser.add_argument('--output', type=Path, default=ROOT/'evidence')
    parser.add_argument('--article-cache', type=Path, help='optional local CDLI article files for cross-checks')
    parser.add_argument('--study-cache', type=Path, help='verify the local SÉPOA, Aula Orientalis and ARRIM PDFs')
    parser.add_argument('--comparison-cache', type=Path, help='verify both Avşar comparison editions')
    args = parser.parse_args()
    if args.study_cache:
        for name, digest in (
            ('nabu2008-3.pdf', '610eae9ebce2ddb39724d174cb403b3a2df4cdb7960a45b3070163fe8e2c9169'),
            ('nabu2011-4.pdf', '7ac2af438e60da6ce16627ed44d8df3d39c7a19b46bbf2b9fed96c610d3f7c19'),
            ('20241AuOrSuch.pdf', 'a06dfb23c42721b1dc4feaae5fd8e19ffb357c2652b08394929fab71078e9327'),
            ('20222AuOr03Notizia.pdf', '8b597241bf343fd1d493f1e1abbcd168922ad79aa9fc1353ccee9b8cbffabe14'),
            ('arrim4-2.pdf', 'a1b728d403765deab7f53528380936602ec78fb8375bbb8a5938927b391051e3'),
            ('arrim7-2.pdf', 'cd25f5a9ab9c4c42e5946cf7adf6149dde777feeac17955da3a06d3984ecf499'),
        ):
            if sha(args.study_cache/name) != digest:
                raise ValueError(f'Unexpected study PDF version for {name}')
    meta = args.inputs/'cdli-update.json'
    outside = json.loads(meta.read_bytes()).get('outside', []) if meta.exists() else []
    cat = build(snapshots(args.inputs), outside)
    print(len(cat.by_id), 'observations,', len(cat.current), 'current')
    n = write(args.output/'relations.jsonl.gz', cat.rows())
    print(n, 'catalogue rows')
    print(Counter(r['kind'] for row in cat.rows() for r in row.get('relations', [])))
    from .relations_casts import studies
    for name, rows in studies(cat, args.article_cache):
        print(write(args.output/(name+'.jsonl.gz'), rows), name)
    from .relations_keibi import rows as keibi_rows
    print(write(args.output/'relations_keibi.jsonl.gz', keibi_rows(cat)), 'relations_keibi')
    from .relations_legal import studies as legal_studies
    for name, rows in legal_studies(cat):
        print(write(args.output/(name+'.jsonl.gz'), rows), name)
    from .relations_notizia import rows as notizia_rows
    print(write(args.output/'relations_notizia.jsonl.gz', notizia_rows(cat)), 'relations_notizia')
    from .relations_notizia2022 import rows as notizia2022_rows
    print(write(args.output/'relations_notizia2022.jsonl.gz', notizia2022_rows(cat)), 'relations_notizia2022')
    from .relations_jagersma import rows as jagersma_rows
    print(write(args.output/'relations_jagersma.jsonl.gz', jagersma_rows(cat)), 'relations_jagersma')
    from .relations_arrim import rows as arrim_rows
    print(write(args.output/'relations_arrim.jsonl.gz', arrim_rows(cat)), 'relations_arrim')
    from .relations_cusas16 import rows as cusas16_rows
    print(write(args.output/'relations_cusas16.jsonl.gz', cusas16_rows(cat)), 'relations_cusas16')
    from .relations_chronology import rows as chronology_rows
    print(write(args.output/'relations_chronology.jsonl.gz', chronology_rows(cat)), 'relations_chronology')
    from .relations_routes import rows as route_rows
    print(write(args.output/'relations_routes.jsonl.gz', route_rows(cat)), 'relations_routes')
    from .relations_accounts import rows as account_rows
    print(write(args.output/'relations_accounts.jsonl.gz', account_rows(cat)), 'relations_accounts')
    from .relations_veldhuis import rows as veldhuis_rows
    print(write(args.output/'relations_veldhuis.jsonl.gz', veldhuis_rows(cat)), 'relations_veldhuis')
    from .relations_groups import rows as group_rows
    print(write(args.output/'relations_groups.jsonl.gz', group_rows(cat)), 'relations_groups')
    from .relations_nisaba22 import rows as nisaba22_rows
    print(write(args.output/'relations_nisaba22.jsonl.gz', nisaba22_rows(cat)), 'relations_nisaba22')
    from .relations_expenses import rows as expenses_rows
    print(write(args.output/'relations_expenses.jsonl.gz', expenses_rows(cat)), 'relations_expenses')
    from .relations_dossiers import rows as dossier_rows
    print(write(args.output/'relations_dossiers.jsonl.gz', dossier_rows(cat)), 'relations_dossiers')
    from .relations_allred import rows as allred_rows
    print(write(args.output/'relations_allred.jsonl.gz', allred_rows(cat, args.article_cache)), 'relations_allred')
    from .relations_englund import rows as englund_rows
    print(write(args.output/'relations_englund.jsonl.gz', englund_rows(cat, args.article_cache)), 'relations_englund')
    from .relations_avsar import rows as avsar_rows
    print(write(args.output/'relations_avsar.jsonl.gz', avsar_rows(cat, args.comparison_cache)), 'relations_avsar')
    from .relations_such import rows as such_rows
    print(write(args.output/'relations_such.jsonl.gz', such_rows(cat)), 'relations_such')


if __name__ == '__main__':
    main()
