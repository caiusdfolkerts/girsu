"""A searchable Girsu expression need not have an ORACC name of its own."""

import os
import unittest

from names.places import description, sequence
from names.query import Index
from names.resolve import Span


def word(i, cf, gw, pos='N'):
    return dict(
        cf=cf,
        gw=gw,
        pos=pos,
        epos=pos,
        entry_id=f'entry{i}',
        kind='word',
        route='context',
        scope='part',
        hit_marked=False,
        first=i,
        stop=i + 1,
        position=3 + i,
        line_no=8,
        match='exact',
        alignment=i,
        line=7,
        external=8,
        start=1 + i,
        end=2 + i,
        word_first=3 + i,
        word_stop=4 + i,
    )


class PlaceSequenceTests(unittest.TestCase):
    span = Span(7, 1, 3)

    def setUp(self):
        self.field = word(0, 'ašag', 'field')
        self.tree = word(1, 'kišig', 'acacia')

    def test_description_requires_one_reviewed_contextual_noun(self):
        span = Span(7, 1, 2)
        field = dict(self.field, scope='whole')
        self.assertEqual(description(span, [field]), ('description', 'supported', 'ašag'))
        self.assertIsNone(description(span, [field, field]))
        for change in (
            dict(cf='kiʾutu', gw='locus'),  # ePSD2 sense "a ritual"
            dict(cf='anubda', gw='quarter'),
            dict(cf='ensikgal', gw='steward'),
            dict(cf='iku', gw='unit'),
            dict(pos='FN'),
            dict(epos='PN'),
            dict(hit_marked=True),
            dict(scope='part'),
            dict(route='dictionary'),
            dict(kind='psu'),
        ):
            with self.subTest(change=change):
                self.assertIsNone(description(span, [dict(field, **change)]))

    def test_require_complete_unambiguous_context(self):
        self.assertEqual(
            sequence(self.span, [self.field, self.tree]), ('components', 'supported', 'ašag kišig')
        )
        for change in (
            dict(route='dictionary'),
            dict(route='variant'),
            dict(scope='whole'),
            dict(hit_marked=True),
            dict(entry_id=None),
            dict(cf='Ki.X'),
            dict(gw='acacia?'),
            dict(position=5),
            dict(line_no=9),
            dict(first=0),
            dict(match='variant'),
        ):
            with self.subTest(change=change):
                self.assertIsNone(sequence(self.span, [self.field, dict(self.tree, **change)]))
        for words in ([self.field], [self.tree, self.field], [self.field, self.tree, self.tree]):
            self.assertIsNone(sequence(self.span, words))

    def test_reject_units_unrelated_phrases_and_adjacent_names(self):
        city = word(1, 'Niŋin', '1', 'SN')
        for first in (
            word(0, 'iku', 'unit'),
            word(0, 'ma', 'ship'),
            word(0, 'Kinunir', '1', 'SN'),
            word(0, 'laʾu', 'arrears'),
        ):
            with self.subTest(first=first['cf']):
                self.assertIsNone(sequence(self.span, [first, city]))

    def test_keep_nested_field_and_check_its_qualifications(self):
        granary = word(0, 'idub', 'granary')
        field = word(1, 'ašag', 'field')
        name = word(2, 'In.tab.en.na', '00', 'FN')
        phrase = dict(name, first=1, kind='psu', cf='ašag In.tab.en.na')
        span = Span(7, 1, 4)
        self.assertEqual(
            sequence(span, [granary, field, phrase, name]),
            ('components', 'supported', 'idub ašag In.tab.en.na'),
        )
        self.assertEqual(
            sequence(span, [granary, field, dict(phrase, epos='PN'), name]),
            ('effective_pos', 'conflict', None),
        )

    def test_split_group_must_be_wholly_inside_the_mention(self):
        granary = word(0, 'idub', 'granary')
        village = dict(word(1, 'eduru', 'village'), match='segmented', word_stop=6)
        priest = dict(village, cf='en', gw='priest', position=5)
        self.assertEqual(
            sequence(self.span, [granary, village, priest]),
            ('segmented_components', 'supported', 'idub eduru en'),
        )
        self.assertIsNone(sequence(self.span, [granary, village]))
        self.assertIsNone(sequence(self.span, [granary, village, dict(priest, end=4)]))

    def test_require_a_geographical_term_after_a_prefix(self):
        mouth = word(0, 'kag', 'mouth')
        river = word(1, 'id', 'river')
        self.assertEqual(sequence(self.span, [mouth, river]), ('components', 'supported', 'kag id'))
        # See Sallaberger, ZA 84 (1994), p. 307 on KA é-gal.
        self.assertIsNone(sequence(self.span, [mouth, word(1, 'egal', 'palace')]))


@unittest.skipUnless(
    os.getenv('GIRSU_NAMES_DB') and os.getenv('GIRSU_LEXICAL_DB'),
    'set GIRSU_NAMES_DB and GIRSU_LEXICAL_DB for corpus checks',
)
class PlaceSequenceIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = cls.enterClassContext(
            Index(os.environ['GIRSU_NAMES_DB'], os.environ['GIRSU_LEXICAL_DB'])
        )

    def test_geographical_nouns_retain_lexical_and_component_scope(self):
        for src, owner, label in [
            ('P130021', 'm13', 'dalbana'),
            ('P207130', 'm14', 'kirimah'),
            ('P206352', 'm2', 'e kurušda'),
            ('P378090', 'm5', 'tul šuʾi'),
        ]:
            with self.subTest(source=src):
                (record,) = self.index.search(
                    source=src, owner=owner, category='place', normalized=label
                )
                self.assertEqual(record['level'], 'sequence' if src == 'P378090' else 'lexical')
                if src == 'P206352':
                    self.assertEqual([a['kind'] for a in record['readings']], ['psu', 'word', 'word'])
                    self.assertEqual(record['method'], 'segmented_description')
        for src, owner in [('P203863', 'm3'), ('P115264', 'm2'), ('P102263', 'm13'), ('P207140', 'm9')]:
            self.assertFalse(self.index.count(source=src, owner=owner, category='place'))

    def test_street_in_status_phrase_does_not_establish_a_location(self):
        for src, owner in [('P109166', 'm2'), ('P316629', 'm14'), ('P380068', 'm3'), ('P362070', 'm2')]:
            (row,) = self.index.search(source=src, owner=owner, category='place', status='all')
            self.assertIsNone(row['normalized'])
            if row['project']:
                (word,) = self.index.inspect(row['id'])['readings']
                self.assertEqual((word['cf'], word['gw']), ('sila', 'street'))
                (phrase,) = word['enclosing_phrases']
                self.assertEqual((phrase['cf'], phrase['gw']), ('silaʾa daba', 'status'))

    def test_gardens_of_amherst_54(self):
        # Greco, Garden Administration §2.2. A garden can include a
        # watercourse name without being classified as a watercourse.
        for owner, name, entry, part in (
            ('m9', 'kiri Šulgirakalamak', 'entry1', 'AN'),
            ('m20', 'kiri Tiraš', 'entry12', 'WN'),
            ('m28', 'kiri gal šag iri', 'entry21', 'V/i'),
        ):
            with self.subTest(owner=owner):
                (garden,) = self.index.search(
                    source='P100892',
                    category='place',
                    name=name,
                    owner=owner,
                    component_pos=part,
                    entry=entry,
                    role='location',
                )
                self.assertTrue(all(a['part'] for a in garden['readings']))
                if owner == 'm28':
                    self.assertEqual(garden['method'], 'segmented_components')
                    self.assertEqual(garden['raw'], '{gesz}kiri6 gu-la sza3-iri')
        for owner in ('m16', 'm19'):  # Damaged text and a dictionary-only second component.
            self.assertFalse(self.index.count(source='P100892', category='place', owner=owner))

    def test_complete_external_sequence_in_one_local_token(self):
        (city,) = self.index.search(source='P100198', owner='m14', category='place', name='šag iri')
        self.assertEqual((city['raw'], city['method']), ('sza3-iri', 'segmented_components'))
        self.assertEqual([a['ref'] for a in city['readings']], ['P100198.3.5', 'P100198.3.6'])
        self.assertFalse(self.index.count(source='P100198', owner='m14', pos='QN'))

    def test_watercourse_inside_a_granary_expression(self):
        # Zanetti, Idraulica sumerica (2023), p. 95 no. 61 cites this
        # text, ASJ 3, 169 no. 157, for i₇ muš-huš.
        granary = dict(source='P102081', owner='m3', category='place')
        (row,) = self.index.search(**granary, component_pos='WN', role='origin', entry='entry2')
        self.assertEqual(row['normalized'], 'idub gu id Muš.huš')
        self.assertEqual(row['readings'][-1]['ref'], 'P102081.9.4')
        self.assertFalse(self.index.count(**granary, pos='WN'))

    def test_descriptions_keep_the_external_common_noun(self):
        for source, owner, name, ref in (
            ('P100896', 'm7', 'GAN₂.gud', 'P100896.9.1'),
            ('P102606', 'm6', 'kimungazi', 'P102606.65.2'),
            ('P115789', 'm47', 'daggi', 'P115789.15.2'),
            ('P102515', 'm3', 'kunzida', 'P102515.3.1'),
        ):
            with self.subTest(source=source):
                (place,) = self.index.search(
                    source=source,
                    owner=owner,
                    category='place',
                    method='description',
                    pos='N',
                    normalized=name,
                )
                (reading,) = place['readings']
                self.assertEqual((reading['part'], reading['ref']), (0, ref))
                self.assertNotIn('gazetteer', reading)

        (mill,) = self.index.search(
            source='P100922',
            owner='m5',
            category='place',
            method='segmented_description',
            entry='entry1',
            role='destination',
        )
        self.assertEqual((mill['raw'], mill['normalized']), ('e2 kikken2-sze3', 'ekinkin'))
        self.assertEqual(mill['readings'][0]['ref'], 'P100922.6.1')

    def test_class_disagreements_and_embedded_nouns_do_not_become_descriptions(self):
        for source, owner in (
            ('P102155', 'm29'),  # aŋeštinak[vinegar]N
            ('P100286', 'm33'),  # ensikgal[steward]N
            ('P340544', 'm3'),  # kiʾutu[locus]N
            ('P109166', 'm2'),  # sila[street]N in silaʾa daba[status]N
            ('P132739', 'm2'),  # idub[granary]N in idub Urenlila[1]AN
        ):
            with self.subTest(source=source):
                (row,) = self.index.search(source=source, owner=owner, category='place', status='all')
                self.assertIsNone(row['normalized'])

    def test_field_expressions_with_different_component_classes(self):
        # See Greco, The Taming of the Wilderness, Ĝirsu table.
        for source, owner, name, ref in (
            ('P110301', 'm13', 'ašag Ambar.lagaš', 'P110301.26.2'),
            ('P100286', 'm6', 'us Ambar.silim', 'P100286.20.3'),
            ('P102514', 'm47', 'ašag kišig', 'P102514.69.3'),
            ('P112956', 'm23', 'ašag gu id Idigna', 'P112956.79.4'),
        ):
            with self.subTest(source=source):
                (field,) = self.index.search(
                    source=source, owner=owner, category='place', normalized=name
                )
                self.assertEqual(field['method'], 'components')
                self.assertIn(ref, [a['ref'] for a in field['readings']])
                self.assertTrue(all(a['part'] and 'gazetteer' not in a for a in field['readings']))

    def test_equal_display_labels_do_not_extend_an_authority(self):
        label = 'ašag Ambar.lagaš'
        (phrase,) = self.index.search(source='P114421', owner='m2', normalized=label, pos='FN')
        (authority,) = [a['entry_id'] for a in phrase['readings'] if not a['part']]
        # In this tablet the second word is annotated SN, not FN.
        other = dict(source='P110301', owner='m13', normalized=label)
        (components,) = self.index.search(**other, component_pos='SN')
        self.assertEqual(components['method'], 'components')
        self.assertFalse(self.index.count(**other, authority=authority))
        self.assertFalse(self.index.count(**other, pos='FN'))

    def test_conflicting_manual_or_effective_tags(self):
        for source, owner in (('P102263', 'm14'), ('P102516', 'm5')):
            with self.subTest(source=source):
                (field,) = self.index.search(
                    source=source, owner=owner, category='place', status='conflict'
                )
                self.assertIsNone(field['normalized'])
