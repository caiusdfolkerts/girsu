"""Reconcile CDLI inventory, text, bibliography and documentary links by P number.

The archival base is the catalogue-time reference. New observations may
supplement it. A retirement or changed provenience never changes membership.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from urllib.parse import quote

from .cdli_api import ORIGIN
from .cdli_inputs import project, snapshots
from .seal_reviews import seal_conflict
from ..common import ROOT, compact, normalize, p_number, read, translated_markers, write

DIRECT = {
    'BDTNS': 'https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=',
    'eBL': 'https://www.ebl.lmu.de/library/',
    'Wikidata': 'https://www.wikidata.org/wiki/',
    'OI': 'https://isac-idb.uchicago.edu/id/',
    'ETCSRI': 'https://oracc.museum.upenn.edu/etcsri/',
}
CONNECTIONS = {
    'seals': ('seal', 'seal_no', 'impression_of', 'impressions'),
    'impressions': ('impression', 'seal_no', 'impressed_on', 'seals'),
    'composites': ('composite', 'composite_no', 'witness_of', 'witnesses'),
    'witnesses': ('witness', 'composite_no', 'has_witness', 'composites'),
}
AMBIGUOUS_SEAL = re.compile(
    r'(?:seal (?:ID|association|number|reading|identification) (?:is )?(?:uncertain|doubtful)|'
    r'unidentified seal|unsealed|sealed\s*\?|S[0-9]{6}[a-z]?\s*\?|'
    r'^\s*(?:uncertain\s*$|\?\s*only potential\b)|'
    r'\b(?:or|suggests(?: seal is)?)\s+S[0-9]{6}[a-z]?\b)', re.I)
MISSING_NUMBER = re.compile(r'^(?:\?+|[-—]+|unknown|n\.?n\.?|.*?\s[—–]\s*\??)$', re.I)


def artifact(pid):
    return ORIGIN + '/artifacts/' + str(int(pid[1:]))


def identifier(record, issues):
    resource = record['external_resource']
    name = resource['abbrev']
    raw = record['external_resource_key']
    value = raw.strip()
    status = 'asserted'
    if name == 'BDTNS' and not re.fullmatch(r'[0-9]{6}', value):
        match = re.fullmatch(r'([0-9]{6})\s+dup\?', value)
        if match:
            value = match[1]
            status = 'candidate'
        elif re.fullmatch('[0-9]{4,5}', value):
            # The BDTNS record number is a six-digit decimal. Check these
            # search leads separately against record-side P numbers.
            value = value.zfill(6)
            status = 'candidate'
        else:
            status = 'unresolved'
        issues.append(dict(kind='cdli_qualified_bdtns', value=raw))
    if name == 'MKGH':
        # The supplied /object/ route failed. The separately corroborated
        # Hamburg catalogue uses a different, non-computable slug.
        status = 'asserted'
        issues.append(dict(kind='obsolete_museum_route', scheme='mkgh', value=raw))
    base = DIRECT.get(name, resource.get('base_url'))
    url = None
    if base and status != 'unresolved' and name != 'MKGH':
        url = base + quote(value, safe='.-_:/')
    return compact(dict(scheme=name.casefold(), value=value, source_value=raw if value != raw else None,
                        url=url, status=status, link_id=record['id'], registry_id=resource['id']))


def qualify_title(row):
    """Keep the mismatched CDLN title as evidence, outside heading search."""
    if (row.get('key') == 'cdli:1653404' and row.get('designation') == 'CDLN 2015/010'
            and row.get('year') == '2015' and row.get('bibtexkey') == 'Firth2015CDLN10'
            and row.get('title') == 'On the “Joys of Cooking in Ur III Babylonia”'):
        row['source_title'] = row.pop('title')
        return True
    return False


def citation(ref):
    pub = ref['publication']
    if pub['id'] != ref['publication_id']:
        raise ValueError(f'Publication link disagreement at {ref["id"]}')
    row = compact(dict(key='cdli:'+str(pub['id']), designation=pub.get('designation'),
                       bibtexkey=pub.get('bibtexkey'), title=pub.get('title'), year=pub.get('year'),
                       reference=ref.get('exact_reference'), type=ref.get('publication_type'),
                       comment=ref.get('publication_comments'), link_id=ref['id'],
                       url=ORIGIN+'/publications/'+str(pub['id']), status='asserted'))
    qualify_title(row)
    return row


def physical(row, issues):
    result = {k: row[k] for k in (
        'museum_no', 'accession_no', 'excavation_no', 'findspot_comments', 'findspot_square',
        'elevation', 'stratigraphic_level', 'artifact_comments', 'artifact_type_comments',
        'seal_information', 'is_artifact_type_uncertain', 'is_provenience_uncertain',
        'is_period_uncertain','is_school_text','is_artifact_fake','provenience_comments',
        'period_comments','has_fragments','archive') if k in row}
    result['collection'] = [x['collection']['collection'] for x in row.get('collections', [])]
    result['collection_ids'] = [x['collection_id'] for x in row.get('collections', [])]
    result['provenience'] = row.get('provenience', {}).get('provenience')
    result['provenience_id'] = row.get('provenience', {}).get('id')
    result['period'] = row.get('period', {}).get('period')
    result['artifact_type'] = row.get('artifact_type', {}).get('artifact_type')
    result['preservation'] = {k: row[k] for k in ('artifact_preservation','surface_preservation',
                                                   'condition_description') if k in row}
    if result.get('museum_no') and MISSING_NUMBER.fullmatch(result['museum_no'].strip()):
        result['museum_no_status'] = 'unresolved'
    if result.get('is_artifact_fake'):
        issues.append(dict(kind='cdli_flagged_fake'))
    if result.get('period_comments') or result.get('is_period_uncertain'):
        issues.append(dict(kind='cdli_period_review', detail=result.get('period_comments', 'uncertain')))
    if result.get('provenience_comments', '').lower().startswith(('purchased', 'acquired')):
        result['acquisition'] = result['provenience_comments']
    dims = {k: row[k] for k in ('height','width','thickness') if k in row}
    if dims:
        result['dimensions'] = dict(unit='mm', **dims)
        if any(float(v) <= 0 for v in dims.values()):
            issues.append(dict(kind='nonpositive_cdli_measurement', value=dims))
        sizes = [float(v) for v in dims.values()]
        if max(sizes) > 400 or (min(sizes) > 0 and max(sizes) / min(sizes) > 25) or (
                result.get('museum_no', '').startswith('LB ') and max(sizes) > 300):
            # The LB series includes several apparent decimal losses. No
            # automatic rescaling, even for the nominal 223416 mm tablet.
            issues.append(dict(kind='cdli_dimension_outlier', value=dims,
                               detail='Check units and original decimal separators'))
            result['dimensions_status'] = 'candidate'
    if 'weight' in row:
        result['weight'] = dict(unit='g', value=row['weight'])
    result['material'] = [compact(dict(value=x['material']['material'], id=x['material_id'],
                                       uncertain=x.get('is_material_uncertain'),
                                       color_id=x.get('material_color_id'),
                                       aspect_id=x.get('material_aspect_id')))
                          for x in row.get('materials', [])]
    for k in ('material_colors', 'material_aspects'):
        if row.get(k):
            result[k] = row[k]
    return compact(result)


def text_links(row, issues):
    pid = p_number(row['id'])
    record = row.get('inscription')
    if not record:
        return [], None
    profile = record['profile']
    url = ORIGIN + '/inscriptions/' + str(record['id'])
    metadata = dict(edition_id=record['id'], profile=profile, url=url)
    resources = []
    if 'atf' not in profile.get('formats', []):
        issues.append(dict(kind='cdli_inscription_without_atf', value=record['id']))
        return resources, metadata
    if profile.get('headers') != [pid] or record['artifact_id'] != row['id']:
        issues.append(dict(kind='cdli_atf_identity_conflict', value=profile.get('headers', [])))
        return resources, metadata
    reading = profile['numbered_lines'] and not profile.get('placeholders_only')
    main = 'transliteration' if reading else 'atf_metadata'
    resources.append(dict(kind=main, url=url+'/atf', format='ATF', status='confirmed',
                          numbered_lines=profile['numbered_lines'], record_url=url))
    if profile.get('placeholders_only'):
        resources[-1]['coverage'] = 'Only unreadable signs in the numbered lines'
    markers = translated_markers(profile)
    languages = set(markers) | set(profile.get('translation_languages', []))
    if languages or 'translation' in profile.get('formats', []):
        resources.append(compact(dict(kind='translation', url=url, status='asserted',
                                      languages=sorted(languages), markers=markers,
                                      placeholders=profile.get('translation_placeholders'),
                                      scope='available_passages')))
    elif profile.get('translation_placeholders'):
        issues.append(dict(kind='translation_placeholders', value=profile['translation_placeholders'],
                           detail='Only placeholders occur on the marked translation lines.'))
    if 'annotation' in profile.get('formats', []) or profile.get('lemma_markers'):
        headers = profile.get('annotation_headers', [])
        status = 'candidate' if headers and headers != [pid] else 'asserted'
        if status == 'candidate':
            issues.append(dict(kind='cdli_annotation_identity_conflict', value=headers))
        resources.append(dict(kind='annotated_edition', status=status, url=url,
                              evidence='annotation' if 'annotation' in profile['formats'] else '#lem'))
    return resources, metadata


def edge_keys(row):
    """Artifact A bearing impression of seal S and the inverse share the link ID."""
    for side, (field, symbol, kind, inverse) in CONNECTIONS.items():
        for link in row.get(side, []):
            target = link.get(field) or {}
            key = p_number(target['id']) if target.get('id') else None
            yield side, field, link, key, link[symbol], kind, inverse


def composite_collisions(row):
    """One event may return several P targets for the same Q number."""
    groups = defaultdict(dict)
    for link in row.get('composites', ()):
        target = link.get('composite') or {}
        if target.get('id'):
            groups[link['id'], link['composite_no']][p_number(target['id'])] = target
    for (event, symbol), targets in groups.items():
        if len(targets) < 2:
            continue
        # Prefer only an explicit and unique composite over an exemplar.
        # A Q number in the metadata of an exemplar is insufficient.
        owners = [p for p, obj in targets.items() if obj.get('composite_no') == symbol
                  and obj.get('artifact_type_comments') == 'composite text']
        for pid, obj in targets.items():
            if owners == [pid]:
                continue
            yield (event, symbol, pid), compact(dict(
                kind='cdli_composite_event_collision', status='candidate', link_id=event,
                symbol=symbol, target=pid, designation=obj.get('designation'),
                accession_no=obj.get('accession_no'), competing=sorted(set(targets) - {pid}),
                detail='One CDLI event lists different P targets for this composite number.'))


def connections(row, available, ids, issues):
    pid = p_number(row['id'])
    relations = []
    unidentified = []
    collisions = dict(composite_collisions(row))
    for side, field, link, target, symbol, kind, inverse in edge_keys(row):
        supplied = link.get(field) or {}
        if symbol == 'S999999' or target == 'P533185' or 'dummy composite seal' in supplied.get('designation',''):
            unidentified.append(link['id'])
            continue
        if not target:
            issues.append(dict(kind='cdli_missing_relation_target', value=symbol, link_id=link['id']))
            continue
        inverse_key = (inverse, target, pid, symbol, link['id'])
        paired = inverse_key in available
        status = 'confirmed' if paired else 'asserted'
        if not paired and target in ids:
            issues.append(dict(kind='cdli_inverse_unobserved', target=target,
                               relation=kind, link_id=link['id']))
        # Both views give the carrier's note. A question about the seal's
        # origin, the legend's format or a bibliography need not doubt its ID.
        carrier = row if side == 'seals' else supplied if side == 'impressions' else {}
        notes = carrier.get('seal_information')
        if notes and AMBIGUOUS_SEAL.search(notes):
            status = 'candidate'
            issues.append(dict(kind='cdli_seal_qualification', detail=notes, target=target,
                               link_id=link['id']))
        if side in ('seals', 'impressions'):
            endpoints = (pid, target) if side == 'seals' else (target, pid)
            if review := seal_conflict(*endpoints, symbol, link['id']):
                status = 'candidate'
                issues.append(review)
        if side == 'composites' and (collision := collisions.get((link['id'], symbol, target))):
            status = 'candidate'
            issues.append(collision)
        if pid == target:
            issues.append(dict(kind='cdli_self_reference', value=symbol))
            status = 'unresolved'
        relations.append(compact(dict(kind=kind, target=target, status=status, link_id=link['id'],
                                      symbol=symbol, url=artifact(target), reciprocal=paired,
                                      carrier_seal_information=notes,
                                      target_designation=supplied.get('designation'),
                                      target_museum_no=supplied.get('museum_no'))))
    return relations, unidentified


def build_row(row, available, ids, *, source='cdli', archived=False, redirect=None):
    pid = p_number(row['id'])
    issues = []
    physical_object = physical(row, issues)
    resources, text = text_links(row, issues)
    relations, placeholder = connections(row, available, ids, issues)
    url = artifact(pid)
    identifiers = [dict(scheme='cdli', value=pid, url=url, status='confirmed')]
    for key, scheme in [('seal_no','cdli_seal'),('composite_no','cdli_composite')]:
        if row.get(key) and row[key] not in ('S999999', 'Q999999'):
            identifiers.append(dict(scheme=scheme, value=row[key], url=url, status='asserted'))
    for resource in row.get('external_resources', []):
        if resource.get('artifact_id') != row['id']:
            raise ValueError(f'Misdirected external resource {resource["id"]}')
        identifiers.append(identifier(resource, issues))
    if text:
        identifiers.append(dict(scheme='cdli_inscription', value=str(text['edition_id']),
                                url=text['url'], status='asserted'))
    citations = []
    for ref in row.get('publications', []):
        if ref['entity_id'] != row['id'] or ref['table_name'] != 'artifacts':
            raise ValueError(f'Misdirected publication link {ref["id"]}')
        pub = citation(ref)
        name, number = pub.get('designation'), pub.get('reference')
        # Compare plain item numbers in one and the same publication.
        # Never compare bare numbers across journal pages, plates or volumes.
        if (pub.get('type') == 'primary' and name and number and number.isdecimal()
                and re.fullmatch(r'[\w ]+', name)):
            designation = row.get('designation', '')
            match = re.fullmatch(re.escape(normalize(name)) + r' (\d+)', normalize(designation))
            if match and int(match[1]) != int(number):
                pub['reference_status'] = 'candidate'
                issues.append(dict(kind='cdli_primary_disagreement', key=pub['key'],
                                   designation=designation, value=number, cited_as=name+' '+number))
        citations.append(pub)
    details = {k: row[k] for k in ('cdli_comments', 'dates_referenced', 'alternative_years',
                                    'accounting_period', 'written_in', 'findspot') if k in row}
    details['dates'] = [x['date'] for x in row.get('dates', [])]
    dates = details.get('dates_referenced') or ''
    if len(dates) == 255 and (dates.rstrip().endswith('.') or dates.count('(') > dates.count(')')):
        issues.append(dict(kind='cdli_possible_date_truncation', value=dates,
                           detail='The 255-character display field stops within a formula. '
                                  'Consult the separate date entries and accounting period.'))
    details['genres'] = [compact(dict(value=x['genre']['genre'], id=x['genre_id'],
                                     uncertain=x.get('is_genre_uncertain'),
                                     comments=(x.get('comments') or '').strip()))
                         for x in row.get('genres', [])]
    details['languages'] = [compact(dict(value=x['language']['language'], id=x['language_id'],
                                       uncertain=x.get('is_language_uncertain'),
                                       code=x['language'].get('protocol_code')))
                            for x in row.get('languages', [])]
    details['inscription'] = text
    details['unidentified_seal_links'] = placeholder
    if placeholder:
        details['seal_placeholder'] = dict(seal_no='S999999', artifact='P533185')
    details['linked_data'] = 'https://cdli.network/entity/'+pid
    details['metadata_history'] = url+'/history/artifact'
    if text:
        details['text_history'] = url+'/history/atf'
    details['snapshot'] = 'base' if archived else 'update'
    if archived:
        details['scope'] = 'historical'
    if redirect:
        details['direct_check'] = redirect
        if target := redirect.get('target'):
            relations.append(dict(kind='cdli_redirect', target=target, url=redirect['location'],
                                  status='confirmed', identity_merge=False))
            issues.append(dict(kind='cdli_retirement_redirect', target=target))
        else:
            issues.append(dict(kind='cdli_missing_current_record', status_code=redirect['status']))
    elif archived and source == 'cdli':
        issues.append(dict(kind='cdli_missing_current_record'))
    return compact(dict(source=source, source_id=pid, status='asserted' if archived else 'confirmed',
                        url=url, designation=row.get('designation'), identifiers=identifiers,
                        object=physical_object, publications=citations, relations=relations,
                        resources=resources, issues=issues, details=compact(details)))


def previous_observations(old, fresh, ids):
    """Restrict the historical repeat to materially changed fields."""
    p = p_number(old['id'])
    before = build_row(old, set(), ids, source='cdli_previous', archived=True)
    prior = dict(source='cdli_previous', source_id=p, status='asserted', url=artifact(p))
    changes = {k for k in old.keys() | fresh.keys() if old.get(k) != fresh.get(k)}
    if 'designation' in changes:
        prior['designation'] = before.get('designation')
    now_object = physical(fresh, [])
    obj = {k:v for k,v in before['object'].items() if v != now_object.get(k)}
    if obj:
        prior['object'] = obj
    if 'publications' in changes:
        latest = [citation(x) for x in fresh.get('publications', [])]
        prior['publications'] = [x for x in before.get('publications', []) if x not in latest]
    if 'external_resources' in changes:
        latest = [identifier(x, []) for x in fresh.get('external_resources', [])]
        prior['identifiers'] = [x for x in before['identifiers'] if 'link_id' in x and x not in latest]
    if changes.intersection(CONNECTIONS):
        now = {(key, target, symbol, entry['id']) for key, _, entry, target, symbol, *_ in edge_keys(fresh)}
        old_ids = {entry['id'] for key, _, entry, target, symbol, *_ in edge_keys(old)
                   if (key, target, symbol, entry['id']) not in now}
        prior['relations'] = [{k:v for k,v in x.items() if k != 'reciprocal'}
                              for x in before.get('relations', []) if x['link_id'] in old_ids]
    details = {'scope': 'historical', 'snapshot': 'base', 'changed_fields': sorted(changes)}
    if 'inscription' in changes:
        earlier = before['details'].get('inscription')
        if earlier:
            details['inscription'] = earlier
            if earlier['edition_id'] != fresh.get('inscription', {}).get('id'):
                prior['resources'] = before.get('resources', [])
    for k in ('dates_referenced', 'accounting_period', 'alternative_years', 'cdli_comments'):
        if k in changes and k in old:
            details[k] = old[k]
    prior['details'] = details
    return compact(prior)


def describe_redirect(row, cache, ids):
    """Keep the replacement catalogue record *under its own identifier*.

    An HTTP redirect is not by itself a scholarly assertion of duplication.
    CDLI supplies a separate reverse record for retirements, sometimes with
    a reason. Do not copy its inscription onto the retired P number.
    """
    pid = row['source_id']
    check = row['details'].get('direct_check', {})
    target = check.get('target')
    if not target:
        return
    path = cache / f'destination-{target}.gz'
    if not path.exists():
        return
    raw, = read(path)
    if p_number(raw['id']) != target or pid == target:
        raise ValueError(f'Bad redirect destination for {pid}')
    entry = project(raw)
    back = [r for r in entry.get('retired_artifacts', [])
            if p_number(r['id']) == pid and r.get('retired') and
            p_number(r['redirect_artifact_id']) == target]
    fields = ('id', 'designation', 'museum_no', 'retired', 'redirect_artifact_id', 'retired_comments')
    reverse = [{k: r[k] for k in fields if k in r} for r in back]
    snapshot = json.loads(path.with_suffix('.json').read_bytes())
    target_row = build_row(entry, set(), set())
    summary = {k:target_row[k] for k in ('source_id','url','designation','object','publications',
               'identifiers','resources') if k in target_row}
    row['details']['destination'] = dict(summary, scope='redirect_destination',
            in_corpus=target in ids, http=snapshot, retired_source=reverse)
    if not reverse:
        row['issues'].append(dict(kind='cdli_unconfirmed_retirement', target=target))
    for r in reverse:
        if r.get('retired_comments','').strip().casefold() == 'duplicate':
            row['relations'].append(dict(kind='retired_duplicate_of', target=target,
                 status='asserted', evidence='CDLI retired_artifacts.retired_comments',
                 url=artifact(target), identity_merge=False))


def build(inputs, cache, output):
    ids, available = set(), set()
    registries = {'base': {}, 'update': {}}
    collections = {'base': {}, 'update': {}}
    baseline_edges = set()
    for pid, old, current in snapshots(inputs):
        if pid in ids:
            raise ValueError('Duplicate P number')
        ids.add(pid)
        for label, record in [('base',old),('update',current)]:
            if not record:
                continue
            for edge in record.get('collections', []):
                collections[label][str(edge['collection_id'])] = edge['collection']
            for ext in record.get('external_resources', []):
                registries[label][str(ext['external_resource_id'])] = ext['external_resource']
            edges = available if label == 'update' else baseline_edges
            edges.update((key, pid, target, symbol, link['id']) for
                         key, _, link, target, symbol, *_ in edge_keys(record))
    prior = []
    def records():
        for pid, old, current in snapshots(inputs):
            direct = cache/f'gap-{pid}.json'
            redirect = json.loads(direct.read_bytes()) if not current and direct.is_file() else None
            result = build_row(current or old, available if current else baseline_edges, ids,
                               archived=not current, redirect=redirect)
            if redirect:
                describe_redirect(result, cache, ids)
            if old and current and old != current:
                prior.append(previous_observations(old, current, ids))
                if old.get('provenience') != current.get('provenience'):
                    result.setdefault('issues', []).append(dict(kind='cdli_changed_provenience',
                        previous=old.get('provenience',{}).get('provenience'),
                        current=current.get('provenience',{}).get('provenience')))
            yield result
    print(write(output/'cdli.jsonl.gz', records()), 'CDLI records')
    print(write(output/'cdli_previous.jsonl.gz', sorted(prior, key=lambda x:x['source_id'])), 'changes')
    for name, entries in [('collections', collections), ('external_resources',registries)]:
        path = output/(name+'.json')
        path.write_text(json.dumps(entries, indent=2, sort_keys=True, ensure_ascii=False)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=ROOT/'inputs')
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT/'evidence')
    args = parser.parse_args()
    build(args.inputs, args.cache, args.output)
