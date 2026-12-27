"""Geographical references are exact, reviewed matches at headword level."""

import csv
import io
import json
import os
import unittest
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from lexical.oracc import OraccArchive
from names.geography import PLACES, RLA, lookup, references
from names.query import Index


class GeographyTests(unittest.TestCase):
    def test_sumerian_networks_examples(self):
        # Drehem examples in Sumerian Networks VI, independently checked here.
        for cf, place in [
            ('Umma', 44626252),
            ('Isin', 912868),
            ('Anšan', 922729),
            ('Zabalam', 921099766),
            ('Eridug', 912845),
        ]:
            with self.subTest(cf=cf):
                self.assertEqual(
                    lookup('SN', cf, '1')['pleiades'], f'https://pleiades.stoa.org/places/{place}'
                )

    def test_scope_and_homonyms(self):
        self.assertEqual(
            lookup('SN', 'Ŋirsu', '1'),
            {
                'label': 'Girsu',
                'pleiades': 'https://pleiades.stoa.org/places/912855',
                'oracc_geonames': 'Girsu[1]SN',
                'cigs': 'GIR',
            },
        )
        for key in [
            ('SN', 'Ŋirsu', None),
            ('WN', 'Ŋirsu', '0'),
            ('SN', 'Girsu', '1'),
            ('SN', 'Eridug', '3'),
            ('QN', 'Eridug', '3'),
            ('GN', 'Anšan', '1'),
            ('SN', 'Uru', '0'),
            ('SN', 'Šušin', '1'),
            ('FN', 'ašag Ŋirsu', '1'),
            ('PN', 'Urim', '1'),
            ('SN', 'Kimaš', '1'),
            ('SN', 'Garšana', '1'),
            ('SN', 'Tummal', '2'),
            ('SN', 'Larak', '1'),
            ('SN', 'Tuttul', '0'),
            ('SN', 'Tintir', '1'),
            ('SN', 'Sippar', '1'),
            ('SN', 'Ba.šim', '00'),
            ('SN', 'Zabala₃', '1'),
            ('SN', 'eduru Meluhha', '1'),
            ('FN', 'ašag Irisaŋrig', '1'),
        ]:
            with self.subTest(key=key):
                self.assertIsNone(lookup(*key))

    def test_named_places_with_uncertain_locations(self):
        for key in [('SN', 'Irisaŋrig', '1'), ('GN', 'Meluhha', '1')]:
            links = lookup(*key)
            self.assertEqual(links['location'], 'uncertain')
            self.assertNotIn('cigs', links)
        self.assertEqual(lookup('SN', 'Irisaŋrig', '1')['oracc_geonames'], 'Irisagrig[1]SN')
        self.assertEqual(lookup('SN', 'Ar.bi₂.lum', '00'), lookup('SN', 'Urbilum', '1'))
        self.assertEqual(lookup('SN', 'Zabala₃', '00'), lookup('SN', 'Zabalam', '1'))

    def test_project_scope(self):
        lagash = 'epsd2/admin/lagash2/qpn'
        oakk = 'epsd2/admin/oakk/qpn'
        self.assertEqual(lookup('SN', 'Ŋirsu', '1', lagash), lookup('SN', 'Ŋirsu', '1'))
        self.assertEqual(lookup('SN', 'Umma', '1', oakk), lookup('SN', 'Umma', '1'))
        self.assertIsNone(lookup('SN', 'Umma', '1', lagash))
        self.assertIsNone(lookup('SN', 'Ŋirsu', '1', oakk))
        self.assertIsNone(lookup('SN', 'Ŋirsu', '1', 'epsd2'))
        self.assertIsNone(lookup('SN', 'Šušin', '1', lagash))

    def test_article_citations_are_not_site_identifications(self):
        citations = {
            (ns, pos, cf, gw): (rid, title, url) for ns, pos, cf, gw, rid, title, url in references()
        }
        key = ('qpn', 'SN', 'Guʾabak', '1')
        self.assertEqual(
            citations[key],
            (
                '4786',
                'D. O. Edzard, Guʾaba, RlA 3, p. 721',
                'https://publikationen.badw.de/de/rla/a/3.738.jpg',
            ),
        )
        self.assertIsNone(lookup(*key[1:]))
        self.assertNotIn(('qpn', 'FN', 'ašag Guʾabak', '1'), citations)
        self.assertNotIn(('qpn', 'AN', 'idub Guʾabak', '1'), citations)
        self.assertIn(('qpn', 'SN', 'Uru', '0'), citations)
        self.assertNotIn(('qpn', 'SN', 'Uru', '00'), citations)
        self.assertEqual(citations['qpn', 'SN', 'Sabum', '1'][0], '10119')  # Sabum A, ED–Ur III
        self.assertIn('Elamite homonym', citations['qpn', 'SN', 'Tuttul', '0'][1])

    @unittest.skipUnless(os.getenv('GIRSU_RLA_INDEX'), 'set GIRSU_RLA_INDEX for the BAdW digital index')
    def test_article_index(self):
        data = json.loads(Path(os.environ['GIRSU_RLA_INDEX']).read_text(encoding='utf-8'))
        rows = {str(r['DT_RowId']): r for r in data['data']}
        for _, pos, cf, gw, rid, citation, url in references():
            with self.subTest(headword=f'{cf}[{gw}]{pos}'):
                row = rows[rid]
                heading = row['0']['_'].split('</div>')[-1].strip()
                lemma = heading.split(' <a')[0].split(' · ')[0]
                self.assertIn(lemma, citation)
                self.assertIn(f'RlA {int(row["5"]["_"])}, p. ', citation)
                self.assertIn(f"'a/{url.split('/')[-1]}'", heading)

    def test_regions_and_rivers_have_no_site_codes(self):
        self.assertEqual(
            lookup('GN', 'Dilmun', '1'),
            {'label': 'Dilmun', 'pleiades': 'https://pleiades.stoa.org/places/912837'},
        )
        self.assertEqual(lookup('WN', 'Idigna', '1'), lookup('WN', 'Idigna', 'Tigris'))
        self.assertEqual(lookup('WN', 'Buranun', 'Euphrates')['label'], 'Euphrates')
        for key in PLACES:
            if key[0] != 'SN':
                self.assertNotIn('cigs', lookup(*key))

    @unittest.skipUnless(os.getenv('GIRSU_ORACC_ZIP'), 'set GIRSU_ORACC_ZIP for real export')
    def test_ur3_occurrences(self):
        examples = {
            # The five example texts in Sumerian Networks VI.
            'P121982.28.1': 'Umma',
            'P136601.8.4': 'Isin',
            'P110363.23.1': 'Anzan',
            'P324788.7.3': 'Zabala',
            'P118180.15.4': 'Eridu',
            # Local examples, including place names inside other expressions.
            'P100173.5.2': 'Girsu',
            'P100173.12.5': 'Ur',
            'P121768.8.2': 'Sumer',
            'P121768.8.3': 'Akkad',
            'P101957.5.6': 'Tigris',
            'P104806.12.4': None,
            'P109985.7.1': 'Susa',
            'P109985.17.1': 'Susa',
            'P109985.11.2': None,
            'P104888.11.2': 'Arbela',
            'P111711.7.4': 'Pašime',
            'P114985.7.1': 'Pašime',
            'P102562.22.1': 'Irisagrig',
            'P283844.11.3': 'Meluhha',
            'P111693.6.1': 'Zabala',
            'P206473.29.2': None,  # Sippar province
            'P206473.10.5': None,  # Dintir in the province of Umma
            'P111493.8.3': None,  # Hu-li₂-bar's domain, not Syrian Tuttul
        }
        with OraccArchive(os.environ['GIRSU_ORACC_ZIP']) as archive:
            for ref, label in examples.items():
                with self.subTest(ref=ref):
                    text = archive.text(ref.split('.')[0])
                    (word,) = [w for w in text.words if w.ref == ref]
                    (a,) = word.analyses
                    result = lookup(a.pos, a.cf, a.gw)
                    self.assertEqual(result and result['label'], label)

    @unittest.skipUnless(os.getenv('GIRSU_ORACC_ZIP'), 'set GIRSU_ORACC_ZIP for real exports')
    def test_other_project_occurrences(self):
        examples = {
            'lagash2': {
                'P340555.5.4': 'Girsu',
                'P340555.7.1': 'Nigin',
                'P114922.7.1': 'Susa',
                'P114922.12.1': 'Susa',
            },
            'oakk': {'P200447.10.4': 'Umma'},
        }
        for name, refs in examples.items():
            path = Path(os.environ['GIRSU_ORACC_ZIP']).with_name(f'epsd2-admin-{name}.zip')
            project = f'epsd2/admin/{name}'
            with self.subTest(project=project):
                if not path.exists():
                    self.skipTest(f'place {path.name} beside the Ur III archive')
                with OraccArchive(path, project) as archive:
                    for ref, label in refs.items():
                        text = archive.text(ref.split('.')[0])
                        (word,) = [w for w in text.words if w.ref == ref]
                        (a,) = word.analyses
                        result = lookup(a.pos, a.cf, a.gw, f'{project}/qpn')
                        self.assertEqual(result['label'], label)

    @unittest.skipUnless(os.getenv('GIRSU_GAZETTEERS'), 'see docs/NAME_PLACES.md for files')
    def test_dedicated_glossaries(self):
        root = Path(os.environ['GIRSU_GAZETTEERS'])
        for glossary, tags in [('places', ('SN', 'GN')), ('waters', ('WN',))]:
            headwords = set()
            for _, element in ElementTree.iterparse(root / f'qpn-x-{glossary}.html'):
                if element.get('class') == 'body':
                    headwords.add(element.get('name').removeprefix(f'epsd2/admin/ur3/qpn-x-{glossary}/'))
                element.clear()
            for pos, cf, gw in PLACES.keys() | RLA.keys():
                if pos in tags:
                    self.assertIn(f'{cf}[{gw}]{pos}', headwords)

    @unittest.skipUnless(os.getenv('GIRSU_GAZETTEERS'), 'see docs/NAME_PLACES.md for files')
    def test_public_identifiers(self):
        root = Path(os.environ['GIRSU_GAZETTEERS'])
        with ZipFile(root / 'geonames.zip') as archive:
            data = json.loads(archive.read('geonames/gloss-qpn.json'))
            places = {e['headword']: e.get('pl_id') for e in data['entries']}
        with ZipFile(root / 'pleiades_gis_data.zip') as archive:
            with archive.open('data/gis/places.csv') as table:
                uris = {r['uri'] for r in csv.DictReader(io.TextIOWrapper(table, 'utf-8-sig'))}
        with (root / 'cigs_v1_7_20241215.csv').open(encoding='utf-8-sig', newline='') as f:
            sites = {r['site_id']: r for r in csv.DictReader(f)}
        for key, (_, number, headword, site) in PLACES.items():
            with self.subTest(key=key):
                url = lookup(*key)['pleiades']
                self.assertIn(url, uris)
                if headword:
                    self.assertEqual(places[headword], str(number))
                if site:
                    self.assertEqual(sites[site]['pleiades_url'], url)
                    self.assertEqual(sites[site]['accuracy'], '3')


@unittest.skipUnless(
    os.getenv('GIRSU_NAMES_DB') and os.getenv('GIRSU_LEXICAL_DB'),
    'set GIRSU_NAMES_DB and GIRSU_LEXICAL_DB for corpus checks',
)
class GeographyIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = cls.enterClassContext(
            Index(os.environ['GIRSU_NAMES_DB'], os.environ['GIRSU_LEXICAL_DB'])
        )

    def unlinked_mention(self, source, number):
        (row,) = self.index.search(
            source=source, pointer=f'/mentions/{number}/literal', category='place', status='all'
        )
        self.assertFalse(any('gazetteer' in a for a in row['readings']))
        return row

    def test_susa_references_and_accounting(self):
        for ref in ('https://pleiades.stoa.org/places/912936', 'geonames:Susa[1]SN', 'cigs:SUS'):
            with self.subTest(gazetteer=ref):
                matches = self.index.search(source='P109985', gazetteer=ref)
                self.assertEqual(
                    {(o['normalized'], b['entry'], b['role']) for o in matches for b in o['accounting']},
                    {('Šušin', 'entry3', 'origin'), ('Susa', 'entry7', 'destination')},
                )

    def test_narrow_watercourse_does_not_locate_enclosing_field(self):
        (river,) = self.index.search(source='P119742', owner='m7', pos='WN')
        self.assertEqual(river['readings'][0]['gazetteer']['label'], 'Tigris')
        detail = self.index.inspect(river['id'])
        self.assertIn(('m6', 'inside'), {(r['owner'], r['scope']) for r in detail['anchors']})
        self.assertEqual(
            self.index.count(
                source='P119742',
                owner='m6',
                status='all',
                gazetteer='https://pleiades.stoa.org/places/912964',
            ),
            0,
        )

    def test_field_named_after_a_settlement(self):
        for number, name in [(61, 'Niŋin'), (62, 'Lagaš')]:
            with self.subTest(name=name):
                member = self.unlinked_mention('P204777', number)
                self.assertEqual(member['status'], 'candidate')
                (field,) = self.index.search(source='P204777', line=member['line'], pos='FN')
                self.assertEqual(field['normalized'], f'ašag {name}')
                self.assertFalse(any('gazetteer' in a for a in field['readings']))

    def test_supported_settlement_with_uncertain_location(self):
        for ref, name in [('P100304.11.1', 'Guʾabak'), ('P104882.12.2', 'Simurrum')]:
            with self.subTest(ref=ref):
                matches = self.index.search(source=ref.split('.')[0], pos='SN', name=name)
                (word,) = [a for item in matches for a in item['readings'] if a['ref'] == ref]
                self.assertEqual(word['headword'], f'{name}[1]SN')
                self.assertNotIn('gazetteer', word)

    def test_field_ends_before_deleted_repetition(self):
        # BPOA 1, 0226 r 1. The published FN ends at the first es3-sa2.
        (field,) = self.index.search(source='P206561', owner='m4', pos='FN')
        self.assertEqual((field['start'], field['end'], field['raw']), (1, 3, 'a-sza3 es3-sa2'))
        self.assertEqual(field['normalized'], 'ašag Es₃.sa₂')
        self.assertEqual(
            [(r['pos'], r['ref']) for r in field['readings']],
            [('FN', None), ('N', 'P206561.9.2'), ('PN', 'P206561.9.3')],
        )
        self.assertFalse(self.index.count(source='P206561', line=field['line'], category='person'))

    def test_phrase_with_different_internal_token_boundaries(self):
        for source, pos, raw in [
            ('P102047', 'SN', 'e2-duru5-{d}nin-mar{ki}-ta'),
            ('P102230', 'FN', 'a-sza3 {gesz}geszimmar du3-a'),
            ('P108477', 'AN', 'i3-dub du6 lugal-u5-a'),
        ]:
            with self.subTest(source=source):
                (row,) = self.index.search(source=source, pos=pos, origin='text', raw=raw)
                self.assertEqual(row['method'], 'phrase')
                self.assertTrue(any(a['match'] == 'segmented' for a in row['readings']))
                self.assertEqual(row['end'] - row['start'], len(raw.split()))
        # The WN classification belongs to the second word of a field name.
        self.assertFalse(self.index.count(source='P102230', line=41, pos='WN'))

    def test_phrase_does_not_restore_a_held_class_or_inherit_an_institution_role(self):
        (held,) = self.index.search(source='P209804', line=18, pos='SN', status='candidate')
        self.assertIsNone(held['normalized'])
        detail = self.index.inspect(held['id'])
        anchors = detail['anchors']
        self.assertIn(('m13', 'equal', None), {(a['owner'], a['scope'], a['code']) for a in anchors})
        self.assertEqual(detail['context']['qualifications']['q7']['null_reason'], 'unresolved')
        (village,) = self.index.search(source='P101930', line=9, pos='SN')
        self.assertEqual(village['normalized'], 'eduru Nin.MAR.KI')
        self.assertFalse(village['accounting'])
        self.assertEqual(
            {(p['scope'], p['owner'], p['entry'], p['role']) for p in village['related_paths']},
            {('inside', 'm3', 'entry1', 'source')},
        )
        (institution,) = self.index.search(source='P101930', owner='m3', status='supported')
        self.assertEqual(institution['category'], 'institution')
        self.assertEqual(institution['method'], 'segmented_components')
        self.assertEqual(institution['normalized'], 'idub eduru Nin.MAR.KI')
        self.assertEqual(
            {(p['entry'], p['role']) for p in institution['accounting']}, {('entry1', 'source')}
        )

    def test_distinct_agricultural_locus_and_field(self):
        # The second word is E₂.gibil₄.le[00]SN in both texts.
        for source, pos, head in [('P100951', 'AN', 'idub'), ('P102106', 'FN', 'ašag')]:
            with self.subTest(source=source):
                name = head + ' E₂.gibil₄.le'
                (item,) = self.index.search(source=source, name=name, pos=pos)
                self.assertEqual((item['normalized'], item['method']), (name, 'phrase'))
                self.assertFalse(self.index.count(source=source, line=item['line'], pos='SN'))

    def test_quarter_candidate_and_edition_disagreement(self):
        for source, status in [('P128461', 'candidate'), ('P205057', 'conflict')]:
            with self.subTest(source=source):
                item = self.unlinked_mention(source, 0)
                self.assertEqual((item['raw'], item['status']), ('eridu{ki}', status))
                choices = {a['headword'] for a in item['readings']}
                self.assertTrue({'Eridug[1]SN', 'Eridug[3]QN'} <= choices)
                if status == 'conflict':
                    self.assertIn('Nibru[1]SN', choices)

    def test_canals_named_for_a_city_and_a_deity(self):
        # DAS 20, tablet and envelope, and ITT 5 06989.
        for source, number, name in [
            ('P108817', 5, 'Ŋirsu'),
            ('P108817', 13, 'Ŋirsu'),
            ('P111699', 0, 'Ninŋirsuk'),
        ]:
            with self.subTest(source=source, number=number):
                canal = self.unlinked_mention(source, number)
                parts = {a['cf'] for a in canal['readings'] if a['part'] > 0}
                self.assertTrue({'id', name} <= parts)
                self.assertFalse(self.index.count(source=source, line=canal['line'], name=name))
