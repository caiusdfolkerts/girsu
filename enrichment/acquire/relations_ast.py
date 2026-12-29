"""Index the two Marburg AST Ur III editions and their eight glossaries.

Place the ten publisher PDFs in --cache. No network access or changes to
the input catalogues. Reruns reuse hash-checked local extraction indexes.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import re

from .cdli_inputs import snapshots
from .relations_ast_index import (
    EDITION_DATES, PROJECT, RIGHTS, SOURCE_DATES, SOURCE_NAMES, extract, url,
)
from .relations_ast_works import compare_work, register_works, reports
from .reported_works import apply_review
from ..common import CONFIDENCE, ROOT, compact, normalize, read, write

ACCESSED = '2026-12-26'
EDITION = 'Akkadische und sumerische Texte (AST), Ur III, Transliterationen mit Hyperlinks'
CREDIT = 'Walter Sommerfeld, Philipps-Universität Marburg'
BASE_LABELS = {'cdli': 'ur3_20110805_public.atf and cdlicat_20110826.fp7',
               'bdtns': 'BDTNS, December 2014'}
BID = re.compile(r'^([0-9]{1,6})(?: dup\?)?$')
GROUPS = ('cdli', 'bdtns')


def source_key(group):
    return 'ast:'+group+':'+EDITION_DATES[group][:4]


def pages(start, end):
    return f'pp. {start}–{end}' if end != start else f'p. {start}'


def edition_ref(item):
    start, end = item['page'], item.get('end', item['page'])
    return pages(start-1, end-1)+' (PDF '+pages(start, end)+'), '+item['id']


def best_status(options):
    return min(set(options), key=CONFIDENCE.index)


@dataclass
class Source:
    designation: str
    inventory: str
    date: str
    snapshot: str
    links: dict = field(default_factory=dict)
    works: dict = field(default_factory=dict)
    citation_checks: list = field(default_factory=list)

    def add(self, bid, basis, raw=None):
        self.links.setdefault(bid, {})[basis] = raw if raw else bid


CHECKS = {
    'P101826': ('031481', 'AR RIM 07 07 06', [(9171, '06 06')],
                'The two pages refer to different parts of no. 6. ARRIM 7 p. 6 has photographs, '
                'p. 7 the heading and p. 9 the reading with a seal legend.'),
    'P101830': ('031485', 'AR RIM 07 13 10', [(9171, '12 10')],
                'The two pages refer to different parts of no. 10. ARRIM 7 p. 12 has photographs. '
                'The heading and reading start on p. 13.'),
    'P102762': ('044770', 'Landless and Hungry 44-45', [(1653174, '52')],
                'The historical citation falls outside the range of the contribution cited '
                'in CDLI (pp. 50–73, specifically p. 52). The historical work remains unassigned.'),
    'P108978': ('028558', 'RA 03 135-2', [(117705, '134 07 = obv. 6-9 ?')],
                'The historical reference reads 135-2. The CDLI citation begins with 134 and '
                'qualifies the association to a passage with a question mark.'),
    'P110115': ('029069', 'ASJ 11 136', [(9969, 'p. 126')],
                'The historical citation gives p. 136 for ASJ 11. CDLI gives p. 126 '
                'for the join of HLC 3 no. 241 with BM 21931.'),
    'P143194': ('047568', 'ASJ 09 009', [(9813, 'p. 99')],
                'The historical citation reads ASJ 9 p. 9. The corresponding CDLI reference '
                'gives p. 99 within Maekawa’s article on pp. 89–129.'),
    'P107409': ('004061', 'Bull. Buffalo SNS 11-2 138 07', [(14901, '138 07')],
                'The issue is 11/2 in CDLI. BDTNS displays the number as 112.'),
    'P108388': ('029334', 'ASJ 10 038 (BM 013650 + CST 881)', [(9947, 'p. 86 1')],
                'The article locators differ. AST has p. 38 and CDLI has p. 86.'),
    'P134231': ('038093', 'ASJ 17 184 107 (LB 29 + BM 24089)', [(10142, 'p. 214 107')],
                'The article locators for no. 107 differ. AST has p. 184 and CDLI has p. 214.'),
    'P108785': ('012174', 'RA 57 089+095 2', [(1650941, '89, 1'), (1644530, '95 no. 2')],
                'The two pages belong to different articles. CDLI associates no. 1 with '
                'p. 89 and no. 2 with p. 95. The compressed reference gives only a final 2.'),
    'P116085': ('024200', 'JSS 1, 214+MCS 860 H6334', [(19769, '214+MCS 8,60 H 6334')],
                'The CDLI reference distinguishes volume 8 from page 60 where AST gives 860.'),
}


def catalogue(inputs, oracc, bdtns):
    scope = {}
    for pid, old, updated in snapshots(inputs):
        row = updated or old
        s = Source(row.get('designation') or '', row.get('museum_no') or '',
                   row.get('dates_referenced') or '', 'update' if updated else 'base')
        if pid in CHECKS:
            for book, value in CHECKS[pid][2]:
                [(i, f)] = [(i, f) for i, f in enumerate(row['publications'])
                            if f.get('publication_id') == book and f.get('exact_reference') == value]
                s.citation_checks.append(dict(link_id=f['id'], publication_id=book,
                    source_field='publications.exact_reference', evidence=value,
                    source_pointer=f'/publications/{i}/exact_reference'))
        for link in row.get('external_resources', []):
            if link['external_resource']['abbrev'] != 'BDTNS':
                continue
            raw = link['external_resource_key']
            if m := BID.fullmatch(raw.strip()):
                s.add(m[1].zfill(6), 'cdli', raw)
        scope[pid] = s
    for name, path in [('oracc', oracc), ('bdtns', bdtns)]:
        for record in read(path):
            src = record['source_id']
            if src not in scope:
                continue
            if record['status'] not in ('asserted', 'confirmed'):
                continue
            if name == 'bdtns' and record['status'] != 'confirmed':
                continue
            for ident in record.get('identifiers', []):
                if ident['scheme'] != 'bdtns' or ident.get('status') in ('candidate', 'unresolved'):
                    continue
                if m := BID.fullmatch(ident['value']):
                    bid = m[1].zfill(6)
                    scope[src].add(bid, name, ident['value'])
                    if name == 'bdtns':
                        register_works(scope[src].works.setdefault(bid, {}), record.get('publications', ()))
    return scope


def row(pid, group, scope):
    return dict(source='relations_ast_'+group, source_id=pid,
        basis='Printed heading and matching PDF record annotation' if group == 'cdli'
              else 'Historical BDTNS number and documentary links listed per entry',
        details=dict(scope='historical', snapshot=scope[pid].snapshot, accessed=ACCESSED,
            edition=EDITION_DATES[group], version='1.0', source=BASE_LABELS[group],
            source_date=SOURCE_DATES[group], project=PROJECT, rights=RIGHTS,
            cdli_designation=scope[pid].designation, entries=[]),
        publications=[], identifiers=[], resources=[], relations=[], issues=[])


def finish(data):
    entries = data['details']['entries']
    if not entries:
        raise ValueError('Missing AST witness')
    data['status'] = best_status(i['status'] for i in entries)
    first = next(i for i in entries if i['status'] == data['status'])
    data['url'] = first['url']
    return compact(data)


def reading_kind(entry):
    kinds = set(entry.get('readings', []))
    flags = set(entry.get('flags', []))
    if 'reconstruction' in flags:
        return 'reconstruction', 'reconstruction marked in edition'
    if entry.get('seal_placeholders'):
        return 'edition_record', 'only unreadable signs are marked in the seal lines'
    if entry.get('seal_lines_only') or entry.get('reading_note'):
        return 'seal_transliteration', entry.get('reading_note') or 'all numbered lines in seal sections'
    if 'numbered' in kinds:
        return 'transliteration', 'numbered lines'
    if kinds == {'s.'}:
        return 'seal_transliteration', 'only lines marked s.'
    if kinds == {'x'}:
        return 'unnumbered_transliteration', 'only lines marked x'
    if kinds:
        return 'unnumbered_transliteration', 'lines marked x or s.'
    caution = sorted(flags & {'unavailable', 'illegible', 'lost', 'uninscribed', 'too damaged', 'destroyed'})
    return 'edition_record', ', '.join(caution) or 'no indexed reading labels'


def medium(data, group, item, entry, works=None):
    id_ = item['id']
    page, status = item['page'], entry['status']
    target, cite = entry['url'], edition_ref(item)
    key = source_key(group)
    credit = CREDIT+' · '+SOURCE_NAMES[group]
    kind, scope = reading_kind(item)
    data['resources'].append(compact(dict(kind=kind, url=target, key=key, reference=cite,
        edition_entry=id_, status=status, scope='historical', coverage=scope, rights=RIGHTS, credit=credit,
        verification='indexed heading', pdf_page=page, pdf_end_page=item.get('end'))))
    for volume, labels in sorted(item.get('glossary', {}).items()):
        # One resource per file, with *all* distinct linked pages. A repeated
        # occurrence on the same page does not create another resource.
        data['resources'].append(dict(
            kind='glossary', url=url(group, volume, labels[0]), edition_entry=id_,
            reference=f'AST Ur III, Glossar Teil {volume}, {id_}', pdf_pages=labels, volume=volume,
            status=status, scope='historical', credit=credit, rights=RIGHTS,
            verification='exact record annotations'))
    data['publications'].append(dict(
        key=key, designation=f'AST Ur III ({group.upper()})', title=EDITION, authors='Walter Sommerfeld',
        year=EDITION_DATES[group][:4], url=target, reference=cite, status=status,
        type='cataloguing' if kind == 'edition_record' else 'edition', cited_as=item['name']))
    if group == 'bdtns':
        for pub in reports(item, key, cite, target):
            if status == 'candidate':
                pub['status'] = 'candidate'
            elif conflict := compare_work(pub, works, id_):
                data['issues'].append(conflict)
            apply_review(data['source'], data['source_id'], pub)
            if (data['source_id'] == 'P106788' and pub['designation'] == 'Letters 081134'
                    and pub.get('key') == 'bdtns:B000765' and pub.get('reference') == '081134'):
                pub.update(reference='p. 81 no. 134', source_reference='081134',
                           locator_basis='CDLI 19883 gives 081:134 and BDTNS B000765 p. 81 no. 134 for this P.')
            for detail in pub.get('key_issues', ()):
                issue(data, 'ast_work_locator_difference', detail, edition_entry=id_,
                      designation=pub['designation'], work=pub['key'])
            data['publications'].append(pub)


def entry_data(group, item, status, **other):
    name, ident = item['name'], item['id']
    return compact(dict(
        identifier=ident, designation=name, status=status, pdf_page=item['page'],
        pdf_end_page=item.get('end'), url=url(group, page=item['page']),
        date=item.get('date'), provenience=item.get('provenience'),
        readings=item.get('readings'), q_numbers=item.get('q'),
        line_observation=item.get('line_observation'),
        reading_note=item.get('reading_note'), seal_lines_only=item.get('seal_lines_only'),
        seal_placeholders=item.get('seal_placeholders'),
        reconstruction=True if 'reconstruction' in item.get('flags', ()) else None, **other))


def relation(kind, target, status, label, page, group, **extra):
    return dict(kind=kind, target_scheme='cdli', target=target, status=status, evidence=label,
                reference=f'PDF p. {page}', url=url(group, page=page),
                identity_merge=False, scope='historical', **extra)


def issue(data, kind, detail, **extra):
    data['issues'].append(compact(dict(kind=kind, detail=detail, **extra)))


# Competing identifiers are not substitutes, even when the strings agree.
# Check the printed heading at the other P number before citing it.
LABEL_DIFFERENCES = {
    'P274435': ('P331063', 'ITT 5, 10065'),
    'P200633': ('P355640', 'NG 2, 152'),
    'P124758': ('P124759', 'Orient 16, 103 161'),
    'P201185': ('P201184', 'Princeton 2, 187'),
    'P127283': ('P128583', 'RTC 430'),
}
# Old P number, affected current P, old note, relationship seen from the
# current P. A removal notice describes the edition's historical state.
NOTICES = {
    'P202799': ('P283812', '(removed, = P283812)', 'former_catalogue_reference'),
    'P110499': ('P142599', '(removed, = P142599, Zinbun 18, 098 03)', 'former_catalogue_reference'),
    'P111352': ('P111327', '(removed, part of P111327)', 'historical_component'),
    'P133445': ('P114662', '(removed to P114662)', 'former_catalogue_reference'),
    'P133622': ('P111403', '(removed, = P111403)', 'former_catalogue_reference'),
    'P212369': ('P134380', '(remove, envelope of P134380)', 'historical_envelope'),
}


def compare_dates(data, info, src, group):
    # Compare only a single unqualified regnal year in a supported system.
    if not src.date or not info.get('date'):
        return
    named = {'Šulgi': 'SH', 'Amar-Suen': 'AS', 'Šū-Suen': 'SS', 'Ibbi-Suen': 'IS'}
    converted = re.fullmatch(r'([^.,]+)\.(\d{2})\.(?:\d{2}|--)\.(?:\d{2}|--)', src.date)
    # "SH42 - 00 - 00 = SH44 - 00 - 00" can name separate witnesses
    # (tablet and envelope). It is unsafe to compare only the first one.
    original = re.fullmatch(r'(SH|AS|SS|IS)\.?(\d{2})(?:(?:\.| - )(?:\d{2}|–|--)){2}',
                            info['date'])
    if (not converted or not original or converted[1] not in named or
            '00' in {converted[2], original[2]}):
        return
    if (named[converted[1]], converted[2]) != original.groups():
        issue(data, 'ast_regnal_year_difference', 'The regnal years in these two catalogue fields differ.',
              edition_entry=info['identifier'], ast=info['date'], cdli=src.date, comparison=group)


def cdli_rows(scope, records):
    notes = defaultdict(list)
    for older, (pid, excerpt, kind) in NOTICES.items():
        historical = records[older]
        [(page, text)] = historical['references']
        if excerpt != text or pid not in scope:
            raise ValueError(f'Check old annotation on {older}')
        notes[pid].append(relation(kind, older, 'asserted', excerpt, page, 'cdli',
                         designation=historical['name'], direction='notice points to current record'))
    for pid in sorted(set(scope).intersection(records) | LABEL_DIFFERENCES.keys() | notes.keys()):
        src = scope[pid]
        data = row(pid, 'cdli', scope)
        if pid in records:
            item = records[pid]
            entry = entry_data('cdli', item, 'asserted', basis='exact P number')
            if normalize(src.designation) != normalize(item['name']):
                entry['designation_difference'] = True
                entry['current_designation'] = src.designation
            compare_dates(data, entry, src, 'cdli')
            data['details']['entries'].append(entry)
            medium(data, 'cdli', item, entry)
            if other := item.get('parallel'):
                data['relations'].append(relation(
                    'historical_text_parallel', other, 'asserted',
                    '34 of 35 numbered rows agree in the AST CDLI edition. Only reverse 2 differs.',
                    item['page'], 'cdli', target_url=url('cdli', page=records[other]['page']),
                    target_reference=edition_ref(records[other]), source_reference=edition_ref(item),
                    method='PDF text layer, numbered rows, Unicode NFC and collapsed whitespace',
                    matching_lines=34, compared_lines=35))
                issue(data, 'ast_historical_text_parallel',
                      'The two historical entries have nearly identical readings under distinct identifiers. '
                      'The printed parallel does not establish which catalogue attribution is correct.',
                      target=other)
            if pid == 'P100171':
                [(page, text)] = item['references']
                if text != 'See P116384':
                    raise ValueError('Check AAS 191 note')
                data['relations'].append(relation('catalogue_comparison', 'P116384',
                                                  'asserted', text, page, 'cdli'))
        if pid in LABEL_DIFFERENCES:
            old, val = LABEL_DIFFERENCES[pid]
            alt = records[old]
            if alt['name'] != val or normalize(src.designation) != normalize(val):
                raise ValueError('Recheck the historical designation '+val)
            data['relations'].append(relation('historical_designation_overlap', old, 'candidate',
                                             val, alt['page'], 'cdli'))
            issue(data, 'ast_p_number_disagreement',
                  'The current designation also occurs under another P number in the historical edition.',
                  target=old, designation=val)
            if pid == 'P200633':
                issue(data, 'ast_bis_qualifier',
                      'AST distinguishes this record as NG 2 no. 152 [bis]. Its unqualified no. 152 '
                      'is under P355640 on the same page. See also P200594, NG 2 no. 33.')
            if pid not in records:
                data['basis'] = 'Exact designation only, historical P number differs'
                entry = entry_data('cdli', alt, 'candidate', basis=data['basis'])
                data['details']['entries'].append(entry)
                medium(data, 'cdli', alt, entry)
        if pid in notes:
            data['relations'].extend(notes[pid])
            if not data['details']['entries']:
                data['basis'] = 'Explicit P number in a historical removal notice'
                link, = notes[pid]
                item = records[link['target']]
                entry = entry_data('cdli', item, 'asserted', basis=data['basis'], notice_only=True)
                data['details']['entries'].append(entry)
                medium(data, 'cdli', item, entry)
        yield finish(data)

# These headers match a current designation but the corresponding BDTNS
# link differs. Retain the rival heading only where individually checked.
RIVAL = {
    'P332550': ('193720', 'FLP 1035'),
    'P375009': ('066562', 'Nisaba 18 180'),
    'P110631': ('031749', 'ITT 2 00761'),
    'P113798': ('018181', 'MVN 03 238'),
    'P124758': ('022986', 'Orient 16 103 161'),
    'P128375': ('000087', 'RT 18 72 015'),
    'P128378': ('000090', 'RT 18 73 018'),
}
COMPONENTS = {
    'P110115': {'001113': 'HLC 3 241 (pl. 110)', '029069': 'ASJ 09 120 50'},
    'P120218': {'017032': 'MVN 19 135', '038211': 'UNT 099'},
}
CAST_PARTS = {
    '044948': {'P143069': 'Erm. 04119', 'P113197': 'WML 34.42', 'P256589': 'UM 29-15-959'},
    '066228': {'P127441': 'SE 004'},
}
TCTI_PAIR = {
    '000747': ('P128460', 'P110762', 'RTC 307'),
    '001939': ('P110762', 'P128460', 'ITT 2 00892'),
}
REVIEWS = {
    '066562': 'The Nisaba 18 no. 180 heading agrees with ePSD2. Its BDTNS number 066562 conflicts with CDLI 067050.',
    '031749': 'The heading gives ITT 2 00761. The same entry lists TCTI 1 00791 and ITT 2 00791.',
    '028282': 'The printed CDLI pointer is P117639. The current P113798 also cites MVN 13 no. 867.',
    '022985': 'AST gives Orient 16 no. 160 and SS07 for P124758. The current label is no. 161 and SS09.',
    '022986': 'The no. 161 heading concerns historical P124759. The modern P124758 bears that designation.',
    '000087': 'AST gives RT 18 no. 15. The direct CDLI link is from a record designated no. 14.',
    '000088': 'AST gives RT 18 no. 16. The direct CDLI link is from a record designated no. 15.',
    '000090': 'AST gives RT 18 no. 18. The direct CDLI link is from a record designated no. 17.',
    '000091': 'AST gives RT 18 no. 19. The direct CDLI link is from a record designated no. 18.',
}


def alternatives(scope, records):
    result, other = defaultdict(set), defaultdict(set)
    for pid, src in scope.items():
        for ident in src.links:
            if ident in records:
                result[pid].add(ident)
                other[ident].add(pid)
    for ident, record in records.items():
        for _, pointer in record.get('references', ()):
            if pointer in scope:
                result[pointer].add(ident)
                other[ident].add(pointer)
    for pid, (ident, label) in RIVAL.items():
        if records[ident]['name'] != label or normalize(scope[pid].designation) != normalize(label):
            raise ValueError(f'Check the competing AST locator at {pid}')
        result[pid].add(ident)
    return result, other


def assessment(pid, src, item, all_ids, others):
    bid = item['id']
    sources = src.links.get(bid, {})
    direct = {v for _, v in item.get('references', ())}
    printed = pid in direct
    cdli = 'cdli' in sources
    confirmed = 'bdtns' in sources
    rival = bid == RIVAL.get(pid, (None,))[0]
    part = bid in COMPONENTS.get(pid, {})
    if part and item['name'] != COMPONENTS[pid][bid]:
        raise ValueError(f'Recheck component of {pid}')
    if rival:
        basis = 'competing edition designation only'
    elif printed:
        basis = 'printed CDLI identifier'
    else:
        basis = 'BDTNS identifier through ' + ', '.join(sorted(sources))
    if part:
        basis += ', component in compound record'
    mismatched = direct and not printed and bid not in CAST_PARTS
    different = bool(set(src.links) - {bid}) and not part
    repeated = len(all_ids) > 1 and not part
    if (rival or mismatched or different or repeated or bid in REVIEWS or len(others) > 1
            or 'dup?' in sources.get('cdli', '')):
        status = 'candidate'
    elif printed and (cdli or confirmed) and not part:
        status = 'confirmed'
    elif cdli or printed or confirmed or normalize(src.designation) == normalize(item['name']):
        status = 'asserted'
    else:
        status = 'candidate'
    return entry_data('bdtns', item, status, basis=basis, component_only=part or None,
                      cdli_external_key=sources.get('cdli'), oracc_identifier=sources.get('oracc'),
                      confirmed_bdtns_record=sources.get('bdtns'), printed_p_ids=sorted(direct),
                      other_linked_bdtns=sorted(set(src.links)-{bid}), other_p_ids=sorted(others-{pid}))


def historic_annotations(data, src, item, entry):
    id_ = item['id']
    pid = data['source_id']
    locator = edition_ref(item)
    pub = source_key('bdtns')
    if pid in CHECKS and CHECKS[pid][0] == id_:
        _, label, _, detail = CHECKS[pid]
        if label not in [item['name'], *item.get('aliases', ())] or not src.citation_checks:
            raise ValueError(f'Check historic article reference at {pid}')
        issue(data, 'ast_article_locator_comparison', detail, edition_entry=id_,
              designation=label, cdli_anchors=src.citation_checks)
    if any(v.startswith('Building Projects T') for v in item.get('aliases', ())):
        project_reference(data, src, item, entry)
    notes = []
    for label in item.get('aliases', ()):
        if label.endswith('(probably envelope, not noted by author)'):
            notes.append(dict(kind='possible_envelope', designation=label.split(' (')[0],
                              status='candidate', reported_by=pub, reported_at=locator))
        if 'destroyed' in label:
            notes.append(dict(kind='reported_destruction', designation=label.split(': destroyed')[0]
                              .split(' (uncollated')[0], status='asserted', reported_by=pub,
                              humidity_mentioned=True if 'humidity' in label else False, reported_at=locator))
        if id_ == '000893' and 'cast)' in label:
            data['relations'].append(dict(
                kind='cast_reference', target=label.split(' (')[0], target_scheme='historical_reference',
                identity_merge=False, status='asserted', url=entry['url'], evidence=label,
                reference=locator, reported_by=pub, scope='historical'))
    if notes:
        entry['observations'] = notes
    if id_ in TCTI_PAIR:
        expected, counterpart, designation = TCTI_PAIR[id_]
        label = 'TCTI 1 00734 = 00892'
        if pid != expected or item['name'] != designation or label not in item['aliases']:
            raise ValueError(f'Check the joint TCTI citation for {pid}')
        data['relations'].append(relation(
            'disputed_edition_equivalence', counterpart, 'candidate', label, item['page'], 'bdtns',
            edition_entry=id_, reported_by=pub, reported_at=locator))
        issue(data, 'ast_joint_tcti_locator',
              'The two AST entries give the same joint TCTI 1 citation. '
              'Such-Gutiérrez 2024, table I.B nos. 13–14 and notes 51–52, lists separate '
              'passages and collation pages for L. 734 and L. 892.',
              edition_entry=id_, target=counterpart,
              url='https://www.ub.edu/ipoa/wp-content/uploads/2024/06/20241AuOrSuch.pdf#page=10')
    if id_ in CAST_PARTS:
        for older, number in sorted(CAST_PARTS[id_].items()):
            label = f'CDLI {older} ({number})'
            component = number.replace('Erm.', 'Erm')
            if label not in item['aliases'] or component not in src.inventory:
                raise ValueError(f'Check the component {label} at {pid}')
            data['relations'].append(relation(
                'historical_cast_group_reference', older, 'asserted', label, item['page'], 'bdtns',
                inventory_component=component, edition_entry=id_))
    elif id_ == '028282':
        if entry.get('printed_p_ids') != ['P117639']:
            raise ValueError('Check MVN 13 no. 867')
        data['relations'].append(relation('historical_edition_reference', 'P117639', 'candidate',
                                         item['name'], item['page'], 'bdtns', edition_entry=id_))
    if id_ in REVIEWS:
        issue(data, 'ast_edition_reference_difference', REVIEWS[id_], edition_entry=id_)
    if entry.get('other_p_ids'):
        issue(data, 'ast_shared_bdtns_number', 'Other P numbers are also associated with this BDTNS number.',
              edition_entry=id_, targets=entry['other_p_ids'])
    if entry.get('other_linked_bdtns') and not entry.get('component_only'):
        issue(data, 'ast_competing_bdtns_reference',
              'The catalogue links also include a different BDTNS number. Check both records.',
              edition_entry=id_, alternatives=entry['other_linked_bdtns'])


def project_reference(data, src, item, entry):
    """Keep earlier labels distinct from the 2015 work cited in the later catalogue."""
    ident = item['id']
    if entry['status'] == 'candidate':
        return
    expected = {'T04': (212, 4), 'T08': (216, 8), 'T22': (222, 34), 'T26': (228, 43)}
    for label in item.get('aliases', ()):
        if not label.startswith('Building Projects T') or label.split()[-1] not in expected:
            continue
        token = label.split()[-1]
        page, n = expected[token]
        modern = f'Labor in the Ancient World 5, p. {page} no. {n}'
        key = 'bdtns:B006230'
        if not any(opts == {key: modern} for opts in src.works.get(ident, {}).values()):
            continue
        entry['possible_later_reference'] = dict(
            status='candidate', historical_designation=label, modern_designation=modern,
            modern_key=key, basis='Same BDTNS number. The 2014 source predates the 2015 publication.',
            url='https://bdtns.cesga.es/resultado_bibliografia.php?id_bdts='+ident)
        if int(token[1:]) != n:
            issue(data, 'ast_possible_renumbering',
                  'The earlier label and the later reference on the same BDTNS record differ in '
                  'number. Their equivalence has not been established.',
                  edition_entry=ident, designation=label, modern_designation=modern)


def hlc_fragments(data, entry, records):
    """Other parts of HLC 54 went to HLC 72. Neither whole tablet joins the other."""
    first, second = '000930', '000948'
    pid = data['source_id']
    pair = {'P109932': (first, 'P109950'), 'P109950': (second, 'P109932')}
    if pid not in pair or entry['identifier'] != pair[pid][0]:
        return
    a, b = records[first], records[second]
    if (a.get('join_notice') != second or a.get('fragment_labels') != ['Fragment B', 'Fragment F']
            or a['name'] != 'HLC 1 054 (pl. 024)' or b['name'] != 'HLC 2 072 (pl. 081) + HLC 1 054 (pl. 024)'
            or 'CDLI P109932' not in a['aliases'] or 'CDLI P109950' not in b['aliases']):
        raise ValueError('Recheck HLC 54 and HLC 72')
    if pid == 'P109932':
        entry['fragment_labels'] = a['fragment_labels']
    data['relations'].append(relation(
        'shared_fragment_publication', pair[pid][1], 'asserted',
        'BDTNS 000930 labels fragments B and F. Its note assigns other fragments of HLC 1 no. 54 '
        'to the join with HLC 2 no. 72 in 000948. It gives no letters for those other fragments.',
        a['page'], 'bdtns', edition_entry=first, reported_by=source_key('bdtns'),
        reported_at=edition_ref(a), joined_entry=second, joined_entry_url=url('bdtns', page=b['page'])))


def bdtns_rows(scope, records):
    groups, other = alternatives(scope, records)
    for pid, bids in sorted(groups.items()):
        src = scope[pid]
        data = row(pid, 'bdtns', scope)
        for bid in sorted(bids):
            item = records[bid]
            entry = assessment(pid, src, item, bids, other[bid])
            data['details']['entries'].append(entry)
            data['identifiers'].append(dict(
                scheme='bdtns', value=bid, status=entry['status'], scope='historical',
                url='https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS='+bid))
            compare_dates(data, entry, src, 'bdtns')
            historic_annotations(data, src, item, entry)
            hlc_fragments(data, entry, records)
            medium(data, 'bdtns', item, entry, src.works.get(bid))
        yield finish(data)


def assemble(group, scope, cache, out, refresh=False):
    items = extract(cache, group, refresh)
    generator = cdli_rows if group == 'cdli' else bdtns_rows
    residual = Counter()

    def rows():
        for item in generator(scope, items):
            residual[item['status']] += 1
            for value in item['resources']:
                residual[value['kind']] += 1
            yield item
    n = write(out/f'relations_ast_{group}.jsonl.gz', rows())
    print(group, n, 'P numbers', dict(residual), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', required=True, type=Path, help='local files from '+PROJECT)
    parser.add_argument('--inputs', type=Path, default=ROOT/'inputs')
    parser.add_argument('--output', type=Path, default=ROOT/'evidence')
    parser.add_argument('--oracc', type=Path, default=ROOT/'evidence'/'oracc.jsonl.gz')
    parser.add_argument('--bdtns', type=Path, default=ROOT/'evidence'/'bdtns.jsonl.gz')
    parser.add_argument('--only', choices=GROUPS)
    parser.add_argument('--refresh', action='store_true', help='force new PDF extraction')
    args = parser.parse_args()
    scope = catalogue(args.inputs, args.oracc, args.bdtns)
    print(len(scope), 'catalogue identifiers', flush=True)
    for group in ([args.only] if args.only else GROUPS):
        assemble(group, scope, args.cache, args.output, args.refresh)


if __name__ == '__main__':
    main()
