"""Reconcile historical edition pointers without needing the original PDFs."""
import unittest

from enrichment.acquire.relations_ast import (
    Source, assessment, compare_dates, edition_ref, reading_kind,
)
from enrichment.acquire.relations_ast_index import FILES, headings, parse, url
from enrichment.acquire.relations_ast_works import (
    ARTICLES, BOOKS, cited, compare_work, locator_key, register_works, reports,
)
from enrichment.common import CONFIDENCE, ROOT, read


class ParserTest(unittest.TestCase):
    def test_seal_scope_is_local_to_this_edition(self):
        record = dict(id='P123456', name='Text 1', page=10)
        def classify(group, *lines):
            item = parse(group, record, [(10, line) for line in lines])
            return reading_kind(item)[0]
        self.assertEqual(classify('cdli', 'seal 1', '1 x-x', '2 x x'), 'edition_record')
        self.assertEqual(classify('bdtns', 's. 1 x-x', 's. 2 x'), 'edition_record')
        self.assertEqual(classify('cdli', 'seal 1', '1 [x]-lu2', '2 x x'), 'seal_transliteration')
        self.assertEqual(classify('cdli', 'seal 1', '1 x', 'rev.', '2 mu'), 'transliteration')
        self.assertEqual(classify('cdli', 'obv.', '1 mu', 'seal 1', '1 x'), 'transliteration')

    def test_numeric_continuation_is_scoped(self):
        body = [(16075, 'k AuOr 31'), (16075, '165'), (16075, 'o. 1 label')]
        record = dict(id='001523', name='OBTR 253', page=16075)
        item = parse('bdtns', record, body)
        self.assertEqual(item['aliases'], ['AuOr 31 165'])
        self.assertEqual(item['readings'], ['numbered'])
        body[1] = (16075, '166')
        with self.assertRaisesRegex(ValueError, 'wrapped final bibliography'):
            parse('bdtns', record, body)

    def test_scoped_locator_variants(self):
        self.assertEqual(cited('Letters 081134')['key'], 'bdtns:B000765')
        self.assertEqual(cited('BE 3-1 155')['key'], 'bdtns:B000051')
        self.assertIn('key_issues', cited('RA 10 065 29'))
        self.assertEqual(cited('COS 3.135A, p. 302')['key'],
                         'urn:cts:suxLit:cso-sux.3-135A.cso-1-tr1-eng')
        self.assertNotIn('key', cited('COS 3.135A, p. 310'))
        self.assertEqual(cited('Messaggeri, Diss., 20')['key'], 'bdtns-abbrev:messaggeri-diss')

    def test_headings_and_bibliography(self):
        body = [(3, 'RTC 307'), (3, 'BDTNS No.: 000747'), (3, 'Provenance: Ĝirsu'),
                (3, 'k ITT 2 00734 k CDLI P128460'), (3, 'o. 1 letters'),
                (4, 'r. 2 fragment'), (4, 'RTC 308'), (4, 'BDTNS No.: 000748'), (4, 's. 1 seal')]
        first, second = [parse('bdtns', *record) for record in headings('bdtns', body)]
        self.assertEqual(first['name'], 'RTC 307')
        self.assertEqual(edition_ref(first), 'pp. 2–3 (PDF pp. 3–4), 000747')
        self.assertEqual(first['aliases'], ['ITT 2 00734', 'CDLI P128460'])
        self.assertEqual(first['references'], [(3, 'P128460')])
        self.assertEqual(reading_kind(first)[0], 'transliteration')
        self.assertEqual(reading_kind(second)[0], 'seal_transliteration')
        self.assertNotIn('aliases', second)
        with self.assertRaises(ValueError):
            list(headings('bdtns', [(4, 'RTC 307'), (5, 'BDTNS No.: 000747')]))

    def test_lines_and_notices(self):
        record = dict(id='P123456', name='Text 1', page=10)
        x = parse('cdli', record, [(10, 'Reconstruction Q500165'), (10, 'I 1 fragment')])
        self.assertEqual(x['q'], ['Q500165'])
        self.assertEqual(reading_kind(x)[0], 'reconstruction')
        self.assertEqual(reading_kind(dict(flags=['lost']))[0], 'edition_record')
        self.assertEqual(reading_kind(dict(readings=['x']))[0], 'unnumbered_transliteration')
        entry = parse('bdtns', dict(id='000123', name='Title', page=3),
                      [(3, 'k RTC 19 k NATN,'), (3, 'o. 1 reading'), (3, 'r. 2 reading')])
        self.assertEqual(entry['aliases'], ['RTC 19', 'NATN,'])
        self.assertIsNone(cited('NATN,'))
        self.assertIsNone(cited('QNAR 1 BM 019386 x reading'))
        self.assertIsNone(cited('CDLI P123456'))

    def test_bibliographical_scope(self):
        self.assertFalse(BOOKS.keys() & ARTICLES.keys())
        for ranges in ARTICLES.values():
            end = 0
            for start, finish, key in sorted(ranges):
                self.assertLess(end, start)
                self.assertLessEqual(start, finish)
                self.assertGreater(key, 0)
                end = finish
        self.assertEqual(cited('Studi Mayer 271, 281, 287')['key'], 'bdtns:B005858')
        self.assertEqual(cited('Studi Mayer 60')['key'], 'bdtns:B005911')
        self.assertEqual(cited('NABU 2011:72 3')['key'], 'bdtns:B006246')
        self.assertNotIn('key', cited('NABU 2011:721 3'))
        self.assertEqual(cited('AOAT 25 449 13')['key'], 'bdtns:B000498')
        self.assertEqual(cited('AOAT 25 082 13')['key'], 'bdtns:B000489')
        self.assertNotIn('key', cited('AOAT 25 090 13'))
        self.assertNotIn('key', cited('RA 57 089+095 2'))
        self.assertEqual(cited('ASJ 16 310')['key'], 'cdli:1656406')
        self.assertEqual(cited('Nisaba 03-2 12')['key'], 'bdtns:B000903')
        manuscript = cited('Messaggeri, Diss., 72')
        self.assertEqual(manuscript['publication_status'], 'unpublished doctoral manuscript')
        self.assertNotEqual(manuscript['key'], cited('Nisaba 22 072')['key'])
        self.assertNotIn('key', cited('Messaggeri, Diss., 76'))
        self.assertEqual(cited('Zinbun 21 pl. 01 37')['key'], 'bdtns:B001099')
        self.assertNotIn('key', cited('Zinbun 21 pl. 02 37'))
        self.assertEqual(cited('LAOS 1 16a+b')['reference'], '16a+b')
        self.assertEqual(cited('BSA 1, 78-79, 92')['key'], 'bdtns:B001078')
        self.assertEqual(cited('BSA 2 088 1')['key'], 'bdtns:B000638')
        self.assertEqual(cited('NABU 2006: 21')['key'], 'cdli:1693029')
        self.assertIn('key_issues', cited('AuOr 10 89 3'))
        self.assertNotIn('key', cited('AuOr 10 74 3'))
        self.assertEqual(cited('RA 03 135-2')['reference'], '135-2')
        self.assertNotIn('key', cited('RA 03 136-2'))
        self.assertEqual(cited('RT 31 130-1')['key'], 'bdtns:B005788')
        self.assertEqual(cited('Kyoto 2000 no. G')['key'], 'cdli:51807')
        self.assertNotIn('key', cited('Kyoto 2000 no. 05'))
        self.assertEqual(cited('Babyl. 3, pl. 2 7')['reference'], 'pl. 2 7')
        item = dict(name='TCTI 1 00734 = 00892', aliases=['CDLI P128460'])
        report, = reports(item, 'ast:bdtns:2015', 'p. 7', 'https://example.org/')
        self.assertEqual(report['status'], 'candidate')
        item = dict(name='ITT 3 05262+ITT 5 06729')
        parts = list(reports(item, 'ast:bdtns:2015', 'p. 7', 'https://example.org/'))
        self.assertEqual([p['key'] for p in parts], ['bdtns:B000071', 'bdtns:B000143'])
        self.assertTrue(all(p['compound_designation'] == item['name'] for p in parts))
        combined = dict(id='012174', name='RA 57 089+095 2')
        split = list(reports(combined, 'ast:bdtns:2015', 'p. 7', 'https://example.org/'))
        self.assertEqual([p['key'] for p in split], ['bdtns:B001202', 'bdtns:B000376'])
        self.assertEqual([p['reference'] for p in split], ['089', '095 2'])
        compacted = dict(id='024200', name='JSS 1, 214+MCS 860 H6334')
        first, second = reports(compacted, 'ast:bdtns:2015', 'p. 7', 'https://example.org/')
        self.assertEqual((first['key'], second['key']), ('bdtns:B000322', 'bdtns:B000344'))
        self.assertEqual(second['status'], 'candidate')

    def test_confirmed_work_alignment(self):
        self.assertEqual(locator_key('RA 19, p. 40 no. 18'), locator_key('RA 019 040 018'))
        self.assertNotEqual(locator_key('RA 19 40 18'), locator_key('RA 19 40 18a'))
        self.assertNotEqual(locator_key('RA 19 40 18'), locator_key('RA 19 40 1-8'))
        index = {}
        sample = dict(designation='AJSL 27, p. 322', key='bdtns:B006440', key_status='confirmed')
        register_works(index, [sample, dict(sample, key='bdtns:B000001', key_status='candidate')])
        report = dict(designation='AJSL 27 322', status='asserted')
        uncertain = dict(report, status='candidate')
        compare_work(uncertain, index, '000900')
        self.assertNotIn('key', uncertain)
        self.assertIsNone(compare_work(report, index, '000900'))
        self.assertEqual(report['key'], sample['key'])
        register_works(index, [dict(sample, key='bdtns:B000002')])
        conflict = compare_work(report, index, '000900')
        self.assertEqual(conflict['kind'], 'ast_work_key_difference')
        self.assertEqual(report['key'], sample['key'])

    def test_confidence_follows_the_record(self):
        src = Source('RTC 307', 'Ist L 00734', '', 'update')
        src.add('000747', 'cdli')
        item = dict(id='000747', page=4, name='RTC 307')
        def confidence():
            return assessment('P128460', src, item, {'000747'}, {'P128460'})['status']
        self.assertEqual(confidence(), 'asserted')
        item['references'] = [(4, 'P128460')]
        self.assertEqual(confidence(), 'confirmed')
        src.add('123456', 'bdtns')
        self.assertEqual(confidence(), 'candidate')
        src.links.clear()
        src.add('000747', 'cdli', '000747 dup?')
        self.assertEqual(confidence(), 'candidate')

    def test_regnal_years(self):
        src = Source('', '', 'Šulgi.44.00.00', 'update')
        data = dict(issues=[])
        for dat in ['SH42 - 00 - 00 = SH44 - 00 - 00', 'SH44 - 06 - 02', 'SH.42.00.00 ?',
                    'SH00 - 00 - 00', 'XX00 - 00 - 00']:
            compare_dates(data, dict(date=dat, identifier='123456'), src, 'bdtns')
        self.assertEqual(data['issues'], [])
        compare_dates(data, dict(date='SH42 - 00 - 00', identifier='123456'), src, 'bdtns')
        self.assertEqual(data['issues'][0]['ast'], 'SH42 - 00 - 00')


class EvidenceTest(unittest.TestCase):
    def test_all_pages_and_historical_links(self):
        keep = {'P121373', 'P226944', 'P274435', 'P128460', 'P110762', 'P200633', 'P131429',
                'P111327', 'P134380', 'P375009', 'P102671', 'P333949', 'P110019', 'P110250',
                'P110115', 'P143194', 'P317781', 'P109932', 'P109950', 'P118629', 'P123188',
                'P111241', 'P116038', 'P110971'}
        selected = {}
        for group in ('cdli', 'bdtns'):
            prev = ''
            n = 0
            for row in read(ROOT/'evidence'/f'relations_ast_{group}.jsonl.gz'):
                pid = row['source_id']
                self.assertGreater(pid, prev)
                prev = pid
                n += 1
                if pid in keep:
                    selected[group, pid] = row
                self.assertEqual(row['details']['scope'], 'historical')
                self.assertIn(row['status'], CONFIDENCE)
                entries = {item['identifier']: item for item in row['details']['entries']}
                self.assertEqual(len(entries), len(row['details']['entries']))
                for resource in row['resources']:
                    entry = entries[resource['edition_entry']]
                    self.assertEqual(entry['status'], resource['status'])
                    volume = resource.get('volume', 0)
                    if volume:
                        self.assertEqual(resource['kind'], 'glossary')
                        sequence = resource['pdf_pages']
                        self.assertEqual(sequence, sorted(set(sequence)))
                    else:
                        sequence = [resource['pdf_page'], resource.get('pdf_end_page', resource['pdf_page'])]
                    self.assertTrue(1 <= sequence[0] <= sequence[-1] <= FILES[group][volume].pages)
                    self.assertEqual(resource['url'], url(group, volume, sequence[0]))
                for p in row['publications']:
                    if p['type'] == 'reported_reference':
                        self.assertEqual(p['reported_by'], 'ast:bdtns:2015')
                        self.assertIn('PDF p', p['reported_at'])
                self.assertTrue(all(r['identity_merge'] is False for r in row.get('relations', [])))
            if group == 'cdli':
                self.assertEqual(n, 12182)
            else:
                self.assertGreaterEqual(n, 14215)
        cdli = lambda pid: selected['cdli', pid]
        bdtns = lambda pid: selected['bdtns', pid]
        self.assertEqual(cdli('P226944')['resources'][0]['kind'], 'reconstruction')
        self.assertEqual(cdli('P274435')['status'], 'candidate')
        self.assertIn('P355640', {v['target'] for v in cdli('P200633')['relations']})
        self.assertIn('P111352', {v['target'] for v in cdli('P111327')['relations']})
        self.assertIn('P212369', {v['target'] for v in cdli('P134380')['relations']})
        self.assertEqual(bdtns('P375009')['status'], 'candidate')
        for pid, ast_label, modern in [('P110115', 'ASJ 11 136', 'p. 126'),
                                       ('P143194', 'ASJ 09 009', 'p. 99')]:
            delta, = [v for v in bdtns(pid)['issues'] if v['kind']=='ast_article_locator_comparison']
            self.assertEqual((delta['designation'], delta['cdli_anchors'][0]['evidence']),
                             (ast_label, modern))
        thesis, = [v for v in bdtns('P317781')['publications']
                   if v.get('key') == 'bdtns-abbrev:messaggeri-diss']
        self.assertEqual((thesis['title'], thesis['reference']), ('Testi di messaggeri di Ur III', '71'))
        for pid, title, key in [
                ('P123188', 'AuOr 31 165', 'bdtns:B006251'),
                ('P111241', 'From the 21st Century BC, p. 272', 'bdtns:B006425'),
                ('P116038', 'MCS 6 079', 'bdtns:B000326'),
                ('P116038', 'MCS 6 106', 'bdtns:B000328'),
                ('P118629', 'MVN 15 364 x-rays (unpubl.)', 'bdtns:B005842')]:
            self.assertIn((title, key), {(p['designation'], p.get('key')) for p in bdtns(pid)['publications']})
        self.assertEqual(bdtns('P109932')['details']['entries'][0]['fragment_labels'],
                         ['Fragment B', 'Fragment F'])
        for pid, target in [('P109932', 'P109950'), ('P109950', 'P109932')]:
            notice, = [v for v in bdtns(pid)['relations'] if v['kind']=='shared_fragment_publication']
            self.assertEqual((notice['target'], notice['joined_entry'], notice['reference']),
                             (target, '000948', 'PDF p. 7874'))
        early = bdtns('P110971')
        label, = [p for p in early['publications'] if p.get('designation') == 'Building Projects T22']
        self.assertEqual((label['key'], label['key_status']), ('bdtns:B006230', 'candidate'))
        self.assertIn('Item differs', label['key_basis'])
        self.assertEqual(label['reference'], 'Building Projects T22')
        entry = early['details']['entries'][0]
        if entry.get('confirmed_bdtns_record'):
            proposal = entry['possible_later_reference']
            self.assertEqual((proposal['status'], proposal['modern_key']), ('candidate', 'bdtns:B006230'))
            self.assertEqual(proposal['modern_designation'], 'Labor in the Ancient World 5, p. 222 no. 34')
            self.assertIn('ast_possible_renumbering', {i['kind'] for i in early['issues']})
        self.assertIn('P143069', {v['target'] for v in bdtns('P121373')['relations']})
        env, = bdtns('P131429')['details']['entries'][0]['observations']
        self.assertEqual((env['designation'], env['status']), ('SAT 1, 321', 'candidate'))
        for pid, counterpart in [('P128460', 'P110762'), ('P110762', 'P128460')]:
            rival, = [v for v in bdtns(pid)['relations'] if v['kind'] == 'disputed_edition_equivalence']
            self.assertEqual((rival['target'], rival['status']), (counterpart, 'candidate'))
        for pid, other in [('P102671', 'P333949'), ('P333949', 'P102671')]:
            link, = [v for v in cdli(pid)['relations'] if v['kind']=='historical_text_parallel']
            self.assertEqual((link['target'], link['matching_lines'], link['compared_lines']),
                             (other, 34, 35))
        for source in (cdli, bdtns):
            for pid, n in [('P110019', 12), ('P110250', 22), ('P102671', 35)]:
                counts, = [e['line_observation'] for e in source(pid)['details']['entries']
                           if 'line_observation' in e]
                self.assertEqual(counts['numbered_lines'], n)


if __name__ == '__main__':
    unittest.main()
