"""Exercise the local quotation and bundle guards against exact source fixtures."""
from copy import deepcopy
from unittest import TestCase

from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index

from maintenance import silver_rates, bundle_rates


class BasisTests(TestCase):
    def setUp(self):
        self.raw = (b'&P999998 = Example\n'
                    b'1. 1(disz) ma-na uruda 2(disz) ma-na-ta\n'
                    b'2. ku3-bi 1/2(disz) gin2\n')
        b = RecordBuilder('P999998', self.raw)
        self.record = b.record
        self.ref = b.anchor(2, 0, 5)
        self.counterpart = b.anchor(3, 0, 3)
        product = dict(id='goods', designation=[b.anchor(2, 2, 3)], type_id='unclassified')
        silver = dict(id='silver', designation=[b.anchor(3, 0, 1)], type_id='silver')
        price = dict(id='rate', function='rate', subject_ref='goods', evidence=[self.ref],
                     expression=dict(terms=[dict(number='2', unit='ma-na', evidence=[b.anchor(2, 3, 5)])]),
                     adopted=dict(numerator=dict(components={'ma-na': '2'}, dimension='mass', standard_ref=None),
                                  denominator=dict(components={'gin2': '1'}, dimension='mass', standard_ref=None),
                                  population_ref='goods'))
        value = dict(id='value', function='amount', subject_ref='silver', evidence=[self.counterpart],
                     expression=dict(terms=[dict(number='1/2', unit='gin2', evidence=[b.anchor(3, 1, 3)])]),
                     adopted=dict(components={'gin2': '1/2'}, dimension='mass', standard_ref=None))
        self.record['entries'].extend([dict(id='e1', items=[product], measurements=[price]),
                                       dict(id='e2', items=[silver], measurements=[value])])
        rel = dict(id='rel1', subject_id='e2', scope_refs=['e1'], evidence=[self.ref, self.counterpart])
        self.record['relations'].append(rel)
        lines = self.raw.decode().splitlines()
        step = dict(rate='rate', amount='value', link='rel1', claim=None, source_line=2, silver_line=3,
                    source=lines[1], silver=lines[2], grounds='Local valuation.', prior='goods', population='silver')
        step['binding'] = silver_rates.signature(self.record['document'], step, price, value, silver, rel, None,
                                                 local_index(self.record))
        self.step = step

    def test_silver_endpoint_preserves_quote_and_counterpart(self):
        old = deepcopy(self.record)
        silver_rates.repair(self.record, [self.step], self.raw)
        ix = local_index(self.record)
        self.assertEqual(ix['rate']['adopted']['population_ref'], 'silver')
        self.assertEqual(ix['value'], local_index(old)['value'])
        self.assertEqual(ix['rate']['expression'], local_index(old)['rate']['expression'])
        self.assertEqual(ix['rate']['adopted']['denominator']['components'], {'gin2': '1'})
        self.assertEqual(ix['q_silver_rate']['targets'], [dict(record_id='rate', field='/adopted/population_ref')])

    def test_changed_source_scope_or_pin_rejected_before_edit(self):
        for plan, raw in (([self.step], self.raw + b' '), ([self.step, self.step], self.raw),
                         ([dict(self.step, binding='0' * 64)], self.raw)):
            old = deepcopy(self.record)
            with self.assertRaises(ValueError):
                silver_rates.repair(self.record, plan, raw)
            self.assertEqual(self.record, old)
        self.record['relations'][0]['scope_refs'] = []
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            silver_rates.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record, old)


class BundleTests(TestCase):
    def setUp(self):
        self.raw = (b'&P999998 = Example\n'
                    b'1. 1(szar2) sa szum2 gaz 6(disz) gin2-ta\n'
                    b'2. sag szum2 gaz-bi 1(asz) 1(barig) gur\n')
        b = RecordBuilder('P999998', self.raw)
        self.record = b.record
        ref = b.anchor(2, 0, 6)
        result = b.anchor(3, 0, 6)
        sa = b.anchor(2, 1, 2)
        gin = b.anchor(2, 5, 6)
        count = dict(id='count', function='amount', subject_ref='item1', evidence=[ref],
                     expression=dict(terms=[dict(unit='atf:sa', number='3600', unit_evidence=[sa])]),
                     adopted=dict(components={'atf:sa': '3600'}, dimension=None, standard_ref=None))
        rate = dict(id='rate', function='amount', subject_ref='item1', evidence=[ref],
                    expression=dict(terms=[dict(unit='atf:gin2-ta', number='6', unit_evidence=[gin])]),
                    adopted=dict(components={'atf:gin2-ta': '6'}, dimension='mass', standard_ref=None))
        capacity = {'gur': '1', 'barig': '1'}
        total = dict(id='total', function='amount', subject_ref='item2', evidence=[result],
                     expression=dict(terms=[dict(unit='gur', number='1'), dict(unit='barig', number='1')]),
                     adopted=dict(components=capacity, dimension='capacity', standard_ref=None))
        self.record['entries'].extend([dict(id='e1', items=[dict(id='item1')], measurements=[count, rate]),
                                       dict(id='e2', items=[dict(id='item2')], measurements=[total])])
        rel = dict(id='rel1', subject_id='e2', scope_refs=['e1'], evidence=[ref, result])
        self.record['relations'].append(rel)
        hold = b.qualify([dict(record_id='count', field='/adopted/dimension')], 'unresolved', ['meaning'],
                         'Unresolved denomination.', [ref], null_reason='unresolved')
        claim = b.qualify([dict(record_id='rate', field='/function')], 'well_supported', ['meaning'],
                          'Per bundle.', [ref, result])
        basis = b.qualify([dict(record_id='count', field='/adopted')], 'well_supported', ['meaning'],
                          'The sa magnitude is written.', [ref])
        link = b.qualify([dict(record_id='rel1', field='/scope_refs')], 'well_supported', ['meaning'],
                         'The sag clause follows the local class.', [ref, result])
        lines = self.raw.decode().splitlines()
        step = dict(premises=[basis, link], count='count', rate='rate', total='total', link='rel1', claim=claim, hold=hold,
                    bundles=3600, coefficient=6, capacity=capacity, source=lines[1][3:], result=lines[2][3:],
                    grounds='The sa count and gin2-ta give the local bundle schedule.')
        ix = local_index(self.record)
        bound = ['P999998', self.record['document']['source_version'], step, count, rate, total, rel, ix[claim],
                 ix[ix[claim]['reasoning_ref']], ix[hold], ix[ix[hold]['reasoning_ref']], [ix[basis], ix[link]], ix[ref], ix[result], ix[sa], ix[gin]]
        step['binding'] = digest(encode(bound))
        self.step = step

    def test_bundle_denominator_and_unchanged_written_capacity(self):
        old = deepcopy(self.record)
        bundle_rates.repair(self.record, [self.step], self.raw)
        ix = local_index(self.record)
        self.assertEqual(ix['rate']['function'], 'rate')
        self.assertEqual(ix['rate']['adopted']['population_ref'], 'item1')
        self.assertEqual(ix['rate']['adopted']['denominator']['components'], {'atf:sa': '1'})
        self.assertEqual(ix['rate']['adopted']['numerator']['dimension'], 'capacity')
        self.assertEqual(ix['count']['adopted']['dimension'], 'count')
        self.assertEqual(ix['total'], local_index(old)['total'])
        reason = ix[ix[self.step['claim']]['reasoning_ref']]
        self.assertEqual(reason['premise_refs'], self.step['premises'])

    def test_disagreement_cannot_be_forced(self):
        ix = local_index(self.record)
        ix['total']['adopted']['components'] = {'gur': '2'}
        old = deepcopy(self.record)
        with self.assertRaisesRegex(ValueError, 'conditional comparison failed'):
            bundle_rates.repair(self.record, [dict(self.step, capacity={'gur': '2'})], self.raw)
        self.assertEqual(self.record, old)
