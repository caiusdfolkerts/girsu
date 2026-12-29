"""Concordance rules and a few offline checks on the delivered FactGrid snapshot."""
from __future__ import annotations

from collections import Counter
import unittest

from enrichment.acquire.factgrid import (
    ENTITY, associations, ebl_status, inventory, measurements, parse_bdtns,
)
from enrichment.common import ROOT, read, status_of


class FakeIndex:
    def index(self, prop):
        return {'692': [('Q1', 'P100000'), ('Q2', 'P100001'), ('Q3', 'P200000')],
                '959': [('Q1', '000009'), ('Q2', '000008'), ('Q3', '000007')]}[prop]


class Concordance(unittest.TestCase):
    def test_reverse_links_retained(self):
        def row(raw):
            return {'external': {'BDTNS': [raw]}}
        cases = {'P100000': row('8'), 'P100001': row('000009 '),
                 'P100002': row('000007 dup?')}
        self.assertEqual(associations(FakeIndex(), cases), [
            ('P100000', 'Q1'), ('P100000', 'Q2'), ('P100001', 'Q1'), ('P100001', 'Q2'),
            ('P100002', 'Q3')])
        self.assertEqual(parse_bdtns('000007 dup?'), ('000007', True))
        with self.assertRaises(ValueError):
            parse_bdtns('000007/8')

    def test_quantity_preserves_precision_and_bounds(self):
        amount = {'amount': '+1.20', 'unit': ENTITY + 'Q102135',
                  'lowerBound': '+1.15', 'upperBound': '+1.25'}
        claim = {'rank': 'normal', 'mainsnak': {'datavalue': {'value': amount}}}
        entity = {'claims': {'P61': [claim]}}
        self.assertEqual(measurements(entity, {}), {'thickness': {
            'value': '1.20', 'unit_id': 'Q102135', 'unit': 'cm', 'property': 'P61',
            'lower_bound': '+1.15', 'upper_bound': '+1.25'}})

    def test_inventory_and_link_conflicts(self):
        row = dict(inventory='BM 086278 ?', designation='Edition 1', external={})
        issues = []
        self.assertEqual(ebl_status('BM.86279', row, issues), 'candidate')
        for reported in ('Edition 1', 'BM —', 'BM 086278A'):
            qualifiers = {'Q1': {'P10': [reported]}}
            raw, obj, _ = inventory(row, qualifiers, {'Q1': 'Museum'}, False, issues)
            self.assertEqual(raw['Q1']['P10'], [reported])
            self.assertNotIn('museum_no', obj)
        self.assertEqual([x['kind'] for x in issues], [
            'ebl_inventory_conflict', 'designation_as_inventory',
            'inventory_placeholder', 'inventory_conflict'])


class DeliveredExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wanted = {'P295828', 'P134380', 'P134429', 'P134572', 'P377959', 'P507790', 'P124369'}
        cls.examples = {pid: [] for pid in wanted}
        cls.pairs = []
        cls.resources = Counter()
        cls.direct = set()
        for row in read(ROOT/'evidence'/'factgrid.jsonl.gz'):
            pid = row['source_id']
            cls.pairs.append((pid, row['identifiers'][0]['value']))
            if pid in row['details'].get('P692', []):
                cls.direct.add(pid)
            for resource in row.get('resources', []):
                cls.resources[resource['kind'], status_of(row, resource)] += 1
            if pid in wanted:
                cls.examples[pid].append(row)

    def test_complete_ordered_snapshot(self):
        self.assertEqual(self.pairs, sorted(set(self.pairs)))
        self.assertEqual(len(self.direct), 17837)
        self.assertEqual(self.resources['rendering', 'asserted'], 84)
        self.assertEqual(self.resources['rendering', 'candidate'], 18)
        self.assertEqual(self.resources['model_3d', 'asserted'], 14)

    def test_publication_label_is_not_an_inventory(self):
        row, = self.examples['P507790']
        self.assertNotIn('museum_no', row['object'])
        self.assertIn('designation_as_inventory', {i['kind'] for i in row['issues']})
        additional, = self.examples['P124369']
        self.assertEqual(additional['object']['museum_no'], 'A 1899/3.22 9574')

    def test_swapped_bdtns(self):
        first, reverse = self.examples['P295828']
        self.assertEqual(first['details']['cdli_bdtns'], ['072979'])
        self.assertEqual(first['details']['P959'], ['072990'])
        self.assertEqual(next(x for x in first['identifiers'] if x['scheme'] == 'bdtns')['status'],
                         'candidate')
        self.assertEqual(reverse['status'], 'candidate')
        self.assertEqual(reverse['details']['P692'], ['P295838'])
        self.assertNotIn('object', reverse)

    def test_jena_images_and_unit(self):
        row, = self.examples['P134429']
        self.assertEqual(row['object']['dimensions']['area']['unit'], 'cm²')
        self.assertEqual(row['object']['dimensions']['volume']['value'], '12.77')
        sides = {r['face'] for r in row['resources'] if r['kind'] == 'rendering'}
        self.assertEqual(sides, {'Top', 'Bottom', 'Left', 'Right', 'Front', 'Back'})
        self.assertNotIn('photo', {r['kind'] for r in row['resources']})
        shifted, = self.examples['P134572']
        self.assertIn('provenience_conflict', {i['kind'] for i in shifted['issues']})

    def test_1068b_is_partial(self):
        rows = self.examples['P134380']
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row['status'] == 'candidate' for row in rows))
        models = [status_of(row, item) for row in rows for item in row['resources']
                  if item['kind'] == 'model_3d']
        self.assertCountEqual(models, ['candidate', 'candidate', 'unresolved'])

    def test_ebl_conflict(self):
        row, = self.examples['P377959']
        self.assertEqual(next(x for x in row['identifiers'] if x['scheme'] == 'ebl')['status'],
                         'candidate')
