"""Reconcile CDLI's linked-data snapshot with the live digital asset index."""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, unquote, urlsplit

from ..common import ROOT, compact, p_number, read, write
from .cdli import artifact
from .cdli_api import ORIGIN
from .cdli_rdf import ENTITY

TYPES = {'photo':'photo', 'lineart':'hand_copy', 'ptm':'reflectance_transformation',
         'rti':'reflectance_transformation', 'vcmodels':'model_3d', '3d':'model_3d',
         'pdf':'pdf', 'model':'model_3d', '3D model':'model_3d'}
MIGRATED = {'cdli.earth', 'cdli.mpiwg-berlin.mpg.de'}
TERMS = ORIGIN+'/terms-of-use'


def unpack(cache, name):
    with gzip.open(cache/(name+'.json.gz')) as stream:
        return json.load(stream)


def facet_ids(cache, ids):
    import csv
    index = defaultdict(set)
    for path in sorted(cache.glob('facet-*-????.gz')):
        kind = path.name.split('-')[1]
        with gzip.open(path, 'rt', encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream)
            if 'artifact_id' not in (reader.fieldnames or []):
                raise ValueError(f'No artifact_id in {path}')
            for row in reader:
                pid = p_number(row['artifact_id'].removeprefix('P'))
                if pid in ids:
                    index[kind].add(pid)
    # A query silently ignoring its facet could otherwise mark the whole corpus.
    if any(len(members) == len(ids) for members in index.values()):
        raise ValueError('Asset facet appears to have been ignored')
    return index


def current_assets(cache, ids):
    pages = []
    by_object = defaultdict(dict)
    seen = {}
    ranges = []
    for path in sorted(cache.glob('asset-????.gz')):
        meta = json.loads(path.with_suffix('.json').read_bytes())
        pages.append(meta)
        pids = []
        for record in read(path):
            pid = p_number(record['artifact_id'])
            pids.append(record['artifact_id'])
            if pid not in ids:
                continue
            if record.get('artifact', {}).get('id') != record['artifact_id']:
                raise ValueError(f'Asset association disagrees at {record["id"]}')
            key = 'artifact-assets/'+str(record['id'])
            if key in seen:
                raise ValueError(f'Overlapping asset pages at {key}, {seen[key]}, {path}')
            seen[key] = path.name
            record.pop('artifact')
            by_object[pid][key] = record
        if pids != sorted(pids) or not pids or (ranges and ranges[-1][1] > pids[0]):
            raise ValueError(f'Changed asset index ordering at {path}')
        ranges.append((pids[0], pids[-1]))
    return by_object, pages


def media_url(source, pid):
    """Only migrate recorded file paths. Never fill gaps from a name pattern."""
    u = urlsplit(source)
    if (u.hostname not in MIGRATED or u.scheme not in ('http','https') or u.query or
        u.fragment or not u.path.startswith('/dl/') or '..' in u.path.split('/') or
        not re.search('/'+pid+r'(?=[_.\/])',u.path)):
        raise ValueError(f'Unexpected CDLI asset binding for {pid}, {source}')
    return ORIGIN + u.path, u.path.split('/')[2]


def people(authorlinks):
    result = []
    for entry in authorlinks:
        actor = entry.get('author', entry)
        if isinstance(actor, str):
            result.append(actor)
        elif name := actor.get('author') or actor.get('name'):
            result.append(name)
    return result


def resources(pid, rdf, asset, files, online, checked, collections, issues, previews=None):
    previews = previews or {}
    direct = set(rdf.get('assets', []))
    aspects = set(rdf.get('aspects', {}))
    for key in sorted(direct | aspects | online.keys() | previews.keys(), key=lambda s:int(s.split('/')[1])):
        current = online.get(key, {})
        node = asset.get(key) if key in direct or key in aspects else None
        number = int(key.split('/')[1])
        reader = artifact(pid)+'/reader/'+str(number)
        preview = previews.get(key)
        file_info = {}
        rdf_kind = original = direct_url = None
        if node:
            expected = pid if key in direct else key+'#aspect'
            if expected not in node.get('documents', []):
                raise ValueError(f'RDF inverse document link disagrees at {pid}: {key}')
            main, = [v for v in node['representations'] if not v.endswith('#thumbnail')]
            file_info = files[main]
            if file_info.get('encodesCreativeWork') != [ENTITY+key]:
                raise ValueError(f'RDF file does not encode {key}')
            original, = file_info['contentUrl']
            direct_url, rdf_kind = media_url(original, pid)
        if preview:
            if preview['reader'] != reader or preview['asset_id'] != number:
                raise ValueError(f'CDLI preview refers to a different asset on {pid}')
            if preview.get('url'):
                actual, preview_kind = media_url(preview['url'], pid)
                if preview_kind != 'photo' or (direct_url and actual != direct_url):
                    raise ValueError(f'Disputed CDLI file path on {pid}')
                direct_url = actual
        source_kind = current.get('asset_type') or rdf_kind or ('photo' if preview else None)
        status = 'confirmed' if current and (node or preview) else 'asserted'
        if preview and source_kind != 'photo':
            raise ValueError(f'CDLI image type conflict on {pid}')
        if current and rdf_kind and TYPES.get(source_kind, source_kind) != TYPES.get(rdf_kind, rdf_kind):
            issues.append(dict(kind='asset_type_disagrees', asset_id=number,
                               rdf=rdf_kind, api=current['asset_type']))
            status = 'candidate'
        kind = TYPES.get(source_kind, source_kind)
        face = current.get('artifact_aspect')
        filename = original.rsplit('/',1)[1] if original else None
        if filename == 'info.xml':
            filename = original.rsplit('/', 2)[1]
        fields = {k:current[k] for k in ('file_format','file_size','image_width','image_height',
                   'created','modified','image_color_depth') if k in current}
        for prop, field in [('encodingFormat','mime'),('contentSize','rdf_bytes'),('created','rdf_created'),
                            ('height','rdf_height'),('width','rdf_width')]:
            if prop in file_info:
                fields[field] = file_info[prop][0]
        if current.get('publications'):
            fields['publication_ids'] = [x['publication_id'] for x in current['publications']
                                         if x.get('publication_id')]
        if original:
            fields['rdf_url'] = original
            fields['rdf_type'] = node['type']
            if key in aspects:
                fields['feature'] = key+'#aspect'
        if preview:
            fields['thumbnail_url'] = preview['thumbnail']
        if checked.get(direct_url):
            fields['http'] = checked[direct_url]
            check = fields['http']
            if check['status'] != 200 or (kind in ('photo','hand_copy') and
                                         not str(check['type']).startswith('image/')):
                issues.append(dict(kind='media_http_review', value=direct_url,
                                   status_code=check['status']))
                direct_url = None
        # The reader is an object-specific fallback for newer assets that
        # have no published file URI in this version of the RDF graph.
        yield compact(dict(kind=kind, status=status, url=direct_url or reader, reader=reader,
                           asset_id=number, asset_type=source_kind, face=face,
                           path_component=filename if filename and key in aspects else None,
                           metadata_sources=[k for k,v in (('rdf',node),('api',current),('page',preview)) if v],
                           credit=people(current.get('authors', [])) or ['CDLI'],
                           rights=TERMS, collection_notices=collections, **fields))


def archived_key(url):
    """Only parse explicitly identified legacy routes. Keep their original URI."""
    parsed = urlsplit(url)
    if parsed.hostname == 'bdtns.filol.csic.es' and re.fullmatch('/[0-9]{4,6}', parsed.path):
        return 'bdtns', parsed.path[1:].zfill(6)
    if parsed.hostname == 'www.ebl.lmu.de' and parsed.path.startswith('/fragmentarium/'):
        return 'ebl', unquote(parsed.path.rsplit('/',1)[1])
    if parsed.hostname == 'www.i3-mesop-oil.gwi.uni-muenchen.de':
        return 'i3.mesopoil', parse_qs(parsed.query).get('p',[None])[0]
    if parsed.hostname == 'www.armep.gwi.uni-muenchen.de' and parsed.fragment.startswith('documents/'):
        return 'armep', parsed.fragment.split('/',1)[1]
    return None, None


def rdf_assertions(pid, current, rdf, details, issues):
    prior, alternatives = [], []
    if not rdf:
        return prior, alternatives
    if rdf.get('label') != current.get('designation'):
        details['rdf_designation'] = rdf.get('label')
    links = {str(x.get('link_id')):x for x in current.get('identifiers', []) if x.get('link_id')}
    external = []
    for k,url in sorted(rdf.get('external', {}).items()):
        # Preserve archival URIs even where the target host has changed.
        item = links.get(k)
        # A few legacy values include trailing spaces or even " dup?".
        # Preserve these as literals, never publish them as clickable links.
        raw = any(char.isspace() for char in url)
        if raw:
            issues.append(dict(kind='malformed_rdf_uri', link_id=int(k),
                               detail='Legacy external identifier contains whitespace.'))
        external.append(compact(dict(link_id=int(k), rdf_uri=None if raw else url,
                                    rdf_literal=url if raw else None,
                                    current_scheme=item.get('scheme') if item else None)))
        scheme, value = archived_key(url)
        if scheme and value and not any(i.get('scheme') == scheme and i['value'] == value
                                        for i in links.values()):
            prior.append(compact(dict(scheme=scheme, value=value, link_id=int(k),
                                      url=None if raw else url,
                                      scope='historical', status='candidate')))
    if external:
        details['rdf_external'] = external
    refs = {int(x['key'].split(':')[1]) for x in current.get('publications', [])}
    extra = sorted(set(rdf.get('works', [])) - refs)
    if extra:
        details['rdf_only_publications'] = ['cdli:'+str(k) for k in extra]
    editions = set(rdf.get('inscriptions', []))
    edition = current.get('details', {}).get('inscription', {}).get('edition_id')
    if editions and editions != {edition}:
        details['rdf_inscriptions'] = sorted(editions)
    edges = {x.get('link_id'): x.get('target') for x in current.get('relations', [])
             if x.get('kind') in ('impression_of','impressed_on')}
    paired = []
    different = []
    for source,target in [('impressions','seal'),('uses','carrier')]:
        for event, node in rdf.get(source, {}).items():
            if node.get('seal') == 'P533185':
                continue
            link = int(event.rsplit('/',1)[1])
            if node.get(target) == edges.get(link) and link in edges:
                paired.append(link)
            else:
                different.append(dict(event=event, **node))
                if (other := node.get(target)) and other != pid:
                    alternatives.append(dict(kind='impression_of' if source=='impressions' else 'impressed_on',
                        target=other, url=artifact(other), status='candidate', scope='historical',
                        event=ENTITY+event, link_id=link))
    if paired:
        details['rdf_verified_impression_ids'] = sorted(paired)
    if different:
        details['rdf_alternative_impressions'] = different
        issues.append(dict(kind='rdf_impression_review', events=[x['event'] for x in different]))
    return prior, alternatives


def build(cache, linked, directory):
    ids = {x['source_id'] for x in read(directory/'cdli.jsonl.gz')}
    online, pages = current_assets(cache, ids)
    facets = facet_ids(cache, ids)
    objects = unpack(linked, 'objects')
    assets = unpack(linked, 'assets')
    files = unpack(linked, 'files')
    known = {media_url(x['contentUrl'][0], re.search(r'/((?:P)\d{6,})[_.\/]',x['contentUrl'][0])[1])[0]
             for x in files.values()}
    checks = []
    for path in sorted(cache.glob('checked-*.json')):
        sample = json.loads(path.read_bytes())
        if '/dl/' not in sample['url'] or sample['url'] in known:
            checks.append(sample)
    checked = {r['url']:r for r in checks}
    stats = {'objects':0, 'media':0, 'api':0, 'rdf':0, 'page':0}
    catalogue = directory.parent/'inputs/cdli_photos.jsonl.gz'
    previews = {}
    if catalogue.exists():
        for rec in read(catalogue):
            pid = rec['source_id']
            if rec['receipt']['url'] != artifact(pid):
                raise ValueError(f'Misdirected CDLI page on {pid}')
            previews[pid] = rec
    def entries():
        for current in read(directory/'cdli.jsonl.gz'):
            pid = current['source_id']
            rdf = objects.get(pid, {})
            issues = []
            details = {}
            prior, alternatives = rdf_assertions(pid, current, rdf, details, issues)
            indexed = [k for k,v in facets.items() if pid in v]
            if indexed:
                details['asset_facets'] = indexed
            found = previews.get(pid, {})
            if found:
                details['page_check'] = found['receipt']
            preview = {'artifact-assets/'+str(x['asset_id']): x for x in found.get('images', ())}
            docs = list(resources(pid, rdf, assets, files, online.get(pid,{}), checked,
                                  current['object'].get('collection_ids'), issues, preview))
            for kind in indexed:
                if not any(x['kind']==TYPES.get(kind, kind) for x in docs):
                    issues.append(dict(kind='unlocated_indexed_asset', value=kind))
            if docs:
                stats['objects'] += 1
                stats['media'] += len(docs)
                for k in ('api','rdf','page'):
                    stats[k] += sum(k in x['metadata_sources'] for x in docs)
            if not (rdf or docs or details):
                continue
            if rdf:
                details['linked_data'] = ENTITY+pid
            # Graph citations have no attached page number and may be older.
            references = [dict(key=k, type='rdf_reference', status='asserted',
                               url=ORIGIN+'/publications/'+k.split(':')[1], scope='historical')
                          for k in details.get('rdf_only_publications', [])]
            yield compact(dict(source='cdli_media', source_id=pid, url=artifact(pid),
                              status='confirmed', basis='CDLI P number', resources=docs,
                              identifiers=prior, relations=alternatives,
                              issues=issues, details=details, publications=references))
    n = write(directory/'cdli_media.jsonl.gz', entries())
    source = {'asset_pages':pages, 'linked_data_queries':json.loads((linked/'manifest.json').read_bytes()),
              'http_samples':checks, 'facets':{k:len(v) for k,v in facets.items()}, 'counts':stats}
    for path in sorted(cache.glob('facet-*-????.json')):
        source.setdefault('facet_pages', []).append(json.loads(path.read_bytes()))
    if (cache/'asset-index.json').exists():
        source['index'] = json.loads((cache/'asset-index.json').read_bytes())
    (directory/'cdli_media.json').write_text(json.dumps(source, indent=2, sort_keys=True)+'\n')
    print(n, 'rows;', stats)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--linked', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT/'evidence')
    args = parser.parse_args()
    build(args.cache, args.linked, args.output)
