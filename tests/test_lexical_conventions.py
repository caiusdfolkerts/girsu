"""Preserve disagreements, including those with useful alternate spellings."""
import os
import unittest

from lexical.conventions import comparison, completion
from lexical.oracc import Analysis, PROJECT, Word
from lexical.query import Index
from lexical.resolve import Match
from test_lexical_oracc import lemma


def word(form, cf, pos='N', gdl=None):
    raw = lemma('l1', 'P1.1.1', form, cf=cf, pos=pos, gdl=gdl or [])
    return Word(raw['ref'], form, form, (Analysis.from_node(raw),))


class Comparisons(unittest.TestCase):
    def test_quality_is_not_any_reading_of_sig5(self):
        signs = {'sig5': 'SIG₅', 'sag10': 'SIG₅'}
        reading = [word('sag₁₀', 'sag', 'V/i')]
        self.assertEqual(comparison(PROJECT, ['saga'], reading, signs)[0], 'saga')
        self.assertIsNone(comparison(PROJECT, ['saga'], reading, {}))
        self.assertIsNone(comparison('epsd2/admin/oakk', ['saga'], reading, signs))
        self.assertIsNone(comparison(PROJECT, ['saga'], [word('sag₁₀', 'saŋ', 'V/t')], signs))
        self.assertIsNone(comparison(PROJECT, ['saga-bi'], reading, signs))

    def test_semantic_prefix_requires_explicit_complete_noun(self):
        det = dict(det='semantic', pos='pre', seq=[dict(v='tug₂')])
        def check(gdl, local=('tug2', 'usz-bar'), pos='N'):
            return comparison(PROJECT, local, [word('{tug₂}uš-bar', 'ušbar', pos, [gdl])], {})
        self.assertEqual(check(det), ('prefix', det))
        self.assertIsNone(check(det, ['tug2']))
        self.assertIsNone(check(det, ['tug2', 'usz-bar', 'bi']))
        self.assertIsNone(check(det, pos='V/t'))
        self.assertIsNone(check(dict(det, seq=[dict(v='lu₂')])))
        self.assertIsNone(check(dict(det, pos='post')))
        self.assertIsNone(check(dict(det, det='phonetic')))
        self.assertIsNone(check({}))

    def test_sign_groups_require_all_signs_and_readings(self):
        signs = {'SZIM':'ŠIM', 'bappir2':'ŠIM', 'sig5':'SIG₅', 'sag10':'SIG₅'}
        words = [word('bappir₂', 'bappir'), word('sag₁₀', 'sag', 'V/i')]
        self.assertEqual(comparison(PROJECT, ['SZIM', 'saga'], words, signs),
                         ('group', (('SZIM', 'bappir2', 'ŠIM'), ('saga', 'sag10', 'SIG₅'))))
        self.assertIsNone(comparison(PROJECT, ['SZIM'], words, signs))
        self.assertIsNone(comparison(PROJECT, ['SZIM', 'saga'], words, dict(signs, SZIM='other')))
        self.assertIsNone(comparison(PROJECT, ['SZIM', 'saga'],
                                     [words[0],word('sag₁₀','')], signs))

    def test_numeral_is_never_an_inferred_word(self):
        rules = {1:'number', 2:'word', 3:'prefix'}
        numeral = Match(1, 'tag', 'part', 1, 2, False)
        noun = Match(2, 'context', 'part', 0, 1, False)
        prefix = Match(3, 'variant', 'part', 2, 4, False)
        phrase = Match(4, 'context', 'part', 0, 4, False)
        self.assertEqual(completion([noun, numeral], rules, 2), 'number')
        self.assertEqual(completion([noun, numeral, prefix], rules, 4), 'combined')
        self.assertIsNone(completion([noun, numeral, phrase], rules, 4))
        self.assertIsNone(completion([noun], rules, 1))
        self.assertEqual(completion([Match(1,'tag','whole',0,1,False)],rules,1),'number_only')


@unittest.skipUnless(os.getenv('GIRSU_LEXICAL_DB'), 'requires the built lexical database')
class PublishedConventions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Index(os.environ['GIRSU_LEXICAL_DB'])
        cls.addClassCleanup(cls.index.db.close)

    def test_number_with_an_attested_word(self):
        q = dict(kind='item', expression='gu4 1(disz)')
        self.assertEqual(self.index.count(**q, resolution='context'), 0)
        self.assertEqual(self.index.count(**q, completion='administrative', lemma='gud'), 119)
        self.assertEqual(self.index.count(**q, completion='number', route='number'), 119)
        self.assertEqual(self.index.count(**q, route='number', pos='N'), 0)
        self.assertEqual(self.index.count(**q, completion='number_only'), 0)
        self.assertEqual(self.index.count(kind='item',completion='number',marked=True),3193)
        self.assertEqual(self.index.count(kind='item',completion='administrative',marked=True),129817)
        self.assertEqual(self.index.count(kind='item',completion='administrative'),120710)
        with self.assertRaises(ValueError):
            self.index.count(completion='imaginary')

    def test_saga_and_prefix_remain_optional(self):
        q = dict(source='P106928', pointer='/entries/0/items/0/native_term_id')
        row, = self.index.search(**q, route='saga', identifier='o0011062', completion='saga')
        self.assertEqual(row['resolution'], 'conflict')
        self.assertEqual(row['matched_by'], [['saga']])
        self.assertEqual(self.index.count(**q, lemma='sag'), 0)
        self.assertEqual(self.index.count(**q, completion='administrative'), 0)
        self.assertEqual(self.index.count(ref='P123132.18.4', route='saga', marked=True), 0)
        q = dict(source='P100888',pointer='/entries/27/items/0/native_term_id')
        self.assertEqual(self.index.count(**q,route='prefix',scope='whole',lemma='ušbar'),1)
        data = self.index.inspect(**q)
        self.assertEqual(data['target']['completion'], 'prefix')
        reading, = [r for r in data['readings'] if r.get('comparison')]
        self.assertEqual(reading['comparison']['proof']['pos'], 'pre')
        self.assertEqual(self.index.count(source='P108486',pointer='/entries/7/items/1/native_term_id',
                                          route='prefix',marked=True),0)
        self.assertEqual(self.index.count(ref='P114375.67.2',route='prefix',marked=True),0)

    def test_changed_boundaries_are_candidates(self):
        q = dict(source='P109975',pointer='/entries/0/items/1/native_term_id')
        data = self.index.inspect(**q)
        self.assertIsNone(data['target']['completion'])
        compared = [a for a in data['readings'] if a.get('comparison')]
        self.assertEqual([a['written'] for a in compared],['gu₄','tug₂-saga₁₁'])
        self.assertEqual(self.index.count(**q,route='group',marked=True),1)
        self.assertEqual(self.index.count(**q,route='group',scope='whole',marked=True),0)
        self.assertEqual(self.index.count(**q,route='context',marked=True),0)
        with self.assertRaises(ValueError):
            self.index.count(**q,route='group',also=[dict(lemma='gud')])

    def test_master_requires_both_oids(self):
        db = self.index.db
        mismatch = db.execute("""SELECT 1 FROM attestation b JOIN analysis a ON a.id=b.analysis
            JOIN lex_sense local ON local.sense_id=a.sense_id
            JOIN lex_entry le ON le.entry_id=local.entry_id
            JOIN lex_sense shared ON shared.sense_id=b.sense
            JOIN lex_entry se ON se.entry_id=shared.entry_id
            WHERE shared.sense_id!=local.sense_id AND
             (se.namespace!='epsd2' OR le.oid IS NULL OR local.oid IS NULL OR
              le.oid IS NOT se.oid OR local.oid IS NOT shared.oid) LIMIT 1""").fetchone()
        self.assertIsNone(mismatch)
        q = dict(kind='item',identifier='o0010541',route='attested')
        row = next(self.index.search(**q,limit=1))
        data = self.index.inspect(row['source'],row['pointer'])
        self.assertTrue(any(f['local_spelling']=='ninda' and f['external_spelling']=='nindan'
                            for r in data['readings'] for f in r.get('attestations',())))
        self.assertEqual(self.index.count(route='aform', ref='P107190.3.1',
                                          aform='lugal-mu',marked=True)>0,True)
