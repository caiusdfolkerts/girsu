"""Registry IDs, exact digital leaves and their separate search roles."""
from collections import Counter
import sqlite3
import unittest

from enrichment import Catalogue
from enrichment.access import resource_access
from enrichment.audit import check_resource_queries, resource_urls
from enrichment.catalogue import work_query
from enrichment.common import ROOT, normalize, read
from enrichment.resources import resources, routes
from enrichment.verify import check_glossary_pages


class WorkURLs(unittest.TestCase):
    def setUp(self):
        self.cat = Catalogue.__new__(Catalogue)
        self.cat.has_routes = True
        self.db = self.cat.db = sqlite3.connect(":memory:")
        self.addCleanup(self.cat.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript((ROOT / "schema.sql").read_text())

    def test_scoped_catalogue_keys(self):
        sample = [
            ("https://opac.k10plus.de/DB=2.299/PPNSET?PPN=099249154", "k10plus", "099249154", "work"),
            ("https://opac.k10plus.de/DB=2.299/PPNSET?PPN=129502693", "k10plus", "129502693", "journal"),
            ("https://catalogue.bnf.fr/ark:/12148/cb422968687", "bnf", "cb422968687", "set"),
            ("https://catalogue.bnf.fr/ark:/12148/cb31467533g", "bnf", "cb31467533g", "work"),
            ("https://openalex.org/W2325497875", "openalex", "W2325497875", "work"),
            ("https://openalex.org/W2021844353", "openalex", "W2021844353", "host")]
        for n, (_, field, value, scope) in enumerate(sample):
            key = "test:" + str(n)
            self.db.execute("INSERT INTO work VALUES (?)", (key,))
            self.db.execute("INSERT INTO work_label VALUES (?,?,?,?,'confirmed',?)",
                            (key, field, value, normalize(value), scope))
        # An unrelated identifier can have exactly the same digits.
        self.db.execute("INSERT INTO work_label VALUES ('test:1','oclc','099249154',?,'asserted','work')",
                        (normalize("099249154"),))
        for n, (url, field, value, scope) in enumerate(sample):
            self.assertEqual(work_query(url), (value, field))
            label, = self.cat.find_work(url)
            self.assertEqual((label["scope"], label["key"]), (scope, "test:" + str(n)))
            if scope == "work":
                self.assertEqual(self.cat.resolve_work(url), label["key"])
            else:
                with self.assertRaises(ValueError):
                    self.cat.resolve_work(url)
            for suffix in ("#page=5", "&part=2", "/"):
                self.assertFalse(self.cat.find_work(url + suffix))
        self.assertFalse(self.cat.find_work(sample[0][0].replace("=099", "=0099")))
        self.assertFalse(self.cat.find_work(sample[4][0].replace("/W", "/W0")))

    def test_publisher_doi_preserves_scope_and_url_boundaries(self):
        labels = [
            ("https://www.degruyterbrill.com/document/doi/10.1515/ZA.2007.011/html", "10.1515/za.2007.011", "work"),
            ("https://www.degruyterbrill.com/document/doi/10.1524/aofo.1997.24.1.35/html?lang=de",
             "10.1524/aofo.1997.24.1.35", "work"),
            ("https://www.inlibra.com/10.5771/9783963271137", "10.5771/9783963271137", "host"),
            ("https://www.jstor.org/stable/10.2307/j.ctvh1dvx0", "10.2307/j.ctvh1dvx0", "host")]
        for n, (url, doi, scope) in enumerate(labels):
            key = "test:" + str(n)
            self.db.execute("INSERT INTO work VALUES (?)", (key,))
            self.db.execute("INSERT INTO work_label VALUES (?, 'doi', ?, ?, 'confirmed', ?)",
                            (key, doi, normalize(doi), scope))
            self.assertEqual(self.cat.find_work(url), self.cat.find_work(doi))
            hit, = self.cat.find_work(url)
            self.assertEqual((hit["key"], hit["scope"]), (key, scope))
            for other in (url + "#page=12", url + "/more", "https://example.org/" + doi,
                          "https://api.crossref.org/works/" + doi):
                self.assertFalse(self.cat.find_work(other))
        # A supplied link to just part of a book has its own scope.
        self.db.execute("INSERT INTO work_label VALUES (?, 'publication_page', ?, ?, 'asserted', 'part')",
                        (key, url, normalize(url)))
        self.assertEqual([r["scope"] for r in self.cat.find_work(url)], ["part"])

    def test_resource_and_citation_on_a_shared_page(self):
        leaf = "https://archive.org/download/study/study.pdf#page=75"
        self.db.executemany("INSERT INTO evidence VALUES (?,?,'pages','pages','asserted','record','{}')",
                            [(1, "P000001"), (2, "P000002")])
        self.db.execute("""INSERT INTO citation(evidence_id,status,url,citation_class,scope,context_only)
                         VALUES (2,'asserted',?,'reference','record',0)""", (leaf,))
        expected = {}
        for pos, (url, kind, status, scope) in enumerate([
                (leaf, "translation", "asserted", "closing formula"),
                (leaf + "&zoom=100", "glossary", "candidate", "historical"),
                ("https://archive.org/details/study/page/n15/mode/1up", "publication_scan", "asserted", "record"),
                ("https://zenodo.org/api/records/1/files/paper.pdf/content#page=10", "study", "confirmed", "record")]):
            item = dict(kind=kind, url=url)
            access = resource_access(item)
            self.db.execute("INSERT INTO resource VALUES (1,?,?,?,?,NULL,NULL,NULL,?,?)",
                            (pos, kind, status, url, access, scope))
            route, = routes(dict(source="pages"), item, access)
            self.assertEqual([route], list(resource_urls(dict(item, access=access))))
            self.db.execute("INSERT INTO resource_route VALUES (?,1,?,?)", (url, pos, route[0]))
            expected[url] = {("P000001", status, "url", kind, scope, 1)}
        check_resource_queries(self.cat, expected, Counter())
        self.assertEqual([r["source_id"] for r in self.cat.find(leaf)], ["P000001", "P000002"])
        self.assertEqual(self.cat.find(leaf, field="citation_page")[0]["source_id"], "P000002")
        for url in expected:
            with self.assertRaises(ValueError):
                self.cat.resolve(url)
        for address in (leaf + "0", leaf.replace("study", "Study"), leaf.replace("page=75", "page=075")):
            self.assertFalse(self.cat.find(address))
        for address in (leaf.split("#")[0], "https://archive.org/details/study",
                        "https://example.org/study.pdf#page=0"):
            self.assertFalse(self.cat.find(address))
            item = dict(url=address, kind="publication_scan")
            self.assertFalse(list(routes(dict(source="pages"), item, resource_access(item))))

    def test_ast_annotations_are_not_page_ranges(self):
        base = "https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar4-2.pdf#page="
        for eid, number, pages, state in ((1, "000098", [332, 1653], "candidate"),
                                          (2, "000099", [332, 915, 1653], "asserted")):
            row = dict(source="relations_ast_bdtns", details=dict(entries=[dict(identifier=number)]))
            item = dict(kind="glossary", url=base+"332", pdf_pages=pages, scope="historical",
                        verification="exact record annotations", edition_entry=number, volume=4)
            self.db.execute("INSERT INTO evidence VALUES (?,?,'ast',?,?,'historical','{}')",
                            (eid, "P12838"+str(eid+2), row["source"], state))
            self.db.execute("""INSERT INTO resource VALUES
                (?,0,'glossary',?,?,NULL,NULL,NULL,'publication_page','historical')""", (eid, state, item["url"]))
            links = list(routes(row, item, "publication_page"))
            self.assertEqual(links, list(resource_urls(dict(item, access="publication_page"))))
            for role, url in links:
                self.db.execute("INSERT INTO resource_route VALUES (?,?,0,?)", (url, eid, role))
        found, = self.cat.find(base+"915")
        self.assertEqual(found["source_id"], "P128384")
        self.assertFalse(found["matches"][0]["shared"])
        self.assertEqual(found["matches"][0]["role"], "glossary_page")
        self.assertEqual(found["matches"][0]["scope"], "historical")
        self.assertEqual(len(self.cat.find(base+"1653")), 2)
        accepted, = self.cat.find(base+"1653", include_candidates=False)
        self.assertTrue(accepted["matches"][0]["shared"])
        self.assertEqual(accepted["source_id"], "P128384")
        self.assertEqual(accepted["matches"][0]["evidence_id"], 2)
        with self.assertRaises(ValueError):
            self.cat.resolve(base+"915")
        for suffix in ("914", "0915", "915&zoom=100"):
            self.assertFalse(self.cat.find(base+suffix))
        for change in (dict(volume=3), dict(edition_entry="000098"), dict(verification="other"),
                       dict(url=base+"331"), dict(pdf_pages=[332, 332]), dict(pdf_pages=[332, 10859]),
                       dict(pdf_pages=[332, "915"]), dict(pdf_pages=[332, True])):
            self.assertEqual(len(list(routes(row, dict(item, **change), "publication_page"))), 1)
        self.assertEqual(len(list(routes(dict(row, source="relations_ast_cdli"), item, "publication_page"))), 1)

    def test_equal_page_hits_on_one_member_keep_both_evidence_positions(self):
        base = "https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar4-2.pdf#page="
        claim = dict(kind="glossary", verification="exact record annotations", url=base+"332",
                     pdf_pages=[332, 1653])
        record = dict(resources=[claim, dict(claim, pdf_pages=[332, 915, 1653])])
        self.db.execute("INSERT INTO evidence VALUES (1,'P128384','ast','ast','asserted','historical','{}')")
        for pos, data in enumerate(record["resources"]):
            self.db.execute("""INSERT INTO resource VALUES
                (1,?,'glossary','asserted',?,NULL,NULL,NULL,'publication_page','historical')""", (pos, claim["url"]))
            for n, page in enumerate(data["pdf_pages"]):
                self.db.execute("INSERT INTO resource_route VALUES (?,1,?,?)",
                                (base+str(page), pos, "glossary_page" if n else "url"))
        self.assertEqual(check_glossary_pages(self.db, 1, record), 3)
        self.db.execute("DELETE FROM resource_route WHERE url=? AND position=0", (base+"1653",))
        with self.assertRaisesRegex(ValueError, "leaf 1653"):
            check_glossary_pages(self.db, 1, record)

    def test_rt19_reader_follows_each_resource(self):
        row = next(r for r in read(ROOT/"evidence/istanbul_rt19.jsonl.gz") if r["source_id"] == "P128383")
        claims = []
        for item, leaf in zip(row["resources"], (73, 74), strict=True):
            reader = f"https://archive.org/details/recueildetravaux00mas/page/n{leaf}/mode/1up"
            self.assertEqual(list(routes(row, item, "publication_page")),
                             [("url", item["url"]), ("archive_reader", reader)])
            for changed in (dict(archive_reader=reader+"0"), dict(archive_scan_sha256="changed")):
                source = dict(row, details=dict(row["details"], **changed))
                self.assertEqual(list(routes(source, item, "publication_page")), [("url", item["url"])])
            claims.append(dict(item, data=item, evidence_id=1, status="asserted", access="publication_page"))
        projected = resources(dict(source_id="P128383", resources=claims,
                                   evidence=[dict(id=1, source=row["source"], data=row)]))
        for item, source in zip(projected, row["resources"], strict=True):
            self.assertEqual(list(resource_urls(item)), list(routes(row, source, "publication_page")))
        changed = dict(row, details=dict(row["details"], translation_page=62))
        self.assertEqual(len(list(routes(changed, row["resources"][1], "publication_page"))), 1)
