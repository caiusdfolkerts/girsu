"""Release checks for direct bases, manuscript variation and secondary editions."""

import csv
import os
import unittest
from collections import Counter

from names import build
from names.authorities import instances
from names.bases import boundaries
from names.query import Index, editorial_marks, selection
from names.validation.cdl import method_counts


class EvidenceRules(unittest.TestCase):
    def test_summary_separates_views_and_does_not_double_count_review_totals(self):
        readings = [
            dict(
                category='place',
                method='exact',
                origin=origin,
                status=status,
                occurrences=n,
                conditional=marked,
            )
            for origin, status, n, marked in (
                ('mention', 'supported', 2, 0),
                ('text', 'supported', 1, 0),
                ('mention', 'candidate', 3, 2),
            )
        ]
        contexts = {'place/exact': {'line': 1, 'line+neighbor': 1, 'edited+neighbor': 1, 'edited': 1}}
        reviews = {
            'all': dict(total=2),
            '1': dict(total=1),
            '1/place/exact': dict(total=1, transcription=1, decision=0),
            '2/place/exact': dict(total=1, transcription=1, decision=1),
        }
        counts = method_counts(readings, contexts, reviews)
        self.assertEqual(
            counts['place', 'exact'],
            Counter(
                mention_supported=2,
                text_supported=1,
                mention_candidate=3,
                reported=2,
                traced_union=4,
                line_agrees=2,
                neighbor_only=1,
                neither=1,
                reviewed=2,
                transcription_agrees=2,
                decision_agrees=1,
            ),
        )

    def test_require_complete_explicit_prefix_and_inflection(self):
        def test(written='ab-ba-ta', norm='Aba,ta', morph='~,ta'):
            return boundaries('ab-ba', written, 'Aba', norm, morph)

        self.assertTrue(test())
        self.assertFalse(test('x-ab-ba-ta'))
        self.assertFalse(test('ab-bata'))
        self.assertFalse(test('ab-ba-'))
        self.assertFalse(test(morph='~'))
        self.assertFalse(test(morph='~,'))
        self.assertFalse(test(norm='Aba,eše'))
        self.assertFalse(test(norm='Other,ta'))

    def test_qualified_preserves_multiple_editorial_marks(self):
        self.assertEqual(
            editorial_marks(dict(raw='[lu2]#?', readings=[dict(frag='⸢lu₂⸣')])),
            ['damage', 'restoration', 'uncertain'],
        )
        self.assertEqual(editorial_marks(dict(raw='lu2', readings=[])), ['context'])
        with self.assertRaises(ValueError):
            selection(status='conflict', include_marked=True)

    def test_master_instances_check_namespace_and_retain_multiple_labels(self):
        group = {('A[0]PN', 'a'), ('A[1]PN', 'a')}
        lines = [
            b'  "instances": {',
            b'    "sux.r1": [',
            b'      "other:P1.1.1",',
            b'      "epsd2/admin/ur3:P1.1.1",',
            b'      "epsd2/admin/ur3:P2.1.1"',
            b'  }',
        ]
        self.assertEqual(instances(lines, {'sux.r1': group}, {'P1'}), {'P1.1.1': group})
        with self.assertRaises(ValueError):
            instances(lines[:-1], {'sux.r1': group}, {'P1'})


@unittest.skipUnless(
    os.getenv('GIRSU_NAMES_DB') and os.getenv('GIRSU_LEXICAL_DB'), 'release indexes required'
)
class EvidenceCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = cls.enterClassContext(
            Index(os.environ['GIRSU_NAMES_DB'], os.environ['GIRSU_LEXICAL_DB'])
        )

    def one(self, sid, owner):
        (row,) = self.g.search(source=sid, owner=owner, status='all')
        return row

    def test_occurrence_base_has_direct_accounting_and_no_supplement(self):
        for source, owner, raw, label, ref, role in (
            ('P100162', 'm2', 'ur-{d}ig-alim', 'Urigalim', 'P100162.9.2', 'source'),
            ('P100146', 'm4', 'szuszin{ki}', 'Šušin', 'P100146.9.1', 'destination'),
        ):
            row = self.one(source, owner)
            self.assertEqual((row['raw'], row['method'], row['normalized']), (raw, 'base', label))
            self.assertEqual(row['characters'], [0, len(raw)])
            self.assertEqual(row['readings'][0]['ref'], ref)
            self.assertTrue(row['readings'][0]['local_text'].startswith(raw + '-'))
            self.assertTrue(row['readings'][0]['morph'].startswith('~,'))
            self.assertEqual(self.g.count(id=row['id'], role=role, entry='entry2'), 1)
            self.assertFalse(
                any(
                    a['ref'] == ref
                    for r in self.g.search(source=source, origin='text')
                    for a in r['readings']
                    if not a['part']
                )
            )
            self.assertTrue(self.g.inspect(row['id'])['lexical']['pieces'])

    def test_several_owners_same_written_word(self):
        for owner, entry in (('m7', 'e21'), ('m9', 'e22'), ('m11', 'e23')):
            row = self.one('P210021', owner)
            self.assertEqual(row['readings'][0]['ref'], 'P210021.25.2')
            self.assertEqual({a['entry'] for a in row['accounting']}, {entry})

    def test_variant_base_needs_same_entry_with_separate_uninflected_witness(self):
        row = self.one('P100163', 'm7')
        self.assertEqual(row['method'], 'attested_base')
        word = row['readings'][0]
        self.assertEqual((word['ref'], word['base']), ('P100163.10.2', 'niŋ₂-u₂-rum'))
        other = word['base_witness']
        self.assertEqual(
            (other['ref'], other['form'], other['morph']), ('P100197.5.3', 'nig₂-u₂-rum', '~')
        )
        self.assertEqual(other['entry_id'], word['entry_id'])
        self.assertEqual(other['base'], word['base'])

    def test_never_complete_an_uncertain_or_unrelated_prefix(self):
        for source, owner in [
            ('P205536', 'm3'),
            ('P202088', 'm4'),
            ('P131404', 'm2'),
            ('P128334', 'm4'),
            ('P109952', 'm59'),
            ('P115144', 'm3'),
        ]:
            with self.subTest(source=source):
                row = self.one(source, owner)
                self.assertIsNone(row['normalized'])
                self.assertNotIn('characters', row)

    def test_lexical_base_has_no_site_or_temple_authority(self):
        for src, owner, label in [
            ('P100860', 'm1', 'egal'),
            ('P105783', 'm2', 'ekišibak'),
            ('P107003', 'm1', 'aʾabak'),
        ]:
            row = self.one(src, owner)
            self.assertEqual(
                (row['normalized'], row['level'], row['method']), (label, 'lexical', 'base_description')
            )
            self.assertEqual(row['readings'][0]['pos'], 'N')
            self.assertNotIn('gazetteer', row['readings'][0])

    def test_whole_segmented_word_or_complete_sequence(self):
        row = self.one('P111538', 'm3')
        self.assertEqual((row['normalized'], row['method']), ('LuBaba', 'segmented'))
        self.assertEqual(row['end'] - row['start'], 2)
        self.assertEqual(self.one('P102230', 'm14')['method'], 'embedded')
        self.assertEqual(self.one('P102533', 'm12')['method'], 'crossing')
        self.assertIsNone(self.one('P114744', 'm52')['normalized'])
        q = dict(source='P101930', owner='m3', level='sequence')
        self.assertEqual(self.g.count(**q, name='idub e2-duru5 {d}nin-mar{ki}'), 1)
        self.assertFalse(self.g.count(**q, name='idub {d}nin-mar{ki} e2-duru5'))
        self.assertFalse(self.g.count(**q, name='idub eduru'))

    def test_marked_is_explicitly_opt_in_and_remains_a_candidate(self):
        q = dict(source='P100144', owner='m7', name='Urninazu')
        self.assertFalse(self.g.count(**q))
        (row,) = self.g.search(**q, include_marked=True)
        self.assertEqual(
            (row['normalized'], row['reported'], row['status']), (None, 'Urninazu', 'candidate')
        )
        self.assertEqual(row['raw'], 'ur-{d}[nin-a-zu]')
        self.assertIn('restoration', row['editorial'])
        self.assertFalse(self.g.count(**q, normalized='Urninazu', include_marked=True))
        self.assertFalse(self.g.count(source='P128545', owner='m4', include_marked=True))

    def test_gdl_flags_supplement_visible_marks_across_categories(self):
        for sid, owner, ref in [
            ('P117631', 'm2', 'P117631.6.2'),
            ('P109896', 'm44', 'P109896.147.2'),
            ('P114911', 'm4', 'P114911.7.3'),
            ('P100858', 'm14', 'P100858.32.1'),
        ]:
            row = self.one(sid, owner)
            self.assertEqual(row['status'], 'candidate')
            self.assertIsNone(row['normalized'])
            self.assertIn('uncertain', row['editorial'])
            self.assertNotIn('?', row['raw'])
            self.assertEqual([r['ref'] for r in row['readings'] if r.get('sign_flags')], [ref])
            self.assertFalse(self.g.count(id=row['id']))
        self.assertIn('damage', row['editorial'])
        self.assertEqual(row['readings'][0]['sign_flags'], [dict(sign=ref + '.0', flag='queried')])
        self.assertFalse(
            self.g.count(
                source='P109896',
                category='deity',
                raw='{d}nansze',
                line=self.one('P109896', 'm44')['line'],
            )
        )

    def test_word_boundaries_do_not_extend_local_name(self):
        for owner, label in [('m8', 'Ki.ab.ba'), ('m9', 'Ki.lam')]:
            row = self.one('P132386', owner)
            self.assertEqual(
                (row['method'], row['status'], row['reported']), ('boundary', 'candidate', None)
            )
            self.assertEqual(row['readings'][0]['cf'], label)
            self.assertFalse(self.g.count(id=row['id'], include_marked=True))

    def test_shorter_search_form_has_a_separate_spelling_comparison(self):
        (row,) = self.g.search(word='P129868.13.2', comparison='boundary')
        self.assertEqual(
            (row['raw'], row['search_form'], row['normalized']), ('ur-mes-a', 'ur-mes', 'Ur.mes.a')
        )
        shorter = self.g.inspect(row['id'])['boundary']
        self.assertEqual(shorter['search_form'], 'ur-mes')
        self.assertTrue(shorter['parallels'])
        self.assertNotIn(
            row['readings'][0]['entry_id'], {p['entry_id'] for p in shorter['co_spellings']}
        )
        self.assertFalse(self.g.count(word='P100162.9.2', comparison='boundary'))

    def test_travel_to_nigin_and_the_nigin_canal(self):
        for source, owner in [('P110127', 'm65'), ('P111010', 'm12'), ('P340538', 'm7')]:
            (row,) = self.g.search(source=source, owner=owner, status='conflict', role='destination')
            self.assertEqual(row['method'], 'local_scope')
            self.assertEqual(row['readings'][0]['pos'], 'WN')
            self.assertEqual(row['search_form'], 'nigin6{ki}')
        (modifier,) = self.g.search(word='P108419.87.2', status='candidate', method='local_scope')
        self.assertIn('rel39', {field['owner'] for field in modifier['other_fields']})
        for sid, owner in [('P202745', 'm5'), ('P203300', 'm10'), ('P234833', 'm3')]:
            self.assertEqual(self.g.count(source=sid, owner=owner, pos='WN'), 1)

    def test_marked_spelling_only_matches_its_own_occurrence(self):
        for src, owner, tag in [
            ('P102766', 'm2', 'SN'),
            ('P110927', 'm4', 'PN'),
            ('P109881', 'm112', 'N'),
        ]:
            row = self.one(src, owner)
            q = dict(id=row['id'], name=row['raw'], include_marked=True)
            self.assertEqual(self.g.count(**q), 1)
            self.assertEqual(self.g.count(**q, pos=tag), 1)
            self.assertFalse(self.g.count(**q, pos='DN'))

    def test_preserve_glossary_disambiguators_on_components(self):
        for src, owner, tag, written in [
            ('P111316', 'm11', 'DN', '{d}nin-mar{ki}-ka'),
            ('P128446', 'm3', 'PN', 'ba-zi-ka'),
        ]:
            row = self.one(src, owner)
            self.assertEqual(self.g.count(id=row['id'], component=written, component_pos=tag), 1)
            self.assertTrue(
                any(chr(92) in (r['glossary_form'] or '') for r in row['readings'] if r['part'])
            )

    def test_open_writing_is_searchable_with_the_competing_tag(self):
        examples = [
            ('P100858', 'm2', 'ur-me:te-na', 'PN', 'conflict'),
            ('P226270', 'm4', 'e2 szesz-szesz-gar-ra-ka-ni', 'TN', 'candidate'),
            ('P110615', None, 'si-ma-num2{ki}', 'GN', 'unresolved'),
        ]
        for source, owner, raw, pos, status in examples:
            filters = dict(source=source, name=raw, pos=pos)
            if owner:
                filters['owner'] = owner
            row = next(self.g.search(**filters, status=status, raw=raw))
            self.assertIsNone(row['normalized'])
            self.assertEqual(self.g.count(id=row['id'], status='all', **filters), 1)
            self.assertFalse(self.g.count(id=row['id'], **filters))
            self.assertFalse(self.g.count(id=row['id'], name=raw, pos='DN', status='all'))

    def test_observed_parallels_do_not_transfer_across_tablets(self):
        row = self.one('P100866', 'm16')
        matches = self.g.inspect(row['id'])['parallels']
        self.assertTrue({'Atu[0]PN'} <= {p['headword'] for p in matches})
        self.assertTrue(any(p['headword'].endswith(']N') for p in matches))
        self.assertFalse(any(p['example'].startswith('P100866.') for p in matches))
        self.assertIsNone(row['normalized'])
        self.assertFalse(list(self.g.parallels('a-tu#', 'P100866')))

    def test_follow_the_full_field_from_a_shorter_mention(self):
        short = self.one('P100166', 'm18')
        self.assertEqual(short['status'], 'conflict')
        (outer,) = self.g.search(source='P100166', anchor='m18', pos='FN')
        self.assertEqual(outer['raw'], 'a-sza3 sirara6-he2-gal2')
        self.assertNotEqual(outer['owner'], 'm18')
        self.assertEqual(self.g.count(id=outer['id'], anchor='m18', via='contains', kind='place'), 1)
        self.assertFalse(self.g.count(id=outer['id'], anchor='m18', via='equal', kind='place'))
        related = self.g.inspect(short['id'])['related_expressions']
        self.assertIn((outer['id'], 'contains'), [(x['id'], x['scope']) for x in related])

    def test_sign_level_disagreement_and_manual_class(self):
        row = self.one('P115340', 'm8')
        self.assertEqual(row['status'], 'conflict')
        self.assertNotIn('form_witness', row)
        (word,) = [a for a in row['readings'] if a['kind'] == 'word']
        self.assertIn(['inanna', 'inana', 'MUŠ₃'], word['variant']['signs'])
        manual = self.g.inspect(self.one('P128545', 'm4')['id'])['manual']
        self.assertEqual((manual[0]['xpos'], manual[0]['segm']), ('PN', 'Adda[1]'))

    def test_multi_line_owner_keeps_distinct_word_references_and_paths(self):
        for src, owner, name, role, lines in [
            ('P106900', 'm16', 'Urutu', 'intermediary', {8, 11}),
            ('P207512', 'm1', 'Šuninšubur', 'seal_owner', {8, 14}),
        ]:
            mention = self.one(src, owner)
            self.assertIsNone(mention['normalized'])
            found = list(self.g.search(source=src, name=name, anchor=owner, via='piece', role=role))
            self.assertEqual({word['line'] for word in found}, lines)
            self.assertEqual(len(found), 2)
            self.assertEqual(
                {word['readings'][0]['ref'] for word in found}, {a['ref'] for a in mention['readings']}
            )
            for word in found:
                self.assertFalse(word['accounting'])
                self.assertIn(
                    ('piece', owner, role),
                    [(p['scope'], p['owner'], p['role']) for p in word['related_paths']],
                )
                self.assertFalse(self.g.count(id=word['id'], role=role))
        # A non-repeating member of a longer mention does not pass.
        self.assertFalse(self.g.count(source='P203105', anchor='m5', via='piece', category='person'))

    def test_conflict_can_be_a_single_untagged_part(self):
        row = self.one('P317633', 'm63')
        self.assertEqual((row['status'], row['normalized']), ('conflict', None))
        (alternative,) = row['differences']
        self.assertEqual(
            (alternative['ref'], alternative['form'], alternative['pos']),
            ('P317633.213.2', 'du₆-ga-tukur₂-a', 'X'),
        )
        self.assertEqual(self.one('P317633', 'm13')['status'], 'unresolved')

    def test_qualification_target_and_identity_are_retained(self):
        row = self.one('P102564', 'm1')
        self.assertEqual(
            {(q['id'], q['field']) for q in row['qualifications']}, {('q1', '/search_form')}
        )
        self.assertEqual(self.g.count(id=row['id'], qualification='ambiguous'), 1)
        self.assertIn('al-la-lu5?', self.g.inspect(row['id'])['context']['reasoning']['reason1']['text'])
        self.assertEqual({q['id'] for q in self.one('P109944', 'm11')['qualifications']}, {'q14', 'q16'})

    def test_dictionary_alternatives_preserve_suffixes_without_merging(self):
        (row,) = self.g.search(source='P101830', owner='m38', compare='Namzitara')
        self.assertEqual(row['normalized'], 'Nam.zi.tar')
        self.assertEqual(row['readings'][0]['morph'], '~,ra')
        options = {v['headword']: v['norms'] for v in row['co_spellings']}
        self.assertEqual(options['Nam.zi.tar[00]PN'], ['Nam.zi.tar,ra'])
        self.assertEqual(options['Namzitara[0]PN'], ['Namzitara'])
        self.assertEqual(options['Namzidtar[0]PN'], ['Namzidtar,ra'])
        self.assertFalse(self.g.count(id=row['id'], normalized='Namzitara'))
        self.assertFalse(self.g.count(id=row['id'], master='o0023865'))

    def test_distinguish_dictionary_and_same_word_master_links(self):
        if self.g.counts['master_word']:
            (nanna,) = self.g.search(word='P100145.9.3', pos='DN')
            master = nanna['readings'][0]['master']
            self.assertEqual(
                (master['form_id'], master['shared_form']), ('epsd2:o0046577.3', '{d}nanna')
            )
        kind = 'word' if self.g.counts['master_word'] else 'dictionary'
        for sid, basis in [('P100304', kind), ('P102119', 'dictionary')]:
            (row,) = self.g.search(source=sid, owner='m2', master='o0044774', reference='rla:4786')
            reading = row['readings'][0]
            self.assertEqual(reading['entry_id'], 'qpn:x000089650')
            self.assertEqual(reading['master']['entry_id'], 'epsd2:o0044774')
            self.assertEqual(reading['master']['basis'], basis)
            self.assertEqual('form_id' in reading['master'], basis == 'word')
            self.assertFalse(self.g.count(id=row['id'], authority='epsd2:o0044774'))
            self.assertNotIn('gazetteer', reading)
            self.assertIn('Guʾaba', row['references'][0]['citation'])

    def test_web_spellings_and_a_changed_effective_pos(self):
        self.assertEqual(self.g.count(alternate='UrSamanak'), 3)
        self.assertEqual(self.g.count(alternate='Simu', status='conflict'), 19)
        (item,) = self.g.search(source='P107040', owner='m5', status='all', alternate='Simu')
        self.assertEqual(item['status'], 'conflict')
        self.assertEqual(item['readings'][0]['epos'], 'SN')
        self.assertEqual(item['editions'][0]['epos'], 'PN')
        self.assertEqual(item['editions'][0]['ref'], item['readings'][0]['ref'])
        self.assertEqual(len(item['editions'][0]['web']['sha256']), 64)
        self.assertEqual(self.g.count(edition='epsd2/admin/ur3', edition_scope='web', status='all'), 37)

    def test_composite_alignment_with_two_different_word_ids(self):
        if not self.g.count(edition='etcsri', status='all') and not os.getenv('GIRSU_ROYAL_RESOURCES'):
            self.skipTest('build --resources required')
        row = self.one('P458279', 'm3')
        self.assertEqual(row['normalized'], 'Ur.šar₂.ur₃')
        self.assertEqual({e['ref'] for e in row['editions']}, {'Q008903.3.1', 'Q008903.4.1'})
        self.assertEqual(
            self.g.count(source='P458279', owner='m3', alternate='Uršarura', edition='etcsri'), 1
        )
        self.assertFalse(self.g.count(source='P226242', edition_scope='composite', status='all'))
        self.assertEqual(self.g.count(source='P226242', edition_scope='exemplar', status='candidate'), 2)
        opts = dict(source='P458279', word='Q008903.3.1', edition_scope='composite')
        self.assertEqual(self.g.count(**opts, edition='epsd2/royal', owner='m3'), 1)
        # The ETCSRI word uses the same ID for another reading. A GDL
        # qualification prevents this comparison from being offered.
        self.assertFalse(self.g.count(**opts, edition='etcsri', status='all'))
        self.assertFalse(self.g.count(**opts, text_id='Q000952'))
        pair = self.one('P226246', 'm6')
        self.assertEqual(
            {(p['ref'], p['cf']) for p in pair['editions']},
            {('Q000966.8.3', 'Akkad'), ('Q000966.8.3', 'Kiuri')},
        )
        self.assertIsNone(pair['normalized'])

    def test_seal_and_section_comparisons_keep_a_separate_scope(self):
        for sid, owner, scope, text, ref in [
            ('P525368', 'm1', 'seal_impression', 'P207667', 'P207667.9.1'),
            ('P109921', 'm7', 'section', 'P109921', 'P109921.16.2'),
        ]:
            with self.subTest(sid=sid):
                row = self.one(sid, owner)
                self.assertEqual(row['status'], 'candidate')
                self.assertIsNone(row['normalized'])
                opts = dict(id=row['id'], status='all', word=ref)
                self.assertEqual(self.g.count(**opts), 1)
                self.assertEqual(self.g.count(**opts, text_id=text, edition_scope=scope), 1)
                self.assertFalse(self.g.count(**opts, edition_scope='web'))

    def test_reassigned_identifier_and_museum_number(self):
        if not self.g.metadata.get('name_sources'):
            self.skipTest('additional edition links required')
        opts = dict(source='P361874', owner='m4')
        self.assertEqual(self.g.count(**opts, text_id='P518018', word='P518018.9.2'), 1)
        self.assertEqual(self.g.count(**opts, word='P518018.9.1', component='ašag'), 1)
        self.assertFalse(self.g.count(**opts, text_id='P361874', word='P518018.9.2'))
        self.assertFalse(self.g.count(**opts, word='P361874.9.2'))
        row = self.one('P361799', 'm2')
        self.assertEqual((row['normalized'], row['readings'][0]['ref']), ('Urnanše', 'P517954.4.2'))
        self.assertIn('P517955', row['references'][0]['citation'])
        self.assertIsNone(self.one('P362379', 'm1')['text_id'])
        self.assertEqual(self.one('P361969', 'm3')['status'], 'conflict')

    def test_catalogue_links_do_not_resolve_competing_references(self):
        row = next(self.g.search(source='P120218', status='all'))
        self.assertEqual({r['number'] for r in row['bdtns']}, {'017032', '038211'})
        self.assertFalse('bdtns' in self.g.inspect(row['id'])['links'])
        for number in ['017032', '038211']:
            self.assertEqual(self.g.count(id=row['id'], status='all', bdtns=number), 1)
        with self.assertRaises(ValueError):
            selection(bdtns='17032')
        item = next(self.g.search(source='P234827', status='all', bdtns='167988'))
        self.assertIn(('167988 dup?', 'blank'), [(r['raw'], r.get('assessment')) for r in item['bdtns']])

    def test_whole_phrase_precedes_member_homonyms(self):
        opts = dict(source='P100196', owner='m4', name='ašag i₃-si₂-na', pos='FN')
        self.assertEqual(self.g.count(**opts, authority='qpn:x000279570'), 1)
        self.assertFalse(self.g.count(**opts, authority='qpn:x000272300'))
        self.assertFalse(self.g.count(source='P100196', name='i₃-si₂-na ašag'))
        self.assertFalse(self.g.count(source='P116766', name='idub {geš}tir-gaba-gid₂-da-ta'))
        self.assertFalse(self.g.count(name='ašag Inanna', normalized='ašag Inanak'))
        self.assertEqual(self.g.count(normalized='ašag Inanak', source='P206399', owner='m2'), 1)

    def test_component_filters_must_match_one_member(self):
        opts = dict(source='P102230', pos='FN', component_pos='WN')
        self.assertEqual(self.g.count(**opts, word='P102230.39.2'), 1)
        self.assertFalse(self.g.count(**opts, word='P102230.39.1'))
        self.assertFalse(self.g.count(**opts, word='P102230.39.2', component='ašag'))
        with self.assertRaises(ValueError):
            selection(component='  ')
        opts = dict(source='P317633', status='unresolved', component='du6-bu-ra', component_pos='X')
        self.assertEqual(self.g.count(**opts, owner='m13', word='P317633.50.2'), 1)
        self.assertFalse(self.g.count(**opts, owner='m13', pos='FN'))
        self.assertEqual(
            self.g.count(source='P317633', owner='m63', word='P317633.213.2', status='conflict'), 1
        )

    def test_complete_groups_with_a_shorter_final_token(self):
        row = self.one('P133004', 'm3')
        self.assertEqual((row['raw'], row['normalized']), ('e2\nnam-ha-ni', 'e Namhani'))
        self.assertEqual([p['end'] for p in row['pieces']], [2, 9])
        self.assertEqual(row['readings'][-1]['local_text'], 'nam-ha-ni-me')
        whole = self.one('P100892', 'm4')
        self.assertEqual((whole['method'], whole['readings'][0]['pos']), ('base_phrase', 'AN'))
        self.assertEqual(len(whole['accounting']), 27)
        self.assertEqual({p['place_evidence'] for p in whole['accounting']}, {'ev24'})
        for sid, owner, part, tag, ref in [
            ('P110268', 'm3', 'u2-udu-a', 'PN', 'P110268.5.2'),
            ('P116773', 'm3', 'gu2-a-du10-ga', 'WN', 'P116773.4.3'),
        ]:
            q = dict(source=sid, owner=owner, component=part, word=ref)
            self.assertEqual(self.g.count(**q, component_pos=tag), 1)
            self.assertFalse(self.g.count(**q, component_pos='DN'))

    def test_evidence_for_a_wider_phrase_does_not_move_the_entry(self):
        opts = dict(source='P100166', anchor='m6', role='location', entry='entry11')
        (row,) = self.g.search(**opts, via='evidence')
        self.assertEqual(row['normalized'], 'ašag saharduba')
        self.assertFalse(row['accounting'])
        self.assertIn(
            ('contains', 'ev677'), [(p['scope'], p['place_evidence']) for p in row['related_paths']]
        )
        self.assertFalse(self.g.count(id=row['id'], entry='entry11', via='mention'))
        self.assertEqual(self.g.count(source='P100166', anchor='m18', via='evidence', pos='FN'), 1)
        self.assertEqual(
            self.g.count(source='P204297', role='source', via='contains', status='candidate'), 1
        )

    def test_qualified_paths_stay_separate(self):
        row = self.one('P205928', 'm4')
        self.assertEqual([p['qualifications'][0]['id'] for p in row['accounting']], ['q16'] * 4)
        self.assertEqual(
            self.g.count(id=row['id'], kind='relation_scope', path_qualification='ambiguous'), 1
        )
        self.assertFalse(self.g.count(id=row['id'], path_qualification='unresolved'))
        q = dict(source='P102391', owner='m1', path_qualification='ambiguous')
        self.assertFalse(self.g.count(**q, entry='entry1'))

    def test_year_formula_requires_a_clean_complete_date(self):
        (row,) = self.g.search(source='P116761', method='year_components')
        self.assertEqual((row['line'], row['normalized'], row['level']), (15, 'e Šara', 'sequence'))
        self.assertFalse(row['accounting'] or row['related_paths'])
        self.assertEqual(self.g.count(id=row['id'], component_pos='DN', reference='year:SS09'), 1)
        self.assertFalse(self.g.count(source='P116761', line=28, method='year_components'))
        self.assertFalse(self.g.count(source='P101985', method='year_components'))
        self.assertEqual(
            self.g.count(word='P100167.10.2', normalized='EnunugalAnak', reference='year'), 1
        )
        for word in ('P100927.11.2', 'P114055.9.4'):
            self.assertTrue(self.g.count(word=word, status='conflict', reference='year'))

    def test_competing_publication_readings(self):
        for word, code, category in [
            ('P379399.38.2', 'zanetti:26', 'place'),
            ('P319075.4.2', 'alivernini:2', 'place'),
            ('P102515.9.1', 'zanetti:7', 'place'),
            ('P110327.4.1', 'george-passage:430', 'institution'),
            ('P111163.32.1', 'borrelli:13', 'institution'),
            ('P114577.6.2', 'george-passage:762', 'person'),
        ]:
            with self.subTest(word=word):
                q = dict(word=word, reference=code, category=category)
                self.assertFalse(self.g.count(**q))
                self.assertTrue(self.g.count(**q, status='conflict'))
        (dada,) = self.g.search(source='P379399', word='P379399.38.2', category='place', status='all')
        self.assertEqual(dada['readings'][0]['headword'], 'ašag Dada[1]FN')
        self.assertEqual(self.one('P379399', 'm41')['category'], 'person')
        self.assertIsNone(self.one('P114566', 'm5')['reported'])
        self.assertEqual(self.g.count(source='P114744', owner='m56', component_pos='PN'), 1)
        (water,) = self.g.search(
            source='P108472', word='P108472.2.3', method='published_context', status='all'
        )
        self.assertEqual(water['status'], 'candidate')
        self.assertIsNone(water['normalized'])

    def test_unowned_personal_tag_with_only_contrary_local_mentions(self):
        for source, raw, head in [
            ('P100872', 'e2-sukkal-sze3', 'E₂.sukkal'),
            ('P110796', 'e2-gu-za-la2-me', 'E₂.gu.za.la₂'),
            ('P117121', 'an-ta-sur-ra', 'An.ta.sur'),
        ]:
            (row,) = self.g.search(
                source=source, raw=raw, category='person', method='class_parallel', status='candidate'
            )
            self.assertIsNone(row['normalized'])
            self.assertIsNone(row['owner'])
            (reading,) = row['readings']
            self.assertEqual((reading['cf'], reading['pos']), (head, 'PN'))
            self.assertTrue(
                self.g.count(authority=reading['entry_id'], status='conflict', method='class')
            )

    def test_notizia_points_to_the_particular_words_including_competing_class(self):
        hits = list(self.g.search(category='institution', status='all', reference='notizia'))
        all_pairs = list(self.g.search(name='House of Ur-DUN', status='all'))
        self.assertEqual(len(all_pairs), 100)
        self.assertLess({r['id'] for r in hits}, {r['id'] for r in all_pairs})
        self.assertEqual(self.g.count(name='House of Ur-DUN', status='all', reference='notizia'), 20)
        self.assertEqual(Counter(r['status'] for r in hits), {'supported': 16, 'candidate': 4})
        self.assertEqual(len({r['source'] for r in hits}), 19)
        self.assertEqual(
            {r['source'] for r in hits if r['status'] == 'candidate'},
            {'P204468', 'P203324', 'P205960', 'P406355'},
        )
        self.assertTrue(
            all(r['category'] == 'institution' for r in self.g.search(name='House of Ur-DUN'))
        )
        (pn,) = self.g.search(reference='notizia:8')
        self.assertEqual((pn['source'], pn['category']), ('P318609', 'person'))

    def test_greco_edition_differences_do_not_become_resolved_phrases(self):
        for src, owner, code in [('P110672', 'm1', 'greco:12'), ('P114723', 'm21', 'greco:21')]:
            row = self.one(src, owner)
            self.assertEqual(row['status'], 'conflict')
            self.assertIsNone(row['normalized'])
            self.assertEqual(self.g.count(id=row['id'], reference=code, status='conflict'), 1)
            self.assertTrue(row['readings'])
        self.assertFalse(self.g.count(source='P115383', owner='m1', level='name'))

    def test_publication_labels_are_passage_specific(self):
        self.assertEqual(self.g.count(reference='greco', status='all'), 27)
        self.assertEqual(self.g.count(reference='greco-note', status='all'), 2)
        people = list(self.g.search(reference='greco-person', status='all'))
        self.assertEqual(len(people), 264)
        self.assertEqual(
            Counter(a['alignment'] for row in people for a in row['references'] if a['reader_label']),
            {'same': 203, 'different': 61},
        )
        atu = list(self.g.search(alternate='Atu', reference='greco-person', status='all'))
        self.assertEqual(len(atu), 5)
        self.assertTrue(all(r['status'] == 'conflict' and not r['normalized'] for r in atu))
        self.assertFalse(self.g.count(alternate='Atu', edition='etcsri', status='all'))
        self.assertEqual(self.g.count(reference='greco-person:5', alternate='Inu’u', status='all'), 1)

    def test_flag_the_title_only_mention_without_removing_its_role(self):
        row = self.one('P130362', 'm3')
        self.assertEqual((row['method'], row['status']), ('title', 'conflict'))
        self.assertEqual(row['readings'][0]['pos'], 'PN')
        self.assertTrue(row['accounting'])
        self.assertIn('rel15', [f['owner'] for f in row['other_fields']])
        self.assertEqual(self.one('P130362', 'm1')['method'], 'class')

    def test_cited_labels_are_comparisons_only_on_other_tablets(self):
        row = self.one('P100206', 'm6')
        self.assertEqual(row['normalized'], 'A.hu')
        forms = {r['reader_label'] for r in row['translation_parallels']}
        self.assertTrue({'Aḫua', 'Aḫu’a'} <= forms)
        for label in forms:
            self.assertEqual(self.g.count(id=row['id'], parallel_label=label), 1)
            self.assertFalse(self.g.count(id=row['id'], alternate=label))
        for reading in row['translation_parallels']:
            self.assertNotEqual(row['source'], reading['source'])
            self.assertEqual(
                self.g.count(
                    id=reading['example'],
                    word=reading['ref'],
                    alternate=reading['reader_label'],
                    reference=reading['code'],
                ),
                1,
            )

    def test_vocabulary_comparisons_do_not_override_conflicts(self):
        for sid, owner, route in [
            ('P107190', 'm1', 'aform'),
            ('P100858', 'm8', 'group'),
            ('P115340', 'm8', 'attested'),
            ('P115340', 'm8', 'variant'),
            ('P145642', 'm4', 'prefix'),
        ]:
            q = dict(source=sid, owner=owner, comparison=route)
            self.assertEqual(self.g.count(**q, status='conflict'), 1)
            self.assertFalse(self.g.count(**q))
        with self.assertRaises(ValueError):
            selection(comparison='unknown')

    def test_variant_agreement_retains_both_readings_and_the_independent_word(self):
        row = self.one('P102080', 'm4')
        self.assertEqual(
            (row['raw'], row['normalized'], row['method']),
            ('inim-{d}inanna', 'InimInanakak', 'attested_variant'),
        )
        self.assertEqual(row['form_witness']['form'], 'inim-{d}inanna')
        self.assertNotEqual(row['form_witness']['source'], row['source'])
        self.assertEqual(row['form_witness']['compared_ref'], 'P102080.8.4')
        self.assertEqual(row['differences'][0]['form'], 'inim-{d}inana')
        self.assertEqual(row['readings'][0]['match'], 'conflict')
        self.assertEqual(row['readings'][0]['variant']['signs'], [['inanna', 'inana', 'MUŠ₃']])
        self.assertEqual(row['form_witness']['sense_id'], row['readings'][0]['sense_id'])
        self.assertTrue(self.g.count(id=row['id'], comparison='attested'))
        # A proposed sign agreement still fails when the complete forms
        # have competing senses or the only independent reading is damaged.
        self.assertFalse(self.g.count(source='P115340', owner='m8'))
        self.assertFalse(self.g.count(source='P116375', owner='m2'))
        self.assertFalse(self.g.count(raw='lu2-{d}inanna', method='attested_variant'))

    def test_variant_with_a_direct_whole_phrase_or_two_separate_words(self):
        for src, owner, label, tag in [
            ('P100893', 'm3', 'ašag Inanak', 'FN'),
            ('P101940', 'm9', 'eduru Inanak', 'SN'),
            ('P110238', 'm15', 'idub InimInanakak', 'AN'),
        ]:
            (row,) = self.g.search(source=src, owner=owner, method='attested_variant', pos=tag)
            self.assertEqual((row['normalized'], row['level']), (label, 'name'))
            self.assertEqual([a['part'] for a in row['readings']], [0, 1, 2])
            self.assertEqual(row['readings'][0]['kind'], 'psu')
        (row,) = self.g.search(
            source='P108653', owner='m14', component_pos='DN', role='reference_location'
        )
        self.assertEqual(
            (row['category'], row['normalized'], row['level']), ('place', 'e Inanak', 'sequence')
        )
        self.assertIn('inana[goddess]N', {v['headword'] for v in row['dictionary_options']})
        self.assertEqual([r['pos'] for r in row['readings']], ['N', 'DN'])
        self.assertTrue(
            self.g.count(source='P100949', category='institution', component='Inanak', level='sequence')
        )
        self.assertTrue(
            self.g.count(source='P120695', pos='SN', raw='nigin6{ki}', method='attested_variant')
        )

    def test_temple_edition_comparisons_keep_the_reconstruction_in_provenance(self):
        opts = dict(edition_scope='temple_parallel', word='Q000964.7.1')
        self.assertFalse(self.g.count(**opts))
        if self.g.count(**opts, status='all'):
            self.assertEqual(self.g.count(**opts, status='candidate'), 46)
            (row,) = self.g.search(**opts, status='candidate', source='P432175')
            self.assertEqual({e['project'] for e in row['editions']}, {'etcsri', 'epsd2/royal'})
            for entry in row['editions']:
                self.assertEqual(entry['temple_parallel']['witness'], 'composite')
                self.assertIn('reconstruction', entry['temple_parallel'])

    def test_catalogue_and_translation_have_different_scopes(self):
        q = dict(source='P110592', reference='itt2', alternate='A-geštin-na')
        self.assertEqual(self.g.count(**q, status='all'), 56)
        row = next(self.g.search(**q, status='conflict'))
        self.assertIn('vinegar', [r['gw'] for r in row['readings']])
        self.assertIn(('itt2:723', 'document'), [(r['code'], r['scope']) for r in row['references']])
        self.assertFalse(self.g.count(reference='basket'))
        self.assertEqual(self.g.count(reference='basket', status='all', category='place'), 35)
        self.assertEqual(self.g.count(reference='li', source='P114704'), 4)
        self.assertFalse(self.g.count(reference='li', source='P134286'))

    def test_tiras_retains_the_alternative_at_the_exact_line(self):
        self.assertEqual(self.g.count(reference='notizia12', status='all'), 24)
        (row,) = self.g.search(reference='notizia12', word='P405912.6.3', pos='FN')
        self.assertEqual(row['normalized'], 'ašag Uludi')
        label = 'field of Uludi/the lamentation singer'
        self.assertTrue(self.g.count(id=row['id'], reference='notizia12:edition', alternate=label))
        self.assertFalse(self.g.count(id=row['id'], reference='notizia12:B', alternate=label))
        self.assertTrue(self.g.count(reference='notizia12:A', word='P114744.94.2', component_pos='WN'))

    def test_schrakamp_variant_preserves_the_two_written_forms(self):
        opts = dict(reference='schrakamp', alternate='e-dam-DUN{ki}')
        self.assertEqual(self.g.count(**opts, status='all'), 2)
        (supported,) = self.g.search(**opts)
        self.assertEqual((supported['source'], supported['normalized']), ('P132995', 'E.dam.šah₂'))
        self.assertNotIn('gazetteer', supported['readings'][0])
        (marked,) = self.g.search(**opts, status='candidate')
        self.assertEqual((marked['source'], marked['normalized']), ('P110537', None))
        self.assertIn('!', marked['raw'])
        self.assertEqual(
            next(r['ref'] for r in marked['references'] if r['code'] == 'schrakamp:668'), 'P110537.32.1'
        )

    def test_comparisons_retain_source_scope_and_selected_lines(self):
        seal = self.one('P207512', 'm1')
        item = next(b for b in seal['references'] if b['code'] == 'cbt2:21713.m1')
        self.assertEqual(
            (item['scope'], item['comparison'], item['selected_lines']), ('document', 'seal_only', [14])
        )
        self.assertEqual(set(item['line_sha256']), {'8', '14'})
        self.assertFalse(seal['normalized'])
        (garden,) = self.g.search(source='P374648', reference='greco-garden', status='all')
        item = next(b for b in garden['references'] if b['code'] == 'greco-garden:kisura')
        self.assertEqual((item['scope'], item['designation']), ('document', 'whole'))
        loan = next(self.g.search(source='P100859', reference='notizia22', status='all'))
        self.assertIn('table', [b['scope'] for b in loan['references']])

    def test_bdtns_compares_an_unanalysed_last_word(self):
        self.assertEqual(self.g.count(reference='bdtns-spelling', status='all'), 125)
        (row,) = self.g.search(
            source='P317633',
            owner='m63',
            status='conflict',
            reference='bdtns-spelling',
            word='P317633.213.2',
            alternate='du₆-ga-tukur₂-a',
        )
        self.assertIn('gu7', row['raw'])
        self.assertFalse(row['normalized'])
        self.assertEqual(row['differences'][0]['pos'], 'X')
        self.assertFalse(self.g.count(id=row['id'], status='all', reference='bdtns-spelling:031716'))

    def test_third_masked_sample_including_reassigned_publication_numbers(self):
        if not self.g.metadata.get('name_sources'):
            self.skipTest('additional edition links required')
        path = build.HERE / 'validation/review3.tsv'
        with path.open(encoding='utf-8') as stream:
            cases = list(csv.DictReader(stream, delimiter='\t'))
        self.assertEqual(len({r['case'] for r in cases}), 72)
        for case in cases:
            with self.subTest(case=case['case']):
                matches = self.g.search(
                    source=case['source'],
                    category=case['category'],
                    line=int(case['line']),
                    status='all',
                )
                (r,) = [
                    m
                    for m in matches
                    if m['owner'] == (case['owner'] or None)
                    and m['start'] == int(case['start'])
                    and m['end'] == int(case['end'])
                ]
                words = [a for a in r['readings'] if a['kind'] == 'word']
                for key, column in [('ref', 'refs'), ('cf', 'cf'), ('pos', 'pos')]:
                    self.assertEqual(' '.join(a[key] for a in words), case[column])
                actual = (
                    r['level']
                    if r['status'] == 'supported'
                    else 'qualified'
                    if r['reported']
                    else r['status']
                )
                self.assertEqual(
                    actual, {'open': 'candidate'}.get(case['assessment'], case['assessment'])
                )

    def test_unowned_purpose_and_kinship_labels_remain_open(self):
        for ref, kind in [
            ('P135656.6.1', 'purpose'),
            ('P133247.6.1', 'purpose'),
            ('P101952.4.1', 'relation_value'),
            ('P101979.8.1', 'relation'),
            ('P110128.10.2', 'action'),
        ]:
            (row,) = self.g.search(word=ref, status='candidate', origin='text')
            self.assertIn(kind, [f['kind'] for f in row['other_fields']])
            self.assertIsNone(row['normalized'])
        for source in ('P102520', 'P113340'):
            self.assertTrue(self.g.count(source=source, raw='szesz-a-ni', pos='PN', origin='mention'))

    def test_gabbay_gardens_and_gates_are_not_automatic_identifications(self):
        self.assertEqual(self.g.count(reference='gabbay', status='all'), 30)
        for ref, pos in [('P108976.7.2', 'PN'), ('P111531.7.3', 'SN'), ('P109901.95.4', 'N')]:
            (row,) = self.g.search(reference='gabbay', word=ref, status='conflict')
            self.assertIn((ref, pos), [(a['ref'], a['pos']) for a in row['readings']])
            self.assertIsNone(row['normalized'])
        self.assertTrue(self.g.count(reference='gabbay', word='P113442.12.2', level='sequence'))

    def test_british_museum_roles_are_document_comparisons(self):
        q = dict(source='P101930', reference='cbt2')
        (bazi,) = self.g.search(**q, role='source', alternate='Bazi')
        (atu,) = self.g.search(**q, role='recipient', alternate='Atu', status='conflict')
        self.assertEqual((bazi['owner'], atu['owner']), ('m4', 'm5'))
        self.assertIn(
            ('cbt2:17928.m5', 'document'), [(r['code'], r['scope']) for r in atu['references']]
        )
        self.assertIsNone(atu['normalized'])
        self.assertFalse(self.g.count(**q, role='source', alternate='Atu', status='all'))

    def test_split_mentions_keep_individual_addresses(self):
        q = dict(source='P203454', owner='m1', status='unresolved', role='source', reference='cbt2')
        (row,) = self.g.search(**q, line=7)
        self.assertIsNone(row['line'])
        self.assertEqual([p['line'] for p in row['pieces']], [7, 7, 8])
        self.assertEqual(self.g.count(**q, line=8), 1)
        self.assertFalse(self.g.count(**q, line=9))
        self.assertFalse(self.g.count(reference='cbt2', source='P106900', owner='m16', status='all'))

    def test_masked_word_refs_and_forms(self):
        # The second review transcribed individual words even when a whole
        # phrase exists. The independent assessments remain in the file.
        path = build.HERE / 'validation/review2.tsv'
        with path.open(encoding='utf-8') as stream:
            cases = list(csv.DictReader(stream, delimiter='\t'))
        self.assertEqual(len({r['case'] for r in cases}), 128)
        for case in cases:
            with self.subTest(case=case['case']):
                row = self.one(case['source'], case['owner'])
                self.assertEqual(row['category'], case['category'])
                self.assertEqual(
                    [row[k] for k in ('line', 'start', 'end')],
                    [int(case[k]) for k in ('line', 'start', 'end')],
                )
                words = [a for a in row['readings'] if a['kind'] == 'word']
                for key, column in [('ref', 'refs'), ('cf', 'cf'), ('pos', 'pos')]:
                    self.assertEqual(' '.join(a[key] for a in words), case[column])
                if case['assessment'] == 'qualified':
                    self.assertTrue(row['reported'])
                    self.assertIsNone(row['normalized'])
                if case['assessment'] == 'variant':
                    self.assertEqual(row['method'], 'attested_base')
                    self.assertEqual(words[0]['base_witness']['base'], words[0]['base'])
