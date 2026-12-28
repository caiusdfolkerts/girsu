from copy import deepcopy
import unittest

from maintenance import stock_panels as module
from maintenance.storage import digest


class StockRubricTests(unittest.TestCase):
    def setUp(self):
        self.raw = (b'&P204060 = Test\n1. 5(disz) u8\n2. mu-kux(DU)\n'
                    b'3. zi-ga\n4. 5(disz) gub-ba\n')
        heads = ['row', 'incoming', 'out', 'total']
        evidence = [dict(id=k, spans=[dict(line=j+2, token_start=0, token_end=n)])
                    for j, (k, n) in enumerate(zip(heads, [2, 1, 1, 2]))]
        version = dict(sha256=digest(self.raw), bytes=len(self.raw), encoding='utf-8')
        self.action = dict(id='a1', type='receipt', state='source_asserts_completed',
                           evidence=['row', 'incoming'])
        self.entry = dict(id='e1', kind='detail', action=self.action, evidence=['row'])
        self.note = dict(id='r1', premise_refs=[], evidence_refs=['incoming'], text='Earlier.')
        self.q = dict(id='q1', targets=[dict(record_id='a1', field='/state')],
                      support='well_supported', impact=['meaning'], reasoning_ref='r1')
        self.record = dict(document=dict(id='d1', source_id='P204060', source_version=version,
                                         evidence=evidence), entries=[self.entry], relations=[],
                           qualifications=[self.q], reasoning=[self.note])

    def plan(self, indirect=None):
        step = dict(mode='rubric', cue='incoming', links=[], separate=[], outlay='out', states=[['a1', 'receipt', 'incoming', indirect]],
                    refs=dict(incoming='mu-kux(DU)', out='zi-ga', total='5(disz) gub-ba'),
                    grounds='This heading labels the stock section.',
                    wording={'r1': 'Stated intake.'})
        step['binding'] = module._binding(self.record, step, {'a1': self.entry},
                                          module.local_index(self.record))
        return [step]

    def test_limit_to_the_planned_stage(self):
        q = deepcopy(self.q)
        edits = module.repair(self.record, self.plan(), self.raw)
        self.assertEqual(self.action, dict(id='a1', type='receipt', state='stated',
                                           evidence=['row', 'incoming']))
        self.assertEqual(self.q, q)
        self.assertEqual(self.note['text'], 'Stated intake.')
        self.assertEqual(edits[0]['reasoning'], ['r1'])
        self.assertEqual(self.record['qualifications'][-1]['targets'], q['targets'])

    def test_caption_must_reach_the_exact_entry(self):
        self.action['evidence'] = ['row']
        rel = dict(id='rel1', subject_id='elsewhere', type='unclassified',
                   evidence=['incoming'], native_label='mu-kux(DU)',
                   value=dict(code='unclassified', native_term='mu-kux(DU)'))
        self.record['relations'].append(rel)
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan('rel1'), self.raw)
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        rel['subject_id'] = 'e1'
        module.repair(self.record, self.plan('rel1'), self.raw)
        self.assertEqual(self.action['evidence'], ['row', 'incoming'])
        self.assertEqual(rel['subject_id'], 'e1')

    def test_reject_stale_reasoning_options_and_named_receiver(self):
        old = self.plan()
        self.note['text'] = 'Different.'
        with self.assertRaises(ValueError):
            module.repair(self.record, old, self.raw)
        self.q['alternatives'] = {'options': []}
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        del self.q['alternatives']
        self.entry['participants'] = [dict(id='l1', role='recipient', ref='name')]
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        self.assertEqual(self.action['state'], 'source_asserts_completed')

    def test_reject_separate_predicate_or_multiple_incoming_clauses(self):
        for clause in (b'5. ur-mes szu ba-ti\n', b'5. mu-kux(DU)\n'):
            raw = self.raw + clause
            self.record['document']['source_version'].update(sha256=digest(raw), bytes=len(raw))
            with self.assertRaises(ValueError):
                module.repair(self.record, self.plan(), raw)
        self.assertEqual(self.note['text'], 'Earlier.')


class IntakePanelTests(unittest.TestCase):
    def setUp(self):
        self.raw = (b'&P204073 = Test\n1. 5(disz) u8\n2. mu-kux(DU)\n'
                    b'3. szunigin 5(disz) gub-ba\n4. da-da i3-dab5\n')
        heads = ['row', 'incoming', 'total', 'close']
        evidence = [dict(id=k, spans=[dict(line=j+2, token_start=0, token_end=n)])
                    for j, (k, n) in enumerate(zip(heads, [2, 1, 3, 2]))]
        version = dict(sha256=digest(self.raw), bytes=len(self.raw), encoding='utf-8')
        self.action = dict(id='a1', type='receipt', state='source_asserts_completed',
                           evidence=['incoming'])
        self.first = dict(id='e1', kind='group', action=self.action, evidence=['row'])
        self.last = dict(id='e2', kind='detail', evidence=['close'],
                         action=dict(id='a2', type='custody', state='source_asserts_completed',
                                     evidence=['close']),
                         participants=[dict(id='l2', role='custodian', ref='name')])
        self.note = dict(id='r1', premise_refs=[], evidence_refs=['incoming'], text='Earlier.')
        self.q = dict(id='q1', targets=[dict(record_id='a1', field='/state')],
                      support='well_supported', impact=['meaning'], reasoning_ref='r1')
        self.record = dict(document=dict(id='d1', source_id='P204073', source_version=version,
                                         evidence=evidence), entries=[self.first, self.last],
                           relations=[], qualifications=[self.q], reasoning=[self.note])

    def plan(self, links=None, separate=None):
        step = dict(mode='intake', cue='incoming', states=[['a1', 'receipt', 'incoming']],
                    links=links or [], separate=separate or ['a2'],
                    refs=dict(incoming='mu-kux(DU)', total='szunigin 5(disz) gub-ba',
                              close='da-da i3-dab5'),
                    grounds='This heading labels the stock section.',
                    wording={'r1': 'Stated intake.'})
        step['states'] = [[*r, None] for r in step['states']]
        step['binding'] = module._binding(self.record, step, {'a1': self.first, 'a2': self.last},
                                          module.local_index(self.record))
        return [step]

    def test_explicit_custody_is_separate(self):
        old = deepcopy(self.last)
        edits = module.repair(self.record, self.plan(), self.raw)
        self.assertEqual(self.action, dict(id='a1', type='receipt', state='stated',
                                           evidence=['incoming']))
        self.assertEqual(self.last, old)
        self.assertEqual(self.note['text'], 'Stated intake.')
        self.assertEqual(edits[0]['reasoning'], ['r1'])
        self.assertEqual(self.record['qualifications'][-1]['targets'], self.q['targets'])

    def test_cannot_demote_an_action_with_an_explicit_predicate(self):
        self.action['evidence'].append('close')
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        self.action['evidence'] = ['row']
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)

    def test_overlapping_evidence_or_stale_controls(self):
        before = self.plan()
        self.last['participants'][0]['role'] = 'recipient'
        with self.assertRaises(ValueError):
            module.repair(self.record, before, self.raw)
        self.last['action']['evidence'].append('incoming')
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(separate=['a1']), self.raw)
        self.assertEqual(self.action['state'], 'source_asserts_completed')

    def test_reject_contested_stage_or_local_recipient(self):
        self.q['alternatives'] = {'options': []}
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        del self.q['alternatives']
        self.first['participants'] = [dict(id='l1', role='recipient', ref='name')]
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(links=['l1']), self.raw)
        self.assertEqual(self.first['participants'][0]['role'], 'recipient')


class StockPhaseTests(unittest.TestCase):
    def setUp(self):
        self.raw = (b'&P102237 = Test\n1. mu-kux(DU)\n2. 4(disz) udu-nita2\n'
                    b'3. zi-ga\n4. szunigin 4(disz) zi-ga\n5. kuruszda i3-dab5\n')
        heads = ['incoming', 'row', 'issue', 'total', 'close']
        evidence = [dict(id=k, spans=[dict(line=j+2, token_start=0, token_end=n)])
                    for j, (k, n) in enumerate(zip(heads, [1, 2, 1, 3, 2]))]
        version = dict(sha256=digest(self.raw), bytes=len(self.raw), encoding='utf-8')
        self.incoming = dict(id='a1', type='other', state='source_asserts_completed',
                             evidence=['incoming'], native_label='mu-kux(DU)')
        self.detail = dict(id='a2', type='issue', state='source_asserts_completed',
                           evidence=['issue'])
        self.recap = dict(id='a3', type='issue', state='source_asserts_completed',
                          evidence=['total'])
        self.taking = dict(id='a4', type='receipt', state='source_asserts_completed',
                           evidence=['close'])
        self.entries = [dict(id='e1', kind='group', action=self.incoming, evidence=['incoming']),
                        dict(id='e2', kind='detail', action=self.detail, evidence=['row']),
                        dict(id='e3', kind='total', action=self.recap, evidence=['total']),
                        dict(id='e4', kind='detail', action=self.taking, evidence=['close'],
                             participants=[dict(id='l2', role='recipient', ref='name')])]
        self.note = dict(id='r1', premise_refs=[], evidence_refs=['incoming'], text='Earlier.')
        self.q = dict(id='q1', targets=[dict(record_id='a1', field='/state')],
                      support='well_supported', impact=['meaning'], reasoning_ref='r1')
        self.record = dict(document=dict(id='d1', source_id='P102237', source_version=version,
                                         evidence=evidence), entries=self.entries,
                           relations=[], qualifications=[self.q], reasoning=[self.note])

    def plan(self):
        step = dict(mode='phase', links=[], cue='incoming', states=[['a1', 'other', 'incoming'], ['a2', 'issue', 'issue'],
                                            ['a3', 'issue', 'total']], separate=['a4'],
                    refs=dict(incoming='mu-kux(DU)', issue='zi-ga', total='szunigin 4(disz) zi-ga',
                              close='kuruszda i3-dab5'),
                    grounds='This heading labels the stock section.',
                    wording={'r1': 'Stated intake.'})
        hosts = {e['action']['id']: e for e in self.entries}
        step['states'] = [[*r, None] for r in step['states']]
        step['binding'] = module._binding(self.record, step, hosts, module.local_index(self.record))
        return [step]

    def test_preserve_native_type_and_independent_taking(self):
        previous = deepcopy(self.entries)
        edits = module.repair(self.record, self.plan(), self.raw)
        self.assertEqual(len(edits), 3)
        for e in previous[:3]:
            e['action']['state'] = 'stated'
        self.assertEqual(self.entries, previous)
        self.assertEqual(self.note['text'], 'Stated intake.')
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)

    def test_changed_type_or_cue_is_rejected(self):
        self.detail['type'] = 'receipt'
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        self.detail['type'] = 'issue'
        self.incoming['native_label'] = 'other'
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        self.assertEqual(self.note['text'], 'Earlier.')

    def test_changed_direction_or_independent_predicate_is_rejected(self):
        old = self.plan()
        self.entries[1]['participants'] = [dict(id='l1', role='recipient', ref='name')]
        with self.assertRaises(ValueError):
            module.repair(self.record, old, self.raw)
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        del self.entries[1]['participants']
        self.detail['evidence'].append('close')
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        self.assertEqual(self.incoming['state'], 'source_asserts_completed')

    def test_reject_stale_note_or_competing_assignment(self):
        old = self.plan()
        self.note['text'] = 'Updated.'
        with self.assertRaises(ValueError):
            module.repair(self.record, old, self.raw)
        self.q['alternatives'] = {'options': []}
        with self.assertRaises(ValueError):
            module.repair(self.record, self.plan(), self.raw)
        self.assertEqual(self.note['text'], 'Updated.')
