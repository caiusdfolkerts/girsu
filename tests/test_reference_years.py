import unittest

from maintenance import reference_years
from maintenance.storage import digest


class ReferenceYearTests(unittest.TestCase):
    def setUp(self):
        posting = '1(disz) gu4 su-su nu-su im-ma'
        wording = 'su-su nu-su im-ma'
        self.raw = ('&P377968 = Test\n1. ' + posting + '\n').encode()
        evidence = [dict(id=k, spans=[dict(line=2, token_start=a, token_end=5)])
                    for k, a in [('row', 0), ('clause', 2)]]
        version = dict(sha256=digest(self.raw), bytes=len(self.raw), encoding='utf-8')
        self.entry = dict(id='posting', kind='detail', evidence=['row'])
        self.rel = dict(id='rel1', subject_id='posting', type='unclassified',
                        evidence=['clause'], scope_refs=['posting'], native_label=wording,
                        value=dict(code='unclassified', native_term=wording))
        self.q = dict(id='q1', support='well_supported', impact=['meaning'],
                      targets=[dict(record_id='rel1', field='/scope_refs')], reasoning_ref='r1')
        note = dict(id='r1', premise_refs=[], evidence_refs=['row'], text='Prior-year nonreturn.')
        self.record = dict(document=dict(id='d1', source_id='P377968', source_version=version,
                                         evidence=evidence, dates=[]), entries=[self.entry],
                           relations=[self.rel], qualifications=[self.q], reasoning=[note])
        self.plan = [dict(entry='posting', line=2, basis='q1', relation='rel1', text=note['text'],
                          posting=posting, wording=wording)]

    def apply(self):
        return reference_years.repair(self.record, self.plan, self.raw)

    def test_only_one_reference_and_no_calendar(self):
        change, = self.apply()
        self.assertEqual(self.record['document']['dates'], [
            dict(id=change['date'], kind='relative', base_ref=None, relation='before',
                 offset=dict(unit='year', value='1'), evidence=['clause'])])
        self.assertEqual(self.entry['dates'], [
            dict(id=change['link'], evidence=['clause'], role='reference_date', ref=change['date'])])
        self.assertEqual(self.record['reasoning'][-1]['premise_refs'], ['q1'])
        self.assertEqual(self.record['qualifications'][-1]['null_reason'], 'not_written')
        with self.assertRaises(ValueError):
            self.apply()

    def test_wrong_row_or_changed_source(self):
        for k, replacement in [('line', 3), ('posting', 'su-su nu-su im-ma'),
                               ('wording', 'nu-su im-ma')]:
            with self.subTest(field=k), self.assertRaises(ValueError):
                reference_years.repair(self.record, [dict(self.plan[0], **{k: replacement})], self.raw)
        with self.assertRaises(ValueError):
            reference_years.repair(self.record, self.plan, self.raw + b'2. zi-ga\n')
        self.assertNotIn('dates', self.entry)

    def test_changed_scope_and_contested_assessment(self):
        self.rel['scope_refs'].append('other')
        with self.assertRaises(ValueError):
            self.apply()
        self.rel['scope_refs'].pop()
        self.record['qualifications'].append(dict(self.q, id='hold', support='ambiguous'))
        with self.assertRaises(ValueError):
            self.apply()
        self.record['qualifications'].pop()
        self.record['reasoning'][0]['text'] = 'Unreturned.'
        with self.assertRaises(ValueError):
            self.apply()
        self.assertNotIn('dates', self.entry)
