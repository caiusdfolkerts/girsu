"""Regression cases for the pinned f22104f corpus. Opt in with GIRSU_LEXICAL_DB."""
from collections import Counter, defaultdict
import csv
from itertools import groupby
import os
from pathlib import Path
import re
import unittest
from zipfile import ZipFile

from lexical.align import key
from lexical.query import Index
from lexical.report import inventory
from lexical.validation.blind import proposed
from lexical.variants import CDLI_UR3


@unittest.skipUnless(os.getenv('GIRSU_LEXICAL_DB'), 'requires the built lexical database')
class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Index(os.environ['GIRSU_LEXICAL_DB'])
        cls.addClassCleanup(cls.index.db.close)

    def test_audit_denominators(self):
        db = self.index.db
        self.assertEqual(db.execute('SELECT count(*),count(catalogue) FROM document').fetchone(),
                         (18409,17784))
        for table in ('current_target', 'canonical_target'):
            row = db.execute(f"""SELECT count(*), count(expression), count(DISTINCT expression),
                sum(location='exact') FROM {table} WHERE kind='item'""").fetchone()
            self.assertEqual(row, (167028,141196,13762,141196))
        self.assertEqual(self.index.count(kind='item',by='span'),116151)
        self.assertEqual(self.index.count(kind='mention'),149429)
        self.assertEqual(self.index.count(kind='relation_value',code='title',layer='canonical'),36525)

    def test_inventory_partitions_every_non_null_expression(self):
        db = self.index.db
        expected = dict(db.execute('SELECT kind,count(expression) FROM current_target GROUP BY kind'))
        observed = Counter()
        statuses = ('context','partial','dictionary','mixed','ambiguous','ambiguous_location',
                    'nonliteral','conflict','unresolved')
        for row in inventory(db,kind=None):
            self.assertEqual(row['fields'],sum(row[s] for s in statuses))
            self.assertLessEqual(row['spans'],row['fields'])
            self.assertLessEqual(row['context_unmarked'],row['context'])
            self.assertLessEqual(row['context'],row['any_context'])
            self.assertLessEqual(row['whole_context'],row['any_context'])
            observed[row['kind']] += row['fields']
        self.assertEqual(observed,Counter(expected))

    def test_every_piece_reproduces_its_source_slice(self):
        db = self.index.db
        checked = 0
        for source, raw in db.execute('SELECT source,witness FROM document'):
            lines = [re.sub(r"^[ \t]*\d+[A-Za-z'′?]*\.[ \t]*", '', line).split()
                     for line in raw.split('\n')]
            for n, i, start, stop, spelling in db.execute("""
                    SELECT p.line,p.token,p.start,p.end,p.spelling FROM target t
                    JOIN piece p ON p.target=t.id WHERE t.source=?""", (source,)):
                self.assertEqual(lines[n-1][i][start:stop],spelling,(source,n,i))
                checked += 1
        self.assertEqual(checked,db.execute('SELECT count(*) FROM piece').fetchone()[0])

    def test_localizations_reproduce_the_field_in_strict_physical_order(self):
        pieces = self.index.db.execute("""
            SELECT t.id,t.expression,p.line,p.token,p.spelling
            FROM current_target t JOIN piece p ON p.target=t.id
            WHERE t.location='localized' ORDER BY t.id,p.position""")
        count = 0
        for target, group in groupby(pieces, lambda r: r[0]):
            rows = list(group)
            self.assertEqual([row[4] for row in rows], rows[0][1].split(), target)
            coords = [row[2:4] for row in rows]
            self.assertEqual(coords, sorted(set(coords)), target)
            count += 1
        self.assertEqual(count, self.index.count(location='localized'))

    def test_disjoint_groups_and_complete_ordered_sign_sequences(self):
        db = self.index.db
        for line, start, stop in [('line','start','end'), ('external','first','stop')]:
            overlap = db.execute(f"""SELECT 1 FROM (
                SELECT {start} lo,{stop} hi,lag({stop}) OVER (
                    PARTITION BY source,{line} ORDER BY {start}) prev
                FROM alignment) WHERE lo>=hi OR lo<prev LIMIT 1""").fetchone()
            self.assertIsNone(overlap)
        rows = db.execute("""SELECT a.id,a.local_text,a.first,a.stop,w.position,w.form
            FROM alignment a JOIN word w ON w.alignment=a.id
            WHERE a.match IN ('exact','segmented') ORDER BY a.id,w.position""")
        for aid, group in groupby(rows,lambda r:r[0]):
            words = list(group)
            _, text, first, stop, _, _ = words[0]
            self.assertEqual([r[4] for r in words],list(range(first,stop)),aid)
            self.assertEqual('-'.join(map(key,text.split())), '-'.join(key(r[5]) for r in words),aid)

    def test_frozen_blind_samples(self):
        path = Path(__file__).resolve().parents[1]/'lexical'/'validation'
        for name, count in [('blind-review.csv',120),('layout-review.csv',47)]:
            with (path/name).open(encoding='utf-8') as f:
                cases = list(csv.DictReader(f))
            self.assertEqual(len(cases),count)
            for row in cases:
                addr = row['source'],int(row['physical']),int(row['start']),int(row['end'])
                choice, _ = proposed(self.index.db,*addr)
                self.assertEqual(choice,tuple(int(row[k]) for k in ('line','first','last')),addr)

    def test_blind_multiline_selections_and_external_ranges(self):
        path = Path(__file__).resolve().parents[1]/'lexical'/'validation'/'multiline-review.csv'
        with path.open(encoding='utf-8') as f:
            cases = list(csv.DictReader(f))
        self.assertEqual(len(cases), 30)
        for r in cases:
            source, case = r['source'], r['case']
            target, = self.index.search(source=source, pointer=r['pointer'])
            pieces = list(self.index.db.execute(
                'SELECT line,token FROM piece WHERE target=? ORDER BY position', (target['id'],)))
            expected, external = [], []
            if r['reviewed_selection'] != '-':
                for span in r['reviewed_selection'].split(';'):
                    line, first, last = map(int, re.split('[:-]', span))
                    expected.extend((line, i) for i in range(first - 1, last))
                    (n, i, j), _ = proposed(self.index.db, source, line, first - 1, last)
                    external.append(f'{n}:{i}-{j}' if n else '-')
            self.assertEqual(pieces, expected, case)
            complete = r['reviewed_external']
            if case == 'M27':
                # The positions agree. Case-sensitive readings still conflict.
                links = self.index.inspect(source, r['pointer'])['alignments']
                conflicts = [(a['line'], a['local_text'], a['form']) for a in links
                             if a['match'] == 'conflict']
                self.assertEqual(conflicts, [(11, 'har', 'HAR'), (12, 'har', 'HAR')])
                complete = '-;-'
            self.assertEqual(';'.join(external) or '-', complete, case)

    def test_published_item_coverage_and_uncertainty_partition(self):
        counts = dict(self.index.db.execute("""SELECT resolution,count(*) FROM current_target
            WHERE kind='item' AND expression IS NOT NULL GROUP BY resolution"""))
        self.assertEqual(counts, dict(context=126624, dictionary=942, mixed=1186, partial=3307,
                                      ambiguous=2715, conflict=4799, unresolved=1623))
        self.assertEqual(self.index.count(kind='item',route='context',marked=True),134060)
        self.assertEqual(self.index.count(kind='item',route='context',marked=True,scope='whole'),109506)
        self.assertEqual(self.index.db.execute("""SELECT count(*),sum(NOT marked),count(DISTINCT expression)
            FROM current_target WHERE kind='item' AND resolution='context'""").fetchone(),
                         (126624,117865,8323))

    def test_every_citation_and_psu_has_its_exact_period_sense_and_form(self):
        # Zero in a name title can be absent from the optional mng field.
        row = self.index.db.execute("""
            SELECT count(*), count(a.form_id),
                   sum(s.title=CASE WHEN a.kind='psu' THEN a.inst ELSE
                       a.cf||'['||a.gw||'//'||a.sense||']'||a.pos||char(39)||a.epos END),
                   sum(e.namespace!='epsd2')
            FROM analysis a LEFT JOIN lex_sense s USING(sense_id)
            LEFT JOIN lex_entry e ON a.entry_id=e.entry_id
            WHERE (a.kind='word' AND a.cf!='') OR a.kind='psu'
        """).fetchone()
        self.assertEqual(row, (638990+12454+270+7,)*4)
        self.assertEqual(self.index.db.execute(
            "SELECT count(*) FROM analysis WHERE aform IS NOT NULL").fetchone()[0],474)

    def test_supplementary_project_glossaries_remain_distinct(self):
        for source, project in [('P200447','oakk'), ('P114559','lagash2')]:
            expected = f'epsd2/admin/{project}'
            target = next(self.index.search(source=source, kind='item', level='context', marked=True))
            detail = self.index.inspect(source, target['pointer'])
            self.assertEqual(detail['oracc']['project'], expected)
            for hit in detail['readings']:
                if hit['route'] == 'context':
                    self.assertTrue(hit['entry_id'].startswith(expected + '/'))
        self.assertEqual(self.index.count(source='P517013', level='context', marked=True),0)

    def test_inflected_barley_sense_and_namespace(self):
        query = dict(source='P100166', pointer='/entries/43/items/0/native_term_id')
        row, = self.index.search(**query, technical='še-bi', lemma='sze', pos='N',
                                 norm='še,bi', morph='~,bi', sense='barley',
                                 form='sze-bi', identifier='o0012073')
        self.assertEqual(row['value'],'atf:sze-bi')
        self.assertEqual(self.index.count(**query,identifier='sux:o0038944.3'),1)
        self.assertEqual(self.index.count(**query,identifier='epsd2:o0038944.3'),0)
        self.assertEqual(self.index.count(**query,meaning='volume'),0)
        with self.assertRaises(ValueError):
            self.index.count(identifier='o0038944.3')

    def test_reverse_lookup_and_pos_only_citation(self):
        q = dict(kind='item',ref='P100166.82.1',lemma='še')
        self.assertGreater(self.index.count(**q),1)
        self.assertEqual(self.index.count(**q,by='span'),1)
        self.assertEqual(self.index.count(**q,source='P100165'),0)
        self.assertEqual(self.index.count(**q,node='P100166.l02192'),self.index.count(**q))
        q = dict(source='P100891',pointer='/entries/0/items/0/native_term_id',ref='P100891.3.3',pos='n')
        self.assertEqual(self.index.count(**q),0)
        self.assertEqual(self.index.count(**q,route='tag'),1)
        self.assertEqual(self.index.count(**q,passage=True),1)

    def test_manual_and_projected_morphology_keep_their_own_ids(self):
        examples = [
            ('manual','P100149','/entries/0/items/0/native_term_id','o.1.4','zid[flour]','N'),
            ('projected','P254348','/document/purposes/1/native_term',
             'o.10.2','nam-til3[life]','N.3-SG-H-POSS.TERM'),
        ]
        for collection, source, pointer, node, segm, xpos in examples:
            route = 'mtaac_' + collection
            row, = self.index.search(source=source, pointer=pointer, node=node,
                                     route=route, segm=segm, xpos=xpos)
            self.assertEqual(row['matched_by'], [[route]])
            detail = self.index.inspect(source,pointer)
            reading, = [r for r in detail['readings'] if r['route']==route and r['node']==node]
            self.assertIsNone(reading['sense_id'])
            self.assertTrue(reading['mtaac']['path'].endswith(source + '.conll'))
            self.assertEqual(reading['mtaac']['row_text'].split('\t')[:4],
                             [node,reading['mtaac']['written'],segm,xpos])
        self.assertIsNone(detail['oracc'])
        self.assertEqual(self.index.count(source='P254350',route='mtaac_projected',segm='?'),0)
        self.assertEqual(self.index.db.execute(
            "SELECT count(*) FROM mtaac WHERE segm='?'").fetchone(), (80,))

    @unittest.skipUnless(os.getenv('GIRSU_ORACC_ZIP'), 'requires the six adjacent archives')
    def test_supplemental_rows_and_selected_groups_against_both_sources(self):
        db = self.index.db
        path = Path(os.environ['GIRSU_ORACC_ZIP']).with_name('mtaac-gold.zip')
        # Re-read by original row ID, without the CoNLL loader or line aligner.
        with ZipFile(path) as archive:
            files = list(db.execute('SELECT DISTINCT path FROM mtaac'))
            self.assertEqual(len(files),138)
            for name, in files:
                sid = Path(name).stem
                rows = [s for s in archive.read(name).decode().splitlines()
                        if s.strip() and not s.startswith('#')]
                witness, = db.execute('SELECT witness FROM document WHERE source=?',(sid,)).fetchone()
                lines = witness.splitlines()
                groups = defaultdict(list)
                results = list(db.execute("""SELECT a.node, m.row_text, m.written, m.segm, m.xpos,
                        m.line, m.start, m.end, m.match FROM mtaac m JOIN analysis a ON a.id=m.analysis
                        WHERE a.source=? AND m.path=? ORDER BY m.analysis""",(sid,name)))
                self.assertEqual([r[1] for r in results],rows)
                for ref,raw,form,segm,xpos,line,start,end,match in results:
                    self.assertEqual(raw.split('\t')[:4],[ref,form,segm,xpos])
                    if match in ('exact','segmented'):
                        groups[line,start,end].append(key(form))
                for (line,start,end), forms in groups.items():
                    raw = re.sub(r"^\s*\d+[a-zA-Z'′?]*\.\s*", '', lines[line-1])
                    self.assertEqual('-'.join(map(key,raw.split()[start:end])), '-'.join(forms),
                                     (sid,line,start,end))
        invalid = db.execute("""SELECT h.target FROM hit h JOIN mtaac m ON h.analysis=m.analysis
            JOIN analysis a ON a.id=h.analysis JOIN target t ON t.id=h.target
            WHERE a.source!=t.source OR m.segm IN ('','?','_','_[_]') OR
            h.route!=CASE WHEN m.path LIKE '%/external/%' THEN 'mtaac_projected' ELSE 'mtaac_manual' END OR
            (SELECT count(*) FROM piece p WHERE p.target=t.id AND p.position>=h.first AND p.position<h.stop
             AND p.line=m.line AND p.token=m.start+p.position-h.first AND p.start=0
             AND p.end=length(p.spelling)) != m.end-m.start LIMIT 1""").fetchone()
        self.assertIsNone(invalid)

    def test_marked_spans_are_not_independent_fields(self):
        q = dict(kind='item',value='atf:siki%23-bi',key='siki-bi')
        self.assertEqual(self.index.count(**q),420)
        self.assertEqual(self.index.count(**q,by='span'),4)
        self.assertEqual(self.index.count(**q,lemma='siki'),0)
        self.assertEqual(self.index.count(**q,marked=True,lemma='siki'),420)
        self.assertEqual(self.index.count(**q,technical='siki-bi'),0)
        self.assertEqual(self.index.count(source='P100888',expression='siki-gi',
                                          lemma='siki',scope='whole'),0)
        self.assertGreater(self.index.count(source='P100888',expression='siki-gi',
                                           lemma='sikigi',identifier='o0037927'),0)

    def test_master_phrase_does_not_replace_contextual_words(self):
        q = dict(kind='item', expression='siki mug')
        self.assertEqual(self.index.count(**q, lemma='siki',also=[dict(lemma='mug')]),57)
        self.assertEqual(self.index.count(**q, scope='whole',lemma='siki mug'),0)
        self.assertEqual(self.index.count(**q, scope='whole',identifier='o0037915',
                                          route='dictionary'),56)
        # Source-order concatenation does not establish a contiguous phrase.
        split = self.index.inspect('P133008','/entries/2/items/0/native_term_id')
        self.assertEqual([p['line'] for p in split['pieces']], [7,9])
        self.assertEqual([r['scope'] for r in split['readings']], ['part','part'])
        data = self.index.inspect('P100965','/entries/0/items/0/native_term_id')
        self.assertEqual(data['catalogue']['bdtns_id'],'012544')
        self.assertEqual([r['route'] for r in data['readings']],['context','dictionary','context'])
        self.assertEqual(data['readings'][1]['sense'],'inferior wool')
        self.assertIn('siki mug',data['passage'][7])
        self.assertTrue(data['neighbours']['nodes'])

    def test_label_roles_and_economic_identity_are_preserved(self):
        row, = self.index.search(source='P114836',kind='item',code='sheep_skin',
                                 expression='udu',lemma='udu',identifier='o0041062')
        self.assertEqual(row['pointer'],'/entries/2/items/0/native_term_id')
        detail = self.index.inspect(row['source'],row['pointer'])
        self.assertEqual(detail['accounting']['items'][0]['type_id'],'sheep_skin')
        row, = self.index.search(source='P100166',pointer='/entries/0/items/0/native_term_id',
                                 technical='GAN₂',code='land',lemma='iku',sense='a unit of area')
        self.assertEqual(row['expression'],'GAN2')
        self.assertEqual(self.index.count(source='P100166', pointer=row['pointer'],key='gan2'),0)
        self.assertGreater(self.index.count(kind='relation_value',code='title',
                                          lemma='ugula',value_code='overseer'),0)
        self.assertEqual(self.index.count(kind='mention',search_form='szuszin{ki}'),1019)

    def test_action_context_is_not_a_lexical_designation(self):
        self.assertEqual(self.index.count(analysis='psu'), 10593)
        self.assertEqual(self.index.count(analysis='psu', kind='action'), 268)
        self.assertEqual(self.index.count(analysis='cof'), 0)
        q = dict(source='P100164',kind='action',code='receipt',state='source_asserts_completed',
                 lemma='šu teŋ',analysis='psu')
        self.assertEqual(self.index.count(**q),0)
        hit, = self.index.search(**q,passage=True)
        self.assertEqual(hit['matched_by'],[['passage']])
        data = self.index.inspect(hit['source'],hit['pointer'])
        self.assertFalse(data['readings'])
        phrase, = data['cited_compounds']
        self.assertEqual(phrase['entry_id'],'sux:o0039669')
        self.assertEqual([w['form'] for w in phrase['members']],['šu','ba-ti'])

    def test_multiline_labels_keep_their_actual_scope_and_edition_conflicts(self):
        pointer = '/entries/0/action/native_label'
        case = self.index.inspect('P129972', pointer)
        self.assertEqual(case['target']['expression'], 'szu-du8-a-ni\nin-gub')
        self.assertEqual([p['line'] for p in case['pieces']], [7, 8])
        self.assertEqual(self.index.count(source='P129972', pointer=pointer, analysis='psu',
                                          scope='whole', identifier='o0039798'), 1)
        title = self.index.inspect('P116062', '/relations/2/value/native_term')
        self.assertEqual([p['line'] for p in title['pieces']], [17, 18])
        self.assertEqual(title['target']['resolution'], 'conflict')
        self.assertNotIn(('context', 'erešdiŋir'), [(r['route'], r['cf']) for r in title['readings']])
        for sid, pointer in [('P134603', '/relations/2/native_label'),
                             ('P100855', '/relations/27/value/native_term')]:
            row, = self.index.search(source=sid, pointer=pointer)
            self.assertEqual(row['location'], 'nonliteral')

    def test_qualified_default_and_serialized_alternative(self):
        for sid,p in [('P210013','/relations/95/native_label'), ('P340634','/relations/5/native_label')]:
            row, = self.index.search(source=sid,pointer=p)
            self.assertIsNone(row['value'])
            canonical, = self.index.search(source=sid,pointer=p,layer='canonical')
            self.assertIsNotNone(canonical['value'])
            self.assertEqual(canonical['location'],'nonliteral')

    def test_subwords_splits_and_incomplete_context(self):
        for sid,p in [('P100855','/entries/1/items/0/native_term_id'), ('P100144','/mentions/0/literal')]:
            self.assertEqual(self.index.count(source=sid,pointer=p,level='context',marked=True),0)
            self.assertEqual(self.index.count(source=sid,pointer=p,passage=True,marked=True),0)
        for sid,p in [('P109033','/mentions/1/literal'),('P110716','/entries/11/items/0/native_term_id')]:
            self.assertEqual(self.index.count(source=sid,pointer=p,analysis='psu',scope='whole'),0)
            self.assertEqual(self.index.count(source=sid,pointer=p,analysis='psu',scope='part'),1)
        row, = self.index.search(source='P110779',pointer='/mentions/6/literal',route='tag')
        self.assertEqual(row['resolution'],'partial')
        self.assertGreater(self.index.count(source='P100891',kind='item',expression='gu4 1(disz)',
                                          route='tag',pos='n'),0)

    def test_disagreement_and_non_textual_notes(self):
        q = dict(source='P106928',pointer='/entries/0/items/0/native_term_id',lemma='sag')
        self.assertEqual(self.index.count(**q),0)
        self.assertEqual(self.index.count(**q,route='variant'),1)
        data = self.index.inspect(q['source'], q['pointer'])
        variant, = [r for r in data['readings'] if r['route']=='variant']
        self.assertEqual(variant['convention'], CDLI_UR3)
        self.assertEqual(variant['signs'],[['saga','sag10','|IGI.ERIN₂|']])
        self.assertEqual(self.index.count(source='P133740',pointer='/entries/3/items/2/native_term_id',
                                          marked=True,level='all'),0)
        self.assertEqual(self.index.count(source='P333949',level='context',marked=True),0)
        self.assertGreater(self.index.count(source='P109151',kind='item',lemma='še'),0)

    def test_separately_written_determinative_requires_complete_group(self):
        q = dict(source='P100888',pointer='/entries/27/items/0/native_term_id')
        self.assertEqual(self.index.count(**q,lemma='ušbar'),0)
        self.assertEqual(self.index.count(**q,lemma='ušbar',route='variant',scope='whole'),1)
        detail = self.index.inspect(**q)
        variant, = [r for r in detail['readings'] if r['route']=='variant']
        self.assertEqual((variant['variant_basis'],variant['written']),
                         ('determinative','{tug₂}uš-bar'))
        self.assertEqual(self.index.count(source='P108486',pointer='/entries/7/items/1/native_term_id',
                                          route='variant',marked=True),0)

    def test_deleted_copy_is_not_the_attested_occurrence(self):
        for sid, i, lemma, line, token in [('P107116',0,'udu',5,3), ('P113518',5,'kaš',12,1)]:
            pointer = f'/entries/{i}/items/0/native_term_id'
            self.assertEqual(self.index.count(source=sid,pointer=pointer,lemma=lemma),1)
            detail = self.index.inspect(sid,pointer)
            link, = [l for l in detail['alignments'] if l['start']==token and l['line']==line]
            self.assertEqual((link['match'],link['end']),('exact',token+1))
