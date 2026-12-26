"""Follow explicit, source-local Girsu references from written mentions."""

from typing import NamedTuple

from girsu import walk
from lexical.fields import lines
from lexical.query import LAYERS, rows
from lexical.snapshot import documents


class Link(NamedTuple):
    owner: str  # mention ID
    entry: str  # entry ID
    kind: str
    role: str | None  # applicability role, relation type, or null
    pointer: str  # applicability link, group member or relation
    reference: str  # exact field holding the mention ID


def _endpoints(relation):
    for key in ('subject_id', 'object_id'):
        if relation.get(key):
            yield key, relation[key]
    for i, member in enumerate(relation.get('members') or ()):
        yield f'members/{i}', member


def links(record):
    """Emit mention-to-entry paths, never through an identity or group closure."""
    mentions = {m['id'] for m in record['mentions']}
    entries = {e['id'] for e in record['entries']}
    purposes = {p['id']: (i, p) for i, p in enumerate(record['document']['purposes'])}
    for i, entry in enumerate(record['entries']):
        eid = entry['id']
        base = f'/entries/{i}'
        for key, kind in (('participants', 'participant'), ('places', 'place')):
            for j, link in enumerate(entry.get(key) or ()):
                if link['ref'] in mentions:
                    path = f'{base}/{key}/{j}'
                    yield Link(link['ref'], eid, kind, link['role'], path, path + '/ref')
        for j, member in enumerate(entry.get('group_members') or ()):
            if member in mentions:
                path = f'{base}/group_members/{j}'
                yield Link(member, eid, 'group_member', None, path, path)
        for j, measure in enumerate(entry.get('measurements') or ()):
            population = (measure.get('adopted') or {}).get('population_ref')
            if population in mentions:
                path = f'{base}/measurements/{j}'
                yield Link(
                    population, eid, 'rate_population', None, path, path + '/adopted/population_ref'
                )
        for j, link in enumerate(entry.get('purposes') or ()):
            if link['ref'] in purposes:
                k, purpose = purposes[link['ref']]
                for n, member in enumerate(purpose.get('entity_refs') or ()):
                    if member in mentions:
                        yield Link(
                            member,
                            eid,
                            'purpose_entity',
                            link['role'],
                            f'{base}/purposes/{j}',
                            f'/document/purposes/{k}/entity_refs/{n}',
                        )

    for i, rel in enumerate(record['relations']):
        path = f'/relations/{i}'
        endpoints = list(_endpoints(rel))
        for key, owner in endpoints:
            if owner not in mentions:
                continue
            for kind, ids in (
                ('relation_scope', rel.get('scope_refs') or ()),
                ('relation_endpoint', (ref for _, ref in endpoints)),
            ):
                for eid in ids:
                    if eid in entries:
                        yield Link(owner, eid, kind, rel['type'], path, f'{path}/{key}')


def rows_for(doc):
    """Share identical paths across views, independently of mention spellings."""
    canonical = dict.fromkeys(links(doc.canonical))
    for link in links(doc.default):
        layer = 'both' if link in canonical else 'default'
        canonical.pop(link, None)
        yield doc.source, layer, *link
    for link in canonical:
        yield doc.source, 'canonical', *link


def iter_links(root):
    for doc in documents(root):
        yield from rows_for(doc)


def other_fields(db, analysis, layer):
    """Whole accounting terms coincident with an external word, not just its context."""
    return rows(
        db,
        """
        SELECT t.pointer,t.owner,t.kind,t.code
        FROM hit h JOIN target t ON t.id=h.target
        WHERE h.analysis=? AND h.scope='whole' AND h.route='context'
          AND (?='both' OR t.layer IN ('both',?))
          AND (t.kind IN ('item','action','unit','native_component','native_standard','month_name')
               OR t.kind LIKE 'attribute.%'
               OR (t.kind='relation_value' AND t.code IN ('title','person_status')))
        ORDER BY t.pointer""",
        (analysis, layer, layer),
    )


def field_context(db, source, line, start, end, layer='default'):
    """Fields containing this entire aligned span, apart from mention anchors.

    An exact field selection and a code-only field's supporting citation are
    different evidence. Neither creates a new role for a constituent.
    """
    if layer not in LAYERS:
        raise ValueError('Unknown layer')
    if None in (line, start, end) or start >= end:
        return []
    return list(
        rows(
            db,
            f"""
        WITH span AS (
            SELECT id,start,end,local_text FROM alignment
            WHERE source=? AND line=? AND start>=? AND end<=?
        ), matches AS (
            SELECT p.target,'field' AS scope FROM span s JOIN piece p ON p.alignment=s.id
            WHERE p.start=0 AND p.spelling=s.local_text
            GROUP BY p.target HAVING count(DISTINCT p.token)=?
            UNION ALL
            SELECT p.target,'citation' FROM span s JOIN passage p ON p.alignment=s.id
            GROUP BY p.target HAVING sum(s.end-s.start)=?
        )
        SELECT t.pointer,t.owner,t.kind,t.code,m.scope
        FROM matches m JOIN {LAYERS[layer]} t ON t.id=m.target
        WHERE t.kind!='mention' AND (m.scope='field' OR t.location='code_only')
        ORDER BY m.scope='citation',t.pointer
    """,
            (source, line, start, end, end - start, end - start),
        )
    )


def _take(objects, ids):
    return {obj['id']: obj for obj in objects if obj['id'] in ids}


def _anchors(data):
    for _, obj in walk(data):
        if not isinstance(obj, dict):
            continue
        for key in ('evidence', 'designation', 'evidence_refs'):
            yield from obj.get(key) or ()
        if 'evidence_ref' in obj:
            yield obj['evidence_ref']
        units = obj.get('unit_evidence') or ()
        if isinstance(units, dict):
            for refs in units.values():
                yield from refs
        else:
            yield from units


def context(graph, source, owners, layer='default'):
    """Inspect one or more local mentions. Related mentions inherit no roles.

    Preserve whole entries and relations including their own local IDs, scopes,
    qualifications and nulls. Distinguish office scope from actual participation.
    """
    if layer not in ('default', 'canonical'):
        raise ValueError('Unknown layer')
    owners = {owners} if isinstance(owners, str) else set(owners)
    default, metadata = graph._default(source)
    canonical = graph.evidence_record(source)
    record = default if layer == 'default' else canonical
    doc = record['document']
    mentions = _take(record['mentions'], owners)
    if owners != mentions.keys():
        raise KeyError((source, sorted(owners - mentions.keys())))

    paths = [link for link in links(record) if link.owner in owners]
    entries = _take(record['entries'], {link.entry for link in paths})
    relations = {
        r['id']: r for r in record['relations'] if any(ref in owners for _, ref in _endpoints(r))
    }
    endpoints = {ref for r in relations.values() for _, ref in _endpoints(r)}
    scopes = {ref for r in relations.values() for ref in r.get('scope_refs') or ()}
    related = _take(record['mentions'], endpoints - owners)
    parts = {obj['part_id'] for objects in (mentions, related, entries) for obj in objects.values()}

    def linked(key):
        return {link['ref'] for e in entries.values() for link in e.get(key) or ()}

    purposes = {p['id'] for p in doc['purposes'] if owners.intersection(p.get('entity_refs') or ())}
    data = dict(
        mentions=mentions,
        related_mentions=related,
        relations=relations,
        scope_relations=_take(record['relations'], scopes - relations.keys()),
        entries=entries,
        parts=_take(doc['parts'], parts | endpoints),
        purposes=_take(doc['purposes'], purposes | linked('purposes')),
        dates=_take(doc['dates'], linked('dates')),
    )

    # Collect target IDs from the original structure so qualifications beneath
    # a held-null entry field remain visible. Never take its value as a default.
    ids = {key for objects in data.values() for key in objects}
    for entry in canonical['entries']:
        if entry['id'] in entries:
            ids.update(obj['id'] for _, obj in walk(entry) if isinstance(obj, dict) and 'id' in obj)
    quals = {
        q['id']: q for q in record['qualifications'] if any(t['record_id'] in ids for t in q['targets'])
    }
    data['qualifications'] = quals
    data['reasoning'] = _take(record['reasoning'], {q['reasoning_ref'] for q in quals.values()})
    data['evidence'] = _take(doc['evidence'], set(_anchors(data)))
    cited = {span['line'] for ev in data['evidence'].values() for span in ev['spans']}
    witness = graph._source_original(record).decode('utf-8')
    data['lines'] = {line.number: line.raw for line in lines(witness) if line.number in cited}
    data['branches'] = [
        b for b in metadata['branches'] if layer == 'default' and b['qualification_id'] in quals
    ]
    data['links'] = [link._asdict() for link in paths]
    return dict(
        data,
        source=source,
        layer=layer,
        version=metadata['version_hash'],
        original=metadata['original_hash'],
        default_hash=metadata['default_record_sha256'],
    )
