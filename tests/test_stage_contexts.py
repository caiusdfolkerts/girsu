from copy import deepcopy
from unittest import TestCase

from maintenance import stage_contexts
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class StageContextTests(TestCase):
    def setUp(self):
        lines = ['1(disz) gu4 apin', 'a-sza3 1(iku) GAN2', 'u4 1(u) 5(disz)-sze3',
                 'a-sza3 1(bur3) GAN2', '2(disz) sza3-gu4 u4 1(u) 5(disz)-sze3',
                 'iti mu-szu-du7', '1(disz) engar', 'u4 3(u)-sze3',
                 'a2-bi 1(u) gurusz u4 1(disz)-sze3', 'ab-ba', 'u3 du-du engar']
        self.raw = ('&P123456 = test\n#atf: lang sux\n@tablet\n@obverse\n'
                    + ''.join(f'{i}. {source_line}\n' for i, source_line in enumerate(lines, 1))).encode()
        b = RecordBuilder('P123456', self.raw, document_type='account')
        b.coverage('complete')
        self.r = r = b.record
        self.refs = refs = [b.anchor(i, 0, len(source_line.split())) for i, source_line in enumerate(lines, 5)]

        def entry(key, line, function=None):
            e = dict(id=key, evidence=[refs[line - 1]], kind='detail', part_id='part1')
            if function:
                e["measurements"] = [dict(id="m" + key, function=function)]
            if key == 'e5':
                e["dates"] = [dict(id='link', role='reference_date', evidence=[refs[5]], ref='date')]
            r['entries'].append(e)

        for i in range(1, 12):
            entry(f'e{i}', i, 'relative_work' if i == 9 else None)
        for i in (3, 5, 8, 9):
            entry(f'd{i}', i, 'duration')
        r['relations'].append(dict(id='peer', type='unclassified', subject_id='e10',
                                   native_label='ab-ba', evidence=refs[9:], scope_refs=['e2', 'e4']))
        self.plan = []
        for n, mode, old, new in [
                (3, 'plough', 'e1 e2 e4 e5 d3', 'e1 e2 e4 d3'),
                (5, 'rotation', 'e5 e7 d3 d5', 'e5 d5'),
                (8, 'period', 'e4 e9 d8', 'e7 d8 e9'),
                (9, 'basis', 'e7 d8 e9 d9', 'e9 d9'),
                (11, 'coordinated', 'e1 e2', 'e2 e4')]:
            key = f'r{n}'
            r['relations'].append(dict(id=key, subject_id=f'e{n}', evidence=[refs[n - 1]],
                                       type='unclassified', native_label=lines[n - 1], scope_refs=old.split()))
            q = b.qualify([dict(record_id=key, field='/scope_refs')], 'well_supported',
                          ['meaning'], 'Earlier scope.', [refs[n - 1]])
            step = dict(mode=mode, rel=key, claim=q, scope=new.split(), refs=refs,
                        text='Local scope.')
            if mode == 'coordinated':
                step.update(peer='peer')
            self.plan.append(step)
        self.pin()

    def pin(self):
        for step in self.plan:
            step['pin'] = stage_contexts.binding(local_index(self.r), step)

    def rejected(self):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            stage_contexts.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r, before)

    def test_scopes_and_preservation(self):
        before = deepcopy(self.r)
        events = stage_contexts.repair(self.r, self.plan, self.raw)
        ix = local_index(self.r)
        for each in self.plan:
            self.assertEqual(ix[each['rel']]['scope_refs'], each['scope'])
        for key in ('entries', 'qualifications', 'document'):
            self.assertEqual(self.r[key], before[key])
        self.assertEqual(len(events), 5)
        self.rejected()

    def test_changed_decision(self):
        self.plan[1]['text'] += ' Changed.'
        self.rejected()

    def test_foreign_duration(self):
        self.plan[1]['scope'] = ['e5', 'd3']
        self.pin()
        self.rejected()

    def test_duplicate(self):
        self.plan.append(self.plan[0])
        self.rejected()

    def test_disagreeing_peer_rejects_all(self):
        local_index(self.r)['peer']['scope_refs'] = ['e1', 'e2']
        self.pin()
        self.rejected()

    def test_wrong_witness(self):
        self.raw += b'\n'
        self.rejected()

    def test_missing_month(self):
        del local_index(self.r)['e5']['dates']
        self.pin()
        self.rejected()
