"""Recount source references independently and resolve each stored accounting path."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from girsu import resolve_pointer
from lexical.build import ROOT
from lexical.snapshot import documents
from names.context import Link
from names.query import Index


def expected(record, mentions, entries):
    def count(refs):
        return sum(ref in mentions for ref in refs)

    purposes = {p['id']: count(p.get('entity_refs') or ()) for p in record['document']['purposes']}
    counts = Counter()
    for entry in record['entries']:
        for field, kind in (('participants', 'participant'), ('places', 'place')):
            counts[kind] += count(link['ref'] for link in entry.get(field) or ())
        counts['group_member'] += count(entry.get('group_members') or ())
        counts['rate_population'] += count(
            (m.get('adopted') or {}).get('population_ref') for m in entry.get('measurements') or ()
        )
        counts['purpose_entity'] += sum(purposes.get(p['ref'], 0) for p in entry.get('purposes') or ())
    for rel in record['relations']:
        endpoints = [rel.get('subject_id'), rel.get('object_id'), *(rel.get('members') or ())]
        counts['relation_scope'] += count(endpoints) * len(
            entries.intersection(rel.get('scope_refs') or ())
        )
        counts['relation_endpoint'] += count(endpoints) * len(entries.intersection(endpoints))
    return counts


def valid(record, path):
    """The owner and entry must belong to this particular assertion."""
    if resolve_pointer(record, path.reference) != path.owner:
        return False
    obj = resolve_pointer(record, path.pointer)
    if path.kind in ('relation_scope', 'relation_endpoint'):
        endpoint = re.fullmatch(
            r'(/relations/[0-9]+)/(subject_id|object_id|members/[0-9]+)', path.reference
        )
        if not endpoint or endpoint[1] != path.pointer:
            return False
        refs = (obj.get('subject_id'), obj.get('object_id'), *(obj.get('members') or ()))
        if path.kind == 'relation_scope':
            refs = obj.get('scope_refs') or ()
        return obj['type'] == path.role and path.entry in refs

    link = re.fullmatch(r'/entries/([0-9]+)/([a-z_]+)/[0-9]+', path.pointer)
    if not link or path.entry != record['entries'][int(link[1])]['id']:
        return False
    if path.kind == 'purpose_entity':
        ref = re.fullmatch(r'/document/purposes/([0-9]+)/entity_refs/[0-9]+', path.reference)
        if not ref or link[2] != 'purposes':
            return False
        return (
            obj['ref'] == record['document']['purposes'][int(ref[1])]['id'] and path.role == obj['role']
        )
    if path.kind == 'group_member':
        return link[2] == 'group_members' and path.reference == path.pointer and path.role is None
    if path.kind == 'rate_population':
        return (
            link[2] == 'measurements'
            and path.reference == path.pointer + '/adopted/population_ref'
            and path.role is None
        )
    collection = {'participant': 'participants', 'place': 'places'}.get(path.kind)
    return link[2] == collection and path.reference == path.pointer + '/ref' and obj['role'] == path.role


def audit(db):
    result = {k: Counter() for k in ('default', 'canonical')}
    covered, seen = Counter(), Counter()
    for doc in documents(ROOT):
        rows = list(
            db.execute(
                """
            SELECT layer,owner,entry,kind,role,pointer,reference FROM accounting WHERE source=?
            """,
                (doc.source,),
            )
        )
        seen.update(row[0] for row in rows)
        for layer, record in [('default', doc.default), ('canonical', doc.canonical)]:
            paths = [Link(*row[1:]) for row in rows if row[0] in ('both', layer)]
            mentions = {m['id'] for m in record['mentions']}
            entries = {e['id'] for e in record['entries']}
            counts = Counter(p.kind for p in paths)
            if len(set(paths)) != len(paths) or counts != expected(record, mentions, entries):
                raise ValueError(f'Accounting count differs for {doc.source} {layer}')
            for path in paths:
                if path.owner not in mentions or path.entry not in entries or not valid(record, path):
                    raise ValueError(f'Invalid path in {doc.source} {layer}: {path}')
            result[layer].update(counts)
            covered[layer] += bool(paths)
    if set(seen) - {'both', 'default', 'canonical'}:
        raise ValueError('Unknown accounting layer')
    if sum(seen.values()) != db.execute('SELECT count(*) FROM accounting').fetchone()[0]:
        raise ValueError('Accounting references outside current sources')
    return dict(stored=seen, sources_with_paths=covered, paths=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    args = parser.parse_args()
    with Index(args.db, args.lexical) as index:
        print(json.dumps(audit(index.db), sort_keys=True))
