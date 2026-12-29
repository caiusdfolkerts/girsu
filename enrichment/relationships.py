"""Documentary relationships. No edge is an instruction to merge records."""
from __future__ import annotations

from collections import defaultdict
import json
import re

from .common import CONFIDENCE, PID, compact, normalize
from .reconcile import weaker


def _remark_labels(db):
    """The target index is global, so a literal must be safe at every occurrence."""
    labels = db.execute("""
        SELECT DISTINCT r.target FROM evidence e JOIN relation r ON r.evidence_id=e.id
        WHERE e.dataset='bdtns_remarks' AND instr(r.target, ':')=0
        ORDER BY r.target""")
    for (label,) in labels:
        # Keep structured authority keys in the separate identifier resolver.
        if PID.fullmatch(label) or re.match(r'[SQ][0-9]{6}', label):
            continue
        rows = list(db.execute("""
            SELECT e.dataset,e.source_id,json_extract(e.data,'$.relations[' || r.position || ']')
            FROM relation r JOIN evidence e ON e.id=r.evidence_id WHERE r.target=?""", (label,)))
        if any(dataset != 'bdtns_remarks' for dataset, _, _ in rows):
            continue
        items = [json.loads(data) for _, _, data in rows]
        schemes = {item.get('target_scheme') for item in items}
        if schemes == {'edition'} or schemes == {'inventory'}:
            yield label, schemes.pop(), {pid for _, pid, _ in rows}, items


def _authorities(db, label, scheme, items):
    """Broad matching can veto. Only an exact full label can support a link."""
    exact, records = [], set()
    for eid, pid, dataset, status, field, alias, effective, whole, raw in db.execute("""
            SELECT e.id,e.source_id,e.dataset,e.status,a.field,a.value,a.status,
                   e.scope != 'component' AND a.scope != 'component', e.data
            FROM alias a JOIN evidence e ON a.evidence_id=e.id
            WHERE a.term=? AND e.dataset IN
                ('cdli','bdtns','bdtns_index','oracc','bm','ebl','ebl_search','factgrid')
              AND a.field IN ('publication','designation','museum_no','bm_inventory','factgrid_alias')
              AND a.scope IN ('record','object','component')
              AND e.scope IN ('record','object','component')""", (normalize(label),)):
        records.add(pid)
        if alias != label or status != 'confirmed' or effective != 'confirmed' or not whole:
            continue
        row = json.loads(raw)
        museum = row.get('object', {}).get('museum_no')
        if any(item.get('target_inventory', museum) != museum
               or item.get('target_p_id', pid) != pid for item in items):
            continue
        if dataset == 'bdtns' and row.get('details', {}).get('linked_p_ids') == [pid]:
            if not db.execute("""SELECT 1 FROM identifier WHERE evidence_id=? AND scheme='bdtns'
                    AND status='confirmed' AND scope IN ('record','object')""", (eid,)).fetchone():
                continue
            if scheme == 'inventory' and field == 'museum_no' and label == museum:
                exact.append((label, pid, eid))
            elif scheme == 'edition' and field == 'publication' and db.execute("""
                    SELECT 1 FROM citation WHERE evidence_id=? AND type='edition'
                      AND designation=? AND status='confirmed' AND position IS NOT NULL""",
                    (eid, label)).fetchone():
                exact.append((label, pid, eid))
        # A printed text label accompanied by a matching museum number is
        # independently checkable against the pair on a current CDLI record.
        elif (dataset == 'cdli' and scheme == 'edition' and field == 'designation'
              and row.get('designation') == label and museum
              and all(item.get('target_inventory') == museum for item in items)
              and db.execute("""SELECT 1 FROM alias WHERE evidence_id=? AND field='museum_no'
                    AND value=? AND status='confirmed' AND scope='record'""", (eid, museum)).fetchone()):
            exact.append((label, pid, eid))
    if len(records) == 1 and exact:
        return min(exact)


def _numbered_form(label):
    """Only the compact abbreviation and a single number, preserving its suffix."""
    if m := re.fullmatch(r'([A-Z]+) 0*(\d+[A-Z]?)', label):
        return f'{m[1]}, no. {m[2]}'


def _duplicate_edition(db, label, items):
    """UNT 021A is the exact AST heading on what BDTNS now calls UNT, no. 21A."""
    current = _numbered_form(label)
    mark = items[0].get('target_inventory')
    if not current or not mark or any(i['kind'] != 'duplicate' or i.get('target_inventory') != mark
                                      for i in items):
        return
    authority = _authorities(db, current, 'edition', items)
    if not authority:
        return
    _, pid, eid = authority
    # A shared inventory, a competing spelling elsewhere or a component
    # alone cannot establish the target of a catalogue-wide literal.
    if db.execute("""SELECT 1 FROM alias a JOIN evidence e ON e.id=a.evidence_id
            WHERE a.term IN (?, ?, ?) AND e.source_id<>? LIMIT 1""",
            (normalize(label), normalize(current), normalize(mark), pid)).fetchone():
        return
    if not db.execute("""SELECT 1 FROM alias a JOIN evidence e ON e.id=a.evidence_id
            WHERE a.term=? AND a.field='museum_no' AND a.value=? AND a.status='confirmed'
              AND a.scope='record' AND e.source_id=? AND e.dataset='cdli'
              AND e.status='confirmed' AND e.scope='record'""", (normalize(mark), mark, pid)).fetchone():
        return
    # The historical heading and today's edition must have the same
    # reviewed work key and the same confirmed BDTNS number at this P.
    for bid, raw, position in db.execute("""
            SELECT i.value,h.data,old.position FROM evidence h
            JOIN citation old ON old.evidence_id=h.id
            JOIN citation c ON c.evidence_id=? AND c.work_key=old.work_key
            JOIN identifier i ON i.evidence_id=c.evidence_id
            WHERE h.source_id=? AND h.dataset='relations_ast_bdtns' AND h.scope='historical'
              AND h.status IN ('confirmed','asserted') AND old.type='reported_reference'
              AND old.designation=? AND old.status IN ('confirmed','asserted')
              AND old.key_status IN ('confirmed','asserted') AND old.position IS NOT NULL
              AND c.type='edition' AND c.designation=? AND c.status='confirmed'
              AND c.key_status IN ('confirmed','asserted') AND c.scope='record'
              AND i.scheme='bdtns' AND i.status='confirmed' AND i.scope='record'""",
            (eid, pid, label, current)):
        history = json.loads(raw)
        printed = history['publications'][position]
        if printed.get('location') == 'heading' and any(
                x.get('identifier') == x.get('confirmed_bdtns_record') == bid
                and x.get('designation') == label and x.get('url') == printed.get('url')
                and x.get('status') in ('asserted','confirmed')
                for x in history['details']['entries']):
            return label, pid, eid


def _remark_targets(db):
    for label, scheme, owners, items in _remark_labels(db):
        match = _authorities(db, label, scheme, items)
        if not match and scheme == 'edition':
            match = _duplicate_edition(db, label, items)
        if match and match[1] not in owners:
            yield match


def resolve_remark_targets(db):
    """Index unambiguous literal BDTNS remark targets after ordinary authority keys."""
    db.executemany("INSERT INTO resolved_target VALUES (?,?,?)", _remark_targets(db))


def verify_remark_targets(db):
    """Check completeness, authority and direction against the stored observations."""
    expected = set(_remark_targets(db))
    observed = set()
    for label, pid, eid, dataset, raw in db.execute("""
            SELECT DISTINCT k.target,k.source_id,k.evidence_id,a.dataset,a.data
            FROM evidence e JOIN relation r ON e.id=r.evidence_id
            JOIN resolved_target k ON k.target=r.target JOIN evidence a ON a.id=k.evidence_id
            WHERE e.dataset='bdtns_remarks' AND instr(r.target, ':')=0
                AND json_extract(e.data,'$.relations[' || r.position || '].target_scheme')
                IN ('inventory','edition')"""):
        row = json.loads(raw)
        labels = {row.get('object', {}).get('museum_no')} if dataset == 'bdtns' else {row.get('designation')}
        if dataset == 'bdtns':
            labels.update(p.get('designation') for p in row.get('publications', ())
                          if p.get('type') == 'edition')
        # A numbered variant must also pass the historical concordance in
        # the independently recomputed set of expected targets above.
        if pid != row['source_id'] or (label not in labels and _numbered_form(label) not in labels):
            raise ValueError(f'No exact catalogue label for {label!r} on {pid}')
        observed.add((label, pid, eid))
    if observed != expected:
        raise ValueError(f'Unexpected remark resolutions {sorted(expected ^ observed)[:3]}')
    return len(observed)


def unidentified_seal_links(record):
    """Unassigned CDLI links, separate from the documentary graph."""
    links = []
    for row in record['evidence']:
        if row['dataset'] == 'cdli':
            details = row['data'].get('details', {})
            scope = row.get('scope', details.get('scope', 'record'))
            for link_id in details.get('unidentified_seal_links', ()):
                links.append(dict(link_id=link_id, scope=scope, status='unresolved', evidence=[row['id']]))
    return sorted(links, key=lambda x: x['link_id'])


# Canonical predicates read from subject to object. In a seal entry, for
# example, an impression_of edge comes *in* from the carrier. Source
# predicates and occurrence indices remain available on each observation.
_INVERSE = {
    'impressed_on': 'impression_of',
    'has_witness': 'witness_of',
    'redirected_from': 'cdli_redirect',
    'tablet_with_seal': 'seal_on_tablet',
    'possible_published_seal': 'seal_impression_on',
    'seal_impression_published_as': 'seal_impression_on',
    'possibly_recapped_in': 'possibly_recaps',
    'possible_envelope': 'envelope_of',
    'historical_envelope': 'envelope_of',
    'has_cast': 'cast_of',
    'has_case': 'envelope_of',
    'incoming_catalogue_reference': 'catalogue_cross_reference',
    'incoming_join_reference': 'join_reference',
}
_EQUIVALENT = {
    'case_of': 'envelope_of',
    'possible_envelope_of': 'envelope_of',
    'joined_to': 'join',
    'possible_join': 'join',
    'textual_parallel': 'text_parallel',
    'itt_textual_parallel': 'text_parallel',
    'compared_with': 'comparison',
    'scholarly_comparison': 'comparison',
    'itt_comparison': 'comparison',
    'itt_same_seal': 'same_seal_report',
}
_SYMMETRIC = frozenset("""
    join glued_to envelope same_fragment possible_identity possible_same_tablet same_object
    shared_inventory shared_designation shared_edition_locator shared_sm_accession
    shared_sm_catalogue shared_inventory_component shared_bdtns_record shared_formula_group
    shared_component_reference shared_museum_record shared_publication_locator
    comparison cited_comparison copy_comparison accounting_parallel catalogue_comparison
    historical_text_parallel text_parallel parallel parallel_passages textual_duplicate
    duplicate near_duplicate variant_duplicate same_text_as complementary_document
    same_seal same_seal_report same_seal_owner possible_same_seal cast_from_same_tablet
    same_person same_official same_officials same_mission same_recipients same_delegation
    same_expenditure same_worker overlapping_recipients duplicate_text_number
    disputed_edition_equivalence distinct_publication_sections competing_publication_number
""".split())


def _category(kind):
    if kind.startswith(('excluded_', 'rejected_')):
        return 'rejection'
    if 'comparison' in kind:
        return 'comparison'
    if kind in {'witness_of', 'listed_exemplar', 'atf_alignment', 'composite_id',
                'composite_reference', 'unidentified_composite'}:
        return 'composite'
    if kind in {'same_seal_owner', 'reported_common_sealer', 'same_person', 'same_worker',
                'same_official', 'same_officials', 'possibly_same_official', 'conditional_person_match'}:
        return 'person'
    if 'seal' in kind or kind == 'impression_of':
        return 'seal'
    if 'cast' in kind or kind in {'possible_original', 'has_reconstruction'}:
        return 'reproduction'
    if kind in {'join', 'fragment_join', 'join_component'}:
        return 'join'
    if 'envelope' in kind:
        return 'envelope'
    if kind in {'listed_inventory', 'historical_component', 'tablet_in_combined_record',
                'related_fragment', 'glued_to'}:
        return 'component'
    if kind in {'possible_identity', 'possible_same_tablet', 'same_object', 'same_fragment'}:
        return 'identity_proposal'
    if kind in {'duplicate', 'near_duplicate', 'variant_duplicate', 'near_duplicate_sections'}:
        return 'duplicate'
    if kind in {'copy_of', 'copy_of_sections', 'ancient_copy', 'ancient_copy_of', 'proposed_draft_of'}:
        return 'copy'
    if kind in {'cdli_redirect', 'retired_duplicate_of', 'documentary_alias_only_no_duplicate_transaction'}:
        return 'catalogue_history'
    if ('edition' in kind or 'publication' in kind or 'locator' in kind
            or kind in {'duplicate_text_number', 'alternate_catalogue_key', 'cited_as'}):
        return 'edition'
    if ('inventory' in kind or 'bdtns' in kind or 'designation' in kind or kind.startswith('shared_sm_')
            or kind in {'shared_museum_record', 'shared_component_reference'}):
        return 'identifier'
    if 'reference' in kind or kind in {'supporting_source', 'catalogue_attribution'}:
        return 'cross_reference'
    if ('parallel' in kind or 'passage' in kind or 'inscription' in kind
            or kind in {'same_text_as', 'textual_duplicate', 'shared_formula_group'}):
        return 'text'
    return 'context'


def _scheme(target, item):
    if PID.fullmatch(target):
        return 'cdli'
    if item.get('target_scheme'):
        return item['target_scheme']
    if target.startswith(('bdtns:', 'ebl:')):
        return target.split(':', 1)[0]
    if re.fullmatch(r'Q[0-9]{6}', target):
        return 'cdli_composite'
    if re.fullmatch(r'S[0-9]{6}(?:[a-zA-Z]|\.[0-9]+)?', target):
        return 'cdli_seal'
    return 'label'


def _predicate(row):
    """Return kind and whether the source describes its inverse."""
    kind, item = row['kind'], row['data']
    if kind == 'ancient_copy':
        if item.get('role') in ('original', 'copy'):
            return 'ancient_copy_of', item['role'] == 'original'
        # "Another copy" (BDTNS 052156) gives no direction of dependence.
        if row['source'] == 'bdtns_remarks' and not item.get('role'):
            return 'copy_comparison', False
    if kind == 'envelope' and item.get('role') in ('tablet', 'envelope'):
        return 'envelope_of', item['role'] == 'tablet'
    if kind in _INVERSE:
        return _INVERSE[kind], True
    return _EQUIVALENT.get(kind, kind), False


def _ebl(row, record, details):
    """eBL marks the envelope on the member, which can be the source itself."""
    item = row['data']
    fragment = item.get('ebl_number')
    keys = {i['value']: i['status'] for i in record.get('identifiers', ())
            if i['evidence_id'] == row['evidence_id'] and i['scheme'] == 'ebl'}
    if not fragment and len(keys) == 1:
        fragment, = keys
    other = item['target_ebl_number']
    groups = details.get(fragment, {}).get('join_groups', ())
    members = {m['number']: m for group in groups for m in group}
    reverse = item['kind'] == 'envelope' and item.get('role') != 'envelope'
    source_envelope = members.get(fragment, {}).get('envelope') and not members.get(other, {}).get('envelope')
    kind = 'envelope_of' if item['kind'] == 'envelope' or source_envelope else 'join'
    status = row['status']
    for number in (fragment, other):
        if number in keys:
            status = weaker(status, keys[number])
        if members.get(number, {}).get('checked') is False:
            status = weaker(status, 'candidate')
    return kind, reverse, fragment, other, status, members.get(fragment, {})


def _glued_components(record, details):
    """Keep reciprocal BDTNS member labels local to this one combined record."""
    links = defaultdict(list)
    for row in record['relations']:
        if (row['kind'] != 'glued_to' or row['source'] != 'bdtns_remarks'
                or row['source_id'] != record['source_id'] or row['status'] not in ('confirmed', 'asserted')
                or row.get('target_p') not in (None, record['source_id'])):
            continue
        source = details.get(row['evidence_id'], {}).get('bdtns')
        a, b = row['data'].get('source_inventory'), row['data'].get('target_inventory')
        if source and a and b and a != b:
            links['bdtns:' + source, row['target'], a, b, row['status'], row['scope']].append(row)
    matched = {}
    for (x, y, a, b, status, scope), rows in links.items():
        reverse = links.get((y, x, b, a, status, scope))
        if not reverse or x == y:
            continue
        # A component key deliberately has no whole-record target. The
        # concordance can instead anchor both numbers and their exact marks.
        anchor = None
        if not any(r.get('target_p') for r in rows + reverse):
            if scope != 'component':
                continue
            for entry in record.get('evidence', ()):
                if entry['dataset'] != 'concordance' or entry['status'] not in ('asserted', 'confirmed'):
                    continue
                parts = entry['data']['details'].get('component_identifiers', ())
                marks = {('bdtns:' + p['value'], p.get('inventory')) for p in parts
                         if p['scheme'] == 'bdtns' and 'bdtns:' + p['value'] in (x, y)}
                if marks == {(x, a), (y, b)}:
                    anchor = entry['id']
                    break
            if not anchor:
                continue
        matched.update(((r['evidence_id'], r['position']), anchor) for r in rows)
    return matched


# Keep the scholarly qualifications, including alternatives and component roles.
# Full alignment statistics and machine-readable anchors stay in the dossier.
_OMIT = frozenset("""
    source direction kind status scope evidence target target_scheme target_in_corpus
    symbol identity_merge reciprocal source_pointer target_field comparisons
    index_line csv_record catalogue_timestamp publication_history cited_sha256
    original_sha256 pointer target_version documentary_bridges matches_registered_bytes
""".split())


def _observation(row, literal, kind, scope, status):
    item = row['data']
    source_scope = row.get('source_scope', row['scope'])
    details = {key: value for key, value in item.items() if key not in _OMIT}
    return compact(dict(source=row['source'], evidence_id=row['evidence_id'],
                        relation_index=row['position'], direction=row['direction'],
                        kind=row['kind'] if row['kind'] != kind else None,
                        source_note=item.get('source'), direction_note=item.get('direction'),
                        scope=source_scope if source_scope != scope else None,
                        item_scope=item.get('scope') if item.get('scope') != scope else None,
                        status=row['status'] if row['status'] != status else None,
                        cited_target=literal, note=item.get('evidence'),
                        resolution_evidence_id=row.get('resolution_evidence_id'), **details))


def _bm_number(mark):
    """Unify suffix punctuation in the edge, preserving both raw readings."""
    m = re.fullmatch(r"(\d+)[, ]?([a-z])", mark, re.I)
    return "BM " + (m[1] + "," + m[2].lower() if m else mark)


def _joint_edition(record, row):
    """Require the two numbered designations in one current CDLI heading."""
    item = row['data']
    if (row['kind'] != 'envelope' or row['source'] != 'bdtns_remarks'
            or row['direction'] != 'out' or row.get('target_p')
            or item.get('target_scheme') != 'edition' or item.get('role') not in ('tablet', 'envelope')):
        return
    title = record.get('designation') or ''
    pair = re.fullmatch(r'(.+), ([0-9]+) & ([0-9]+)', title)
    if not pair:
        return
    labels = {f'{pair[1]} {int(n)}' for n in pair.groups()[1:]}
    if len(labels) != 2 or labels != {item.get('source_designation'), row['target']}:
        return
    for alias in record.get('aliases', ()):
        if (alias['source'] == 'cdli' and alias['field'] == 'designation' and alias['value'] == title
                and alias['scope'] == 'record' and alias['status'] == 'confirmed'):
            return alias['evidence_id']


def _inventory_pair(record):
    """Two explicit parts of one confirmed CDLI inventory, including repeated prefixes."""
    mark = record.get('museum_no')
    if not mark or not any(a['source'] == 'cdli' and a['field'] == 'museum_no'
                           and a['scope'] == 'record' and a['status'] == 'confirmed' and a['value'] == mark
                           for a in record.get('aliases', ())):
        return
    parts = [r for r in record['relations'] if r['source'] == 'relations' and r['kind'] == 'listed_inventory'
             and r['direction'] == 'out' and r['data'].get('source_field') == 'museum_no']
    if len(parts) != 2 or any(r['scope'] != 'record' or r['status'] not in ('asserted', 'confirmed')
                              or r['data'].get('evidence') != mark for r in parts):
        return
    a, b = sorted(parts, key=lambda r: r['data'].get('ordinal', 0))
    if (a['evidence_id'] == b['evidence_id'] and a['target'] != b['target']
            and a['data'].get('ordinal') == 1 and b['data'].get('ordinal') == 2
            and b['data'].get('connective') == '+'):
        return {a['target'], b['target']}, a['evidence_id']


def _component_join(record, row, details):
    """A join is local only when both cited members belong to this same record."""
    if (row['kind'] != 'join' or row['source'] not in ('edition_nsgu', 'bdtns_remarks')
            or row['direction'] != 'out' or row.get('target_p') or row['status'] not in ('asserted', 'confirmed')):
        return
    pair = _inventory_pair(record)
    if not pair:
        return
    marks, eid = pair
    item, target = row['data'], row['target']
    scheme = item.get('target_scheme')
    if row['source'] == 'edition_nsgu':
        source = item.get('from_component')
        parts = details.get('joined_fragments', {}).get('parts')
        if (scheme == 'edition' and parts == [source, target]
                and details.get('cdli_anchor', {}).get('museum_no') == record['museum_no']
                and all(re.fullmatch(r'ITT [235] \d+', name or '') for name in parts)
                and {'Ist L ' + name.split()[-1].zfill(5) for name in parts} == marks):
            return source, eid
        return
    source = item.get('source_inventory')
    if scheme == 'inventory' and {source, target} == marks:
        return source, eid
    if scheme != 'edition':
        return
    for key in record.get('identifiers', ()):
        if (key['source'] != 'bdtns' or key['scheme'] != 'bdtns' or key['value'] != details.get('bdtns')
                or key['status'] != 'confirmed' or key['scope'] != 'record'):
            continue
        editions = {p['designation'] for p in record['publications'] if p['evidence_id'] == key['evidence_id']
                    and p['type'] == 'edition' and p['status'] == 'confirmed' and p['scope'] == 'record'}
        # MVN 13 380+ and AAICAB. The join is by publication. This does
        # not assign an inventory number to the upper fragment.
        if name := item.get('source_designation'):
            supplied = item.get('target_inventory')
            if (not source and name != target and target in editions and (name in editions or name + '+' in editions)
                    and (not supplied or target.endswith(', ' + supplied))):
                return name, key['evidence_id']
        # A mixed inventory / edition join. Match the second inventory in
        # the edition's parenthesis, leaving the disputed plate separate.
        if source in marks and re.fullmatch(r'HLC \d+ \d+', target):
            for edition in editions:
                m = re.fullmatch(re.escape(target) + r' \(pl\. \d+\) \(A (\d+)\)', edition)
                if m and {source, 'OIM A' + m[1]} == marks:
                    return source, key['evidence_id']


def historical(item):
    """A past observation in a current record, as in the relationship view."""
    return (item.get('target_snapshot') == 'base'
            or item.get('scope') in ('historical', 'historical catalogue entries'))


def _edge(record, row, details, glued):
    pid, item = record['source_id'], row['data']
    incoming = row['direction'] == 'in'
    locator = (row['evidence_id'], row['position'])
    within = locator in glued or (row['source_id'] == pid and row.get('target_p') == pid)
    target = row['source_id'] if incoming else (
        row['target'] if within else row.get('target_p') or row['target'])
    symbol = (item.get('symbol') or '').strip() or None
    if target in ('P533185', 'S999999') or symbol == 'S999999':
        raise ValueError(f'Unidentified seal used as a counterpart on {pid}')
    scheme = _scheme(target, item)
    status = row['status']
    kind, reverse = _predicate(row)
    scope = 'component' if locator in glued else row['scope']
    if historical(item):
        scope = 'historical'
    elif row['source'] == 'istanbul_rt19':
        # The source puts a prose description of each side in details.scope.
        scope = 'record'
    elif item.get('scope') == 'selected sections':
        scope = 'passage'
    elif item.get('scope') == 'group':
        scope = 'group'
    elif (kind == 'competing_publication_number' and row['source'] == 'paris_collections'
          and scope == 'collection' and not item.get('scope')):
        # A publication number concerns the edition even when reported
        # in a collection record. Keep the enclosing scope on the observation.
        scope = 'edition'
    origin = owner = None
    anchor = glued.get(locator)
    heading = _joint_edition(record, row) if scope == 'record' else None
    if heading:
        within, scope = True, 'component'
        origin = item['source_designation']
        if reverse:
            origin, target = target, origin
    elif scope == 'record' and (joined := _component_join(record, row, details)):
        origin, anchor = joined
        within, scope = True, 'component'
    elif row['source'] == 'ebl':
        kind, reverse, fragment, other, status, source_member = _ebl(row, record, details)
        owner = fragment
        if within:
            # Give an envelope as subject in both observations of one pair.
            if reverse:
                fragment, other = other, fragment
            origin, target, scheme = 'ebl:' + fragment, 'ebl:' + other, 'ebl'
            scope = 'component'
    elif within and row['source'] == 'bdtns_remarks' and details.get('bdtns'):
        origin = 'bdtns:' + details['bdtns']
    elif row['source'] == 'bm' and (within or kind == 'same_seal_report') and 'origin_bm' in item and 'target_bm' in item:
        origin, target = _bm_number(item['origin_bm']), _bm_number(item['target_bm'])
        scheme, scope = 'bm_inventory', 'component'
    if within:
        direction = 'within'
        if origin and kind in _SYMMETRIC:
            origin, target = sorted((origin, target))
    else:
        direction = 'in' if incoming != reverse else 'out'
    if kind == 'witness_of' and row['target'] == 'P546835' and symbol == 'needed':
        # CDLI's dummy composite "needed" is a request for identification.
        kind, status, symbol = 'unidentified_composite', 'unresolved', None
    if not symbol and re.fullmatch(r'Q[0-9]{6}', row['target']):
        symbol = row['target']
    link_id = item.get('link_id') if kind in {'impression_of', 'witness_of', 'unidentified_composite'} else None
    local = bool(incoming or row.get('target_p')) if scheme == 'cdli' else None
    key = (kind, target, scheme, scope, status, symbol, origin, link_id, local,
           None if kind in _SYMMETRIC and not within else direction)
    literal = row['target'] if row['target'] != target and row['target'] != pid else None
    observation = _observation(row, literal, kind, scope, status)
    if kind == 'copy_comparison' and row['kind'] == 'ancient_copy':
        observation.setdefault('orientation', 'unspecified')
    if heading:
        observation['heading_evidence_id'] = heading
    if anchor:
        observation['component_evidence_id'] = anchor
    if item.get('symbol') and item['symbol'] != symbol:
        observation['raw_symbol'] = item['symbol']
    if kind == 'unidentified_composite' and item.get('status') and item['status'] != status:
        observation['status'] = item['status']
    if owner:
        observation['ebl_number'] = owner
        # A join credit belongs to the member carrying it, even when the
        # display order of the pair differs from the original observation.
        if source_member.get('joined_by'):
            observation['source_joined_by'] = source_member['joined_by']
        if source_member.get('date'):
            observation['source_join_date'] = source_member['date']
    if within and row['source'] == 'bdtns_remarks' and details.get('bdtns'):
        observation['source_bdtns'] = details['bdtns']
    return key, direction, observation


def relationships(record):
    """Group matching claims, keeping scope, judgement and counterpart distinct."""
    if not record.get('relations'):
        return []
    details = {e['id']: e['data'].get('details', {}) for e in record.get('evidence', ())
               if e['dataset'] in ('ebl', 'ebl_supplement', 'bdtns_remarks', 'edition_nsgu')}
    groups = defaultdict(list)
    glued = _glued_components(record, details)
    for row in record['relations']:
        key, direction, observation = _edge(record, row, details.get(row['evidence_id'], {}), glued)
        groups[key].append((direction, observation))
    results = []
    for (kind, target, scheme, scope, status, symbol, origin, link_id, local, _), group in groups.items():
        directions = {d for d, _ in group}
        direction = 'both' if len(directions) > 1 else group[0][0]
        observations = sorted((o for _, o in group), key=lambda o: (o['evidence_id'], o['relation_index']))
        evidence = {o['evidence_id'] for o in observations}
        for field in ('resolution_evidence_id', 'heading_evidence_id', 'component_evidence_id'):
            evidence.update(o[field] for o in observations if field in o)
        results.append(compact(dict(kind=kind, category=_category(kind), direction=direction,
                                    target=target, target_scheme=scheme, symbol=symbol, link_id=link_id,
                                    origin=origin, in_corpus=local, scope=scope, status=status,
                                    evidence=sorted(evidence), observations=observations)))
    return sorted(results, key=lambda x: (x['scope'] == 'historical', x['category'], x['kind'],
                                          x['target'], CONFIDENCE.index(x['status']), x['scope'],
                                          x['direction'], x.get('symbol', ''), x['evidence']))
