"""BDTNS extraction and match semantics. Tests do not contact BDTNS."""
import csv
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

from enrichment.acquire.bdtns import (
    BASE, RECORD, Works, assignments, author_matches, mapping, museum_index, parse, reduce_page,
    reconcile_disputes, reference_checks, resource_identifier, session,
)
from enrichment.acquire.bdtns_citations import (
    BIB, COS_SECTIONS, KYOTO_ENTRIES, WORK, additional_checks, locator, page_match,
    pagination, plate_match, publication_year,
)
from enrichment.acquire.bdtns_locators import (
    Checks, Pair, locator as comparable_locator, work_pairs,
)
from enrichment.acquire.bdtns_media import component_media
from enrichment.acquire.bdtns_verified import chapter_paragraphs, verify_numbered_work
from enrichment.common import ROOT, read


class BDTNSTests(unittest.TestCase):
    @staticmethod
    def works(catalogue, abbrevs=None):
        works = Works.__new__(Works)
        works.abbrevs = abbrevs or {}
        works.catalogue = catalogue
        works.records = {}
        return works

    def test_wildcard_policy_applies_to_the_complete_url(self):
        from requests import Response
        response = Response()
        response.status_code = 200
        response._content = (b'User-agent: *\nDisallow: /catalogo*.php?numBDTS=001230$\n'
                             b'Disallow: /*bibliografia*.php?*\n')
        with patch('requests.Session.send',return_value=response) as mocked:
            with session() as client:
                self.assertEqual(mocked.call_args.args[0].url,BASE+'robots.txt')
                self.assertEqual(client.get(RECORD+'001231').status_code,200)
                for url in (RECORD+'001230',BIB+'001231','https://example.org/a'):
                    with self.assertRaises(RuntimeError):
                        client.get(url)
                self.assertEqual(mocked.call_count,2)

    def test_metadata_boundary(self):
        html = b"""BDTNS 000012 = <table>
            <tr><td class="pblanco">Date</td></tr>
            <tr><td class="azul">00</td><td></td><td></td><td>S (2)</td></tr>
            <tr><td class="pblanco">References and External Resources</td></tr>
            <tr><td class="azul">A, B.</td><td>1888</td>
              <td>Ex. 2, p. 98<script>hidden</script></td>
              <td>Study (<a title="Translation">Ts</a>)</td></tr>
            <tr><td class="azul"></td><td></td>
              <td><a href="http://cdli.earth/P123456">CDLI P123456</a></td>
              <td>Resource</td></tr>
            <tr><td class="pblanco">Remarks</td></tr>
            <tr><td class="azul">secret BDTNS 012345</td></tr></table>
            <!--Textos y la imagen-->Text forbidden
            <img src="some_file" onmouseover="hiLite('x','y','Hand copy from A.','')">
            """
        raw = zlib.decompress(reduce_page(html))
        self.assertNotIn(b'forbidden', raw)
        row = parse('000012',raw)
        self.assertEqual(row['details']['seal'],'S (2)')
        self.assertEqual(row['details']['linked_p_ids'],['P123456'])
        self.assertEqual(row['details']['bdtns_mentions_in_remarks'],['012345'])
        self.assertEqual(row['publications'][0]['formats'],['translation'])
        self.assertEqual(row['resources'][0]['kind'],'hand_copy')
        for s in ('hidden','secret','some_file','forbidden'):
            self.assertNotIn(s, str(row))
        with self.assertRaises(ValueError):
            parse('000021',raw)

    @staticmethod
    def with_image(src, click=None, *, credit='Hand copy from DAS 311. © Publisher. © Museum.',
                   href='resultado_bibliografia_img.php?id_bdts=B000633', works=None):
        opened = f" onclick=\"AbrirImagen('{click}')\"" if click is not None else ''
        raw = f"""BDTNS 028614 = <table>
            <tr><td class="pblanco">Date</td></tr>
            <tr><td class="azul">00</td><td></td><td></td><td>S</td></tr>
            <tr><td class="pblanco">References and External Resources</td></tr>
            <tr><td class="azul">Lafont, B.</td><td>1985</td><td>DAS 311</td><td>Edition</td></tr>
            </table><!--Textos y la imagen-->
            <img name="img2" src="{src}"{opened}
            onmouseover="hiLite('img2','gen02on', '{credit}','{href}')">"""
        return parse('028614', zlib.decompress(reduce_page(raw.encode())), works)

    def test_image_link_preserves_label_record_and_copyright(self):
        path = './UR3_imagenes/imagenes/imagenes_027/U028614_1.gif'
        row = self.with_image('./'+path, path, works=self.works({'B000633':'Lafont, B., DAS, 1985'}))
        item = row['resources'][0]
        self.assertNotIn('issues', row)
        self.assertEqual(item['source_image'], 'img2')
        self.assertEqual(item['url'], 'https://bdtns.cesga.es/'+path[2:])
        self.assertEqual(item['record_url'], row['url'])
        self.assertEqual(item['status'], 'asserted')
        self.assertEqual(item['url_basis'], 'img.src and AbrirImagen')
        self.assertEqual(item['rights'], '© Publisher. © Museum.')
        self.assertEqual(item['credit'], 'Hand copy from DAS 311. '+item['rights'])
        self.assertEqual(item['work'], row['publications'][0]['key'])
        self.assertEqual(item['credit_url'], WORK+'B000633')
        self.assertNotIn('face', item)
        row = self.with_image(path, credit='Hand copy from DAS 311, drawing by Lafont, B.',
                              works=self.works({'B000633':'Lafont, B., DAS, 1985'}))
        self.assertEqual(row['publications'][0]['key_basis'], 'image credit for this designation')
        self.assertNotIn('rights',row['resources'][0])

    def test_image_urls_are_source_links_only(self):
        path = './UR3_imagenes/CDLI_imagenes/CDLI_imagenes_040/U028614_3.JPG'
        for bad in ['https://elsewhere.invalid/'+path, '../'+path, path+'?download',
                    path.replace('U028614','BAD'), 'javascript:open()']:
            with self.subTest(path=bad):
                row = self.with_image(bad)
                self.assertEqual(row['resources'][0]['url'], row['url'])
                self.assertEqual(row['issues'][0]['kind'], 'image_url_problem')
                self.assertNotIn(bad, str(row))
        row = self.with_image('', path, credit='Photograph from CDLI P123456.', href='http://cdli.earth/P123456')
        img = row['resources'][0]
        self.assertEqual((img['kind'], img['url_basis']), ('photo','AbrirImagen'))
        self.assertTrue(img['url'].endswith('U028614_3.JPG'))
        self.assertNotIn('rights', img)

    def test_two_discordant_image_links_do_not_override_the_tablet(self):
        path = 'UR3_imagenes/imagenes/imagenes_027/U028614_1.gif'
        row = self.with_image(path, path.replace('028614','073074'))
        assigned = next(assignments(row, {'P109033':'AO 1'}, {'P109033':'028614'}, {}))
        self.assertEqual(assigned['status'], 'asserted')
        item = assigned['resources'][0]
        self.assertEqual(item['status'], 'candidate')
        self.assertTrue(item['url'].endswith('U028614_1.gif'))
        self.assertTrue(item['open_image_url'].endswith('U073074_1.gif'))
        self.assertEqual({q['kind'] for q in assigned['issues']},
                         {'image_path_conflict','image_record_conflict'})
        self.assertTrue(all(q['value']=='028614' and q['source_image']=='img2' for q in assigned['issues']))

    def test_image_key_validation(self):
        path = 'UR3_imagenes/imagenes/imagenes_027/U028614_1.gif'
        for key in ('', 'B00063', 'B000633x', 'B000633&id_bdts=B000123'):
            row = self.with_image(path, href=WORK+key)
            self.assertNotIn('work', row['resources'][0])
            self.assertEqual(row['issues'][0]['kind'], 'image_credit_key_problem')
        row = self.with_image(path, href='https://invalid.example/?id_bdts=B000633')
        self.assertNotIn('work', row['resources'][0])
        row = self.with_image(path, works=self.works({}))
        self.assertEqual(row['resources'][0]['work_status'], 'candidate')
        self.assertEqual(row['issues'][0]['kind'], 'image_credit_key_problem')
        self.assertNotIn('key', row['publications'][0])

    def test_image_credit_disagreements_and_malformed_tip(self):
        path = 'UR3_imagenes/imagenes/imagenes_027/U028614_1.gif'
        for label, href in [('Yale BC 016231','http://collections.peabody.yale.edu/search/Record/YPM-BC-016230'),
                            ('CDLI P127678','http://cdli.earth/P275200')]:
            row = self.with_image(path, credit='Photograph from '+label+'. © Museum.', href=href)
            self.assertEqual(row['resources'][0]['status'], 'candidate')
            self.assertEqual(row['issues'][0]['kind'], 'image_credit_conflict')
        row = self.with_image(path, href='javascript:open()')
        self.assertNotIn('credit_url', row['resources'][0])
        self.assertEqual(row['issues'][0]['kind'], 'image_credit_url_problem')
        href = "http://www.wikiwand.com/fr/Troisième_dynastie_d'Ur"
        row = self.with_image(path, credit="Photograph from Wikiwand d\\'Ur. © Musée.", href=href)
        self.assertEqual(row['resources'][0]['credit_url'], href)
        self.assertIn("d'Ur", row['resources'][0]['credit'])
        self.assertEqual(row['issues'][0]['kind'], 'image_credit_problem')

    def test_crosslinks(self):
        ids = {'P000001':'AO 433','P000002':'AO 444','P000003':''}
        museums = museum_index(ids)
        row = {'details':{'linked_p_ids':['P000001','P000002']},'object':{'museum_no':'AO 00433'}}
        direct = {'P000002':'000022','P000003':'000022 dup?'}
        hits = list(assignments(row,ids,direct,museums))
        self.assertEqual([x['status'] for x in hits], ['confirmed','confirmed','candidate'])
        self.assertEqual(hits[-1]['issues'][0]['kind'],'possible_duplicate')
        hits = list(assignments(row,ids,{},museums))
        self.assertEqual(hits[1]['status'],'candidate')
        row['details'] = {}
        self.assertEqual(next(assignments(row,ids,{},museums))['status'],'candidate')
        self.assertEqual(next(assignments(row,ids,{},museums,{'P000001'}))['status'],'confirmed')

    def test_inventory_rejection_qualifies_only_the_weaker_assignment(self):
        bid, other = '014459', '187725'
        warning = dict(source_bid=bid, remark=1, sha256='fd'*32, predicate='rejected_inventory_assignment')
        records = []
        for pid, number, basis in [
                ('P134254', bid, 'reciprocal catalogue links'),
                ('P134254', other, 'BDTNS resource link and matching inventory number'),
                ('P123456', other, 'BDTNS resource link and matching inventory number')]:
            payload = dict(source_id=pid, status='confirmed', basis=basis)
            records.append((pid, number, zlib.compress(json.dumps(payload).encode())))
        reconcile_disputes(records, {(bid, other): warning})
        first, second, unrelated = [json.loads(zlib.decompress(r[2])) for r in records]
        self.assertEqual([r['status'] for r in (first, second, unrelated)],
                         ['confirmed', 'candidate', 'confirmed'])
        self.assertNotIn('issues', unrelated)
        for item, counterparty in [(first, other), (second, bid)]:
            issue = item['issues'][0]
            self.assertEqual(issue['kind'], 'bdtns_assignment_conflict')
            self.assertEqual(issue['conflicts'], [dict(warning, other_bid=counterparty)])

    def test_resource_urls_with_two_p_numbers_or_whitespace_remain_candidates(self):
        examples = (
            ('CDLI P501854//P501855', 'http://cdli.earth/P501854//P501855'),
            ('British Museum 1899,0415.482 (?)',
             'http://www.britishmuseum.org/collection/object/W_1899-0415-482 (?)'),
        )
        for label, href in examples:
            raw = f"""BDTNS 196985 = <table>
                <tr><td class="pblanco">Period</td></tr>
                <tr><td class="azul">Ur III</td></tr>
                <tr><td class="pblanco">References and External Resources</td></tr>
                <tr><td class="azul"></td><td></td><td><a href="{href}">{label}</a></td><td>Resource</td></tr>
                </table>"""
            row = parse('196985', raw.encode())
            self.assertEqual(row['resources'][0]['url'], href)
            self.assertEqual(row['resources'][0]['status'], 'candidate')
            self.assertEqual(row['issues'][0]['kind'], 'resource_url_problem')
            self.assertEqual(len(row['identifiers']), 1)
            if label.startswith('CDLI'):
                self.assertEqual(row['details']['linked_p_ids'], ['P501854','P501855'])

    def test_cdli_article_preserves_tablet_year_and_rejects_out_of_range_pages(self):
        citation = next(r['citation'] for r in read(ROOT/'evidence'/'bdtns_works.jsonl.gz')
                        if r['key']=='bdtns:B007324')
        works = self.works({'B007324':citation}, {'CDLB':{'Cuneiform Digital Library Bulletin'}})
        for page in (31, 51):
            ref = dict(authors='Földi, Zs., Molina, M.', year='2022',
                       designation=f'CDLB 2023: 3, §4, p. {page}', type='cataloguing')
            works.resolve('204751', ref, set())
            if page == 31:
                self.assertEqual((ref['key_status'], ref['year'], ref['key_year']),
                                 ('confirmed', '2022', '2023'))
                self.assertEqual(ref['key_evidence']['source_differences'], ['year differs from bibliography'])
            else:
                self.assertNotEqual(ref.get('key_status'), 'confirmed')

    def test_unpublished_cataloguing_and_item_locators_keep_separate_scopes(self):
        works = self.works({}, {'BM':{'Tablets in the collections of the British Museum, London'}})
        ref = dict(authors='Verderame, L.', year='2005', type='cataloguing', designation='BM 093494 (unpubl.)')
        works.resolve('066228', ref, set())
        self.assertNotIn('key', ref)
        self.assertIn('inventory', ref['reference_scope'])
        for label, stem, ref in [('AAICAB 1/4, TCICA 29', 'AAICAB 1/4', 'TCICA 29'),
                                 ('Bonhams 18947 L. 153 2', 'Bonhams 18947', 'L. 153 2'),
                                 ('BC Galleries x8598 3', 'BC Galleries', 'x8598 3')]:
            self.assertEqual(locator(label, works.abbrevs), (stem, ref))

    def test_exact_cdli_entries_preserve_authorship_conflicts(self):
        examples = (
            ('P283838','NABU 2006: 21','Wilcke, C.','2006','cdli:1693029','confirmed'),
            ('P332525','NABU 2013: 62','Dolan, C.','2013','cdli:1718448','candidate'),
            ('P332529','NM 31.461 (unpubl.)','Sigrist, M.','2003','cdli:117688','asserted'),
        )
        for pid, name, author, year, key, status in examples:
            ref = dict(designation=name, authors=author, year=year, url=BIB+'123456')
            verified = verify_numbered_work(pid, ref)
            self.assertEqual((verified['key'], verified['key_status']), (key, status))
            self.assertEqual(verified['key_evidence']['source_id'], pid)
            self.assertEqual(verified['source_url'], ref['url'])
            self.assertEqual(verify_numbered_work(pid, dict(ref, year='2021')), dict(ref, year='2021'))
            self.assertEqual(verify_numbered_work('P111111', ref), ref)
        self.assertNotIn('key', ref)

    def test_nisaba_31_part_and_volume_have_separate_citations(self):
        ref = dict(designation='Nisaba 31-2 141', authors='Alivernini, S., Greco, A.', year='2019',
                   key='bdtns:B006832', key_status='candidate', key_basis='volume',
                   citation='Full volume', url=WORK+'B006832')
        verified = verify_numbered_work('P377065', ref)
        self.assertEqual(verified['key'], 'cdli:153809')
        self.assertEqual(verified['container']['key'], ref['key'])
        self.assertEqual(verified['container']['citation'], ref['citation'])
        self.assertNotIn('citation', verified)
        self.assertEqual(verified['key_evidence']['reference'], 'Nisaba 31/2 141')

    def test_inventory_discrepancy_keeps_the_literal_locator(self):
        publication = dict(designation='BM III, p. 00 BM 013536 (unpubl.)')
        issues = list(reference_checks('024493',dict(museum_no='BM 014536'),[publication]))
        self.assertEqual([x['kind'] for x in issues],['reference_inventory_conflict','zero_locator'])
        self.assertEqual(issues[0]['designation'],publication['designation'])
        for mark in ('BM 13536','BM 014536 + BM 013536', 'AO 014536'):
            self.assertEqual([x['kind'] for x in reference_checks('024493',dict(museum_no=mark),[publication])],
                             ['zero_locator'])

    def test_padding_and_duplicates(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/'cdli.gz'
            with gzip.open(p, 'wt') as f:
                for i, key in enumerate(['1234','001234 dup?', '001234 '], start=1):
                    f.write(json.dumps({'id':i,'external_resources':[{
                        'external_resource':{'abbrev':'BDTNS'},'external_resource_key':key}]})+'\n')
            ids, links = mapping(p)
            self.assertEqual(len(ids),3)
            self.assertEqual(set(links),{'001234'})
            self.assertEqual(links['001234']['P000002'],'001234 dup?')

    def test_empty_response_preserves_the_incoming_link_and_duplicate_flag(self):
        raw = b"""BDTNS 000076 = <table>
            <tr><td class="pblanco">Period</td></tr>
            <tr><td class="azul"></td><td></td><td></td><td></td><td></td></tr>
            <tr><td class="pblanco">Date</td></tr>
            <tr><td class="azul"></td><td></td><td></td><td></td></tr></table>"""
        row = parse('000076',raw)
        for key in ('000076', '000076 dup?'):
            r = next(assignments(row, {'P128363':''}, {'P128363':key}, {}))
            self.assertEqual(r['status'],'candidate')
            self.assertEqual(r['details']['cdli_external_key'], key)
            self.assertEqual(r['issues'][-1]['kind'],'empty_catalogue_record')
            self.assertEqual(r['issues'][-1]['value'],'000076')
            self.assertEqual(len(r['issues']), 2 if 'dup?' in key else 1)

    def test_inventory_difference_leaves_reciprocal_link_intact(self):
        ids = {'P128479':'AO 03163'}
        row = dict(details=dict(linked_p_ids=['P128479']), object=dict(museum_no='AO 03463'))
        result = next(assignments(row, ids, {'P128479':'000766'}, museum_index(ids)))
        self.assertEqual(result['status'], 'confirmed')
        self.assertEqual(result['issues'][0]['kind'], 'inventory_number_conflict')
        for label in ('AO 3163', 'BM 03463', 'AO —', 'AO 00000', 'AO 3163 + AO 3164'):
            row['object']['museum_no'] = label
            result = next(assignments(row, ids, {'P128479':'000766'}, museum_index(ids)))
            self.assertNotIn('issues', result)

    def test_disambiguation_requires_volume(self):
        self.assertTrue(author_matches('Smith, A., Doe, B.', 'Smith, A., and Doe, B.C., Title'))
        works = self.works({'B000010':'Smith, A., Title one, Journal of Records 7 (2003) 2-7',
                            'B000011':'Smith, A., Title two, Journal of Records 7 (2003) 30-60'},
                           {'JR':{'Journal of Records, Bilbao'}})
        r = {'authors':'Smith, A.','year':'2003','designation':'JR 7, p. 4'}
        works.resolve('000012',r,set())
        self.assertEqual(r['key'],'bdtns:B000010')
        self.assertEqual(r['key_status'],'confirmed')
        r = {'authors':'Smith, A.','year':'2003','designation':'JR 17, p. 4'}
        works.resolve('000012',r,set())
        self.assertNotIn('key', r)
        r = {'authors':'Smith, A.','year':'2003','designation':'JR 7, no. 4'}
        works.resolve('000012',r,set())
        self.assertNotIn('key', r)

    def test_title_and_page_take_precedence_over_a_wrong_year(self):
        works = self.works({
            'B007472':'Molina, M., "A cache", Dubsar 37, Münster 2025, pp. 85-98',
            'B007499':'Molina, M., "The Laws", Keilschriftrecht zwischen Theorie und Praxis, '
                      'Wiesbaden 2026, pp. 265-339',
        })
        r = dict(authors='Molina, M.', year='2025', designation='Keilschriftrecht, p. 272 no. 9')
        works.resolve('000012', r, set())
        self.assertEqual((r['key'],r['reference']), ('bdtns:B007499','p. 272 no. 9'))
        self.assertEqual((r['year'], r['key_year']), ('2025','2026'))
        self.assertEqual(r['key_status'], 'candidate')
        self.assertIn('year differs from bibliography', r['key_issues'])
        self.assertEqual(r['url'], WORK+'B007499')

    def test_exact_published_paragraph_preserves_disputed_date(self):
        citation = next(r['citation'] for r in read(ROOT/'evidence'/'bdtns_works.jsonl.gz')
                        if r['key']=='bdtns:B007499')
        works = self.works({'B007499':citation})
        ref = dict(authors='Molina, M.',year='2025',designation='Keilschriftrecht, p. 272 no. 9')
        works.resolve('000735',ref,set())
        self.assertEqual(ref['key_status'],'candidate')
        ids = {'P128448':'','P128449':''}
        row = dict(details=dict(linked_p_ids=['P128448']),publications=[ref])
        a,b = list(assignments(row,ids,dict.fromkeys(ids,'000735'),museum_index(ids)))
        hit = a['publications'][0]
        self.assertEqual((hit['key'],hit['key_status'],hit['year'],hit['key_year']),
                         ('bdtns:B007499','confirmed','2025','2026'))
        self.assertEqual(hit['doi'],'10.13173/9783447124522.265')
        self.assertEqual(hit['key_evidence']['paragraphs'][0]['cited_as'],'RTC 295 = NSGU 126')
        self.assertEqual(hit['key_evidence']['source_differences'],['year differs from bibliography'])
        self.assertEqual(b['publications'][0],ref)
        self.assertEqual(ref['key_status'],'candidate')
        disputed = next(assignments(row,ids,{'P128448':'000735 dup?'},museum_index(ids)))
        self.assertEqual(disputed['publications'][0]['key_status'],'candidate')
        compound = 'p. 292 no. 53, p. 293 no. 56, p. 295 no. 60, p. 298 no. 69'
        hit = verify_numbered_work('P111164',dict(ref,reference=compound))
        self.assertEqual([x['paragraph'] for x in hit['key_evidence']['paragraphs']],['53','56','60','69'])
        for value in (compound.replace('69','68'), compound.replace('295','294'), compound+', p. 298 no. 69',
                      'p. 272 n. 9', 'p. 272 no. 9'):
            self.assertEqual(verify_numbered_work('P111164',dict(ref,reference=value))['key_status'],'candidate')

    def test_numbered_paragraph_index_agrees_with_independent_export(self):
        published = {(r['source_id'],p['reference'],p['cited_as'])
                     for r in read(ROOT/'evidence'/'relations_molina.jsonl.gz')
                     for p in r['publications'] if p.get('key')=='bdtns:B007499'
                     and p.get('year')=='2026' and '¶' in p['reference']}
        checked = {(r['source_id'],('pp. ' if '–' in r['pages'] else 'p. ')+r['pages']+', ¶'+r['paragraph'],
                    r['cited_as']) for r in chapter_paragraphs().values()}
        self.assertTrue(checked)
        self.assertEqual(published,checked)

    def test_author_and_year_alone_do_not_create_a_link(self):
        works = self.works({'B000010':'Smith, A., Some Title, Journal of Records 7 (2003) 2-7'},
                           {'JR':{'Journal of Records, Bilbao'}})
        for label in ('JR 17, p. 4', 'Unknown work, p. 3'):
            r = dict(authors='Smith, A.', year='2003', designation=label, url=BIB+'000012')
            works.resolve('000012', r, set())
            self.assertNotIn('key', r)
            self.assertEqual(r['url'], BIB+'000012')
            self.assertEqual(r['designation'], label)
        r = dict(authors='Smith, A.', year='2003', designation='JR 7, p. 94')
        works.resolve('000012', r, set())
        self.assertEqual(r['key_status'], 'candidate')
        self.assertIn('locator outside listed page range', r['key_issues'])

    def test_dates_and_locators(self):
        self.assertTrue(publication_year('Other 1960, Revue 8 (2016) 19 pp. [http://example.org/1980]', '2016'))
        self.assertFalse(publication_year('A study, 2016, https://example.org/1980', '1980'))
        self.assertTrue(publication_year('Journal 26 (1904-1905) 12-15', '1904-5'))
        self.assertTrue(publication_year('Journal 27 (1910-1914) 1-3', '1910-14'))
        self.assertEqual(pagination('Journal 8 (2016) 19 pp.'), ())
        self.assertEqual(pagination('Journal 8 (1969) 231-234 [Turkish], 235-238 [English]'),
                         ((231,234),(235,238)))
        self.assertTrue(page_match('Journal 8 (1991) 255-80', 'p. 269 n. 12'))
        self.assertTrue(page_match('Journal 1 (1961) 77-90, 135-146', 'p. 80, p. 142'))
        self.assertFalse(page_match('Journal 1 (1961) 77-90, 135-146', 'p. 80, p. 120'))
        self.assertIsNone(page_match('Journal 1 (1961) 77-90', 'no. 80'))
        self.assertTrue(plate_match('Journal 4 (1897) 69-86, pl. i-xxxii', 'pl. 29 no. 78'))
        self.assertFalse(plate_match('Journal 4 (1897) 69-86, pl. i-xxxii', 'pl. 39 no. 1'))

    def test_article_number_and_review_title(self):
        works = self.works({
            'B000001':'Smith, A., "Book 1", Nouvelles 2016: 62',
            'B000002':'Smith, A., "Book 2", Nouvelles 2016: 6',
            'B000003':'Smith, A., "Review of Journal of Records 7", Revue 3 (2016) 2-7',
        }, {'NABU':{'Nouvelles, Paris'},'JR':{'Journal of Records, Madrid'}})
        r = dict(authors='Smith, A.', year='2016', designation='NABU 2016: 6 §4')
        works.resolve('000012', r, set())
        self.assertEqual(r['key'], 'bdtns:B000002')
        self.assertEqual(r['reference'], '6 §4')
        r = dict(authors='Smith, A.', year='2016', designation='JR 7, p. 4')
        works.resolve('000012', r, set())
        self.assertNotIn('key', r)

    def test_locators_preserve_item_numbers_and_qualifiers(self):
        abbrevs = {'TCTI 1', 'MVN 7', 'HSS 4', 'ITT 2', 'HLC', 'SVS', 'QNAR',
                   'ASJ', 'Pisan-dub-ba Texts, Diss.', 'CBCT-PUL'}
        for designation, stem, ref in [
                ('EAH 033', 'EAH', '033'),
                ('AOS 32 X 6', 'AOS 32', 'X 6'),
                ('AOS 32 KK24', 'AOS 32', 'KK24'),
                ('AOS 32 Bab 14', 'AOS 32', 'Bab 14'),
                ("Farmer's Instructions 8.5.1", "Farmer's Instructions", '8.5.1'),
                ('Rochester XX1', 'Rochester', 'XX1'),
                ("Sotheby's 2003.06.20 N07914 L42 3", "Sotheby's 2003.06.20 N07914", 'L42 3'),
                ('Kleinanzeigen 2026.09.01 #3500408951','Kleinanzeigen 2026.09.01','#3500408951'),
                ('Studies Sigrist 028 08', 'Studies Sigrist', '028 08'),
                ('AuOr 17-18 223 22', 'AuOr 17-18', '223 22'),
                ('AuOr. Suppl. 11 752', 'AuOr. Suppl. 11', '752'),
                ('Fs. Owen 177 L. 05357', 'Fs. Owen', '177 L. 05357'),
                ('Letters 098:185', 'Letters', '098:185'),
                ('DAA 1 127 BM 013779', 'DAA 1', '127 BM 013779'),
                ('Managing the Land, Diss., T12', 'Managing the Land, Diss.', 'T12'),
                ('RIM E3/2.1.2.2016', 'RIM', 'E3/2.1.2.2016'),
                ('AAICAB 1/2, Ashm. 1974-580', 'AAICAB 1/2', 'Ashm. 1974-580'),
                ('MVN 12 CXI-CXII (CST 881)', 'MVN 12', 'CXI-CXII (CST 881)'),
                ('MVN 11 AA', 'MVN 11', 'AA'),
                ('TCTI 1 00628, p. 34', 'TCTI 1', '00628, p. 34'),
                ('ASJ 2, p. 206', 'ASJ 2', 'p. 206'),
                ('MVN 07 051', 'MVN 07', '051'),
                ('HSS 04 001', 'HSS 04', '001'),
                ('ITT 2 01010 + ITT 5 06848', 'ITT 2', '01010 + ITT 5 06848'),
                ('Pisan-dub-ba Texts, Diss., no. 184', 'Pisan-dub-ba Texts, Diss.', 'no. 184'),
                ('HLC 3 139 (pl. 101)', 'HLC 3', '139 (pl. 101)'),
                ('SVS I/1 001', 'SVS I/1', '001'),
                ('QNAR 1 017', 'QNAR 1', '017'),
                ('CBCT-PUL Ex 0179', 'CBCT-PUL', 'Ex 0179'),
                ('CCO I, T. 217', 'CCO I', 'T. 217'),
                ('Sumerisch III, p. 371, 401 T43', 'Sumerisch III', 'p. 371, 401 T43')]:
            self.assertEqual(tuple(locator(designation, abbrevs)), (stem, ref))

    def test_explicit_series_beats_repeated_title(self):
        works = self.works({
            'B000001':'Alpha, A., and Beta, B., A Very Long Shared Title, Journal 1, London 2000',
            'B000002':'Alpha, A., and Beta, B., A Very Long Shared Title, Journal 2, London 2000',
        }, {'JR':{'Journal, London'},
            'JR 2':{'A. Alpha and B. Beta, A Very Long Shared Title, Journal 2, London 2000'}})
        r = dict(authors='Beta, B., Alpha, A.', year='2000', designation='JR 2, no. 19')
        works.resolve('000012', r, set())
        self.assertEqual(r['key'], 'bdtns:B000002')
        self.assertEqual(r['key_status'], 'candidate')
        self.assertIn('author strings differ', r['key_issues'])

    def test_record_bibliography_and_item_are_distinct(self):
        works = self.works({'B000010':'Smith, A., Title, Journal of Records 7 (2003) 2-7'},
                           {'JR':{'Journal of Records, Bilbao'}})
        works.records = {'000012':works.catalogue}
        r = dict(authors='Smith, A.', year='2003', designation='JR 7, p. 4')
        works.resolve('000012', r, set())
        self.assertEqual(r['key_status'], 'asserted')
        self.assertIn('record bibliography', r['key_basis'])
        r = dict(authors='Smith, A.', year='2003', designation='JR 17, p. 4')
        works.resolve('000012', r, set())
        self.assertNotIn('key', r)

    def test_external_chapter_requires_page_support(self):
        works = self.works({'B007649':'Peled, I. (ed.), Structures of Power, '
                                     'Oriental Institute Seminars 12, Chicago 2017'},
                           {'OIS 12':{'I. Peled (ed.), Structures of Power, Chicago 2017'}})
        r = dict(authors='Culbertson, L.', year='2017', designation='OIS 12, p. 122 n. 49')
        works.resolve('000012', r, set())
        self.assertEqual((r['key'],r['reference']), ('ocb:KEI00130343','p. 122 n. 49'))
        self.assertIn('KEI00130343', r['url'])
        for loc in ('p. 110', 'pp. 129-135', 'no. 12'):
            r = dict(authors='Culbertson, L.', year='2017', designation='OIS 12, '+loc)
            works.resolve('000012', r, set())
            self.assertNotIn('key', r)
            self.assertIn('Peled', r['abbreviation_expansion'])
        for page in (216,222,227):
            r = dict(authors='Garfinkle, S.J.', year='2026', designation=f'SANER 36, p. {page}')
            works.resolve('000012',r,set())
            if page == 222:
                self.assertEqual(r['key'],'doi:10.1515/9781501520358-011')
                self.assertEqual(r['key_status'],'confirmed')
            else:
                self.assertNotIn('key',r)

    def test_inventory_and_work_type_only_support_a_candidate(self):
        works = self.works({'B006839':'Molina, M., Transliterations and collations of cuneiform '
                                     'tablets in the Yale Babylonian Collection, unpubl. ms., 2019'},
                           {'YBC':{'Tablets in the Yale Babylonian Collection, Yale Peabody Museum'}})
        r = dict(authors='Molina, M.', year='2019', designation='YBC 00909', type='collation')
        works.resolve('000012', r, set())
        self.assertEqual((r['key'],r['key_status']), ('bdtns:B006839', 'candidate'))
        r = dict(authors='Molina, M.', year='2019', designation='YBC 00909', type='study')
        works.resolve('000012', r, set())
        self.assertNotIn('key', r)

    def test_british_museum_unpublished_collation(self):
        works = self.works({'B000991':'Molina, M., Cuneiform Tablets from the British Museum, '
                                     'unpubl. ms., 4 vols., 1996-2015'},
                           {'BM':{'Tablets in the collections of the British Museum, London'}})
        for year, kind, expected in [('1996','collation',True),('1995','collation',False),('1996','study',False)]:
            row = dict(authors='Molina, M.',year=year,designation='BM 013603 (unpubl.)',type=kind)
            works.resolve('023052',row,set())
            if expected:
                self.assertEqual((row['key'],row['key_status']),('bdtns:B000991','candidate'))
                self.assertIn('no volume given', row['key_basis'])
            else:
                self.assertNotIn('key',row)

    def test_exact_support_for_collection_manuscripts(self):
        works = self.works({
            'B006559':'Langa Morales, C., Unpublished collations of Ur III texts from the British Museum, unpubl. ms., 2015',
            'B007585':'Flores, M., BM 18744, unpubl. ms., 2025',
            'B000995':'Such-Gutiérrez, M., Texts from the British Museum, unpubl. ms., 2005',
            'B000991':'Molina, M., Cuneiform Tablets from the British Museum, unpubl. ms., 4 vols., 1996-2015',
        },{'BM':{'British Museum'}})
        for author,year,item,kind,bkey in [
                ('Langa Morales, C.','2015','BM 012603','collation','B006559'),
                ('Such-Gutiérrez, M.','2005','BM 018592 (unpubl.)','edition','B000995'),
                ('Flores, M.','2025','BM 018744 (unpubl.)','study','B007585')]:
            r = dict(authors=author,year=year,designation=item,type=kind)
            works.resolve('000012',r,set())
            self.assertEqual((r['key'],r['key_status']),('bdtns:'+bkey,'candidate'))
        r = dict(authors='Flores, M.',year='2025',designation='BM 018745 (unpubl.)',type='study')
        works.resolve('000012',r,set())
        self.assertNotIn('key',r)
        r = dict(authors='Molina, M.',year='2017',designation='BM IV, p. 34 BM 012295',type='collation')
        works.resolve('000012',r,set())
        self.assertNotIn('key',r)
        works.resolve('035309',r,set())
        self.assertEqual((r['key'],r['key_status']),('bdtns:B000991','candidate'))
        self.assertIn('year differs from bibliography',r['key_issues'])
        row = dict(authors='Molina, M.',year='2017',designation='BM IV, p. 33-34 BM 021132',type='collation')
        works.resolve('041835',row,set())
        self.assertEqual((row['reference'], row['key_status']), ('p. 33-34 BM 021132', 'candidate'))
        self.assertIn('year differs from bibliography', row['key_issues'])

    def test_nisaba_apparent_page_conflict(self):
        works = self.works({'B001095':'Pomponio, F., and Verderame, L., Neo-Sumerian Girsu Texts '
                            '(with an Appendix by E. Santagati), '
                            'Nisaba. Studi Assiriologici Messinesi 17, Messina 2007'},
                           {'Nisaba':{'Nisaba. Studi Assiriologici Messinesi'}})
        p = dict(authors='Santagati, E.',year='2007',designation='Nisaba 17, p. 123',type='edition')
        for bid, row in [('000123', p.copy()), ('041841', dict(p,type='collation')),
                         ('041841', dict(p,designation='Nisaba 17, p. 122'))]:
            works.resolve(bid,row,set())
            self.assertNotIn('key',row)
        works.resolve('041841',p,set())
        self.assertEqual((p['key'],p['key_status'],p['reference']),('cdli:54460','candidate','p. 123'))
        self.assertEqual(p['container']['key'],'bdtns:B001095')
        self.assertIn('locator outside listed page range',p['key_issues'])
        self.assertEqual(p['key_evidence']['link_id'],275109792)
        self.assertIn('129–132',p['key_evidence']['reference'])

    def test_cited_item_is_distinct_from_x_rays(self):
        works = self.works({
            'B000736':'Owen, D.I., Neo-Sumerian Texts from American Collections, Materiali per il Vocabolario Neosumerico 15, Rome 1991',
            'B005842':'Owen, D.I., "x-rays images of MVN 15 364 (envelope)", 2007, unpubl. photos, unpubl. ms.',
        },{'MVN':{'Materiali per il Vocabolario Neosumerico, Rome'}})
        for label,expected in [('MVN 15 364 x-rays (unpubl.)','bdtns:B005842'),
                               ('MVN 15 365 x-rays (unpubl.)',None),('BDTNS 034370',None)]:
            p = dict(authors='Owen, D.I.',year='2007',designation=label,type='photo',url=BASE+'034370')
            works.resolve('034370',p,set())
            self.assertEqual(p.get('key'),expected)
            if label.startswith('BDTNS'):
                self.assertIn('photograph',p['reference_scope'])

    def test_reviewed_evidence_is_identical_to_scoped_source(self):
        scope = additional_checks()
        works = {r['key'][6:]:r for r in read(ROOT/'evidence'/'bibliography.jsonl.gz')
                 if r['key'][6:] in scope}
        self.assertEqual(set(works),set(scope))
        for k,r in scope.items():
            fingerprint = hashlib.sha256(works[k]['citation'].encode()).hexdigest()
            self.assertEqual(fingerprint,r['source_hash'],k)
            src = [s for s in works[k]['details']['records'] if s['ref']==r['authority']]
            self.assertEqual(len(src),1,k)
            if r['scope']=='printed entry':
                self.assertIn((k,r['locator']),{('B000267','p. 63'), ('B007553','p. 66 n. 10')})
                if k=='B007553':
                    self.assertEqual(src[0]['url']+'#page=4',r['url'])
            else:
                self.assertEqual((src[0]['url'],src[0]['scope']),(r['url'],r['scope']))

    def test_civil_direct_page_evidence_applies_only_to_the_cited_text(self):
        citation = next(r['citation'] for r in read(ROOT/'evidence'/'bdtns_works.jsonl.gz')
                        if r['key']=='bdtns:B007553')
        works = self.works({'B007553':citation},{'AuOr':{'Aula Orientalis'}})
        for bid,locator,status in [('038104','p. 66 n. 10','confirmed'),('038104','p. 66 n. 9','candidate'),
                                   ('000001','p. 66 n. 10','candidate')]:
            p = dict(authors='Civil, M.',year='2021',designation='AuOr 39, '+locator)
            works.resolve(bid,p,set())
            self.assertEqual(p['key_status'],status)
            if status=='confirmed':
                self.assertIn('locator outside listed page range',p['key_evidence']['source_differences'])
            else:
                self.assertNotIn('key_evidence',p)

    def test_reviewed_variant_expires_when_the_bibliography_changes(self):
        entry = next(r for r in read(ROOT/'evidence'/'bibliography.jsonl.gz') if r['key']=='bdtns:B000520')
        for suffix,expected in [('', 'confirmed'),(' rev.', 'candidate')]:
            works = self.works({'B000520':entry['citation']+suffix},
                               {'MVN':{'Materiali per il Vocabolario Neosumerico, Rome'}})
            item = dict(authors='Pettinato, G., Picchioni, S.A., Waetzoldt, H.',
                        designation='MVN 07 001',year='1978')
            works.resolve('021079',item,set())
            self.assertEqual(item['key_status'],expected)
            if expected=='confirmed':
                self.assertIn('author strings differ',item['key_evidence']['source_differences'])
                self.assertIn('collaborator',item['key_evidence']['note'])
                self.assertNotIn('key_issues',item)
            else:
                self.assertIn('author strings differ',item['key_issues'])
                self.assertNotIn('key_evidence',item)

    def test_kyoto_entry_ids_require_the_right_tablet_and_locator(self):
        records = {r['source_id']:r for r in read(ROOT/'evidence'/'cdli.jsonl.gz')
                   if r['source_id'] in {v[2] for v in KYOTO_ENTRIES.values()}}
        works = self.works({})
        for bid,(item,printed,pid,pubid,link) in KYOTO_ENTRIES.items():
            record = records[pid]
            self.assertIn(bid,[a['value'] for a in record['identifiers'] if a['scheme']=='bdtns'])
            ref = next(x for x in record['publications'] if x['link_id']==link)
            self.assertEqual((ref['key'],ref['designation']),('cdli:'+pubid,'Kyoto2000 no. '+printed))
            citation = dict(authors='Maekawa, K.',year='2000',designation='Kyoto 2000 no. '+item)
            works.resolve('005734',citation,set())
            self.assertNotIn('key',citation)
            works.resolve(bid,citation,set())
            self.assertEqual((citation['key'],citation['key_scope']),(ref['key'],'individual entry'))

    def test_punctuation_and_corrigenda(self):
        works = self.works({
            'B007153':'D’Agostino, F., "Stealing Barley", Studies in Honor of Francesco Pomponio, Münster 2021, pp. 73-86',
            'B000978':'Sigrist, M., Tablets from the Princeton Theological Seminary. Ur III Period. Part 2, Philadelphia 2005',
            'B006383':'Sigrist, M., "Corrigenda for PTST 2", 2005 [unpubl. ms. included in M. Sigrist, '
                      'Tablets from the Princeton Theological Seminary. Ur III Period. Part 2, Philadelphia 2005]',
        },{'Studies Pomponio':{'Editor, Studies in Honor of Francesco Pomponio, 2021'},
            'Princeton 2':{'M. Sigrist, Tablets from the Princeton Theological Seminary. Ur III Period. Part 2, Philadelphia 2008'}})
        for name,author,year,expected in [
                ('Studies Pomponio, p. 75',"D'Agostino, F.",'2021','B007153'),
                ('Princeton 2 245','Sigrist, M.','2005','B000978'),
                ('Corrigenda for PTST 2, no. 245','Sigrist, M.','2005','B006383')]:
            citation = dict(authors=author,year=year,designation=name)
            works.resolve('033296',citation,set())
            self.assertEqual(citation['key'],'bdtns:'+expected)

    def test_named_contribution_is_scoped_to_its_part(self):
        works = self.works({'B000903':'Milone, M.E., Spada, G., and Capitani, M., Umma Messenger Texts. '
                           'Girsu Messenger Texts in the British Museum [M. Capitani], '
                           'Nisaba. Studi Assiriologici Messinesi 3, Messina 2003'},
                           {'Nisaba':{'Nisaba. Studi Assiriologici Messinesi, Messina'}})
        for label in ('Nisaba 03-2 55', 'Nisaba 03-1 55', 'Nisaba 03 55'):
            r = dict(authors='Capitani, M.',year='2003',designation=label)
            works.resolve('000012',r,set())
            if label=='Nisaba 03-2 55':
                self.assertEqual((r['key'],r['key_status']),('bdtns:B000903','candidate'))
            else:
                self.assertNotIn('key',r)

    def test_named_corrigenda_remain_distinct_from_parent_book(self):
        works = self.works({'B006383':'Sigrist, M., "Corrigenda for PTST 2", 2005 [unpubl. ms. included in PTST 2]',
                            'B000001':'Sigrist, M., PTST 2, 2005'})
        r = dict(authors='Sigrist, M.',year='2005',designation='Corrigenda for PTST 2, no. 500')
        works.resolve('000012',r,set())
        self.assertEqual((r['key'],r['key_status']),('bdtns:B006383','candidate'))

    def test_ra57_combined_label_keeps_both_articles(self):
        works = self.works({
            'B001202': "Lambert, M., L'usage de l'argent-métal à Lagash, Orientale 57 (1963) 79-92",
            'B000376': "Fish, T., and Lambert, M., 'Vérification' dans la bureaucratie sumérienne, "
                       "Orientale 57 (1963) 93-97",
        })
        r = dict(authors='Lambert, M.',year='1963',designation='RA 57, p. 89+095 no. 2')
        works.resolve('012174',r,set())
        self.assertNotIn('key', r)
        self.assertIn('two articles',r['key_issues'][0])
        self.assertFalse(page_match(works.catalogue['B001202'],r['reference']))
        self.assertEqual([(q['key'],q['reference'],q['key_evidence']['reference']) for q in r['components']],
                         [('bdtns:B001202','p. 89','89, 1'),('bdtns:B000376','p. 095 no. 2','95 no. 2')])

    def test_compound_fish_citations_keep_articles_and_years_separate(self):
        works = self.works({
            'B000322': 'Fish, T., Example, Journal of Semitic Studies 1 (1956) 206-215',
            'B000344': 'Fish, T., Example, Manchester Cuneiform Studies 8 (1958) 50-82',
            'B000326': 'Fish, T., First article, Manchester Cuneiform Studies 6 (1956) 78-84',
            'B000328': 'Fish, T., Second article, Manchester Cuneiform Studies 6 (1956) 104-113',
        })
        ref = dict(authors='Fish, T.',year='1956',designation='MCS 6, p. 79+106')
        works.resolve('024153',ref,set())
        self.assertNotIn('key',ref)
        self.assertEqual([r['key'] for r in ref['components']],['bdtns:B000326','bdtns:B000328'])
        ref = dict(authors='Fish, T.',year='1956',designation='JSS 1, p. 214 + MCS 8, p. 60 H6334')
        works.resolve('024200',ref,{'B000322'})
        self.assertEqual(ref['key_scope'],'image credit')
        self.assertNotIn('locator outside listed page range',ref['key_issues'])
        self.assertEqual([(r['abbreviation'],r['year'])for r in ref['components']],
                         [('JSS 1','1956'),('MCS 8','1958')])

    def test_civil_reprint_checks_three_specific_tablets_only(self):
        works = self.works({'B000870':'Civil, M., "Of Reed Fences and Furrows", '
                                     'XLI. Rencontre, Berlin 1999, pp. 259-264'})
        for bid, page, item in [('000234',262,'BM 17759'), ('001117',263,'HLC 245'),
                                ('005710',263,'ITT 5 6856'), ('000012',263,''), ('005710',262,'')]:
            r = dict(authors='Civil, M.', year='1999', designation='CRRAI 48, p. '+str(page))
            works.resolve(bid, r, set())
            if item:
                self.assertEqual((r['key'],r['key_status']), ('bdtns:B000870', 'candidate'))
                self.assertIn('CRRAI 41', r['key_issues'][0])
                self.assertEqual(r['key_evidence']['item'], item)
                self.assertEqual(r['abbreviation'], 'CRRAI 48')
            else:
                self.assertNotIn('key', r)

    def test_article_lookup_is_distinct_from_its_container(self):
        works = self.works({'B006174':'Hallo, W.W. (ed.), The Context of Scripture. Volume III, Leiden 2003'})
        r = dict(authors='Hillard, K.', year='1994', designation='ASJ 16, p. 310')
        works.resolve('014133', r, set())
        self.assertEqual((r['key'],r['key_status']), ('cdli:1656406', 'confirmed'))
        r = dict(authors='Hillard, K.', year='1994', designation='ASJ 16, p. 321')
        works.resolve('014133', r, set())
        self.assertNotIn('key', r)
        works.abbrevs = {'COS':{'The Context of Scripture'}}
        r = dict(authors='Steinkeller, P.', year='2003', designation='COS 3.136A, p. 303')
        works.resolve('012664', r, set())
        self.assertNotIn('key', r)
        self.assertEqual(r['container']['key'], 'bdtns:B006174')
        self.assertEqual(r['container']['key_status'], 'candidate')

    def test_publisher_chapter_numbers(self):
        works = self.works({'B006174':'Hallo, W.W. (ed.), The Context of Scripture. Volume III, Leiden 2003'},
                           {'COS':{'The Context of Scripture'}})
        path = Path(__file__).parents[1]/'acquire'/'cos_works.tsv'
        with path.open(encoding='utf-8') as records:
            crosswalk = {r['key']:r for r in csv.DictReader(records, delimiter='\t')}
        self.assertEqual(len(crosswalk),len(COS_SECTIONS))
        for number, (author, page) in {'135A':('Steinkeller, P.','302'), '135B':('Steinkeller, P.','302'),
                                       '136F':('Steinkeller, P.','304'), '142':('Hallo, W.W.','312')}.items():
            r = dict(authors=author, year='2003', designation=f'COS 3.{number}, p. {page}', url=BIB+'012664')
            works.resolve('012664', r, set())
            chapter = crosswalk[r['key']]
            self.assertEqual((r['key_status'], chapter['relation']), ('confirmed','part_of'))
            self.assertIn(r['title'], chapter['basis'])
            self.assertTrue(r['url'].endswith('3-'+number+'.cso-1-tr1-eng%3A1/'))
            self.assertEqual(r['source_url'], BIB+'012664')
            self.assertEqual(r['container']['key'],chapter['target'])
            self.assertEqual(r['reference'],f'3.{number}, p. {page}')
            self.assertIn('Reader text not consulted', r['key_evidence']['note'])

    def test_library_identification_of_part(self):
        title = ('Pettinato, G., and Waetzoldt, H., G. Reisner, Tempelurkunden aus Telloh. '
                 'Testi, Studi per il Vocabolario Sumerico I, Rome 1985')
        for variant in (title, title.replace('Testi','Indice')):
            works = self.works({'B000973':variant}, {'SVS':{'Studi per il Vocabolario Sumerico, Rome'}})
            r = dict(authors='Pettinato, G., Waetzoldt, H.', year='1985', designation='SVS I/1 001')
            works.resolve('000012',r,set())
            if variant==title:
                self.assertEqual((r['key_status'], r['key_evidence']['key']),('confirmed','k10plus:253214556'))
            else:
                self.assertEqual(r['key_status'],'candidate')
                self.assertNotIn('key_evidence',r)

    def test_direct_credit_preserves_disagreement_and_source_url(self):
        works = self.works({'B000001':'Jones, A., Other title, 1905'})
        r = dict(authors='Jones, A.', year='1906', designation='Example, p. 12',
                 url='https://example.org/object')
        works.resolve('000012', r, {'B000001'})
        self.assertEqual((r['key'], r['key_status']), ('bdtns:B000001', 'asserted'))
        self.assertEqual(r['source_url'], 'https://example.org/object')
        self.assertEqual(r['year'], '1906')
        self.assertEqual(r['key_year'], '1905')

    def test_credit_with_a_shared_designation_stays_on_its_own_work(self):
        works = self.works({'B006677':'Vita, P., Cuneiform tablets in the Musei Vaticani, 2017'})
        name = 'Musei Vaticani exhibit 01'
        refs = [dict(authors=a, year=y, designation=name, type='photo')
                for a,y in [('Molina, M.', '2024'), ('Vita, P.', '2017')]]
        works.resolve_rows('018471', refs, {name:{'B006677'}})
        self.assertNotIn('key', refs[0])
        self.assertIn('image credit shared by different citation rows', refs[0]['key_issues'])
        self.assertEqual((refs[1]['key'],refs[1]['key_status']), ('bdtns:B006677', 'asserted'))
        self.assertEqual([r['reference'] for r in refs], ['exhibit 01', 'exhibit 01'])

    def test_components_keep_distinct_volume_years(self):
        works = self.works({
            'B000071':'Genouillac, H. de, Tello conservées au Musée Impérial Ottoman 3, Paris 1912',
            'B000143':'Genouillac, H. de, Tello conservées au Musée Impérial Ottoman 5, Paris 1921',
            'B000050':'Genouillac, H. de, Tello conservées au Musée Impérial Ottoman 12, Paris 1910',
        },{'ITT 2':set(),'ITT 3':set(),'ITT 5':set()})
        name = 'ITT 3 05262+ITT 5 06729'
        q = dict(authors='Genouillac, H. de',year='1921',designation=name)
        works.resolve('002664',q,{'B000143'})
        self.assertEqual((q['key'],q['key_scope'],q['designation']), ('bdtns:B000143','image credit',name))
        self.assertEqual([(x['key'],x['reference'],x['year'])for x in q['components']],
                         [('bdtns:B000071','05262','1912'),('bdtns:B000143','06729','1921')])
        parts = list(works.components('002104','ITT 2 01010 + ITT 5 06848'))
        self.assertNotIn('key',parts[0])
        self.assertEqual(parts[0]['designation'],'ITT 2 01010')
        self.assertEqual(parts[1]['key'],'bdtns:B000143')

    def test_auction_lot_and_abbreviated_journal(self):
        self.assertEqual(locator('Artemis Gallery Lot 0103 #194837',{}),
                         ('Artemis Gallery','Lot 0103 #194837'))
        works = self.works({'B007669':'Example, A., "Title", ZA 108 (2018) 100-131'},
                           {'ZA':{'Zeitschrift für Assyriologie, Berlin'}})
        for year,page in [('2018',115),('2018',1150),('2019',115)]:
            q = dict(authors='Example, A.',year=year,designation=f'ZA 108, p. {page}')
            works.resolve('021049',q,set())
            self.assertEqual(q.get('key'),'bdtns:B007669' if year=='2018' and page==115 else None)

    def test_reviewed_abbreviations_and_initials(self):
        works = self.works({
            'B007488':'Neumann, H., "Der sumerische Baumeister", Houses and Households in '
                      'Ancient Mesopotamia, Leiden 1996, pp. 153-169',
            'B000446':'Sauren, H., "Title", Annali Istituto Universitario Orientale 31 (1971) 165-182',
            'B000463':'Sauren, H., and Naster, P., "Title", Orientalia Lovaniensia Periodica 4 (1973) 17-70',
        }, {'OLP':{'Orientalia Lovaniensia Periodica, Leuven'}})
        r = dict(authors='Sauren, H.', year='1971', designation='AION 31, p. 167')
        works.resolve('000012',r,set())
        self.assertEqual((r['key'],r['key_status']), ('bdtns:B000446','candidate'))
        r = dict(authors='Naster, P., Sauren, H.,', year='1973', designation='OLP 4, p. 49 no. 49')
        works.resolve('018026',r,set())
        self.assertEqual((r['key'],r['key_status']), ('bdtns:B000463','candidate'))
        self.assertEqual(r['authors'],'Naster, P., Sauren, H.,')
        for year, page in [('1996','p. 155'),('1997','p. 155'),('1996','p. 180'),('1996','no. 155')]:
            r = dict(authors='Neumann, G.',year=year,designation='CRRAI 40, '+page)
            works.resolve('000012',r,set())
            if year == '1996' and page == 'p. 155':
                self.assertEqual((r['key'],r['key_status']), ('bdtns:B007488','candidate'))
            else:
                self.assertNotIn('key',r)

    def test_object_targets_are_strict_and_exclude_casts(self):
        self.assertEqual(resource_identifier(
            'British Museum 1894,1015.3', 'http://www.britishmuseum.org/collection/object/W_1894-1015-3'
        )[0]['value'], 'W_1894-1015-3')
        self.assertIsNone(resource_identifier(
            'Musée du Louvre G 2634 (cast)', 'http://collections.louvre.fr/ark:/53355/cl010361221'
        )[0])
        self.assertIsNone(resource_identifier(
            'Musée du Louvre AO 27506', 'http://collections.louvre.fr/recherche?q=AO+27506'
        )[0])
        value, issue = resource_identifier(
            'Yale BC 016231', 'http://collections.peabody.yale.edu/search/Record/YPM-BC-016230')
        self.assertIsNone(value)
        self.assertEqual(issue['target'], 'YPM-BC-016230')

    def test_conflicting_p_target_does_not_confirm_identity(self):
        raw = b"""BDTNS 000012 = <table>
            <tr><td class="pblanco">Date</td></tr>
            <tr><td class="azul">00</td><td></td><td></td><td>N</td></tr>
            <tr><td class="pblanco">References and External Resources</td></tr>
            <tr><td class="azul"></td><td></td>
              <td><a href="http://cdli.earth/P123455">CDLI P123456</a></td>
              <td>Resource</td></tr></table>"""
        row = parse('000012',raw)
        result = list(assignments(row, {'P123456':''}, {'P123456':'000012'}, {}))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['status'], 'candidate')
        self.assertEqual(result[0]['issues'][0]['kind'], 'resource_label_conflict')
        self.assertEqual(result[0]['issues'][0]['value'], '000012')

    def test_short_photo_link_is_distinct_from_the_file_and_the_tablet(self):
        raw = b"""BDTNS 035272 = <table>
            <tr><td class="pblanco">Date</td></tr>
            <tr><td class="azul">00</td><td></td><td></td><td>N</td></tr>
            <tr><td class="pblanco">References and External Resources</td></tr>
            <tr><td class="azul"></td><td></td>
              <td><a href="https://bdtns.cesga.es/029076">BDTNS 035272</a></td>
              <td>Resource (<a title="Photo">P</a>)</td></tr></table>"""
        row = parse('035272', raw)
        row['details']['linked_p_ids'] = ['P109330']
        record, = assignments(row, {'P109330': 'BM 019972'}, {'P109330': '035272'}, {})
        self.assertEqual(record['status'], 'confirmed')
        route, = record['resources']
        self.assertEqual((route['label'], route['status']), ('BDTNS 035272', 'candidate'))
        self.assertEqual(record['issues'][0]['target'], '029076')
        self.assertEqual(len(record['identifiers']), 1)
        for label, href in [('BDTNS 029076Ur-sila-luh', BASE + '029076'),
                            ('BDTNS 029076', None), ('BDTNS 029076', RECORD + '035272')]:
            self.assertEqual(resource_identifier(label, href), (None, None))

    def test_component_credits_remain_local_to_the_named_inventory(self):
        mark = 'BM 013650 (ASJ 10 86f.) + JRL 0881 (CST 881)'
        caption = 'Photograph from CDLI P108388 (JRL 0881). © CDLI. © British Museum [artifact owner].'
        original = [dict(kind='photo', url='file', credit=caption, status='asserted'),
                    dict(kind='photo', url='record', label='CDLI P108388 (JRL 0881)'),
                    dict(kind='hand_copy', credit='Hand copy from MVN 12 (CST 881).'),
                    dict(kind='hand_copy', credit='Hand copy from ASJ (BM 013650 + CST 881).'),
                    dict(kind='hand_copy', credit='Hand copy from CDLI P108388 (composition).'),
                    dict(kind='photo', url='file', credit=caption.replace('P108388','P108389'))]
        row = dict(source_id='P108388', object=dict(museum_no=mark), resources=original)
        component_media(row, 'BM 013650 + JRL 0881')
        photo, pointer, copy, *other = row['resources']
        self.assertEqual((photo['status'], photo['credit']), ('candidate', caption))
        self.assertEqual(row['issues'][0]['kind'], 'image_owner_conflict')
        self.assertNotIn('status', pointer)
        self.assertEqual([x['component'] for x in (photo, pointer, copy)], ['JRL 0881']*3)
        self.assertFalse(any('component' in x for x in [*other,*original]))
        row = dict(source_id='P108388', object=dict(museum_no=mark), resources=original)
        component_media(row, 'BM 013650 + JRL 0882')
        self.assertEqual(row['resources'], original)

    def test_tablet_and_envelope_from_captions_only(self):
        mark = 'MAH 16278 (tab.) + L 00866 (env., Istanbul Archaeological Museum)'
        credits = ['Photograph from CDLI P145700 (tab.). © Istanbul Archaeological Museum [artifact owner].',
                   'Photograph from ITT 2 00866, pl. II (env.). © Istanbul Archaeological Museum [artifact owner].',
                   'Hand copy from Sumerisch II, p. 260 T34.']
        row = dict(source_id='P145700', object=dict(museum_no=mark),
                   resources=[dict(kind='photo', url=f'/{i}/U015139_1.jpg', credit=s, status='asserted')
                              for i,s in enumerate(credits)])
        component_media(row, 'Ist L 00866 & MAH 16278')
        tablet, envelope, unspecified = row['resources']
        self.assertEqual((tablet['component'],tablet['status']), ('MAH 16278','candidate'))
        self.assertEqual((envelope['component'],envelope['status']), ('L 00866','asserted'))
        self.assertNotIn('scope', unspecified)


class LocatorChecks(unittest.TestCase):
    pair = Pair('cdli:167287', 'bdtns:B000552', 'title and pages', 'asserted')
    left = dict(publication_id=167287, id=276900025, exact_reference='p. 103 161',
                publication=dict(designation='Orient 16 (pp. 1-110)'))
    right = dict(key='bdtns:B000552', abbreviation='Orient 16',
                 reference='p. 103 no. 160', designation='Orient 16, p. 103 no. 160',
                 key_status='asserted')

    def compare(self, pairs, cdli, bdtns):
        checks = Checks(pairs)
        checks.add_cdli('P124758',cdli)
        return list(checks.issues('P124758',bdtns))

    def test_single_work_and_locator(self):
        issues = self.compare(work_pairs(None), [self.left], [self.right])
        self.assertEqual(len(issues),1)
        i = issues[0]
        self.assertEqual(i['kind'],'publication_locator_conflict')
        self.assertEqual((i['field'],i['cdli_link_id']), ('item',276900025))
        self.assertEqual(i['bdtns_designation'],self.right['designation'])
        self.assertEqual(i['key_status'],'asserted')
        self.assertEqual(i['work_status'],'asserted')
        q = dict(self.right, key_status='candidate')
        self.assertEqual(self.compare([self.pair],[self.left],[q])[0]['key_status'],'candidate')

    def test_noncomparable_locators(self):
        for ref in ('103', 'p. 103', 'p. 103 no. 000', 'p. 103 no. 160', 'p. 103 nos. 160-161',
                    'pl. 104 no. 166', 'p. 103 no. 160 n. 12'):
            self.assertFalse(self.compare([self.pair],[dict(self.left, exact_reference=ref)],[self.right]))
        for label, ref in [('CT 7','pl. 05–06, BM 017759'),('TUT','000'),('ASJ 2','123')]:
            self.assertIsNone(comparable_locator(label,ref,cdli=True))
            self.assertIsNone(comparable_locator(label,ref,cdli=False))
        for label, left, right in [('TUT','01a','001a'),('TÉL','111e','0111e'),
                                   ('CT 7','pl. 05, BM 012934','pl. 5 BM 012934'),
                                   ('Orient 16','p. 0103 0160','p. 103 no. 160'),
                                   ('RA 4','pl. 31 80','pl. 31 no. 80')]:
            a = comparable_locator(label,left,cdli=True)
            self.assertIsNotNone(a)
            self.assertEqual(a,comparable_locator(label,right,cdli=False))

    def test_unique_work_and_unique_locator_required(self):
        self.assertFalse(self.compare([self.pair], [self.left]*2, [self.right]))
        self.assertFalse(self.compare([self.pair], [self.left], [self.right]*2))
        pairs = [self.pair, self.pair._replace(bdtns='bdtns:B000100')]
        self.assertFalse(self.compare(pairs, [self.left], [self.right]))
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'links.jsonl.gz'
            with gzip.open(path,'wt') as f:
                for relation, status in [('has_part','confirmed'),('part_of','confirmed'),
                                         ('same_work','candidate'),('same_work_in_series','confirmed')]:
                    f.write(json.dumps(dict(key=self.pair.cdli,target=self.pair.bdtns,
                                            relation=relation,status=status,method='test'))+'\n')
            self.assertFalse(self.compare(work_pairs(path), [self.left], [self.right]))

    def test_single_page_or_plate_differences(self):
        for a,b,expected in [('p. 102 160','p. 103 no. 160','page'),('p. 73','p. 75','page'),
                             ('pl. 23 no. 1','pl. 24 no. 1','plate'),('pl. 22','pl. 24','plate')]:
            left = dict(self.left,exact_reference=a)
            right = dict(self.right,reference=b,designation='Orient 16, '+b)
            result = self.compare([self.pair],[left],[right])
            self.assertEqual(result[0]['field'],expected)


if __name__ == '__main__':
    unittest.main()
