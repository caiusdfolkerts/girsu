"""BDTNS note attribution, bounded extraction and typed relationship tests."""
import sqlite3
import unittest
import zlib

from enrichment.acquire.bdtns_remarks import (
    AVSAR, REVIEW, avsar, build, corrected_edition, digest, evidence, inventory_disputes, notes, reviewed,
)
from enrichment.acquire.bdtns_citations import Works
from enrichment.common import read


def page(body):
    return ('BDTNS 005432 = <table><tr><td class="pblanco">Remarks</td></tr>'
            '<tr><td class="azul">'+body+'</td></tr></table>').encode()


def sign(author):
    return '<br><span style="color:#696969">['+author+']<br>------</span><br><br>'


class RemarksTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(source_id='P123456',status='confirmed',url='https://example.org/005432',
                        basis='reciprocal catalogue links',identifiers=[dict(scheme='bdtns',value='005432')],
                        details=dict(remarks_available=True,fetched='2026-12-26',sha256='fd'*32))
        self.works = Works.__new__(Works)
        self.works.catalogue = {'B000123':'Example, A., Sample volume, Madrid 1959'}
        self.works.abbrevs = {}

    def test_multiple_signers_nested_markup(self):
        raw = page('One <b>place</b>.'+sign('A. Author')+'A sign <giš>here.'+sign('M. Editor')+'Unsigned')
        self.assertEqual(list(notes(raw)),[('One place.','A. Author',[]),('A sign here.','M. Editor',[]),
                                          ('Unsigned','',[])])

    def test_unmatched_body_preserves_only_metadata_and_mentions(self):
        raw = page('PROSE P123456 BDTNS 012345 and BDTNS 005432.'+sign('NOT CHECKED'))
        pending = set()
        row = evidence(self.row,raw,{},self.works,pending)
        note = row['details']['remarks'][0]
        self.assertEqual(note['bdtns_mentions'],['012345'])
        self.assertEqual(note['p_mentions'],['P123456'])
        self.assertEqual(note['review'],'unresolved')
        self.assertNotIn('PROSE',str(row))
        self.assertNotIn('NOT CHECKED',str(row))
        self.assertNotIn('relations',row)
        self.assertEqual(len(pending),1)

    def test_digest_bound_to_record_and_attribution(self):
        body = 'PRIVATE SOURCE TEXT'
        claim = dict(bids=['005432'],sha256=digest(body,'A. Author'),
                     relations=[dict(kind='rejected_envelope',target='bdtns:012345')],
                     facts=[dict(kind='collation',year='1996',corrections=0)],
                     publications=[dict(designation='Example, p. 98',key='bdtns:B000123')])
        lookup = reviewed([claim])
        result = evidence(self.row,page(body+sign('A. Author')),lookup,self.works,set())
        self.assertNotIn(body,str(result))
        relation = result['relations'][0]
        self.assertEqual((relation['remark'],relation['kind'],relation['target_scheme']),(1,'rejected_envelope','bdtns'))
        self.assertEqual(result['details']['remarks'][0]['facts'][0]['corrections'],0)
        self.assertEqual(result['publications'][0]['key_year'],'1959')
        self.assertNotIn('year',result['publications'][0])
        for raw in [page(body+sign('Other')),page(body+' differs'+sign('A. Author'))]:
            row = evidence(self.row,raw,lookup,self.works,set())
            self.assertNotIn('relations',row)
        claim['bids'] = ['000001']
        self.assertNotIn('relations',evidence(self.row,page(body+sign('A. Author')),reviewed([claim]),self.works,set()))

    def test_pair_is_not_a_join_or_a_generalized_clique(self):
        pairs = 'BDTNS 005432 // BDTNS 000234; BDTNS 000123 // BDTNS 005432'
        tail = ': Erman Utku Avşar (July 2026)'
        claim = avsar('005432',pairs+tail,[AVSAR])
        self.assertEqual([(r['kind'],r['target'])for r in claim['relations']],
                         [('text_parallel','bdtns:000234'),('text_parallel','bdtns:000123')])
        self.assertIsNone(avsar('000123',pairs+tail,[AVSAR]))
        self.assertIsNone(avsar('005432',pairs+tail,[]))
        self.assertIsNone(avsar('005432',pairs+': unrelated',[AVSAR]))

    def test_inventory_correction_requires_matching_edition(self):
        notice, = [r for r in read(REVIEW) if r['bids'] == ['039274']]
        remark = dict(notice['publications'][0], citation='Lambert and Figulla, RA 58',
                      key_status='candidate', key_basis='work or volume cited in BDTNS remark')
        direct = dict(remark, type='edition', designation=remark['designation'] + '*',
                      reference=remark['reference'] + '*', key_status='confirmed', status='confirmed')
        row = dict(self.row, source_id='P317335', object=dict(museum_no='BM 016029'),
                   details=dict(linked_p_ids=['P317335']), publications=[direct])
        checked = corrected_edition(row, notice, remark)
        self.assertEqual(checked['key_status'], 'asserted')
        self.assertEqual(checked['reference'], 'p. 105 no. 85')
        self.assertEqual(checked['key_evidence']['direct_designation'], 'RA 58, p. 105 no. 85*')
        for change in (dict(status='candidate'), dict(object=dict(museum_no='BM 016021')),
                       dict(details={}), dict(publications=[]),
                       dict(publications=[dict(direct, key_status='candidate')]),
                       dict(publications=[dict(direct, reference='p. 105 no. 86*')])):
            self.assertIs(corrected_edition(dict(row, **change), notice, remark), remark)
        self.assertIs(corrected_edition(row, dict(notice, issues=[]), remark), remark)

    def test_duplicate_review_or_replaced_cache_cannot_be_applied(self):
        claim = dict(bids=['005432'],sha256=digest('text','name'),facts=[dict(kind='collation')])
        with self.assertRaises(ValueError):
            reviewed([claim,claim])
        db = sqlite3.connect(':memory:')
        db.execute('CREATE TABLE pages (bid TEXT,digest TEXT,body BLOB)')
        db.execute('INSERT INTO pages VALUES(?,?,?)',('005432','other',zlib.compress(page('text'))))
        with self.assertRaisesRegex(ValueError,'cache differs'):
            list(build(db,[self.row],{},self.works,set()))
        db.close()

    def test_review_table_has_directed_rejection_and_contained_keys(self):
        entries = reviewed(read(REVIEW))
        source = [r for (bid,_),r in entries.items()if bid=='023293']
        rejected = [relation for r in source for relation in r.get('relations',()) if relation['kind']=='rejected_envelope']
        self.assertEqual([r['target'] for r in rejected],['bdtns:023294'])
        for record in entries.values():
            self.assertFalse(set(record)-{'bids','sha256','relations','publications','facts','issues'})
            self.assertTrue(all(i['kind'].startswith('remark_') for i in record.get('issues',())))

    def test_inventory_dispute_requires_the_original_signed_note(self):
        from unittest.mock import patch
        signature = digest('text', 'name')
        claim = dict(bids=['005432'], sha256=signature, relations=[
            dict(kind='rejected_inventory_assignment', target='bdtns:012345')])
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE pages (bid TEXT, body BLOB)')
        with patch('enrichment.acquire.bdtns_remarks.read', return_value=[claim]):
            db.execute('INSERT INTO pages VALUES(?,?)', ('005432', zlib.compress(page('text'+sign('name')))))
            pairs = inventory_disputes(db)
            self.assertEqual(pairs['005432','012345']['sha256'], signature)
            db.execute('UPDATE pages SET body=?', (zlib.compress(page('text'+sign('different'))),))
            self.assertEqual(inventory_disputes(db), {})

    def test_glued_tablets_and_post_publication_join_are_distinct(self):
        table = reviewed(read(REVIEW))
        for bid, expected in [('157939','bdtns:197185'), ('197185','bdtns:157939')]:
            links = [r for (source,_), entry in table.items() if source==bid
                     for r in entry.get('relations', ())]
            self.assertEqual([(r['kind'], r['target']) for r in links], [('glued_to', expected)])
        joins = [r for (source,_), entry in table.items() if source=='051655'
                 for r in entry.get('relations', ())]
        self.assertEqual([(r['kind'], r['target'], r['after']) for r in joins],
                         [('join','BM 013660','1961')])
