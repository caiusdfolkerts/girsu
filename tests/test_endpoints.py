from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import relationships
from maintenance.storage import digest
from maintenance.validator import endpoints, local_index


class EndpointTests(TestCase):
    def setUp(self):
        self.text = b'&P123456 = Test\n1. e2 lu2-kal-la\n'
        span = dict(line=2, token_start=0, token_end=2)
        doc = dict(source_id='P123456', source_version=dict(
            bytes=len(self.text), sha256=digest(self.text)),
            evidence=[dict(id='ev', spans=[span])])
        self.person = dict(id='m', literal='lu2-kal-la', kind='person')
        self.house = dict(id='h', literal='e2', kind='institution')
        self.rel = dict(id='r', subject_id='h', object_id='m',
                        type='nominal_association', evidence=['ev'])
        self.record = dict(document=doc, entries=[], mentions=[self.person, self.house],
                           relations=[self.rel], qualifications=[])

    def option(self, *assignments):
        targets = [dict(record_id=k, field=path) for k, path, _ in assignments]
        option = dict(id='o', assignments=[
            dict(target=target.copy(), value=value)
            for target, (_, _, value) in zip(targets, assignments)])
        self.record['qualifications'].append(dict(
            id='q', targets=targets, alternatives=dict(options=[option])))
        return option

    def plan(self, action):
        pin = relationships.binding(self.record, local_index(self.record), self.rel)
        return patch.object(relationships, 'decisions',
                            return_value={'P123456': {'r': (action, pin)}})

    def test_reverse_binds_open_slot_and_evidence(self):
        self.rel['object_id'] = None
        option = self.option(('r', '/object_id', 'm'))
        self.assertIn('institution', next(endpoints.errors(self.record)))
        with self.plan('name'):
            corrupted = deepcopy(self.record)
            corrupted['document']['evidence'][0]['spans'][0]['token_start'] = 1
            self.assertFalse(relationships.repair(corrupted, self.text))
            option['assignments'][0]['value'] = 'h'
            self.assertFalse(relationships.repair(self.record, self.text))
            option['assignments'][0]['value'] = 'm'
            changes = relationships.repair(self.record, self.text)
            self.assertEqual(changes[0]['prior']['subject_id'], 'h')
            self.assertIsNone(self.rel['subject_id'])
            self.assertEqual(self.rel['object_id'], 'h')
            self.assertEqual(option['assignments'][0]['target']['field'], '/subject_id')
            self.assertEqual(self.record['qualifications'][0]['targets'][0]['field'], '/subject_id')
            self.assertFalse(list(endpoints.errors(self.record)))
            self.assertFalse(relationships.repair(self.record, self.text))

    def test_joint_option_and_domain(self):
        self.rel.update(subject_id='m', object_id='h')
        self.assertFalse(list(endpoints.errors(self.record)))
        self.option(('h', '/kind', 'deity'), ('r', '/type', 'affiliation'))
        self.assertIn('r in q/o: incompatible affiliation', next(endpoints.errors(self.record)))
        self.assertEqual(self.house['kind'], 'institution')
        self.assertEqual(self.rel['type'], 'nominal_association')

    def test_spouse_and_collective(self):
        self.house['kind'] = 'collective'
        self.rel['type'] = 'spouse_of'
        self.assertIn('spouse_of', next(endpoints.errors(self.record)))
        self.rel.update(subject_id='m', object_id='h', type='nominal_association')
        with self.plan('roster'):
            relationships.repair(self.record, self.text)
        self.assertEqual(self.rel['type'], 'affiliation')
        self.assertFalse(list(endpoints.errors(self.record)))

    def test_native_preserves_order_and_scope(self):
        self.rel['scope_refs'] = ['entry']
        before = self.rel.copy()
        with self.plan('native'):
            self.assertTrue(relationships.repair(self.record, self.text))
            self.assertFalse(relationships.repair(self.record, self.text))
        self.assertEqual(self.rel, dict(before, type='unclassified', native_label='e2 lu2-kal-la'))
        self.assertFalse(list(endpoints.errors(self.record)))

    def test_parent_mentioned_in_current_seal_does_not_cite_another_document(self):
        from maintenance.storage import encode
        doc = self.record['document']
        doc['parts'] = [dict(id='part', kind='seal')]
        party = dict(id='p', ref='m', role='referenced_document_party', evidence=['ev'])
        entry = dict(id='e', part_id='part', participants=[party])
        self.record['entries'] = [entry]
        spans = doc['evidence'][0]['spans']
        pin = digest(encode([doc['source_version'], 'part', 'e', party, self.person, [spans]]))
        with patch.object(relationships, 'decisions',
                          return_value={'P123456': {'p': ('parent', pin)}}):
            self.assertTrue(list(relationships.legend_errors(self.record)))
            with self.assertRaisesRegex(ValueError, 'missing independent'):
                relationships.legends(self.record)
            self.rel['type'] = 'child_of'
            self.house['kind'] = 'person'
            self.assertTrue(relationships.legends(self.record))
            self.assertNotIn('participants', entry)
            self.assertEqual(self.rel['object_id'], 'm')
            self.assertFalse(relationships.legends(self.record))
