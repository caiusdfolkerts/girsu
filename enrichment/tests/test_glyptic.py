"""Regression cases for seal references and independent source observations."""
from collections import Counter
import unittest

from enrichment.acquire import glyptic, glyptic_flags
from enrichment.common import CONFIDENCE, ROOT, read


def evidence(name):
    records = list(read(ROOT / 'evidence' / (name + '.jsonl.gz')))
    if [r['source_id'] for r in records] != sorted(r['source_id'] for r in records):
        raise AssertionError(f'Unsorted evidence in {name}')
    return records


class Studies(unittest.TestCase):
    def test_source_rows(self):
        for suffix, count in (('', 25), ('_marks', 26), ('_legal', 6), ('_envelopes', 22),
                              ('_loans', 83), ('_material', 21)):
            source = 'glyptic' + suffix
            records = evidence(source)
            self.assertEqual(len(records), count)
            for record in records:
                self.assertEqual(record['source'], source)
                self.assertIn(record['status'], CONFIDENCE)
                for publication in record['publications']:
                    self.assertTrue(publication['reference'])
                for resource in record.get('resources', ()):
                    self.assertTrue(resource['locator'] and resource['credit'] and resource['rights'])
                for relation in record.get('relations', ()):
                    self.assertFalse(relation['identity_merge'])
                    self.assertNotEqual(relation['target'], 'P533185')
                    self.assertNotEqual(relation.get('symbol'), 'S999999')

    def test_burgul_list_includes_uncertain_provenance(self):
        sales = {r['details']['bdtns']: r for r in evidence('glyptic')
                 if r['publications'][0]['key'] == 'nabu:2026:104'}
        self.assertEqual(set(sales), {'031635', '209283'})
        for number, (pid, place) in {'031635': ('P129981', 'Girsu'),
                                     '209283': ('P423472', 'Uncertain provenance')}.items():
            row = sales[number]
            self.assertEqual(row['source_id'], pid)
            self.assertEqual(row['publications'][0]['reference'], 'p. 180, no. 104, Sale Documents, ' + place)
            self.assertEqual(row['details']['classification_status'], 'candidate')
            self.assertFalse(row.get('relations'))

    def test_physical_match_and_rejection(self):
        rows = {r['source_id']: r for r in evidence('glyptic')}
        match = rows['P492207']['relations'][0]
        self.assertEqual((match['target'], match['kind']), ('P474625', 'physical_seal_match'))
        self.assertFalse(match['target_in_corpus'])
        for pid in ('P108776', 'P109373'):
            rejection = rows[pid]['relations'][0]
            self.assertEqual((rejection['target'], rejection['kind']), ('P473152', 'rejected_seal_match'))
        self.assertEqual(rows['P131349']['details']['dating_status'], 'candidate')
        self.assertEqual(rows['P525003']['details']['date_as_published'], 'Šulgi 27, month XII')
        self.assertEqual(rows['P525001']['details']['scan_report']['status'], 'candidate')

    def test_carrier_and_composite(self):
        rows = {r['source_id']: r for r in evidence('glyptic_envelopes')}
        self.assertEqual(rows['P458550']['details']['described_impression'], 'P512843')
        photo, = (r for r in rows['P512843']['resources'] if r['kind'] == 'photo')
        self.assertEqual(photo['locator'], 'p. 101')
        self.assertEqual(rows['P205333']['status'], 'candidate')
        self.assertEqual(rows['P114426']['issues'][0]['kind'], 'seal_scope_disagreement')
        self.assertNotIn('relations', rows['P114426'])

    def test_component_measurements(self):
        rows = {r['source_id']: r for r in evidence('glyptic_material')}
        samples = rows['P603078']['details']['samples']
        self.assertEqual([(s['component'], s['sum_clay_wt_percent']) for s in samples],
                         [('tablet', '46.3'), ('envelope', '47.6')])
        self.assertEqual(rows['P603087']['details']['provenience_status'], 'candidate')
        self.assertEqual(rows['P129807']['resources'][1]['status'], 'candidate')

    def test_editions(self):
        marks = {r['source_id']: r for r in evidence('glyptic_marks')}
        self.assertEqual(len(marks['P211386']['details']['compared_carriers']), 9)
        self.assertEqual(marks['P203973']['status'], 'candidate')
        legal = sorted(evidence('glyptic_legal'), key=lambda r: r['details']['edition_number'])
        self.assertEqual([r['details']['copy_page'] for r in legal], ['182', '182', '183', '183', '184', '184'])

    def test_loan_dates_and_labels(self):
        rows = {r['source_id']: r for r in evidence('glyptic_loans')}
        self.assertEqual(Counter(r['details'].get('legend_label') for r in rows.values()),
                         {None: 40, 'named': 38, 'illegible': 4, 'royal': 1})
        self.assertEqual(rows['P116595']['details']['barley_as_printed'], '3.3.4 5 sila₃')
        self.assertEqual(rows['P116595']['details']['date_as_published'], 'AS 1 v–vi')
        self.assertEqual(rows['P116571']['details']['date_comparison'], 'month_disagreement')
        self.assertEqual(rows['P131425']['details']['date_comparison'], 'year_disagreement')
        self.assertEqual(rows['P320170']['details']['date_comparison'], 'year_only')
        self.assertEqual(rows['P131434']['relations'][0]['kind'], 'reported_common_sealer')
        self.assertEqual(rows['P202317']['relations'][0]['kind'], 'loan_comparison')

    def test_placeholder_is_never_an_impression_target(self):
        with self.assertRaises(ValueError):
            glyptic.impression(dict(source_id='P123456', relations=[
                dict(kind='impression_of', symbol='S999999', target='P533185')]),
                'S999999', 'P533185')


class Flags(unittest.TestCase):
    def check(self, code, status='confirmed', **extra):
        row = dict(url='https://example.org/P123456', details=dict(snapshot='test', **extra))
        return glyptic_flags.audit('P123456', row, {}, {}, {}, {}, [dict(url='x', status=status, code=code)])

    def test_missing_and_uncertain_counts(self):
        for code in ('S', 'S (?)', 'S (2?)'):
            details = self.check(code)['details']
            self.assertNotIn('positive_counts', details)
            self.assertNotIn('registered_seal_sections', details)
            self.assertNotIn('oracc_seal_sections', details)
        self.assertIsNone(self.check('N'))
        self.assertEqual(self.check('S (3)')['details']['positive_counts'], {'bdtns_parenthesis': 3})
        weak = self.check('S (3)', 'candidate')
        self.assertEqual(weak['status'], 'candidate')
        self.assertNotIn('positive_counts', weak['details'])

    def test_placeholder_counter(self):
        result = self.check('S', unidentified_seal_links=[42],
                            seal_placeholder={'artifact': 'P533185', 'seal_no': 'S999999'})
        self.assertEqual(result['details']['positive_counts'], {'cdli_links': 1})
        self.assertNotIn('relations', result)
        with self.assertRaises(ValueError):
            self.check('S', unidentified_seal_links=[42])

    def test_original_examples(self):
        rows = {r['source_id']: r for r in evidence('glyptic_flags')}
        mixed = rows['P112980']['details']
        self.assertEqual(mixed['positive_counts']['cdli_links'], 5)
        self.assertEqual(mixed['unidentified_link_ids'], [43434])
        self.assertEqual(mixed['registered_sections_with_forms'], 4)
        self.assertEqual(rows['P108802']['details']['registered_sections_with_forms'], 3)
        self.assertEqual(rows['P108802']['details']['oracc_sections_with_words'], 3)
        self.assertEqual(rows['P131537']['details']['bdtns'][0]['code'], 'N')
        self.assertEqual(rows['P100163']['details']['comparison'], 'equal_counts')


if __name__ == '__main__':
    unittest.main()
