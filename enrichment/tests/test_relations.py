"""Regression cases for documentary references and the published concordances."""
from collections import Counter
import json
import unittest

from enrichment.acquire.relations import Catalogue, Field, inventory_parts, p_notes, seal_notes, build
from enrichment.acquire.relations_casts import TABLE, FIRTH_TITLE
from enrichment.acquire.relations_legal import CULBERTSON, MOLINA, DOI, table
from enrichment.acquire.relations_notizia import MAYER, NABU, NISABA
from enrichment.acquire.relations_expenses import comparable_date
from enrichment.acquire.relations_allred import DISS, LABOR, REVISITED
from enrichment.acquire.relations_such import KEY as SUCH
from enrichment.common import CONFIDENCE, ROOT, read


def sample(n, inventory, owner=1, **fields):
    row = dict(id=n, museum_no=inventory, collections=[dict(collection_id=owner)], **fields)
    return f'P{n:06}', row, row


def evidence(name):
    rows = list(read(ROOT/'evidence'/(name+'.jsonl.gz')))
    ids = [r['source_id'] for r in rows]
    if ids != sorted(set(ids)):
        raise AssertionError(f'Unsorted or repeated identifiers in {name}')
    return dict(zip(ids, rows))


class CatalogueTest(unittest.TestCase):
    def test_components(self):
        parts = list(inventory_parts('P700001', 'Ist L 00032 + 00033 (+) 00035 & ?'))
        self.assertEqual([x['name'] for x in parts[:3]], ['Ist L 00032', 'Ist L 00033', 'Ist L 00035'])
        self.assertEqual(parts[2]['status'], 'candidate')
        self.assertEqual(parts[3]['status'], 'unresolved')
        self.assertEqual(parts[1]['expanded_from'], '00033')
        self.assertFalse(list(inventory_parts('P700001', 'SM 1909.05.214')))

    def test_field_guard(self):
        field = Field('cdli_comments', '/cdli_comments', 'Number P111111')
        with self.assertRaises(ValueError):
            field.cite('P222222')

    def test_numbers_are_scoped(self):
        cat = Catalogue([sample(700001, 'BM 000032'), sample(700002, 'BM 000031', 2),
                         sample(700003, 'BM 000034'), sample(700004, 'BM 000034')])
        self.assertIsNone(cat.resolve('P700001', 'BM 000031'))
        self.assertIsNone(cat.resolve('P700001', 'BM 000034'))
        self.assertIsNone(cat.resolve('P700001', 'BM 32'))
        p_notes(cat, 'P700001', Field('cdli_comments', '/cdli_comments',
                                      'P700001P700001 P7000020 P 700003 P700004 P700004'))
        rel, = cat.out['P700001']['relations']
        self.assertEqual((rel['target'], rel['status']), ('P700004', 'unresolved'))

    def test_seal_suffix(self):
        cat = Catalogue([sample(700001, 'BM 000032'), sample(700002, 'BM 000033', seal_no='S003076')])
        seal_notes(cat, 'P700001', Field('seal_information', '/seal_information', 'cf. S003076a'))
        rel, = cat.out['P700001']['relations']
        self.assertEqual(rel['target'], 'S003076a')
        self.assertEqual(rel['status'], 'unresolved')

    def test_unmatched_and_historical(self):
        pid, row, _ = sample(700001, 'BM 000032', cdli_comments='P700005')
        cat = build([(pid, row, None)])
        result, = cat.rows()
        self.assertEqual(result['details']['scope'], 'historical')
        self.assertEqual(result['status'], 'unresolved')
        self.assertFalse(result['relations'][0]['target_in_corpus'])


class EvidenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalogue = evidence('relations')
        cls.firth = evidence('relations_firth')
        cls.hilgert = evidence('relations_hilgert')
        cls.keibi = evidence('relations_keibi')
        cls.culb = evidence('relations_culbertson')
        cls.molina = evidence('relations_molina')
        cls.notizia = evidence('relations_notizia')
        cls.nisaba22 = evidence('relations_nisaba22')
        cls.expenses = evidence('relations_expenses')
        cls.allred = evidence('relations_allred')
        cls.englund = evidence('relations_englund')
        cls.dossiers = evidence('relations_dossiers')
        cls.avsar = evidence('relations_avsar')
        cls.notizia2022 = evidence('relations_notizia2022')
        cls.jagersma = evidence('relations_jagersma')
        cls.arrim = evidence('relations_arrim')
        cls.cusas16 = evidence('relations_cusas16')
        cls.chronology = evidence('relations_chronology')
        cls.routes = evidence('relations_routes')
        cls.accounts = evidence('relations_accounts')
        cls.veldhuis = evidence('relations_veldhuis')
        cls.groups = evidence('relations_groups')
        cls.such = evidence('relations_such')

    def test_no_redirects(self):
        for rows in [self.catalogue, self.firth, self.hilgert, self.keibi, self.culb, self.molina,
                     self.notizia, self.such, self.expenses, self.nisaba22, self.allred, self.englund,
                     self.dossiers, self.avsar, self.notizia2022, self.jagersma, self.arrim,
                     self.cusas16, self.chronology, self.routes, self.accounts, self.veldhuis, self.groups]:
            for pid, row in rows.items():
                self.assertIn(row['status'], CONFIDENCE)
                for rel in row.get('relations', []):
                    self.assertIs(rel['identity_merge'], False)
                    self.assertIn(rel['status'], CONFIDENCE)
                    self.assertNotEqual(pid, rel['target'])

    def test_group_sizes_and_repeated_labels(self):
        a = self.groups
        self.assertEqual(len(a), 454)
        entries = [x for row in a.values() for x in row['details']['occurrences']]
        self.assertEqual(len(entries), 455)
        self.assertEqual(sum('group_counts' in x for x in entries), 57)
        self.assertEqual(len(a['P128051']['details']['occurrences']), 2)
        for pid, values in [('P127674', ['[x]+5']), ('P128498', ['80','20']),
                            ('P131273', ['2','6','7','25'])]:
            item, = a[pid]['details']['occurrences']
            self.assertEqual(item['group_counts']['values'], values)
        self.assertEqual(a['P135249']['status'], 'candidate')
        self.assertEqual(a['P135253']['status'], 'asserted')
        self.assertEqual(a['P135253']['resources'][0]['status'], 'candidate')
        self.assertEqual(a['P120133']['issues'][0]['kind'], 'publication_locator_conflict')
        outside = json.loads((ROOT/'inputs'/'joins_outside.json').read_text(encoding='utf-8'))
        extra = {r['source_id']: r for r in outside}
        self.assertEqual(extra['P110209']['status'], 'candidate')
        self.assertEqual(extra['P110209']['identifiers'][1]['value'], '001207')
        self.assertNotIn('P110209', a)
        self.assertNotIn('P105407', self.dossiers)

    def test_veldhuis_competing_joins(self):
        a = self.veldhuis
        self.assertEqual(len(a), 36)
        self.assertEqual({pid for pid in a if a[pid]['status'] == 'candidate'},
                         {'P110490','P110491','P209838'})
        joins = [x for x in a['P133571']['relations'] if x['kind'] == 'possible_join']
        self.assertEqual({x['target'] for x in joins}, {'P110763','P110891'})
        for x in joins:
            self.assertEqual(x['status'], 'candidate')
            self.assertNotEqual(x['target'], x['competing_partner'])
            self.assertIn('P133571', [y['target'] for y in a[x['target']]['relations']])
        self.assertEqual(a['P110863']['relations'][0]['target'], 'P133553')
        self.assertEqual(a['P110728']['relations'][0]['status'], 'candidate')
        self.assertEqual(a['P110490']['details']['passage_check']['pdf_page'], 8282)
        self.assertEqual(a['P110491']['details']['passage_check']['pdf_page'], 25636)
        self.assertEqual(a['P110861']['issues'][0]['dates'], ['ŠS 7/viii/-'])
        self.assertEqual(a['P107128']['issues'][0]['source_pointer'], '/accounting_period')
        self.assertEqual(sum(r.get('face') == 'seal' for row in a.values()
                             for r in row.get('resources', [])), 15)

    def test_multimonth_accounts_and_officials(self):
        a = self.accounts
        self.assertEqual(len(a), 37)
        m = {pid: x for pid, row in a.items() for x in row['details']['occurrences']
             if x.get('table') == 'M'}
        self.assertEqual(len(m), 23)
        self.assertEqual(m['P114704']['numbered_subsections'], 4)
        self.assertEqual(m['P203779']['numbered_subsections'], 18)
        self.assertEqual(m['P203779']['district']['status'], 'unresolved')
        self.assertEqual(m['P135749']['district']['label'], 'Guabba')
        self.assertEqual(m['P135749']['station']['label'], 'Hurim')
        self.assertEqual(m['P119650']['commodities'], ['bread', 'flour'])
        self.assertEqual(a['P203779']['relations'][0]['target'], 'P207303')
        self.assertEqual(a['P133570']['relations'][0]['target'], 'P110706')
        self.assertEqual(a['P133570']['relations'][0]['status'], 'candidate')
        self.assertEqual(a['P110891']['status'], 'asserted')
        self.assertEqual(self.routes['P110891']['status'], 'candidate')
        self.assertEqual(a['P110891']['details']['cited_as'], 'TCTI 1, 1021+1022')
        self.assertEqual(a['P127698']['issues'][0]['dates'], ['-/vi/-'])
        self.assertEqual(len(a['P141935']['details']['anchors']), 2)
        self.assertEqual(a['P133592']['resources'][1]['language'], 'Italian')

    def test_journeys_and_complementary_records(self):
        a = self.routes
        self.assertEqual(len(a), 106)
        pairs = [(pid, x) for pid, row in a.items() for x in row.get('relations', [])
                 if x['kind']=='complementary_document']
        self.assertEqual(len(pairs), 18)
        self.assertEqual({pid for pid, x in pairs if x['status']=='candidate'}, {'P406050','P206127'})
        for pid, x in pairs:
            self.assertIn(pid, [r['target'] for r in a[x['target']]['relations']])
        self.assertEqual(a['P108940']['relations'][0]['kind'], 'possible_same_caravan')
        self.assertEqual(a['P108940']['relations'][0]['status'], 'candidate')
        self.assertEqual(a['P108833']['details']['seal_reading']['owner'], 'Nūr-ilī')
        self.assertEqual(a['P406490']['relations'][0]['target'], 'P315958')
        self.assertEqual(a['P406490']['issues'][0]['kind'], 'route_difference_within_work')
        self.assertEqual(a['P136215']['details']['dimensions_as_printed'],
                         dict(value='47×34×19', unit_specified=False, reference='p. 26 n. 53'))

    def test_routes_readings_and_proposed_stations(self):
        a = self.routes
        self.assertEqual([(r['kind'],r['language'],r['reference']) for r in a['P201274']['resources']],
                         [('transliteration', 'Sumerian', 'pp. 86–87'), ('translation', 'Italian', 'p. 87')])
        self.assertEqual(a['P110891']['status'], 'candidate')
        self.assertEqual(a['P110891']['details']['name_locators']['Puzur-Hāli'], 'obv. iv′ 34′, 37′')
        self.assertEqual(a['P108906']['details']['occurrences'][0]['date'], '-/i/19')
        self.assertEqual(a['P108906']['details']['date_in_prose']['value'], '-/i/29')
        passage, chronology = a['P275209']['details']['occurrences']
        self.assertEqual(passage['proposed_station'], dict(label='B', status='candidate'))
        self.assertEqual(chronology['chronological_group'], dict(value='ŠS 1', status='candidate'))
        disputed, = a['P133328']['details']['occurrences']
        self.assertEqual((disputed['date'], disputed['chronological_group']['value']), ('ŠS 1/x/-', 'AS 9'))

    def test_chronology_preserves_individual_occurrences(self):
        a = self.chronology
        self.assertEqual(len(a), 300)
        lists = [o for x in a.values() for o in x['details']['occurrences'] if o['action']=='list']
        self.assertEqual((len(lists), len({o['cited_as'] for o in lists})), (263, 261))
        for o in lists:
            self.assertEqual(o['key'], 'nabu:2008:60')
            self.assertTrue(o['url'].endswith('#page='+str(int(o['page'])-56)))
        self.assertEqual([o['date'] for o in a['P204525']['details']['occurrences']],
                         ['AS 3/iii/-', 'AS 3/-/-', 'AS 3/v/-'])
        self.assertEqual([(o['action'], o['date']) for o in a['P112778']['details']['occurrences']],
                         [('list','AS 9/ix/-'), ('list','AS 9/xi/-'), ('remove','AS 9/ix/-')])
        self.assertEqual(a['P132819']['details']['occurrences'][0]['qualification'], 'rejects ŠS 1')
        self.assertEqual(a['P340502']['status'], 'candidate')
        self.assertEqual(a['P340502']['publications'][1]['key'], 'cdli:110425')
        self.assertEqual(a['P340502']['details']['cdli_anchors'][0]['publication_id'], 123683)
        self.assertTrue(a['P113511']['details']['cdli_anchors'][0]['url'].endswith('#page=26689'))

    def test_chronology_revisions(self):
        a = self.chronology
        self.assertEqual(a['P316311']['details']['edition_comparison']['date'], 'AS 4/vi/-')
        self.assertEqual(a['P316311']['details']['occurrences'][-1]['date_role'], 'withdrawn_date')
        self.assertEqual(a['P316311']['publications'][1]['key'], 'bdtns-abbrev:messaggeri-diss')
        self.assertEqual(a['P316311']['publications'][1]['reported_by'], 'nabu:2008:60')
        self.assertEqual(a['P132357']['details']['occurrences'][-1]['date_role'], 'list_context')
        self.assertIs(a['P132357']['details']['seal_observation']['impression_reported'], False)
        for pid in ('P114990', 'P114999'):
            last = a[pid]['details']['occurrences'][-1]
            self.assertEqual((last['date_role'], last['date']), ('replacement_date', 'Š 28/iii/-'))
        self.assertEqual(a['P114990']['issues'][0]['evidence'], 'Amar-Suen.08.03.00')
        self.assertEqual(a['P114999']['issues'][-1]['evidence'], 'Šulgi.28.01.00')

    def test_cusas16_complete_otr_and_qualifications(self):
        self.assertEqual(len(self.cusas16), 293)
        otr, candidates, fragments = [], set(), set()
        for pid, row in self.cusas16.items():
            if row['details'].get('edited_in_cusas16') is False:
                fragments.add(pid)
                self.assertEqual(row['object']['preservation'], 'fragment')
            for pub in row['publications']:
                if pub['type'] != 'reported_reference':
                    continue
                self.assertEqual(pub['reported_by'], 'bdtns:B006251')
                self.assertIn('Table', pub['reported_at'])
                if pub['designation'] == 'OTR':
                    otr.extend(int(s) for s in pub['reference'].split('+'))
                    if pub['status'] == 'candidate':
                        candidates.add(pub['reference'])
        self.assertEqual(fragments, {'P122980', 'P123075', 'P123131', 'P123133'})
        self.assertEqual(sorted(otr), list(range(1, 259)))
        self.assertEqual(candidates, {'217', '180', '59', '152'})
        self.assertEqual(self.cusas16['P122981']['details']['otr_components'], ['46', '221'])
        self.assertEqual(self.cusas16['P123158']['details']['otr_components'], ['223', '237'])
        self.assertEqual(self.cusas16['P123133']['details']['museum_number_as_printed'], '09.40')
        self.assertEqual(self.cusas16['P416163']['details']['matching_accession_suffix'], 'M100')

    def test_cusas16_readings_and_collations(self):
        a = self.cusas16
        self.assertEqual(sum('review' in r['details'] for r in a.values()), 141)
        self.assertEqual(sum(len(r.get('resources', [])) for r in a.values()), 139)
        self.assertIn('rev.8–15', a['P416163']['details']['review']['reading_labels'])
        self.assertNotIn('resources', a['P123152'])
        self.assertEqual(a['P123152']['details']['date_comparison']['status'], 'candidate')
        for pid, target in [('P123064', 'P131289'), ('P131289', 'P123064')]:
            link, = [v for v in a[pid]['relations'] if v['kind']=='complementary_document']
            self.assertEqual(link['target'], target)
        for pid, bm in [('P131364', 'BM 20584'), ('P131367', 'BM 20535')]:
            collation = a[pid]['details']['reported_collation']
            self.assertEqual((collation['name'], collation['month'], collation['museum_no']),
                             ('Noemi Borrelli', '2011-10', bm))
            self.assertIn('p. 168', collation['reported_at'])

    def test_arrim_text_heading_and_plate(self):
        self.assertEqual(len(self.arrim), 4)
        for pid, vol, heading, image, reading in [
                ('P101768', 4, 3, 18, 3), ('P101773', 4, 4, 19, 4),
                ('P101826', 7, 7, 6, 9), ('P101830', 7, 13, 12, 13)]:
            row = self.arrim[pid]
            base = f'https://oracc.museum.upenn.edu/arrim/downloads/arrim{vol}/arrim{vol}-2.pdf#page='
            self.assertEqual(row['url'], base+str(heading))
            for entry in row['resources']:
                self.assertEqual(entry['license_url'], 'https://creativecommons.org/licenses/by-sa/3.0/')
                if entry['kind'] in ('hand_copy', 'photo'):
                    self.assertEqual(entry['url'], base+str(image))
                if entry['kind'] == 'transliteration':
                    self.assertEqual(entry['url'], base+str(reading))
        manitoba = self.arrim['P101768']
        self.assertEqual(manitoba['object']['dimensions'], '3.9 × 3.0 × 2.1 cm')
        self.assertEqual(manitoba['details']['date_as_printed'], 'Šulgi 44')
        self.assertEqual(manitoba['issues'][0]['kind'], 'published_date_difference')
        mcgill = self.arrim['P101830']
        self.assertNotIn('museum_no', mcgill['object'])
        self.assertEqual(mcgill['details']['study_number'], 'ML 1.16')
        self.assertEqual(mcgill['details']['published_origin']['value'], 'Guʾaba')
        self.assertIn('provenience_difference', {i['kind'] for i in mcgill['issues']})
        self.assertEqual({r['face'] for r in self.arrim['P101826']['resources']
                          if r['kind']=='photo'}, {'obverse', 'reverse', 'seal impression'})

    def test_jagersma_join_and_accounts(self):
        self.assertEqual(len(self.jagersma), 17)
        join = self.jagersma['P117152']
        self.assertEqual([(i['position'], i['designation'], i['status'])
                          for i in join['details']['join_components']],
                         [('top', 'MVN 13', 'asserted'), ('bottom', 'AAICAB I/2', 'asserted')])
        self.assertEqual([(i['target'], i['status']) for i in join['relations'][:2]],
                         [('FLP 1211', 'candidate'), ('Ashm 1974-0580', 'asserted')])
        self.assertEqual([x['year'] for x in join['issues'][0]['references']], ['Shulgi 37', 'Shulgi 35'])
        self.assertEqual({i['target'] for i in join['relations'][2:]}, {'P202698', 'P206300'})
        self.assertTrue(all(i['kind'] == 'parallel_passages' for i in join['relations'][2:]))
        self.assertEqual(self.jagersma['P202698']['object']['dimensions'], '105×46×26 mm')
        self.assertIs(self.jagersma['P204206']['details']['sealed'], False)
        self.assertEqual(self.jagersma['P206300']['issues'][2]['lines_in_jagersma'],
                         [18, 26, 29, 35, 37, 39, 44])
        self.assertEqual(self.jagersma['P119710']['issues'][0]['kind'], 'line_numbering')
        self.assertEqual(Counter(x['kind'] for row in self.jagersma.values()
                                 for x in row.get('resources', [])),
                         Counter(transliteration=11, translation=10))

    def test_conflicting_account(self):
        a, b = self.catalogue['P102401']['relations']
        self.assertEqual({a['target'], b['target']}, {'P108398', 'P108388'})
        self.assertEqual({a['status'], b['status']}, {'candidate'})
        self.assertEqual(a['passage_pairs'], b['passage_pairs'])
        self.assertEqual(len(a['passage_pairs']), 2)
        for pid in ['P202053', 'P497995']:
            self.assertEqual(self.catalogue[pid]['issues'][0]['kind'], 'opposing_copy_directions')

    def test_inventory_and_join(self):
        row = self.catalogue['P110780']
        outcomes = {(r['target'], r['kind']): r['status'] for r in row['relations']}
        self.assertEqual(outcomes['Ist L 28665', 'listed_inventory'], 'candidate')
        self.assertEqual(outcomes['Ist L 28865', 'edition_join_reference'], 'candidate')
        self.assertEqual(outcomes['Ist L 23903', 'edition_join_reference'], 'asserted')
        self.assertIn('joined_from_different_tablets',
                      self.catalogue['P499342']['details']['physical_observations'][0]['kinds'])
        self.assertIn(('joined_to', 'P317139'),
                      [(r['kind'], r['target']) for r in self.catalogue['P317490']['relations']])

    def test_cases_and_dimensions(self):
        self.assertEqual(self.catalogue['P249028']['status'], 'candidate')
        self.assertEqual(self.catalogue['P211400']['details']['case_references'][0]['kind'], 'partially_opened')
        measures = self.catalogue['P109953']['details']['supplementary_dimensions']
        self.assertEqual([m['part'] for m in measures], ['envelope', 'fragment'])
        self.assertNotIn('unit', measures[0])
        self.assertEqual(self.catalogue['P361762']['details']['supplementary_dimensions'][0]['unit'], 'mm')
        self.assertEqual(self.catalogue['P321095']['relations'][0]['status'], 'candidate')
        rels = self.catalogue['P405852']['relations']
        pairs = {(r['kind'], r['target']) for r in rels}
        self.assertIn(('shared_sm_catalogue', 'P405850'), pairs)
        self.assertNotIn(('shared_sm_catalogue', 'P405849'), pairs)

    def test_cast_studies(self):
        self.assertEqual(set(self.firth), set(TABLE))
        self.assertEqual(sum(r['details']['table_entries'] for r in self.firth.values()), 57)
        for pid, row in self.firth.items():
            n = len(TABLE[pid])
            self.assertEqual([(r['evidence'], r.get('accession_no', '')) for r in row['relations'][:n]],
                             list(TABLE[pid]))
            self.assertEqual(row['publications'][0]['title'], FIRTH_TITLE)
            self.assertIn('cdln_title_disagreement', {i['kind'] for i in row['issues']})
        casts = self.firth['P127604']['relations']
        self.assertEqual((casts[-1]['target'], casts[-1]['status']), ('P382215', 'unresolved'))
        alt, = self.hilgert['P127604']['relations']
        self.assertEqual(alt['status'], 'candidate')
        self.assertEqual(alt['alternatives'], ['same_tablet', 'clay_cast'])
        original, = [r for r in self.firth['P121373']['relations'] if r.get('role') == 'possible_original']
        self.assertEqual(original['role_status'], 'candidate')

    def test_register_suffix_and_disagreement(self):
        self.assertEqual(len(self.keibi), 12)
        row = self.keibi['P101744']
        self.assertNotIn('accession_no', row['object'])
        self.assertEqual(row['details']['accession_as_given'], '96-11-10,76')
        self.assertEqual(row['details']['cdli_bm_key'], 'W_1896-0410-76')
        self.assertEqual(row['issues'][0]['kind'], 'keibi_accession_disagreement')
        self.assertEqual(row['publications'][0]['reported_by'], 'keibi:38:287')
        row = self.keibi['P129971']
        self.assertEqual(row['object']['museum_no'], 'BM 13994')
        self.assertEqual(row['relations'][0]['target'], 'BM 13994a')
        self.assertEqual(row['relations'][0]['status'], 'candidate')

    def test_thesis_scope_and_conflicts(self):
        entries = [r for _, r in table('culbertson')]
        self.assertEqual(len(entries), 186)
        self.assertEqual([r['entry'] for r in entries if not r['ng2_witness']], ['91', '186'])
        used = Counter(r['details']['entry'] for r in self.culb.values())
        self.assertEqual({i for i in used if used[i] > 1}, {46, 126, 200})
        self.assertLessEqual(max(used), 216)
        self.assertFalse(any('187, entry' in r['details']['reference'] for r in self.culb.values()))
        for pid in ('P111305', 'P111307', 'P128448', 'P128460', 'P110019', 'P110250'):
            self.assertEqual(self.culb[pid]['status'], 'candidate')
        self.assertNotIn('printed_number', self.culb['P110981']['details'])
        self.assertEqual(self.culb['P110981']['relations'][0]['target'], 'P200594')
        self.assertEqual(self.culb['P110830']['details']['siglum'], 'NGSU')
        for r in self.culb.values():
            self.assertEqual(r['publications'][0]['key'], CULBERTSON)
            for record in r['publications'][1:]:
                self.assertIn(record['status'], ('asserted', 'candidate'))
                self.assertEqual(record['reported_by'], CULBERTSON)
                self.assertEqual(record['reported_at'], r['details']['reference'])
                if record['designation'] == 'TCTI 2':
                    self.assertEqual((record['year_as_cited'], record['year']), ('1989', '1996'))

    def test_chapter_locators(self):
        other = self.molina['P142561']
        self.assertEqual(other['object']['provenience'], 'Nippur')
        self.assertEqual(other['publications'][0]['reference'], 'p. 281, n. 54')
        self.assertEqual(other['details']['citations'][0]['provenience_as_cited'], 'Ni')
        examples = self.molina['P339442']
        self.assertEqual([x['reference'] for x in examples['publications']], ['p. 270, n. 18','p. 274, ¶16'])
        self.assertEqual(examples['resources'][0]['reference'], 'p. 274, ¶16')
        self.assertEqual(examples['object']['provenience'], 'Umma')
        pottery = self.molina['P105236']
        self.assertEqual(pottery['status'], 'candidate')
        self.assertIn('vessels', pottery['issues'][0]['detail'])
        self.assertFalse(pottery.get('resources'))
        self.assertEqual({x['kind'] for x in self.molina['P108568']['resources']},
                         {'translation_excerpt','transliteration_excerpt'})
        cases = self.molina['P111164']['resources']
        self.assertEqual(len(cases), 4)
        self.assertEqual({r['kind'] for r in cases}, {'translation_excerpt'})
        for pid, peer, label in [
            ('P111307', 'P111305', 'ITT 3, 6416 = NSGU 46'),
            ('P110250', 'P110019', 'HLC 3, 381 (pl. 143) = NSGU 200b'),
        ]:
            row = self.molina[pid]
            self.assertIn(label, [x['cited_as'] for x in row['publications']])
            self.assertEqual(row['relations'][0]['target'], peer)
            self.assertEqual(row['relations'][0]['status'], 'candidate')
        self.assertNotIn('P111305', self.molina)
        self.assertEqual(self.molina['P101744']['details']['numbering_witness']['identifier'], '018372')
        self.assertEqual(self.molina['P101749']['details']['numbering_witness']['pdf_page'], 916)
        self.assertEqual(self.molina['P101749']['status'], 'candidate')
        unqualified, = [p for p in self.molina['P110250']['publications'] if p['cited_as'] == 'NSGU 200']
        self.assertEqual(unqualified['status'], 'candidate')
        self.assertEqual(self.molina['P128448']['resources'][0]['reference'], 'p. 272, ¶9')
        self.assertEqual(self.molina['P142552']['status'], 'asserted')
        self.assertEqual(self.molina['P142552']['details']['bdtns_numbering']['identifier'], '013832')
        self.assertEqual(self.molina['P142552']['relations'][0]['target'], 'P500221')
        self.assertEqual(self.molina['P134582']['relations'][0]['target'], 'P332629')
        self.assertEqual(self.molina['P110878']['status'], 'candidate')
        for row in self.molina.values():
            for record in row['publications']:
                self.assertEqual((record['key'], record['doi'], record['year']), (MOLINA, DOI, '2026'))

    def test_appendix_no_atf(self):
        row = self.molina['P375914']
        self.assertEqual(row['status'], 'confirmed')
        self.assertEqual(row['identifiers'][0]['value'], '067371')
        self.assertEqual(row['object']['accession_no'], '1901-10-12-1192')
        res = {r['kind']:r for r in row['resources']}
        self.assertEqual(res['hand_copy']['verification'], 'reported')
        self.assertIn('312', res['transliteration']['reference'])
        self.assertEqual(res['translation']['language'], 'en')
        self.assertNotIn('resources', self.molina['P375272'])

    def test_conflicting_reported_locators(self):
        rival = self.culb['P111314']
        self.assertIn('P145896', {r['target'] for r in rival['relations']})
        for pid, href in [('P111314', '8469'), ('P111164', '8422')]:
            issues = self.culb[pid]['issues']
            q, = [i for i in issues if i['kind'] == 'reported_locator_difference']
            self.assertTrue(q['url'].endswith('#page='+href))

    def test_notizia_publication_and_addenda(self):
        self.assertEqual(len(self.notizia), 149)
        cross = [pub for row in self.notizia.values() for pub in row['publications']
                 if pub['key'] == NISABA]
        self.assertEqual(len(cross), 16)
        self.assertTrue(all(pub['reported_by'] == MAYER for pub in cross))
        self.assertEqual(self.notizia['P110656']['status'], 'candidate')
        rivals = self.notizia['P128051']['details']['citations']
        self.assertEqual({i['anchor']['publication_id'] for i in rivals}, {35251, 49501})
        self.assertNotEqual(self.notizia['P127690']['publications'][0]['cited_as'],
                            self.notizia['P127691']['publications'][0]['cited_as'])
        for pid, inv in [('P316131', 'BM 14794'), ('P316207', 'BM 14931'), ('P317746', 'BM 18000')]:
            row = self.notizia[pid]
            self.assertEqual(row['object']['museum_no'], inv)
            edition, = [v for v in row['resources'] if v['kind'] == 'transliteration']
            self.assertEqual(edition['key'], NABU)
            self.assertTrue(edition['url'].endswith('#page=9'))
            self.assertEqual(edition['pdf_pages'], [9, 10] if pid == 'P317746' else [9])
        self.assertTrue(all(r['kind'] == 'transliteration_excerpt'
                            for r in self.notizia['P207719']['resources']))
        self.assertIn('r. 1–10', self.notizia['P207719']['resources'][0]['lines'])

    def test_messenger_edition_coverage(self):
        editions = [r for r in self.nisaba22.values() if 'text_number' in r['details']]
        self.assertEqual(len(editions), 164)
        self.assertEqual({int(r['details']['text_number']) for r in editions}, set(range(1, 165)))
        self.assertEqual(sum(m['kind'] == 'seal_transliteration' for r in editions
                             for m in r['resources']), 4)
        self.assertNotIn('resources', self.nisaba22['P320380'])
        self.assertEqual(self.nisaba22['P320380']['relations'][0]['target'], 'P405816')
        self.assertEqual(self.nisaba22['P405816']['details']['inventory'], 'HSM 1345')
        self.assertEqual(self.nisaba22['P381655']['status'], 'asserted')
        self.assertEqual(self.nisaba22['P406463']['details']['dated_mark'], '1909.5.340')
        self.assertNotIn('P406443', self.nisaba22)
        self.assertEqual(self.nisaba22['P406484']['details']['edition_date'], 'AS//ŠS [x]/ii/-')
        for pid, final in [('P131238', 278), ('P110360', 279)]:
            row = self.nisaba22[pid]
            self.assertEqual(row['details']['last_printed_page'], final)
            self.assertEqual(row['publications'][0]['type'], 'collation')
        for row in editions:
            details = row['details']
            self.assertLessEqual(details['first_printed_page'], details['readings_begin'])
            self.assertLessEqual(details['readings_begin'], details['last_printed_page'])
            for loc in details.get('edge_labels', []) + details['face_labels']:
                self.assertIn(loc['page'], range(details['first_printed_page'],
                                                 details['last_printed_page'] + 1))

    def test_expense_table(self):
        self.assertEqual(len(self.expenses), 439)
        self.assertEqual(sum(len(r['details']['occurrences']) for r in self.expenses.values()), 743)
        self.assertEqual([r['cited_as'] for _, r in table('expenses') if not r['cdli_id']], ['DC 619'])
        self.assertEqual(comparable_date('Š 48/xidiri/-'), 'Šulgi.48.11d.00')
        for uncertain in ['AS 2//Š 46/x/-', '-/(ix)/20', '-/ix/1?', '-/xi/i', '-/x/']:
            self.assertIsNone(comparable_date(uncertain))
        self.assertEqual(self.expenses['P406516']['details']['occurrences'][0]['date'], '-/xi/24')
        self.assertEqual(self.nisaba22['P406516']['details']['edition_date'], '-/xi/28')
        self.assertEqual(self.expenses['P356026']['relations'][0]['status'], 'candidate')
        self.assertEqual(self.expenses['P131229']['relations'][0]['target'], 'P131254')
        self.assertEqual(self.expenses['P131254']['relations'][0]['kind'], 'complementary_document')
        for r in self.expenses.values():
            for pub in r['publications'][1:]:
                self.assertEqual(pub['reported_by'], NISABA)
                self.assertIn('§6', pub['reported_at'])

    def test_2022_editions_and_correction(self):
        self.assertEqual(len(self.notizia2022), 27)
        expected = {'P320380': 3, 'P375618': 4, 'P375733': 5, 'P316561': 7}
        self.assertEqual({p: r['details']['text_no'] for p, r in self.notizia2022.items()
                          if 'text_no' in r['details']}, expected)
        for pid in expected:
            row = self.notizia2022[pid]
            self.assertEqual(row['status'], 'confirmed')
            self.assertEqual([x['kind'] for x in row['resources'][:3]],
                             ['transliteration', 'translation', 'photo'])
            self.assertEqual(row['resources'][2]['verification'], 'reported')
        new = self.notizia2022['P320380']
        self.assertEqual(new['relations'][0]['target'], 'P405816')
        self.assertEqual(new['details']['bdtns'], '043235')
        self.assertEqual(new['details']['date_as_printed'], 'IS.05.06.00')
        self.assertEqual(new['object']['dimensions'], '40 × 36 × 15 mm')
        self.assertEqual(self.nisaba22['P320380']['object']['dimensions'], '34 × 30 × 17 mm')
        self.assertNotIn('resources', self.notizia2022['P405816'])
        self.assertNotIn('resources', self.notizia2022['P206102'])
        self.assertEqual(self.notizia2022['P206102']['issues'][0]['kind'], 'author_unverified')
        self.assertTrue(self.notizia2022['P375618']['resources'][1]['url'].endswith('#page=9'))
        self.assertEqual(self.notizia2022['P375733']['resources'][-1]['key'], 'bdtns:B007244')
        self.assertEqual(self.notizia2022['P316561']['relations'][0]['target'], 'P340574')

    def test_distinct_parallel_editions(self):
        self.assertEqual(len(self.avsar), 32)
        pairs = {}
        for pid, row in self.avsar.items():
            self.assertEqual(len(row['resources']), len(row['relations'])*2)
            for item in row['relations']:
                self.assertEqual(item['status'], 'candidate')
                self.assertEqual(item['kind'], 'text_parallel')
                self.assertTrue(item['url'].endswith('#'+item['comparison_id']))
                pair = item['comparison_id']
                self.assertEqual(pair.split('_')['ab'.index(item['side'])], pid)
                pairs.setdefault(pair, []).append(item['comparisons'])
        self.assertEqual(len(pairs), 23)
        for left, right in pairs.values():
            self.assertEqual(left, right)
            self.assertIn('exact_normalized', left['cdli'])
            self.assertNotIn('exact_normalized', left['bdtns'])
            self.assertIn('exported', left['bdtns'])
        self.assertEqual(sum(m[0]['bdtns']['aligned'] for m in pairs.values()), 1759)
        self.assertEqual(sum(m[0]['cdli']['aligned'] for m in pairs.values()), 1851)
        self.assertEqual(pairs['P135727_P212234'][0]['bdtns']['first_exact_raw_labels'],
                         {'a': 'i 5', 'b': 'i 4'})
        self.assertEqual(self.avsar['P108388']['details']['bdtns'], '029334')
        self.assertEqual(self.avsar['P108388']['details']['cdli_bdtns_keys'], ['29334'])

    def test_dossier_locators_and_history(self):
        self.assertEqual(len(self.dossiers), 373)
        assertions = [a for row in self.dossiers.values() for a in row['details']['occurrences']]
        self.assertEqual(len(assertions), 376)
        self.assertEqual(sum('tcti3_anchor' in a for a in assertions), 18)
        history = [a['collection_history'] for a in assertions if 'collection_history' in a]
        self.assertEqual(Counter(a['status'] for a in history), {'asserted': 65, 'candidate': 15})
        self.assertEqual(sum(a['kind'] == 'acquisition' for a in history), 27)
        item = self.dossiers['P501245']['details']['occurrences'][0]
        self.assertEqual(item['recipients'], '3')
        self.assertEqual(item['collection_history']['year_as_printed'], '1894–1895')
        self.assertEqual(item['collection_history']['scope'], 'dossier group')
        self.assertEqual(self.dossiers['P501389']['resources'][0]['reference'], 'p. 92 n. 212, L. 5249')
        self.assertEqual(self.dossiers['P501389']['details']['author_note']['worker_origin'], 'Susa')
        self.assertEqual(self.dossiers['P501650']['relations'][0]['target'], 'P108922')

    def test_dossier_distinctions(self):
        item = self.dossiers['P115095']
        self.assertEqual([x['cited_as'] for x in item['details']['occurrences']],
                         ['ITT 4, 7808', 'MVN 7, 206'])
        self.assertEqual(item['issues'][0]['kind'], 'repeated_table_entry')
        self.assertEqual(self.dossiers['P108941']['publications'][1]['reference'], '192')
        self.assertEqual(self.dossiers['P108934']['publications'][1]['reference'], '182')
        self.assertEqual(self.dossiers['P110728']['details']['seal_column']['legibility'], 'unreadable')
        self.assertNotIn('resources', self.dossiers['P110728'])
        self.assertEqual(self.dossiers['P110733']['resources'][0]['face'], 'seal')

    def test_englund_proposed_and_explicit_references(self):
        self.assertEqual(len(self.englund), 7)
        otr, cusas = self.englund['P122977']['publications']
        self.assertEqual((otr['status'], cusas['status']), ('asserted', 'candidate'))
        self.assertEqual(cusas['reported_at'], 'body paragraph 1, OTR 42')
        self.assertEqual(cusas['reference'], '125')
        yos = self.englund['P274567']
        self.assertEqual(yos['details']['historical_catalogue']['museum_no'], 'Kenrick 13')
        self.assertEqual(yos['publications'][1]['reference'], '156')
        self.assertEqual(yos['details']['cdli_anchors'][1]['evidence'], 'Souvay 13')
        self.assertEqual(self.englund['P381724']['publications'][2]['reference'], '16, no. 4')

    def test_allred_identifiers_and_corrections(self):
        self.assertEqual(len(self.allred), 45)
        self.assertEqual({r['details'].get('list_number') for r in self.allred.values()},
                         {*range(1, 39), None})
        self.assertEqual(sum('table_3_1' in r['details'] for r in self.allred.values()), 21)
        self.assertEqual(self.allred['P102671']['details']['list_number'], 2)
        self.assertEqual(self.allred['P102673']['details']['table_3_1']['assigned_to_kitchen'], 36)
        self.assertEqual(self.allred['P102666']['details']['cdln_2014_counts']['assigned'], 116)
        garrett = self.allred['P381724']
        self.assertEqual(garrett['details']['list_number'], 34)
        self.assertEqual(garrett['details']['cited_as'], 'Text 4')
        self.assertEqual([r['key'] for r in garrett['details']['edition_history']],
                         [DISS['key'], LABOR['key'], REVISITED['key']])
        self.assertEqual({r['key'] for r in garrett['resources'] if r['kind']=='translation'},
                         {DISS['key'], REVISITED['key']})
        self.assertEqual(sum(r['kind']=='hand_copy' for r in garrett['resources']), 1)

    def test_such_table_and_notes(self):
        rows = [r for _, r in table('such') if r['reference'].startswith('Table')]
        self.assertEqual(len(rows), 43)
        self.assertEqual([r['reference'] for r in rows if not r['cdli_id']], ['Table I.B, no. 36'])
        self.assertEqual(len(self.such), 71)
        obs = self.such['P124380']['details']['components']
        self.assertEqual([c['date'] for c in obs], ['Š 42 / xi² -', 'Š 44 / -'])
        for pid, number in [('P128460', '734'), ('P110762', '892')]:
            record = self.such[pid]
            coll, = [r for r in record['publications'] if r.get('role') == 'collation']
            self.assertEqual(coll['reported_by'], SUCH)
            self.assertTrue(coll['reference'].endswith(number))
            self.assertEqual(record['issues'][0]['kind'], 'such_date_difference')
        photo = [r for row in self.such.values() for r in row.get('resources', [])
                 if r['kind'] == 'photo']
        self.assertEqual(len(photo), 2)
        self.assertTrue(all(r['verification'] == 'reported' for r in photo))


if __name__ == '__main__':
    unittest.main()
