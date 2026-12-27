"""Independently verify accounting paths, their qualifications and cited place spans."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from girsu import resolve_pointer, walk
from lexical.build import ROOT
from lexical.fields import lines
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


def _assertions(record, path):
    """Find both endpoints of this path in the source assertion."""
    yield path.reference
    if path.pointer.startswith('/relations/'):
        yield path.pointer + '/type'
        field = (
            r'/scope_refs/[0-9]+'
            if path.kind == 'relation_scope'
            else r'/(subject_id|object_id|members/[0-9]+)'
        )
        for pointer, value in walk(resolve_pointer(record, path.pointer)):
            if value == path.entry and re.fullmatch(field, pointer):
                yield path.pointer + pointer
    elif re.search(r'/(places|participants|purposes)/', path.pointer):
        yield path.pointer + '/ref'
        yield path.pointer + '/role'


def _qualifications(record, paths):
    """Locate targets by record ID first, then compare absolute JSON pointers."""
    notes = defaultdict(list)
    for q in record['qualifications']:
        if q['support'] in ('ambiguous', 'unresolved'):
            for t in q.get('targets') or ():
                if rid := t.get('record_id'):
                    notes[rid].append(
                        (rid, t.get('field') or '', q['id'], q['support'], q.get('reasoning_ref'))
                    )
    if not notes:
        return set()
    targets = defaultdict(list)
    for root in ('/entries', '/relations', '/document/purposes'):
        for pointer, obj in walk(resolve_pointer(record, root)):
            if isinstance(obj, dict):
                for note in notes.get(obj.get('id'), ()):
                    targets[root + pointer + note[1]].append(note)
    result = set()
    for path in paths:
        for leaf in _assertions(record, path):
            for target, labels in targets.items():
                if leaf == target or leaf.startswith(target + '/'):
                    for label in labels:
                        result.add((path.pointer, path.reference, path.entry, path.kind, *label))
    return result


def _places(record, paths, lengths):
    """Read each place link's own evidence, which may extend beyond the mention."""
    evidence = {e['id']: e['spans'] for e in record['document']['evidence']}
    result = set()
    for path in paths:
        if path.kind != 'place':
            continue
        refs = resolve_pointer(record, path.pointer).get('evidence') or ()
        if len(refs) != 1 or len(evidence[refs[0]]) != 1:
            continue
        (span,) = evidence[refs[0]]
        if 'token_start' not in span or 'character_start' in span:
            continue
        line, start, end = span['line'], span['token_start'], span['token_end']
        if not 0 <= start < end <= lengths.get(line, 0):
            raise ValueError(f'Bad place citation in {record["document"]["source_id"]} {path.pointer}')
        result.add((path.owner, path.pointer, refs[0], line, start, end))
    return result


def _check_rows(db, source, table, views, seen):
    """Rows shared between views must agree on every field."""
    default, canonical = views['default'], views['canonical']
    wanted = {('both', *row) for row in default & canonical}
    wanted.update(('default', *row) for row in default - canonical)
    wanted.update(('canonical', *row) for row in canonical - default)
    actual = {tuple(row[1:]) for row in db.execute(f'SELECT * FROM {table} WHERE source=?', (source,))}
    if actual != wanted:
        raise ValueError(f'{table} differs for {source}: {next(iter(actual ^ wanted))}')
    seen[table].update(row[0] for row in actual)


def audit(db):
    result = {k: Counter() for k in ('default', 'canonical')}
    covered, seen = Counter(), Counter()
    stored = {'path_caution': Counter(), 'place_span': Counter()}
    labels, qualified, spans = Counter(), Counter(), Counter()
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
        lengths = {line.number: len(line.tokens) for line in lines(doc.witness)}
        notes, places = {}, {}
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
            notes[layer] = _qualifications(record, paths)
            places[layer] = _places(record, paths, lengths)
            labels[layer] += len(notes[layer])
            qualified[layer] += len({row[:4] for row in notes[layer]})
            spans[layer] += len(places[layer])
        _check_rows(db, doc.source, 'path_caution', notes, stored)
        _check_rows(db, doc.source, 'place_span', places, stored)
    if set(seen) - {'both', 'default', 'canonical'}:
        raise ValueError('Unknown accounting layer')
    if sum(seen.values()) != db.execute('SELECT count(*) FROM accounting').fetchone()[0]:
        raise ValueError('Accounting references outside current sources')
    for table, totals in stored.items():
        if sum(totals.values()) != db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]:
            raise ValueError(f'{table} outside current sources')
    return dict(
        stored=seen,
        sources_with_paths=covered,
        paths=result,
        stored_evidence=stored,
        path_cautions=labels,
        qualified_paths=qualified,
        place_spans=spans,
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    args = parser.parse_args()
    with Index(args.db, args.lexical) as index:
        print(json.dumps(audit(index.db), sort_keys=True))
