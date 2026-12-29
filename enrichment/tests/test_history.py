"""Offline checks for the historical catalogue and ATF evidence."""

import csv
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from enrichment.acquire import history as h
from enrichment.acquire import history_atf as atf
from enrichment.acquire.history_fields import citation_fields
from enrichment.acquire.history_io import Source, open_source
from enrichment.common import ROOT, read


def catalogue(wanted, *records):
    headers = sorted(set(h.REFERENCES) | {'id', 'id_text', 'museum_no', 'object_type',
                     'subgenre', 'seal_id', 'composite_id', 'genre'} |
                     {key for row in records for key in row})
    data = StringIO()
    writer = csv.DictWriter(data, headers)
    writer.writeheader()
    writer.writerows(records)
    data.seek(0)
    return h.Catalogue(data, set(wanted))


class History(unittest.TestCase):
    def test_pinned_input(self):
        data = b'catalogue data\n'
        src = Source('test.csv', len(data), sha256(data).hexdigest())
        with TemporaryDirectory() as folder:
            for ending in ('', '.gz', '.bz2'):
                path = Path(folder) / ('table.csv' + ending)
                with patch('enrichment.acquire.history_io.urlopen', return_value=BytesIO(data)):
                    src.obtain(path, fetch=True)
                with open_source(src.obtain(path)) as f:
                    self.assertEqual(f.read(), data)
        for invalid in (b'too short', data + b'!', b'X' * len(data)):
            with self.assertRaises(ValueError):
                src.check(BytesIO(invalid))

    def test_csv_id_and_duplicate_guard(self):
        record = dict(id='17851', id_text='109033', museum_no='AO 27506', designation='DAS 311',
                      primary_publication='DAS 311', publication_date='1985', author='Lafont, Bertrand',
                      lineart_up='150ppi 20160630', external_id='bdtns:028614')
        cat = catalogue(['P017851', 'P109033'], record)
        self.assertEqual(list(cat.rows), ['P109033'])
        row = h.prepare('P109033', cat, {})
        self.assertEqual(row['details']['id'], '17851')
        self.assertEqual(row['publications'][0]['reference'], '311')
        self.assertEqual(row['identifiers'][0]['value'], '028614')
        self.assertEqual(row['details']['image_uploads'][0]['ppi'], 150)
        self.assertNotIn('resources', row)
        with self.assertRaisesRegex(ValueError, 'Duplicate CSV id_text'):
            catalogue(['P109033'], record, record)

    def test_explicit_and_unidentified_seals(self):
        cat = catalogue(['P111111'],
            dict(id='1', id_text='111111', seal_id='S003076a, Sx, S004883 ?', composite_id='needed'),
            dict(id='2', id_text='222222', object_type='seal (not impression)', seal_id='S003076a'))
        row = h.prepare('P111111', cat, {})
        self.assertEqual([(edge['symbol'], edge['target'], edge['status']) for edge in row['relations']],
            [('S003076a', 'P222222', 'asserted'), ('S004883', 'S004883', 'unresolved')])
        self.assertNotIn('identifiers', row)
        self.assertIn('Sx', row['details']['markers']['seal_id'])

    def test_incoming_join_and_self_lead(self):
        cat = catalogue(['P111111'],
            dict(id='1', id_text='111111', join_information='P111111 lead, single entry'),
            dict(id='2', id_text='222222', join_information='P111111 lead, single entry',
                 genre='fake (modern)'))
        row = h.prepare('P111111', cat, {})
        self.assertEqual(row['details']['join_role'], 'lead')
        edge, = row['relations']
        self.assertEqual((edge['target'], edge['status']), ('P222222', 'unresolved'))
        self.assertFalse(edge['identity_merge'])

    def test_exact_compound_locators_and_history(self):
        note = 'Lafont & Yildiz, TCTI 1, 00620; photo obv. TCTI 1, p. 283'
        first, second = citation_fields(note)['locators']
        self.assertEqual(first['reference'], '00620')
        self.assertEqual(second['reference'], 'p. 283')
        self.assertEqual(second['illustration'], 'photo')
        self.assertEqual(note[second['start']:second['end']].strip(), 'photo obv. TCTI 1, p. 283')
        ref = citation_fields('Figulla, H. H., CBT 1 (1961) BM 012399 (catalogue)')
        self.assertEqual((ref['year'], ref['reference']), ('1961', 'BM 012399 (catalogue)'))
        self.assertEqual(citation_fields('CatBM 2'), {})
        cat = catalogue(['P111111'], dict(id='1', id_text='111111',
            acquisition_history='was: Amherst 052', citation=note, publication_date='2012ff.',
            primary_publication='CDLI Seals 014182 (composite)'))
        row = h.prepare('P111111', cat, {})
        self.assertEqual(row['identifiers'][0]['scheme'], 'historical_inventory')
        self.assertEqual(row['identifiers'][0]['value'], 'Amherst 052')
        self.assertEqual(row['publications'][1]['designation'], note)
        self.assertEqual(row['publications'][0]['year'], '2012ff.')

    def test_raw_external_identifier_conflicts_and_padding(self):
        cat = catalogue(['P111111'], dict(id='1', id_text='111111', external_id='bdtns:000305'))
        row = h.prepare('P111111', cat, {'bdtns': ['305']})
        self.assertEqual(row['identifiers'][0]['value'], '000305')
        self.assertEqual(row['identifiers'][0]['status'], 'asserted')
        row = h.prepare('P111111', cat, {'bdtns': ['3051']})
        self.assertEqual(row['identifiers'][0]['status'], 'candidate')
        self.assertEqual(row['issues'][0]['kind'], 'history_identifier_conflict')

    def test_conflicting_atf_inventory_and_translation_marker(self):
        data = b'&P111111 = BM 026230\n1. example\n#tr.en: test\n'
        observation = atf.profile('P111111', 0, 1, data)
        row = dict(museum_no='BM 026203', designation='BM 026203', translation_source='no translation')
        issues = []
        item, resources = atf.resources('P111111', row, observation, {}, issues)
        self.assertEqual(item['status'], 'candidate')
        self.assertEqual(len(resources), 2)
        self.assertTrue(all(x['status'] == 'candidate' for x in resources))
        self.assertEqual({i['kind'] for i in issues},
                         {'history_atf_inventory_conflict', 'history_translation_marker_conflict'})

    def test_markers_are_not_claims(self):
        record = dict(id='7', id_text='111111', primary_publication='unpublished assigned',
                      author='Someone', publication_date='nd', atf_source='partial atf',
                      acquisition_history='check', translation_source='no translation (witness)',
                      publication_history='remove: published in Nisaba 33', height='?',
                      accession_no='1901-10-12, nn', museum_no='Ist L — ?', seal_id='Sx',
                      published_collation='Maeda: "not able to check"', designation='Missing designation')
        row = h.prepare('P111111', catalogue(['P111111'], record), {})
        for key in ('object', 'designation', 'relations', 'identifiers', 'resources', 'publications'):
            self.assertNotIn(key, row)
        self.assertEqual(row['details']['publication_state']['assigned_to'], 'Someone')
        self.assertNotIn('credits', row['details'])
        self.assertEqual(row['details']['markers']['atf_source'], 'partial atf')
        self.assertIn('publication_history', row['details']['publication_notes'])

    def test_atf_boundaries_and_numbered_content(self):
        before = b'&P1111112 = longer number\n1. example\n'
        member = '&P111111= title\r\n#atf: lang sux\r\n1. label\r\n#tr.en: test\r\n\r\n'.encode()
        after = b'&P222222 = title\n$ (not given)'
        base = {'P111111': {}, 'P222222': {}}
        found, issues = atf.observations(BytesIO(before + member + after), base)
        self.assertFalse(issues)
        obs = found['P111111']
        self.assertEqual(obs['byte_offset'], len(before))
        self.assertEqual(obs['byte_length'], len(member))
        self.assertEqual((obs['line_first'], obs['line_last']), (3, 7))
        self.assertEqual(obs['sha256'], sha256(member).hexdigest())
        self.assertEqual(obs['translations'], {'en': 1})
        self.assertEqual(found['P222222']['numbered_lines'], 0)
        self.assertEqual(found['P222222']['status_notes'], ['$ (not given)'])
        self.assertEqual(atf.resources('P222222', {}, found['P222222'], {}, [])[1], [])

    def test_release_regressions(self):
        ids = {'P109033', 'P100876', 'P108388', 'P114364', 'P116233', 'P209424', 'P315520',
               'P406443', 'P406463'}
        subset = {r['source_id']: r for r in read(ROOT/'evidence'/'history.jsonl.gz')
                  if r['source_id'] in ids}
        self.assertEqual(set(subset), ids)
        example = subset['P109033']
        self.assertEqual(example['details']['id_text'], '109033')
        self.assertEqual(example['details']['credits']['atf_source'], 'cdlistaff')
        self.assertEqual(example['identifiers'][0]['value'], '21198/zz001r6jbd')
        self.assertEqual(example['identifiers'][0]['resolver_status'], 'unverified')
        self.assertEqual(subset['P108388']['details']['join_role'], 'lead')
        self.assertEqual(subset['P114364']['basis'], 'CDLI ATF header')
        self.assertNotIn('csv_record', subset['P114364']['details'])
        self.assertFalse(any(x['type'] == 'publication_history' for x in subset['P116233']['publications']))
        self.assertIn('history_identifier_conflict', {x['kind'] for x in subset['P100876']['issues']})
        self.assertIn('history_target_absent', {x['kind'] for x in subset['P315520']['issues']})
        self.assertEqual({x['target'] for x in subset['P209424']['relations']
                          if x['kind'] == 'incoming_join_reference'}, {'P481118', 'P481119'})
        # The old heading gives the first ID. Its item designation and all
        # 24 numbered lines occur at the second, distinct inventory.
        self.assertNotIn('resources', subset['P406443'])
        self.assertEqual(subset['P406443']['details']['atf']['status'], 'unresolved')
        for pid in ('P406443', 'P406463'):
            issue, = [x for x in subset[pid]['issues'] if x['kind'] == 'history_numbered_lines_other_id']
            self.assertEqual((issue['historical_header'], issue['base_id']), ('P406443', 'P406463'))
            self.assertEqual(issue['historical_label'], issue['base_label'])
            self.assertFalse(issue['identity_merge'])


if __name__ == '__main__':
    unittest.main()
