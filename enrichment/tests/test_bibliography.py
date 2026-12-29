"""Reproduce the reviewed work links and exercise their scope and provenance rules."""
from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import urlsplit
from xml.etree import ElementTree

from enrichment.acquire import bibliography as bib
from enrichment.acquire.bibliography_collect import citations, marc
from enrichment.acquire.bibliography_links import EXTERNAL_QUEUES, probe_url, targets
from enrichment.acquire.bibliography_review import REVIEW
from enrichment.common import ROOT, read


EVIDENCE = ROOT / 'evidence/bibliography.jsonl.gz'


class BibliographyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.works = citations(ROOT / 'evidence/bdtns_works.jsonl.gz')
        cls.sources = bib.source_records(read(bib.SOURCE_FILE))
        cls.rows = {r['key'][6:]: r for r in read(EVIDENCE)}

    def test_exact_offline_rebuild(self):
        rows = list(bib.build(self.works, REVIEW, self.sources))
        self.assertEqual(rows, list(read(EVIDENCE)))
        self.assertEqual([r['key'] for r in rows], sorted({'bdtns:' + k for k in self.rows}))
        self.assertEqual(set(self.sources),
                         {i.casefold() for _, _, ids, _, _ in REVIEW for i in ids.split()})

    def test_identifiers_keep_scope_and_source(self):
        for key, row in self.rows.items():
            with self.subTest(key=key):
                self.assertEqual(row['citation'], self.works[key])
                refs = {r['ref'] for r in row['details']['records']}
                self.assertEqual(len(refs), len(row['details']['records']))
                ids = row['identifiers']
                self.assertEqual(len(ids), len({(i['scheme'], i['value'].casefold(), i['scope'])
                                                 for i in ids}))
                self.assertTrue(any(i.get('url') == row['url'] and i['scope'] == row['scope']
                                    and i['status'] == 'confirmed' for i in ids))
                for i in ids:
                    self.assertIn(i['scope'], bib.SCOPES)
                    self.assertTrue(i['via'] and set(i['via']) <= refs)
                    if i['scheme'] == 'isbn':
                        self.assertEqual(bib.isbn(i['value']), i['value'])
                        self.assertEqual(i['status'], 'asserted')
                    if i['scheme'] == 'issn':
                        self.assertEqual(i['scope'], 'journal')
                        self.assertEqual(bib.issn(i['value']), i['value'])
                    if i['scheme'] == 'k10plus':
                        self.assertTrue(bib.mod11(i['value']))
                confirmed = {i['value'] for i in ids if i['scheme'] == 'doi' and
                             i['scope'] == 'work' and i['status'] == 'confirmed'}
                self.assertEqual(row.get('doi'), next(iter(confirmed)) if len(confirmed) == 1 else None)
                for link in row.get('links', []):
                    self.assertEqual(link['status'], 'asserted')
                    self.assertIn(link['via'], refs)
                    self.assertTrue(bib.landing_link(link['url']))

    def test_arabic_index_and_publication_are_different_sources(self):
        study = self.rows["B006906"]
        locator, = study["details"]["records"]
        self.assertEqual(locator["registry"], "index_locator")
        self.assertEqual(locator["index_page"], "530")
        self.assertTrue(study["url"].endswith("#page=18"))
        self.assertIn("السومري الحديث", locator["title"])
        self.assertNotIn("doi", study)
        self.assertEqual(self.rows["B007493"]["url"], "https://cdli.earth/articles/cdlb/2024-4")

    def test_any_citation_scope_or_source_change_needs_review(self):
        key, scope, group, basis, signature = REVIEW[0]
        changed = (key, 'host' if scope != 'host' else 'work', group, basis, signature)
        name = group.split()[0].casefold()
        item, date = self.sources[name]
        altered = {**self.sources, name: (dict(item, title='Different title'), date)}
        for works, review, sources in (
                ({key: 'Changed citation'}, REVIEW[0], self.sources),
                (self.works, changed, self.sources),
                (self.works, REVIEW[0], altered)):
            with self.assertRaisesRegex(ValueError, 'Review required'):
                list(bib.build(works, [review], sources))
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'Direct lookups required'):
                bib.source_blocks(Path(tmp), REVIEW)

    def test_manual_references_survive_cache_restore(self):
        manual = [m for m in REVIEW if all(
            bib.expected_registry(i) in bib.MANUAL for i in m[2].split())]
        with tempfile.TemporaryDirectory() as tmp:
            blocks = bib.source_blocks(Path(tmp), manual, read(bib.SOURCE_FILE))
            rebuilt = bib.source_records(blocks)
        self.assertEqual(rebuilt, {k: v for k, v in self.sources.items()
                                   if v[0]['registry'] in bib.MANUAL})
        refs = self.rows['B000844']['details']['records']
        index = next(r for r in refs if r['registry'] == 'index_locator')
        self.assertEqual(index['index_page'], '24')
        self.assertTrue(index['url'].endswith('#page=3'))
        refs = self.rows['B000323']['details']['records']
        index = next(r for r in refs if r['registry'] == 'index_locator')
        self.assertTrue(index['url'].endswith('#page=6'))
        with self.assertRaisesRegex(ValueError, 'Index locator mismatch'):
            bib.validate_record(dict(index, pages='2-19'), self.works['B000323'], 'work')
        entry = self.sources['waetzoldt/ii/32'][0]
        self.assertIn('F. Yildiz', entry['names'])
        with self.assertRaisesRegex(ValueError, 'Author bibliography mismatch'):
            bib.validate_record(dict(entry, entry='IV.32'), self.works['B006580'], 'work')

    def test_direct_lookups_require_provider_url_and_response_digest(self):
        examples = {block['records'][0]['registry']: block for block in read(bib.SOURCE_FILE)}
        for registry, block in examples.items():
            if registry in bib.MANUAL:
                continue
            with self.subTest(registry=registry):
                with self.assertRaisesRegex(ValueError, 'Wrong registry URL'):
                    bib.source_records([dict(block, url='https://example.org/other')])
                with self.assertRaisesRegex(ValueError, 'Missing or malformed response digest'):
                    bib.source_records([dict(block, sha256=None)])
        group = examples['k10plus']
        ppn = group['records'][0]['id']
        other = group['url'].replace(ppn, '000000001')
        with self.assertRaisesRegex(ValueError, 'Wrong registry URL'):
            bib.source_records([dict(group, url=other)])

    def test_reference_is_distinct_from_citing_publication(self):
        for key in ('B000342', 'B001098', 'B001202'):
            row = self.rows[key]
            evidence = next(r for r in row['details']['records']
                            if r['registry'] == 'reference_locator')
            self.assertTrue(evidence['url'].endswith(evidence['citing_doi']))
            self.assertTrue(evidence['id'].endswith('#' + evidence['reference_key']))
            self.assertNotIn(evidence['citing_doi'], [i['value'] for i in row['identifiers']])
            with self.assertRaisesRegex(ValueError, 'Cited reference mismatch'):
                bib.validate_record(dict(evidence, doi=[evidence['citing_doi']]),
                                    self.works[key], 'work')
        self.assertNotIn('10.1080/00119253.1957.10743767',
                         [i['value'] for i in self.rows['B000342']['identifiers']])
        record = self.sources['elte/29.lam.2./1961'][0]
        with self.assertRaisesRegex(ValueError, 'Library locator mismatch'):
            bib.validate_record(record, self.works['B000360'], 'work')
        self.assertNotIn('#page=', self.rows['B000011']['url'])
        self.assertEqual(self.sources['pomponio2023/455/scheil-1897b-265'][0]['index_page'], '455')

    def test_historical_bibliography_and_partial_scans(self):
        record = self.sources['pratt1918/84/thureau-dangin-1910-81'][0]
        self.assertEqual(record['series_dates'], '1910–14')
        self.assertNotIn('year', record)
        self.assertEqual(record['scan_leaf'], 106)
        self.assertTrue(bib.url('index_locator', record['id']).endswith('/page/84/mode/1up'))
        self.assertEqual(self.rows['B000065']['scope'], 'work')
        self.assertTrue(any(i['scope'] == 'part' for i in self.rows['B000065']['identifiers']))
        self.assertTrue(any(i['kind'] == 'page_range_difference' and i['source_pages'] == '41-68'
                            for i in self.rows['B000082']['issues']))
        self.assertTrue(any(i['kind'] == 'incomplete_scan' for i in self.rows['B000857']['issues']))

    def test_issue_doi_is_separate_from_article(self):
        for key, doi in [('B007689', '10.48235/1171'), ('B007688', '10.48235/1172')]:
            article = self.rows[key]
            self.assertEqual(article['doi'], doi)
            self.assertEqual({i['value'] for i in article['identifiers']
                              if i['scheme'] == 'doi' and i['scope'] == 'host'}, {'10.48235/1160'})
        with self.assertRaisesRegex(ValueError, 'Issue DOI must identify the host'):
            bib.validate_record(self.sources['10.48235/1160'][0], self.works['B007689'], 'work')

    def test_book_parts_and_explicit_source_disagreements(self):
        for key in ('B001035', 'B001036'):
            identifiers = self.rows[key]['identifiers']
            self.assertTrue(any(i['value'] == '1957874953' and i['scope'] == 'host'
                                for i in identifiers))
            self.assertEqual({i['scope'] for i in identifiers if i['scheme'] == 'isbn'}, {'set'})
        self.assertEqual(self.rows['B006863']['doi'], '10.1093/oxfordhb/9780199557301.013.0001')
        for key, kind in [('B006863', 'author_conflict'), ('B007553', 'source_page_range_difference')]:
            row = self.rows[key]
            warning = next(w for w in row['issues'] if w['kind'] == kind)
            self.assertGreaterEqual(len(warning['via']), 2)
            self.assertTrue(set(warning['via']) <= {r['ref'] for r in row['details']['records']})
        item = self.sources['waetzoldt/i/7'][0]
        self.assertEqual(item['volume'], '16')
        with self.assertRaisesRegex(ValueError, 'Author bibliography mismatch'):
            bib.validate_record(dict(item, level='journal-article'), self.works['B000791'], 'work')

    def test_host_doi_and_secondary_doi(self):
        review = self.rows['B001142']
        self.assertEqual(review['doi'], '10.11588/propylaeumdok.00006155')
        self.assertIn('https://archiv.ub.uni-heidelberg.de/propylaeumdok/id/eprint/6155',
                      {link['url'] for link in review['links'] if link['scope'] == 'work'})
        self.assertEqual({i['value'] for i in review['identifiers']
                          if i['scheme'] == 'doi' and i['scope'] == 'host'}, {'10.1515/za.2006.013'})
        self.assertFalse(any(i['scheme'] == 'isbn' and i['scope'] == 'work'
                             for i in review['identifiers']))
        chapter = self.rows['B007492']
        self.assertNotIn('doi', chapter)
        self.assertEqual([(i['value'], i['scope']) for i in chapter['identifiers']
                          if i['scheme'] == 'doi'], [('10.12946/gplh9', 'host')])
        wilcke = self.rows['B006810']
        self.assertEqual(wilcke['doi'], '10.1515/9781575066394-003')
        self.assertTrue(all(i['scope'] == 'host' for i in wilcke['identifiers']
                            if i['scheme'] == 'isbn'))
        self.assertIn('10.5325/j.ctv1bxh2q3.5', [i['value'] for i in wilcke['issues']
                                                 if i['kind'] == 'doi_alias'])

    def test_handle_checks(self):
        self.assertEqual(self.rows['B007252']['doi'], '10.15496/publikation-13997')
        self.assertNotIn('doi', self.rows['B007624'])
        self.assertTrue(any(i.get('value') == '10.16758/j.cnki.1004-9371.2024.02.015'
                            and i['kind'] == 'unconfirmed_doi'
                            for i in self.rows['B007624']['issues']))
        cited = set()
        for row in self.rows.values():
            for entry in row['identifiers']:
                check = entry.get('handle_check')
                if not check:
                    continue
                self.assertEqual(entry['value'], check['doi'])
                cited.add(check['doi'])
                if check['http_status'] == 404:
                    self.assertEqual(entry['status'], 'asserted')
                    self.assertTrue(any(i.get('value') == entry['value'] and
                                        i['kind'] == 'unconfirmed_doi' for i in row['issues']))
                if check.get('alias_of'):
                    self.assertEqual(entry['status'], 'asserted')
                    self.assertEqual(row['doi'], check['alias_of'])
        self.assertEqual(cited, set(bib.handle_observations(bib.HANDLE_FILE)))

    def test_isbn_assignment_and_omissions(self):
        def assigned(key, scope='work'):
            return {i['value'] for i in self.rows[key]['identifiers']
                    if i['scheme'] == 'isbn' and i['scope'] == scope}
        self.assertEqual(assigned('B000623'), {'0943872251'})
        self.assertEqual(assigned('B000674'), {'0943872324'})
        self.assertFalse(assigned('B005756') & assigned('B005757'))
        self.assertIn('9788400088613', assigned('B005757', 'set'))
        self.assertEqual(assigned('B007485'), {'9783935012577', '3935012578'})
        self.assertFalse(assigned('B007485', 'set') & {'9789935012517', '9783935012560'})
        self.assertIn('isbn_conflict', {i['kind'] for i in self.rows['B007485']['issues']})
        printed = next(i for i in self.rows['B007485']['details']['records'] if 'translators' in i)
        self.assertEqual(printed['names'], ['Laurent Colonna d’Istria'])
        self.assertEqual(printed['translators'], ['Walther Sallaberger'])
        self.assertEqual(printed['isbn'], ['9783935012577'])
        record = bib.normalize(dict(id='cb450931617',
                                    isbn=['0-943872-32-4', '888268010X', '9788882680107', '0001']))
        self.assertNotIn('isbn', record)
        self.assertEqual(set(record['omissions']),
                         {'unclear_isbn_scope', 'reused_isbn', 'invalid_isbn'})
        # MARC 020$z is cancelled or invalid, even when its check digit works.
        sample = ElementTree.fromstring(
            '<record xmlns="http://www.loc.gov/MARC21/slim"><datafield tag="020">'
            '<subfield code="a">0943872324</subfield><subfield code="q">part 2</subfield>'
            '<subfield code="z">0943872251</subfield></datafield></record>')
        self.assertEqual(marc(sample)['isbn'], ['0943872324'])

    def test_locator_conflicts_stay_visible(self):
        self.assertTrue(any(i.get('source_pages') == '58-64'
                            for i in self.rows['B000158']['issues']))
        self.assertTrue(any(i.get('source_year') == '2000'
                            for i in self.rows['B000957']['issues']))
        self.assertEqual({i['source_pages'] for i in self.rows['B005858']['issues']
                          if i['kind'] == 'page_range_difference'}, {'269-291', '269-292'})
        self.assertIn('237-260', self.rows['B005858']['citation'])
        self.assertTrue(any(i.get('source_year') == '1986'
                            for i in self.rows['B000647']['issues']))
        self.assertIn('1896', self.rows['B000647']['citation'])
        self.assertTrue(any(i.get('comparison') == 'cdli:1656406'
                            for i in self.rows['B001214']['issues']))
        self.assertTrue(any(i.get('bdtns_volume') == '7' and i.get('source_volume') == '8'
                            for i in self.rows['B007307']['issues']))
        for record, _ in self.sources.values():
            if record['registry'] == 'ricas_locator':
                self.assertNotIn('names', record)

    def test_editors_and_translations(self):
        host = self.rows['B000779']['details']['records']
        self.assertTrue(any(r.get('call_number') == 'GA42-G10' for r in host))
        for r in host:
            if r.get('roles') == ['editor', 'editor']:
                self.assertEqual(r['scope'], 'host')
        records = self.rows['B006030']['details']['records']
        self.assertTrue(any(r['scope'] == 'part' and r.get('pages') == '235-238'
                            for r in records))
        self.assertTrue(any(r['scope'] == 'work' and r.get('pages') == '231-234, 235-238'
                            for r in records))

    def test_reviews_and_chapter_identifiers(self):
        review = self.rows['B006702']
        self.assertIn('Bauer, T.', review['citation'])
        self.assertTrue(any(r.get('names') == ['J. Bauer'] and r['level'] == 'review'
                            for r in review['details']['records']))
        self.assertTrue(any(issue['kind'] == 'author_conflict' for issue in review['issues']))
        chapter = self.rows['B007711']
        self.assertEqual(chapter['doi'], '10.1515/9781501520358-015')
        self.assertTrue(any(i['value'] == '10.1515/9781501520358' and i['scope'] == 'host'
                            for i in chapter['identifiers']))
        self.assertTrue(any(i.get('bdtns_pages') == '277-312' and i.get('source_pages') == '275-312'
                            for i in chapter['issues']))
        self.assertEqual(self.rows['B006172']['scope'], 'host')
        self.assertEqual(self.rows['B007435']['doi'], '10.25358/openscience-7775')

    def test_nabu_versions_stay_distinct(self):
        publication = self.rows['B005654']
        notes = [v for v in publication['identifiers'] if v['scheme'] == 'nabu']
        self.assertEqual({v['value'] for v in notes}, {'2000/010', '2000/030'})
        self.assertEqual({link['scope'] for link in publication['links']}, {'host'})
        self.assertEqual(len({link['url'] for link in publication['links']}), 2)
        second = self.sources['2000/030'][0]
        for unrelated in ('NABU 2000:10, pp. 30–34', 'NABU 2000:300', 'NABU 2001:10, 30'):
            with self.assertRaisesRegex(ValueError, 'NABU locator mismatch'):
                bib.validate_record(second, unrelated, 'work')

    def test_journal_volume_controls_cdli_year(self):
        tags = dict(journal_title='Cuneiform Digital Library Journal',
                    volume='2007', issue='1', publication_date='1970', title='Example')
        body = ''.join(f'<meta name="citation_{k}" content="{v}">' for k, v in tags.items())
        self.assertEqual(bib.cdli_article('cdlj/2007-1', body.encode())['year'], '2007')
        with self.assertRaises(ValueError):
            bib.cdli_article('cdlj/2007-2', body.encode())
        self.assertEqual(bib.url('ricas_locator', 'all_asia1_1/44'),
                         'https://ricas.ioc.u-tokyo.ac.jp/eng/asj/collect/category/all_asia1_1.html')
        self.assertEqual(bib.url('ricas_locator', 'w_asia1_1/44'),
                         'https://ricas.ioc.u-tokyo.ac.jp/eng/asj/collect/category/w_asia1_1.html')

    def test_http_observations(self):
        report = json.loads((ROOT / 'inputs/bibliography_links.json').read_text(encoding='utf-8'))
        checks = report['observations']
        self.assertEqual(Counter(r['status'] for r in checks), report['summary'])
        self.assertEqual([r['url'] for r in checks], targets(EVIDENCE))
        for r in checks:
            target = probe_url(r['url'])
            if urlsplit(target).hostname in EXTERNAL_QUEUES:
                self.assertEqual(r.get('reason'), 'separate_queue')
                self.assertNotIn('http_status', r)
            if r.get('method'):
                self.assertEqual(target, r.get('checked_url', r['url']))
        with self.assertRaises(ValueError):
            probe_url('https://sepoa.fr@example.org/invalid')
        with self.assertRaises(ValueError):
            probe_url('https://hdl.handle.net/https://hdl.handle.net/1234/5678')
