"""Contrived counterexamples and physical-copy regressions."""
import os
import unittest

from girsu import Graph
from lexical.align import Link, align, editorial, technical, key, readable, _groups
from lexical.fields import Field, tokenize
from lexical.oracc import Text, Word, Line, OraccArchive
from lexical.resolve import Reading, Resolver
from lexical.store import Forms
from lexical.variants import attached_determinative, correspondence


def edition(*rows):
    return Text('P', {}, tuple(
        Line('ref', label, label.split()[-1], tuple(
            Word(str(i), key(w), w, ()) for i, w in enumerate(words.split())))
        for label, words in rows), ())


class Encoding(unittest.TestCase):
    def test_strict_and_mark_tolerant(self):
        self.assertEqual(technical("2(gešʾu) ŠE₂ ṣ ṭ kuₓ(DU)"), "2(gesz'u) SZE2 s, t, kux(DU)")
        self.assertNotEqual(technical('siki#-bi'), technical('siki-bi'))
        self.assertEqual(key('siki#-bi'), key('⸢siki⸣-bi'))
        self.assertNotEqual(key('GAN₂'), key('gan2'))
        self.assertNotEqual(key('siki-gi'), key('siki gi'))
        self.assertNotEqual(key('{d}utu'), key('utu'))
        self.assertNotEqual(key('še-bi'), key('še'))
        self.assertTrue(readable('kuₓ(DU)'))
        for lost in ('[x]', '[...]', 'ur-x', 'n(bur3)', '<<du>>'):
            self.assertFalse(readable(lost))

    def test_sign_value_not_semantic_equivalence(self):
        signs = {'ninda': 'GAR', 'nindan': 'GAR', 'inanna': 'MUŠ₃', 'inana': 'MUŠ₃'}
        self.assertEqual(correspondence(signs, '{d}inanna', '{d}inana'),
                         (('inanna', 'inana', 'MUŠ₃'),))
        self.assertFalse(correspondence(signs, '{d}inanna', 'inana'))
        self.assertFalse(correspondence(signs, 'saga', 'sag₁₀'))
        signs.update(sig5='|IGI.ERIN₂|', sag10='|IGI.ERIN₂|')
        self.assertEqual(correspondence(signs, 'saga#', 'sag₁₀'),
                         (('saga', 'sag10', '|IGI.ERIN₂|'),))
        self.assertFalse(correspondence(signs, 'sag10', 'saga'))
        self.assertFalse(correspondence(signs, 'saga', 'SIG₅'))
        self.assertFalse(correspondence(dict(signs, sig5='other'), 'saga', 'sag10'))

    def test_explicit_determinative_boundary(self):
        self.assertTrue(attached_determinative(['tug2', 'usz-bar'], '{tug₂}uš-bar'))
        self.assertTrue(attached_determinative(['tug2', 'mug', 'ba'], '{tug₂}mug-ba'))
        self.assertTrue(attached_determinative(['bulug4', 'zabar'], 'bulug₄{zabar}'))
        for words in (['tug2'], ['usz-bar'], ['tug2', 'mug'], ['TUG2', 'usz-bar']):
            self.assertFalse(attached_determinative(words, '{tug₂}uš-bar'))
        for form in ('uš-bar', '{+tug₂}uš-bar', '{{tug₂}}uš-bar', '{tug₂}uš'):
            self.assertFalse(attached_determinative(['tug2','usz-bar'], form))


class Occurrence(unittest.TestCase):
    def test_several_lines_are_better_than_single_words(self):
        self.assertFalse(align('1. udu', edition(('1','udu'))))
        self.assertFalse(align('1. udu\n2. siki', edition(('1','udu'),('2','gu₄'))))
        self.assertFalse(align('# 1. udu\n$ udu', edition(('1','udu'))))

    def test_renumbering_headers_and_insertion(self):
        src = '@tablet\n1. sze-bi\n#tr.en: note\n2. ki lu2\n3. gur'
        text = edition(('10','še-bi'),('11','ki lu₂'),('12','gur'))
        self.assertEqual([(a.line,a.external) for a in align(src,text)], [(2,0),(4,1),(4,1),(5,2)])
        later = edition(('10','še-bi'),('11','zi-ga'),('12','ki lu₂'),('13','gur'))
        self.assertEqual([a.external for a in align(src,later)], [0,2,2,3])

    def test_adjacent_duplicate_even_when_one_long_run_is_unique(self):
        for name in ['ur-gi7#','mu','gu4-gal']:
            result = list(_groups([name,name,'lugal'],[key(name),'lugal']))
            self.assertEqual([r for r in result if r[-1]=='exact'], [(2,3,1,2,'exact')])

    def test_live_occurrence_next_to_a_deleted_duplicate(self):
        for spelling, i in [('udu <<udu>>', 1), ('<<udu>> udu', 2)]:
            src = '1. kusz '+spelling+'\n2. al-la\n3. giri3'
            other = edition(('1','kuš udu'),('2','al-la'),('3','giri₃'))
            hits = [(l.start,l.first) for l in align(src,other) if l.line==1 and l.match=='exact']
            self.assertEqual(hits,[(0,0),(i,1)])
        self.assertNotIn((1,2,1,2,'exact'),list(_groups(['ka','udu','<<udu>>'],['ki','udu'])))

    def test_reordered_or_interrupted_tokens_do_not_complete_one_group(self):
        tokens = tokenize('1. tug2 usz-bar mug')
        link = Link(1,0,2,0,0,1,'run','conflict',False)
        resolver = Resolver(tokens, {link:1}, Forms({}), set(), set())
        resolver.add(Reading(1,(link,),'word'))
        resolver.variants.add(1)
        def hits(order):
            pieces = tuple((1,i,0,len(tokens[1,i])) for i in order)
            f = Field('/item','i','item',None,None,None,(),pieces,'exact')
            return resolver.resolve(f)[2]
        self.assertEqual(hits([0,1])[0].route, 'variant')
        self.assertFalse(hits([1,0]))
        self.assertFalse(hits([0,2,1]))

    def test_differing_segments_and_rejected_subword(self):
        self.assertEqual(list(_groups(['pisan-dub-ba','zi','ga'],['pisan','dub-ba','zi-ga'])),
                         [(0,1,0,2,'segmented'),(1,3,2,3,'segmented')])
        self.assertEqual(list(_groups(['siki-gi'],['siki'])), [(0,1,0,1,'conflict')])

    def test_phrase_requires_adjacent_characters_at_each_boundary(self):
        forms = Forms({'siki mug': (1,)})
        pieces = ((1,0,0,4),(1,1,0,3))
        for src, selection in [('siki-gi mug',pieces), ('siki a-mug',((1,0,0,4),(1,1,2,5)))]:
            resolver = Resolver(tokenize('1. '+src), {}, forms, set(), set())
            f = Field('/item','i','item',None,None,'siki mug',(),selection,'exact')
            self.assertFalse(resolver.resolve(f)[2])

    def test_compound_members_keep_order_and_leave_intervening_words_available(self):
        tokens = tokenize('1. a b c')
        first = Link(1,0,1,0,0,1,'run','exact',False)
        last = Link(1,2,3,0,2,3,'run','exact',False)
        resolver = Resolver(tokens, {first:1,last:2}, Forms({'a b c': (4,)}), set(), set())
        resolver.add(Reading(3,(first,last),'psu'))

        def hits(order):
            selection = tuple((1,i,0,1) for i in order)
            f = Field('/item','i','item',None,None,None,(),selection,'exact')
            return [(h.analysis,h.scope) for h in resolver.resolve(f)[2]]

        self.assertEqual(hits([0,2]), [(3,'whole')])
        self.assertFalse(hits([2,0]))
        self.assertEqual(hits([0,1,2]), [(3,'part'),(4,'whole')])

    def test_cross_token_damage_and_deletion(self):
        for word,kind in [('[siki mug gu4]', 'exact'),('<<siki mug gu4>>', 'lost')]:
            links = align('1. '+word+'\n2. itI',edition(('1','siki mug gu₄'),('2','itI')))
            self.assertEqual((links[1].marked,links[1].match), (True,kind))

    def test_inline_blanks_are_layout_not_lexical_support(self):
        src = '1. ($ blank space $) sze'
        self.assertFalse(align(src, edition(('1','o o o še'))))
        links = align(src+'\n2. al-la', edition(('1','o o o še'), ('2','al-la')))
        self.assertEqual([(l.line,l.start,l.first,l.match) for l in links],
                         [(1,0,0,'lost'), (1,4,3,'exact'), (2,0,0,'exact')])
        self.assertEqual(editorial('ki ($ erased $) udu'.split())[1], {1,2,3})

    def test_explicit_copies_and_seals(self):
        src = '@tablet\n1. udu\n2. gu4\n@envelope\n1. udu\n2. gu4'
        text = edition(('env o 1','udu'),('env o 2','gu₄'),('o 1','udu'),('o 2','gu₄'))
        self.assertFalse(align(src,text))
        self.assertFalse(align('@seal 1\n1. ur\n2. lu2',edition(('seal 2 1','ur'),('seal 2 2','lu₂'))))

    def test_displaced_lines_defeat_matching_number(self):
        src = '1. 1(disz) udu\n2. 2(disz) udu\n3. 1(disz) gu4\n4. ezem\n5. en\n6. ur'
        text = edition(('1','2(diš) udu'),('2','1(diš) gu₄'),('3','3(diš) gu₄'),
                       ('4','ezem'),('5','en'),('6','ur'))
        self.assertNotIn((1,0), [(l.line,l.external) for l in align(src,text)])

    def test_two_faces_require_independent_evidence_both_ways(self):
        src = '@obverse\n1. udu\n2. kasz\n3. sze\n@reverse\n1. udu\n2. ninda\n3. zi3'
        text = edition(('o 1','udu'),('o 2','ninda'),('o 3','zi₃'),
                       ('r 1','udu'),('r 2','kaš'),('r 3','še'))
        self.assertEqual([(a.line,a.external) for a in align(src,text)],
                         [(2,3),(3,4),(4,5),(6,0),(7,1),(8,2)])
        self.assertNotIn('swapped', {a.basis for a in align(src.replace('zi3','siki'),text)})
        copies = src.replace('ninda','kasz').replace('zi3','sze')
        same = edition(('o 1','udu'),('o 2','kaš'),('o 3','še'),
                       ('r 1','udu'),('r 2','kaš'),('r 3','še'))
        self.assertEqual([a.external for a in align(copies,same)], list(range(6)))

    def test_numbered_blank_preserves_original_ordinals_and_conflicts(self):
        src = '1. gu4\n2. szunigin 5(u) udu\n3. siki'
        text = edition(('1','gu₄'),('2',''),('3','šu-nigin₂ 5(u) udu'),('4','siki'))
        self.assertEqual([(a.external,a.first,a.match) for a in align(src,text) if a.line==2],
                         [(2,0,'conflict'),(2,1,'exact'),(2,2,'exact')])

    def test_reflow_requires_a_complete_block_between_unique_readable_lines(self):
        src = '1. ninda\n2. gu4 apin\n3. [6(disz) kasz]\n4. siki'
        text = edition(('1','ninda'),('2','gu₄-apin 6(diš) kaš'),('3','siki'))
        parts = [(a.line,a.start,a.end,a.external,a.first,a.match,a.marked)
                 for a in align(src,text) if a.basis=='reflow']
        self.assertEqual(parts,[(2,0,2,1,0,'segmented',False),
                                (3,0,1,1,1,'exact',True),(3,1,2,1,2,'exact',True)])
        for bad in (src.replace('kasz]', 'kasz kasz]'),
                    src.replace('ninda','[...]'),src.split('\n',1)[1]):
            self.assertNotIn('reflow', {a.basis for a in align(bad,text)})
        for first in ('[x]', 'siki'):
            other = edition(('1',first),('2','gu₄-apin 6(diš) kaš'),('3','siki'))
            self.assertNotIn('reflow', {a.basis for a in align(src.replace('ninda',first),other)})

    def test_reflow_does_not_move_deletions_or_form_words_across_lines(self):
        src = '1. ninda\n2. <<udu>>\n3. udu\n4. siki'
        text = edition(('1','ninda'),('2','udu <<udu>>'),('3','siki'))
        self.assertFalse(any(a.line in (2,3) for a in align(src,text)))
        joined = edition(('1','ninda'),('2','gu₄-apin'),('3','siki'))
        src = '1. ninda\n2. gu4\n3. apin\n4. siki'
        self.assertFalse(any(a.line in (2,3) for a in align(src,joined)))

    @unittest.skipUnless(os.getenv('GIRSU_ORACC_ZIP'), 'real export required')
    def test_edited_layouts(self):
        g = Graph()
        with OraccArchive(os.environ['GIRSU_ORACC_ZIP']) as src:
            for sid, basis, point in [('P317482','blank',(19,13,2)),
                                      ('P110001','swapped',(19,0,5)),
                                      ('P128257','reflow',(16,7,2))]:
                witness = g._source_original(g.record(sid)).decode()
                links = align(witness,src.text(sid))
                self.assertIn(point, [(l.line,l.external,l.first) for l in links
                                      if l.basis==basis and l.match=='exact'])

    @unittest.skipUnless(os.getenv('GIRSU_ORACC_ZIP'), 'real export required')
    def test_envelope_only_and_physical_order(self):
        g = Graph()
        with OraccArchive(os.environ['GIRSU_ORACC_ZIP']) as src:
            text = src.text('P105740')
            witness = g._source_original(g.record('P105740')).decode()
            links = align(witness,text)
            self.assertTrue(all(l.line>=17 for l in links))
            self.assertIn((19,1), [(l.line,l.external) for l in links])
            self.assertTrue(any(l.line==36 and l.marked for l in links))
