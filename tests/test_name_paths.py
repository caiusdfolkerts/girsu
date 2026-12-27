"""A supported reading leaves the extent of an accounting statement open."""

import sqlite3
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from girsu import Graph
from names import context


def qualified(record, *, canonical=None, view='default'):
    doc = SimpleNamespace(source='P1', canonical=canonical or record, default=record)
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript(Path(context.__file__).with_name('schema.sql').read_text())
        with patch.object(context, 'documents', return_value=[doc]):
            context.write(db, None)
        paths = (p._asdict() for p in context.links(getattr(doc, view)))
        return list(context.qualify(db, dict(source=doc.source, view=view), paths))


def note(ident, record, field):
    return dict(id=ident, support='ambiguous', targets=[dict(record_id=record, field=field)])


def ids(path):
    return {q['id'] for q in path.get('qualifications', ())}


class PathQualifications(unittest.TestCase):
    def test_notizia_14_household_has_ambiguous_account_scope(self):
        paths = qualified(Graph().record('P205928'))
        house = [p for p in paths if p['pointer'] == '/relations/2' and p['owner'] == 'm4']
        self.assertEqual([p['entry'] for p in house], ['entry1', 'entry2', 'entry3', 'entry4'])
        for path in house:
            self.assertEqual(
                path['qualifications'],
                [
                    dict(
                        id='q16',
                        record_id='rel3',
                        field='/scope_refs',
                        support='ambiguous',
                        reasoning_ref='reason16',
                    )
                ],
            )

    def test_object_warning_stays_on_its_endpoint(self):
        paths = qualified(Graph().record('P206015'))
        relation = [p for p in paths if p['pointer'] == '/relations/12']
        self.assertEqual(
            {(p['owner'], q['field']) for p in relation for q in p['qualifications']},
            {('m13', '/object_id'), ('m13', '/scope_refs'), ('m14', '/scope_refs')},
        )
        (participant,) = [p for p in paths if p['owner'] == 'm14' and p['kind'] == 'participant']
        self.assertNotIn('qualifications', participant)

    def test_member_and_scope_indices(self):
        record = dict(
            document=dict(purposes=[], evidence=[]),
            mentions=[dict(id='m1'), dict(id='m2')],
            entries=[dict(id='e1'), dict(id='e2')],
            relations=[
                dict(id='r1', type='unclassified', subject_id='m1', scope_refs=['e1', 'e2']),
                dict(id='r2', type='unclassified', members=['m1', 'm2', 'e1', 'e2']),
            ],
            qualifications=[
                note('a', 'r1', '/scope_refs/1'),
                note('b', 'r2', '/members/1'),
                note('c', 'r2', '/members/2'),
            ],
        )
        paths = {(p['kind'], p['owner'], p['entry']): ids(p) for p in qualified(record)}
        self.assertEqual(paths['relation_scope', 'm1', 'e1'], set())
        self.assertEqual(paths['relation_scope', 'm1', 'e2'], {'a'})
        self.assertEqual(paths['relation_endpoint', 'm2', 'e1'], {'b', 'c'})
        self.assertEqual(paths['relation_endpoint', 'm1', 'e2'], set())

    def test_held_reference_and_containing_field(self):
        canonical = dict(
            document=dict(purposes=[dict(id='p', entity_refs=['m1', 'm2'])], evidence=[]),
            mentions=[dict(id='m1'), dict(id='m2')],
            entries=[
                dict(
                    id='e1',
                    participants=[dict(id='l1', ref='m1', role='recipient')],
                    purposes=[dict(id='l2', ref='p', role='use')],
                    measurements=[dict(id='m', adopted=dict(population_ref='m1'))],
                )
            ],
            relations=[],
            qualifications=[
                note('a', 'l1', '/ref'),
                note('b', 'l2', '/ref'),
                note('c', 'p', '/entity_refs/1'),
                note('d', 'm', '/adopted'),
                note('e', 'm', '/adopted/dimension'),
                note('f', 'm1', '/kind'),
            ],
        )
        default = deepcopy(canonical)
        default['entries'][0]['participants'][0]['ref'] = None
        current = qualified(default, canonical=canonical)
        self.assertEqual([ids(p) for p in current], [{'d'}, {'b'}, {'b', 'c'}])
        original = qualified(default, canonical=canonical, view='canonical')
        self.assertEqual(ids(original[0]), {'a'})
        self.assertEqual(original[1:], current)
