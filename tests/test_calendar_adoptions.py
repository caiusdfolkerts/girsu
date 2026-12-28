from copy import deepcopy
import unittest
from unittest.mock import patch

from maintenance import calendar_adoptions as module
from maintenance.storage import digest


def version(raw):
    return dict(bytes=len(raw), sha256=digest(raw), encoding='utf-8')


class CalendarAdoptionTests(unittest.TestCase):
    def setUp(self):
        self.raw = b'&P000001 = Test\n1. iti sze-il2-[la]\n'
        self.peer = b'&P000002 = Parallel\n1. iti sze-il2-la\n'
        self.span = dict(line=2, token_start=0, token_end=2)
        self.date = dict(id='dt', kind='calendar', evidence=['e'], month_name='sze-il2-la')
        self.link = dict(id='ln', ref='dt', role='reference_date', evidence=['e'])
        self.target = dict(record_id='dt', field='/month_name')
        self.mark = dict(evidence_ref='e', condition='restored')
        self.q = dict(id='q3', reasoning_ref='reason3', support='ambiguous', impact=['meaning'],
                      targets=[self.target], reading_marks=[self.mark])
        self.note = dict(id='reason3', evidence_refs=['e'], premise_refs=[], text='Supplied month.')
        self.record = dict(document=dict(id='d', source_id='P000001', source_version=version(self.raw),
                                         evidence=[dict(id='e', spans=[self.span])], dates=[self.date]),
                           entries=[dict(id='entry1', dates=[self.link])], qualifications=[self.q],
                           reasoning=[self.note])
        self.peer_row = ['P000002', version(self.peer), [self.span], 'iti sze-il2-la']
        mapped = {('P000002', digest(self.peer)): self.peer}
        witness = patch.object(module, '_sources', return_value=mapped)
        witness.start()
        self.addCleanup(witness.stop)

    def plan(self):
        step = dict(claim='q3', targets=[['dt', '/month_name', 'sze-il2-la']],
                    text='The complete parallel supports the supplied la.',
                    refs=[['e', 'iti sze-il2-[la]']], witnesses=[self.peer_row])
        step['binding'] = module._binding(module.local_index(self.record), step)
        return step

    def apply(self, *steps):
        return module.repair(self.record, steps, self.raw)

    def test_support_does_not_change_date_or_attachment(self):
        old = deepcopy(self.record)
        self.apply(self.plan())
        self.assertEqual(self.record['entries'], old['entries'])
        self.assertEqual(self.record['document']['dates'], old['document']['dates'])
        self.assertEqual(self.q['support'], 'well_supported')
        self.assertEqual(self.q['reading_marks'], [self.mark])
        source, = self.record['supporting_sources']
        self.assertEqual(source['source_version'], version(self.peer))
        cited, = source['evidence']
        self.assertEqual(cited['spans'], [self.span])
        self.assertEqual(self.note['supporting_evidence_refs'], [cited['id']])

    def test_keep_separate_comparisons_and_reject_duplicate_sources(self):
        peer = dict(id='w0', source_id='P000002', source_version=version(self.peer), evidence=[])
        self.record['supporting_sources'] = [peer]
        with self.assertRaises(ValueError):
            self.apply(self.plan())
        peer['source_id'] = 'P000003'
        before = deepcopy(peer)
        self.apply(self.plan())
        preserved, added = self.record['supporting_sources']
        self.assertEqual(preserved, before)
        self.assertEqual(added['source_id'], 'P000002')

    def test_only_the_date_portion_is_split(self):
        role = dict(record_id='ln', field='/role')
        self.q['targets'].append(role)
        self.apply(dict(self.plan(), move=['e']))
        self.assertEqual(self.q['targets'], [role])
        self.assertEqual(self.q['support'], 'ambiguous')
        self.assertNotIn('reading_marks', self.q)
        second = self.record['qualifications'][-1]
        self.assertEqual(second['targets'], [self.target])
        self.assertEqual(second['reading_marks'], [self.mark])
        self.assertIn('calendar', second['id'])

    def test_refuse_competing_claim_changed_field_and_elsewhere_dependency(self):
        pinned = self.plan()
        with self.assertRaises(ValueError):
            self.apply(pinned, pinned)
        self.date['month_name'] = 'another'
        with self.assertRaises(ValueError):
            self.apply(pinned)
        self.date['month_name'] = 'sze-il2-la'
        self.note['text'] = 'A different reading.'
        with self.assertRaises(ValueError):
            self.apply(pinned)
        self.q['alternatives'] = {'options': []}
        with self.assertRaises(ValueError):
            self.apply(self.plan())
        del self.q['alternatives']
        self.record['reasoning'].append(dict(id='reason4', premise_refs=['q3']))
        with self.assertRaises(ValueError):
            self.apply(self.plan())
        self.assertEqual(self.q['support'], 'ambiguous')

    def test_refuse_wrong_comparison_and_wrong_local_literal(self):
        before = deepcopy(self.record)
        self.peer_row[-1] = 'iti sze-il2-la-ta'
        with self.assertRaises(ValueError):
            self.apply(self.plan())
        self.peer_row[-1] = 'iti sze-il2-la'
        with self.assertRaises(ValueError):
            self.apply(dict(self.plan(), refs=[['e', 'iti sze-il2-la']]))
        self.assertEqual(self.record, before)
