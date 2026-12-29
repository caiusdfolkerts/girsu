"""Source checks that need neither network access nor a private cache."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import unittest

from enrichment.acquire import yale, yale_models, yale_publications, yale_us
from enrichment.common import ROOT, read


def rows(name):
    return list(read(ROOT / 'evidence' / (name + '.jsonl.gz')))


def mock_manifest(item):
    canvas = yale.CANVAS + item.first_canvas
    service = yale.IMAGES + item.first_canvas
    body = dict(type='Image', format='image/jpeg', height=10, width=8,
                id=service + '/full/full/0/default.jpg', service=[{'@id': service}])
    annotation = dict(target=canvas, motivation='painting', body=body)
    return dict(
        id=yale.MANIFESTS + item.manifest, type='Manifest', rights=yale.CC0,
        label={'en': ['Tablet. Receipt. Ur III. Clay.']},
        homepage=[dict(id=yale.HOMEPAGE + 'YPM-BC-' + item.bc)],
        metadata=[
            dict(label={'en': ['Institution']}, value={'en': [yale.MUSEUM]}),
            dict(label={'en': ['Catalog Number']}, value={'en': ['YPM BC ' + item.bc]}),
        ],
        requiredStatement=dict(value={'en': ['Open Access']}),
        items=[dict(id=canvas, type='Canvas', width=8, height=10, items=[dict(items=[annotation])],
                    label={'en': [f'BC.{item.bc}: (photo by Test, 2021)']})],
    )


class Yale(unittest.TestCase):
    def test_require_institutional_metadata_and_image(self):
        item = next(i for i in yale.inventory() if i.count == 1 and i.caption)
        data = mock_manifest(item)
        record = yale.record(item, data)
        self.assertEqual(record['object']['museum_no'], item.caption)
        self.assertIn('Test, 2021', record['resources'][0]['credit'])
        for path, replacement in [
                (('metadata', 1, 'value', 'en', 0), 'YPM BC 999999'),
                (('items', 0, 'id'), yale.CANVAS + item.lux_object),
                (('items', 0, 'label', 'en', 0), 'BC.999999: (photo by Test, 2021)'),
                (('items', 0, 'items', 0, 'items', 0, 'body', 'width'), 9),
                (('rights',), 'unknown')]:
            with self.subTest(path=path):
                copy = deepcopy(data)
                node = copy
                for key in path[:-1]:
                    node = node[key]
                node[path[-1]] = replacement
                with self.assertRaises(ValueError):
                    yale.record(item, copy)

    def test_manifest_coverage_and_no_speculative_seal_match(self):
        items = list(yale.inventory())
        records = rows('yale')
        self.assertEqual(len(items), 352)
        self.assertEqual(len({r['url'] for r in records}), len(items))
        self.assertEqual(len({r['source_id'] for r in records}), 355)
        self.assertEqual(Counter(r['status'] for r in records), dict(confirmed=350, candidate=5, asserted=1))
        self.assertNotIn('P477993', {r['source_id'] for r in records})
        photos = {v['url']: v for r in records for v in r.get('resources', [])}
        self.assertEqual(len(photos), 405)
        self.assertTrue(all(v['rights'] == yale.CC0 and 'YPM BC' in v['credit'] for v in photos.values()))

    def test_caption_and_ink_are_distinct(self):
        photo, catalogue = [r for r in rows('yale') if r['source_id'] == 'P142081']
        self.assertEqual(photo['scope'], 'photo')
        self.assertEqual(photo['details']['ink_number'], '1490')
        self.assertEqual(photo['details']['caption_inventory'], 'YBC 1489')
        self.assertEqual(photo['identifiers'][0]['status'], 'candidate')
        self.assertEqual(catalogue['details']['ink_number'], '1489')
        self.assertEqual(catalogue['issues'][0]['value'], 'BC-016231')
        self.assertNotIn('resources', catalogue)

    def test_two_different_messenger_reversals(self):
        manifests = {r['source_id']: r for r in rows('yale')}
        publications = {r['source_id']: r for r in rows('yale_publications') if r['source'] == 'yale_messenger'}
        self.assertNotIn(531, yale_publications.COLLATIONS)
        for p, incorrect in [('P295935', 'BC-001167'), ('P295936', 'BC-001168')]:
            self.assertEqual(manifests[p]['issues'][0]['value'], incorrect)
            self.assertEqual(manifests[p]['object']['museum_no'], publications[p]['object']['museum_no'])
            self.assertEqual(publications[p]['issues'][0]['kind'], 'cdli_inventory_conflict')
        for p in ('P295828', 'P295838'):
            self.assertNotEqual(manifests[p]['object']['museum_no'], publications[p]['object']['museum_no'])
            self.assertEqual(publications[p]['object']['museum_no_status'], 'candidate')
            self.assertEqual(publications[p]['issues'][0]['kind'], 'source_inventory_conflict')

    def test_shared_marks_do_not_imply_joins(self):
        reports = {r['source_id']: r for r in rows('yale')}
        self.assertEqual(reports['P127598']['scope'], 'cast')
        self.assertEqual(reports['P127598']['status'], 'candidate')
        self.assertEqual(reports['P289489']['status'], 'confirmed')
        for a, b in [('P115793', 'P115794'), ('P114443', 'P507373'), ('P114445', 'P507371')]:
            self.assertEqual(reports[a]['url'], reports[b]['url'])
            self.assertTrue(reports[a]['issues'])
            self.assertTrue(reports[b]['issues'])

    def test_seal_figures_and_suffixes(self):
        seals = {r['source_id']: r for r in rows('yale_seals')}
        self.assertEqual(seals['P136142']['details']['entry'], '617x')
        self.assertEqual(seals['P304271']['details']['entry'], '617xx')
        self.assertEqual(seals['P457505']['status'], 'candidate')
        self.assertEqual(seals['P457878']['details']['cross_checked_carriers'], ['P274300', 'P274358'])
        for pid in ('P274300', 'P274358', 'P475717'):
            self.assertNotIn('photo', {r['kind'] for r in seals[pid]['resources']})

    def test_comparative_seals_are_separate_from_the_fribourg_object(self):
        examples = [r for r in rows('yale_seal_studies') if r['source'] == 'yale_bodo']
        self.assertEqual(len(examples), 6)
        for item in examples:
            self.assertEqual(item['scope'], 'comparison')
            self.assertNotIn('object', item)
            self.assertNotIn('resources', item)
        yale_seal, = [r for r in examples if r['source_id'] == 'P477993']
        self.assertEqual(yale_seal['issues'][0]['kind'], 'authenticity_question')
        self.assertEqual(yale_seal['issues'][0]['status'], 'asserted')

    def test_fischer_drawing_and_component_suffixes(self):
        study = {r['source_id']: r for r in rows('yale_seal_studies') if r['source'] == 'yale_zora'}
        self.assertEqual(study['P458510']['details']['listed_carrier_records'],
                         ['P101967', 'P202241', 'P202340'])
        for p in ('P101967', 'P202241'):
            self.assertEqual(study[p]['status'], 'candidate')
        self.assertEqual(study['P202340']['status'], 'confirmed')
        self.assertEqual(study['P202340']['details']['credit_inventory'], 'BM 21841,a')
        self.assertEqual(study['P202340']['resources'][0]['locator'], 'fig. 7b')
        self.assertTrue(study['P202340']['url'].endswith('#page=11'))
        self.assertNotIn('resources', study['P274416'])

    def test_morgan_and_scheil_locators(self):
        records = rows('yale_publications')
        morgan = {r['source_id']: r for r in records if r['source'] == 'yale_morgan'}
        scheil = {r['source_id']: r for r in records if r['source'] == 'yale_scheil'}
        self.assertEqual(morgan['P128384']['object']['provenience'], 'Jokha')
        self.assertEqual(morgan['P128384']['publications'][0]['year'], '1920')
        self.assertTrue(scheil['P128387']['url'].endswith('#page=178'))
        self.assertTrue(scheil['P128387']['resources'][0]['url'].endswith('#page=179'))
        self.assertEqual([r['kind'] for r in scheil['P128388']['resources']], ['typeset_cuneiform'])
        self.assertNotIn('P128389', morgan)

    def test_harvard_component_letters_and_conflicts(self):
        self.assertEqual(yale_models.dated_mark('1899.02.064b'), (1899, 2, 64, 'B'))
        self.assertIsNone(yale_models.dated_mark('1899.02.064b + 2'))
        models = {(r['source_id'], r['object']['museum_no']): r for r in rows('yale_models')}
        self.assertEqual(models['P110306', 'HMANE1899.2.121']['status'], 'candidate')
        self.assertEqual(models['P110308', 'HMANE1899.2.26']['status'], 'confirmed')
        relation, = models['P405850', 'HMANE1899.2.64B']['relations']
        self.assertEqual((relation['target'], relation['status']), ('P405852', 'candidate'))
        self.assertEqual(models['P405852', 'HMANE1899.2.64A']['status'], 'asserted')

    def test_nypl_image_and_eames_number_must_agree(self):
        row = dict(source_id='P122743', object=dict(accession_no='Eames KK24'))
        self.assertEqual(yale_us.nypl(row, 'p122743')['object']['accession_no'], 'KK-24')
        row['object']['accession_no'] = 'Eames K24'
        with self.assertRaises(ValueError):
            yale_us.nypl(row, 'p122743')

    def test_depaul_inventory_and_container_boundaries(self):
        for n, inv, box in [(1, '001.018', '005.001'), (50, '001.018', '004.001'),
                            (51, '001.019', '004.001'), (62, '001.019', '004.001'),
                            (63, '001.019', '005.001')]:
            hit = yale_us.souvay(dict(source_id='P000001', object=dict(museum_no=f'Souvay {n}')))
            self.assertEqual(hit['scope'], 'inventory_range')
            self.assertEqual(hit['details']['inventory_box_folder'], inv)
            self.assertEqual(hit['details']['tablet_box_folder'], box)


if __name__ == '__main__':
    unittest.main()
