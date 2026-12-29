"""Reconcile FactGrid's Cuneiform Project with both Girsu CDLI snapshots.

Use python3 -m enrichment.acquire.factgrid from the repository root.
See factgrid.md for the scope of the matches and the media qualifiers.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlsplit

from ..common import ROOT, compact, status_of, write
from .cdli_inputs import snapshots
from .factgrid_fetch import BASE, ENTITY, JENA_1068, Client, get_data, qid

WIKI = BASE + '/wiki/Item:'
BDTNS = 'https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS='
JENA = 'P134380'
MEASURES = {
    'P59': 'height', 'P60': 'width', 'P61': 'thickness',
    'P1020': 'area', 'P1091': 'volume',
}
UNITS = {'Q102135': 'cm', 'Q898122': 'cm³', 'Q898160': 'cm²'}
CREDIT = ('Heidelberg Cuneiform Benchmark Dataset (HeiCuBeDa), '
          'Hilprecht Collection of Babylonian Antiquities, Jena')
WIKIDATA = 'https://www.wikidata.org/wiki/'


def parse_bdtns(raw):
    """Keep the possible-duplicate annotation separate from a six-digit key."""
    match = re.fullmatch(r'([0-9]{1,6})(\s+dup\?)?', raw.strip())
    if not match:
        raise ValueError(f'Unrecognised CDLI BDTNS value {raw!r}')
    return match[1].zfill(6), bool(match[2])


def corpus(inputs):
    catalogue = {}
    for pid, original, current in snapshots(inputs):
        row = original or current
        ids = defaultdict(set)
        for source in (original, current):
            if source:
                for link in source.get('external_resources', []):
                    name = link['external_resource']['abbrev']
                    if name in ('BDTNS', 'eBL', 'Wikidata', 'BM', 'Louvre'):
                        ids[name].add(link['external_resource_key'])
        catalogue[pid] = dict(
            inventory=(row.get('museum_no') or '').strip(), designation=row['designation'],
            collections=[h['collection']['collection'] for h in row.get('collections', [])],
            external={key: sorted(vals) for key, vals in ids.items()},
            current_place=(current or {}).get('provenience', {}).get('provenience'),
            current_period=(current or {}).get('period', {}).get('name'),
        )
    return catalogue


def associations(client, catalogue):
    """Union both directions, including reverse hits on different P numbers."""
    by_bdtns = defaultdict(set)
    pairs = set()
    for pid, item in catalogue.items():
        for raw in item['external'].get('BDTNS', []):
            key, _ = parse_bdtns(raw)
            by_bdtns[key].add(pid)
    for item, pid in client.index('692'):
        if pid in catalogue:
            pairs.add((pid, item))
    for item, b in client.index('959'):
        pairs.update((pid, item) for pid in by_bdtns.get(b, ()))
    # An explicit compound shelfmark, limited to a named collection. These
    # subnumbers are possible components only, even when several are returned.
    jena = catalogue.get(JENA, {})
    if (jena.get('inventory') == 'HS 1068a & HS 1068b'
            and any('Hilprecht' in c and 'Jena' in c for c in jena['collections'])):
        for url, inventory, assigned in client.select('look1068', JENA_1068):
            if not assigned and re.fullmatch(r'HS 1068B_[0-9]+', inventory):
                pairs.add((JENA, qid(url)))
    return sorted(pairs)


def one(seq):
    return next(iter(seq)) if len(seq) == 1 else None


def issue(kind, detail):
    return dict(kind=kind, detail=detail)


def link(scheme, value, url=None, status=None, prop=None):
    return compact(dict(scheme=scheme, value=value, url=url, status=status, property=prop))


def raw_value(snak):
    return snak['datavalue']['value']


def refs(statement):
    return sorted({raw_value(snak) for ref in statement.get('references', [])
                   for snak in ref['snaks'].get('P146', [])})


def statement_data(entity):
    """Keep reference URLs grouped by property, including repeated statements."""
    props = defaultdict(set)
    repeated = {}
    for prop, statements in entity.get('claims', {}).items():
        duplicates = Counter()
        for statement in statements:
            if statement.get('rank') == 'deprecated':
                continue
            for url in refs(statement):
                props[url].add(prop)
            val = raw_value(statement['mainsnak'])
            if isinstance(val, dict):
                val = val.get('id')
            if val:
                duplicates[val] += 1
        many = {value: n for value, n in duplicates.items() if n > 1}
        if many:
            repeated[prop] = many
    return compact(dict(reference_properties={url: sorted(group) for url, group in props.items()},
                        duplicate_statements=repeated))


def measurements(entity, names):
    dimensions = {}
    for prop, name in MEASURES.items():
        values = []
        for claim in entity.get('claims', {}).get(prop, []):
            if claim['rank'] == 'deprecated':
                continue
            value = raw_value(claim['mainsnak'])
            unit = qid(value['unit'])
            values.append(compact(dict(
                value=value['amount'].removeprefix('+'), unit=UNITS.get(unit, names.get(unit)),
                unit_id=unit, property=prop, lower_bound=value.get('lowerBound'),
                upper_bound=value.get('upperBound'), references=refs(claim),
            )))
        if values:
            dimensions[name] = one(values) or values
    return dimensions


def media(entity, names, inventories, issues):
    """Use statement-local side and media type, never infer sides from file order."""
    resources = []
    claims = entity.get('claims', {})
    for prop in ('P188', 'P1034'):
        for statement in claims.get(prop, []):
            if statement['rank'] == 'deprecated':
                continue
            url = raw_value(statement['mainsnak'])
            qualifiers = {k: one([raw_value(v)['id'] for v in group])
                          for k, group in statement.get('qualifiers', {}).items()
                          if k in ('P15', 'P1029', 'P903')}
            kind = 'model_3d' if prop == 'P1034' else 'image'
            if prop == 'P188' and qualifiers.get('P15') == 'Q893157':
                kind = 'rendering'
            entry = compact(dict(
                kind=kind, url=url, property=prop, statement=statement['id'],
                label=names.get(qualifiers.get('P15')), face=names.get(qualifiers.get('P1029')),
                format=names.get(qualifiers.get('P903')), qualifiers=qualifiers,
                status='asserted', credit=CREDIT, rights='File rights not stated in FactGrid',
            ))
            if prop == 'P1034':
                file = unquote(urlsplit(url).path.rsplit('/', 1)[-1])
                expected = [n.replace(' ', '_') + '_' for n in inventories]
                if expected and not any(file.startswith(prefix) for prefix in expected):
                    entry['status'] = 'unresolved'
                    issues.append(issue('model_filename_conflict',
                        f'P1034 names {file} while P329 reports {", ".join(inventories)}.'))
            resources.append(entry)
    return sorted(resources, key=lambda x: (x['kind'], x.get('face', ''), x['url']))


def inventory(row, qualifiers, names, component, issues):
    """Keep P10, P804 and P8 attached to the institution that supplied them."""
    holders, numbers, accessions, parts = {}, set(), set(), set()
    current = row['inventory']
    for holder, group in sorted(qualifiers.items()):
        holders[holder] = {prop: sorted(x.removeprefix(ENTITY) for x in vals)
                           for prop, vals in group.items()}
        for label in group.get('P10', []):
            if not re.search('[0-9]', label):
                issues.append(issue('inventory_placeholder', f'P329/P10 has no number ({label}).'))
            elif label.strip() != current and label.strip() == row['designation'].strip():
                issues.append(issue('designation_as_inventory',
                                    f'P329/P10 repeats the CDLI designation {label}.'))
            elif not component and re.search('[0-9]', current) and label.strip() != current:
                issues.append(issue('inventory_conflict',
                                    f'P329/P10 gives {label}, CDLI gives {current}.'))
            else:
                numbers.add(label)
        accessions.update(group.get('P804', []))
        parts.update(qid(uri) for uri in group.get('P8', []))
    institutions = set(holders) - parts
    obj = compact(dict(collection=names.get(one(institutions)), department=names.get(one(parts)),
                       museum_no=one(numbers), accession_no=one(accessions)))
    return holders, obj, sorted(numbers | accessions)


def ebl_status(key, row, issues):
    if key in row['external'].get('eBL', []):
        return 'confirmed'
    mark = row['inventory']
    a = re.fullmatch(r'(BM|VAT)\.0*([0-9]+)([a-zA-Z]*)', key)
    b = re.fullmatch(r'(BM|VAT) 0*([0-9]+)([a-zA-Z]*)\s*\??', mark)
    if a and b and a.groups() != b.groups():
        issues.append(issue('ebl_inventory_conflict', f'P1173 gives {key}, CDLI gives {mark}.'))
        return 'candidate'
    return 'asserted'


def add_external(row, data, sites, identifiers, resources, issues):
    """Retain the source's links, including catalogue and transcript URLs."""
    for key in sorted(data.get('P1173', [])):
        identifiers.append(link('ebl', key, 'https://www.ebl.lmu.de/library/' + quote(key),
                                ebl_status(key, row, issues), 'P1173'))
    for key in sorted(data.get('P960', [])):
        identifiers.append(link('oracc', key, prop='P960', status='asserted'))
    for url in sorted(sites):
        key = url.removeprefix(WIKIDATA)
        if not re.fullmatch('Q[0-9]+', key):
            raise ValueError(url)
        status = 'confirmed' if key in row['external'].get('Wikidata', []) else 'asserted'
        identifiers.append(link('wikidata', key, url, status, 'sitelink'))
    for doi in sorted(data.get('P634', [])):
        identifiers.append(link('doi', doi, 'https://doi.org/' + doi, 'asserted', 'P634'))
    for url in sorted(data.get('P138', [])):
        resources.append(dict(kind='digitisation', url=url, credit=CREDIT, status='asserted',
                              property='P138', rights='File rights not stated in FactGrid'))
    for url in sorted(data.get('P69', [])):
        resources.append(dict(kind='transcript', url=url, credit='ORACC, ePSD2',
                              property='P69', status='asserted'))
    for url in sorted(data.get('P438', [])):
        host = urlsplit(url).hostname
        scheme = {'www.britishmuseum.org': 'BM', 'collections.louvre.fr': 'Louvre'}.get(host)
        if scheme:
            value = url.rsplit('/', 1)[-1]
            status = 'confirmed' if any(url.endswith(x) for x in row['external'].get(scheme, [])) else 'asserted'
            identifiers.append(link(scheme.lower(), value, url, status, 'P438'))


def literature(entity):
    citations = []
    for statement in entity.get('claims', {}).get('P1053', []):
        if statement['rank'] == 'deprecated':
            continue
        citation = raw_value(statement['mainsnak'])
        citations.append(compact(dict(
            key='factgrid:' + statement['id'], designation=citation, type='secondary',
            property='P1053', references=refs(statement), status='asserted',
        )))
    return sorted(citations, key=lambda x: (x['designation'], x['key']))


def evidence(pid, q, row, data, holdings, sites, names, entity):
    url = WIKI + q
    issues, resources, identifiers = [], [], [link('factgrid', q, url)]
    ps = sorted(data.get('P692', []))
    bs = sorted(data.get('P959', []))
    raw = row['external'].get('BDTNS', [])
    parsed = [parse_bdtns(x) for x in raw]
    exact = {key for key, duplicate in parsed if not duplicate}
    uncertain = {key for key, duplicate in parsed if duplicate}
    agreement = bool(set(bs) & exact)
    conflict = bool(bs and raw and not agreement)
    direct = pid in ps
    component = pid == JENA and not ps and not bs
    details = compact(dict(
        revision=int(data['version'][0]), modified=data['dateModified'][0],
        label=one(data.get('label', [])), P692=ps, P959=bs, cdli_bdtns=raw,
    ))
    for b in bs:
        if not direct or (raw and b not in exact):
            rating = 'candidate'
        else:
            rating = 'confirmed' if b in exact else 'asserted'
        identifiers.append(link('bdtns', b, BDTNS + b, rating, 'P959'))
    if uncertain:
        issues.append(issue('possible_duplicate', 'CDLI flags a possible duplicate in ' + ', '.join(raw)))
    if not direct and not component:
        if not set(bs) & (exact | uncertain):
            raise ValueError(f'{pid}/{q}: no longer linked. Refresh the FactGrid cache.')
        status, basis = 'candidate', 'CDLI BDTNS key matches FactGrid P959 only'
        if ps:
            issues.append(issue('cdli_conflict', f'P692 gives {", ".join(ps)}. The BDTNS key links to {pid}.'))
        # Omit object, edition and media claims on a reverse-only association.
        return compact(dict(source='factgrid', source_id=pid, url=url, basis=basis, status=status,
                            details=details, issues=issues, identifiers=identifiers))
    holder_info, obj, numbers = inventory(row, holdings, names, component, issues)
    if component:
        if not any(re.fullmatch('HS 1068B_[0-9]+', n) for n in holder_info.get('Q21880', {}).get('P804', [])):
            raise ValueError('Jena subnumber no longer present')
        status, basis = 'candidate', 'Jena P329/P804 is a subnumber of the HS 1068b component'
        issues.append(issue('possible_component',
                            'No P692 or P959. The CDLI record also includes HS 1068a.'))
    elif conflict:
        status, basis = 'asserted', 'Exact P692 with discrepant BDTNS numbers'
        issues.append(issue('bdtns_conflict', f'P959 gives {", ".join(bs)}, CDLI gives {", ".join(raw)}.'))
    elif agreement:
        status, basis = 'confirmed', 'P692 and P959 agree with CDLI'
    elif row['inventory'] in numbers and not re.search(r'[?—]', row['inventory']):
        status, basis = 'confirmed', 'P692 and exact P329 shelfmark agree with CDLI'
    else:
        status, basis = 'asserted', 'Exact FactGrid P692'
    if any(i['kind'] == 'inventory_conflict' for i in issues):
        status, basis = 'asserted', 'Exact P692 with discrepant inventory numbers'
    linked = {k: sorted(qid(x) for x in vals) for k, vals in data.items()
              if k.startswith('P') and k != 'P329' and all(v.startswith(ENTITY) for v in vals)}

    def terms(prop):
        labels = [names.get(i, i) for i in linked.get(prop, [])]
        return one(labels) or labels

    if 'Q389832' in linked.get('P695', []) and row['current_place'] not in (None, 'Girsu (mod. Tello)'):
        issues.append(issue('provenience_conflict',
                            f'FactGrid gives Girsu. Later CDLI gives {row["current_place"]}.'))
    if 'Q512149' in linked.get('P853', []) and row['current_period'] == 'Ur III':
        issues.append(issue('period_conflict', 'FactGrid gives Isin-Larsa. Later CDLI gives Ur III.'))
    obj.update(compact(dict(material=terms('P401'), provenience=terms('P695'),
                            dimensions=measurements(entity, names))))
    details.update(compact(dict(
        aliases=sorted(data.get('altLabel', [])), entity_ids=linked, holdings=holder_info,
        artifact_type=terms('P2'), period=terms('P853'), type_of_work=terms('P121'),
        language=terms('P18'), script_style=terms('P747'), writing_system=terms('P1456'),
        writing_surface=terms('P480'), historical_collection=terms('P136'),
        date_literals=sorted(data.get('P112', [])), catalogues=sorted(data.get('P438', [])),
        published_in=terms('P64'), **statement_data(entity),
    )))
    add_external(row, data, sites, identifiers, resources, issues)
    resources.extend(media(entity, names, numbers, issues))
    result = compact(dict(source='factgrid', source_id=pid, status=status, basis=basis,
                          url=url, identifiers=identifiers, object=obj, resources=resources,
                          publications=literature(entity), issues=issues, details=details))
    for kind in ('identifiers', 'resources', 'publications'):
        for item in result.get(kind, []):
            if 'status' in item:
                item['status'] = status_of(result, item)
    return result


def accessed(records, day):
    """Keep the acquisition date separate from the Wikibase modification."""
    for row in records:
        if day:
            row["details"]["accessed"] = day.isoformat()
        yield row


def generate(client, catalogue):
    pairs = associations(client, catalogue)
    data, holders, sites, names, entities = get_data(client, {q for pid, q in pairs})
    for pid, q in pairs:
        yield evidence(pid, q, catalogue[pid], data[q], holders.get(q, {}),
                       sites.get(q, []), names, entities.get(q, {}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=ROOT/'inputs')
    parser.add_argument('--output', type=Path, default=ROOT/'evidence'/'factgrid.jsonl.gz')
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--accessed', type=date.fromisoformat,
                        help='UTC acquisition date of the response set (YYYY-MM-DD), if known')
    parser.add_argument('--fetch', action='store_true', help='Fetch missing FactGrid data')
    args = parser.parse_args()
    client = Client(args.cache, args.fetch)
    catalogue = corpus(args.inputs)
    count = write(args.output, accessed(generate(client, catalogue), args.accessed))
    print(count, 'FactGrid records for', len(catalogue), 'input IDs')


if __name__ == '__main__':
    main()
