"""Names carry local references, never the attributes of an equal spelling."""

import json
import sqlite3
import unittest
from copy import deepcopy
from types import SimpleNamespace

from girsu import Graph, resolve_pointer
from names.context import Link, context, field_context, links, other_fields, rows_for
from names.validation.accounting import valid


class AccountingContext(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = Graph()

    def test_seal_not_an_entry_recipient(self):
        seal = context(self.graph, 'P133163', 'm4')
        self.assertEqual(seal['relations']['rel1']['members'], ['m2', 'm3', 'm4'])
        self.assertEqual(seal['relations']['rel2']['object_id'], 'm5')
        self.assertEqual(seal['relations']['rel3']['value']['native_term'], 'dub-sar')
        self.assertEqual(seal['relations']['rel4']['type'], 'seal_owner')
        self.assertEqual(seal['parts']['part3']['kind'], 'seal')
        self.assertNotIn('rel5', seal['relations'])  # title with unresolved bearer
        self.assertFalse(seal['links'])
        recipient = context(self.graph, 'P133163', 'm3')
        self.assertEqual(recipient['links'][0]['role'], 'recipient')
        self.assertNotIn('rel3', recipient['relations'])
        self.assertEqual(set(recipient['related_mentions']), {'m2', 'm4'})

    def test_audit_checks_the_kind_and_both_ends_of_each_path(self):
        record = dict(
            relations=[
                dict(type='title', subject_id='m1', scope_refs=['e1']),
                dict(type='title', subject_id='m2', scope_refs=['e1']),
            ],
            entries=[dict(id='e1', participants=[dict(ref='m1', role='recipient')])],
        )
        rel = Link('m1', 'e1', 'relation_scope', 'title', '/relations/0', '/relations/0/subject_id')
        self.assertTrue(valid(record, rel))
        self.assertFalse(valid(record, rel._replace(owner='m2', reference='/relations/1/subject_id')))
        self.assertFalse(valid(record, rel._replace(kind='relation_endpoint')))
        participant = Link(
            'm1',
            'e1',
            'participant',
            'recipient',
            '/entries/0/participants/0',
            '/entries/0/participants/0/ref',
        )
        self.assertTrue(valid(record, participant))
        self.assertFalse(valid(record, participant._replace(kind='place')))

    def test_scoped_affiliation_and_parent_direction(self):
        office = context(self.graph, 'P100163', 'm3')
        self.assertEqual(office['relations']['rel5']['type'], 'affiliation')
        self.assertEqual(office['scope_relations']['rel2']['type'], 'title')
        self.assertFalse(office['entries'])
        parent = context(self.graph, 'P205120', 'm3')
        self.assertEqual(parent['relations']['rel1']['subject_id'], 'm2')
        self.assertEqual(parent['relations']['rel1']['object_id'], 'm3')
        self.assertFalse(parent['links'])

    def test_house_components_keep_their_own_references(self):
        data = context(self.graph, 'P205975', ['m4', 'm5'])
        self.assertEqual(data['relations']['rel4']['type'], 'nominal_association')
        self.assertEqual([(x['owner'], x['entry']) for x in data['links']], [('m4', 'entry2')])
        self.assertIn('e2 ur-dun', data['lines'][9])
        self.assertEqual(data['evidence']['ev19']['spans'][0]['line'], 9)
        self.assertEqual(data['entries']['entry2'], self.graph.pointer('P205975', '/entries/1'))
        json.dumps(data)

    def test_qualification_is_local_and_options_require_canonical(self):
        data = context(self.graph, 'P100150', 'm5')
        self.assertIn('branch_evidence', data['qualifications']['q1'])
        self.assertNotIn('alternatives', data['qualifications']['q1'])
        self.assertIn('reason1', data['reasoning'])
        self.assertTrue(any(b['status'] == 'held' for b in data['branches']))
        self.assertIsNone(data['entries']['entry5']['measurements'][0]['adopted'])
        raw = context(self.graph, 'P100150', 'm5', layer='canonical')
        self.assertIn('alternatives', raw['qualifications']['q1'])
        self.assertFalse(raw['branches'])
        with self.assertRaises(ValueError):
            context(self.graph, 'P100150', 'm5', layer='both')
        with self.assertRaises(KeyError):
            context(self.graph, 'P100150', 'entry5')

    def test_reference_paths_and_distinct_kinds(self):
        kinds = set()
        for source in ('P100144', 'P100145', 'P102090', 'P133163'):
            record = self.graph.record(source)
            for link in links(record):
                kinds.add(link.kind)
                self.assertEqual(resolve_pointer(record, link.reference), link.owner)
                self.assertTrue(resolve_pointer(record, link.pointer))
        self.assertEqual(
            kinds,
            {
                'participant',
                'place',
                'purpose_entity',
                'rate_population',
                'group_member',
                'relation_endpoint',
                'relation_scope',
            },
        )

    def test_no_group_expansion_or_restoring_null_endpoint(self):
        canonical = dict(
            mentions=[dict(id='m')],
            relations=[],
            document=dict(purposes=[]),
            entries=[
                dict(id='g', group_members=['m']),
                dict(
                    id='e', participants=[dict(ref='g', role='source'), dict(ref='m', role='recipient')]
                ),
            ],
        )
        default = deepcopy(canonical)
        default['entries'][1]['participants'][1]['ref'] = None
        doc = SimpleNamespace(source='P1', canonical=canonical, default=default)
        rows = list(rows_for(doc))
        self.assertEqual(
            [row[:6] for row in rows],
            [
                ('P1', 'both', 'm', 'g', 'group_member', None),
                ('P1', 'canonical', 'm', 'e', 'participant', 'recipient'),
            ],
        )
        self.assertEqual(rows, list(rows_for(doc)))

    def test_other_field_requires_direct_whole_term_in_the_selected_view(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE target(id,layer,pointer,owner,kind,code);
            CREATE TABLE hit(target,analysis,scope,route);
            CREATE TABLE analysis(id,pos);
            INSERT INTO analysis VALUES (8,'DN'),(9,'PN');
            INSERT INTO target VALUES
                (1,'both','/a','x','item','oil'),
                (2,'canonical','/b','y','relation_value','title'),
                (3,'both','/c','z','year_formula','calendar');
            INSERT INTO hit VALUES
                (1,9,'part','context'), (1,8,'whole','dictionary'),
                (2,9,'whole','context'), (3,9,'whole','context');
        """)
        self.assertFalse(list(other_fields(db, 9, 'default')))
        self.assertFalse(list(other_fields(db, 8, 'canonical')))
        self.assertEqual([x['pointer'] for x in other_fields(db, 9, 'canonical')], ['/b'])

    def test_field_requires_complete_span_and_keeps_citations_separate(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE alignment(id,source,line,start,end,local_text);
            CREATE TABLE piece(target,alignment,token,start,spelling);
            CREATE TABLE passage(target,alignment);
            CREATE TABLE target(id,layer,pointer,owner,kind,code,location);
            CREATE VIEW current_target AS SELECT * FROM target WHERE layer!='canonical';
            CREATE VIEW canonical_target AS SELECT * FROM target WHERE layer!='default';
            INSERT INTO alignment VALUES (1,'P1',6,1,2,'e2'), (2,'P1',6,2,3,'ur-dun');
            INSERT INTO target VALUES
                (1,'both','/a','x','year_formula','calendar','localized'),
                (2,'both','/b','x','month_name','calendar','localized'),
                (3,'canonical','/c','y','date_link','entry_date','code_only'),
                (4,'both','/d','z','mention','person','exact');
            INSERT INTO piece VALUES (1,1,1,0,'e2'), (1,2,2,0,'ur-dun'),
                                     (2,1,1,0,'e2'), (4,2,2,0,'ur-dun');
            INSERT INTO passage VALUES (2,1), (2,2), (3,1), (3,2);
        """)
        for layer, expected in [
            ('default', [('/a', 'field')]),
            ('canonical', [('/a', 'field'), ('/c', 'citation')]),
        ]:
            result = field_context(db, 'P1', 6, 1, 3, layer)
            self.assertEqual([(r['pointer'], r['scope']) for r in result], expected)
        self.assertFalse(field_context(db, 'P1', 6, 1, 4))
