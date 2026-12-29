"""Bylines, explicit contributor roles and digital journal identifiers."""
import unittest

from enrichment import Catalogue
from enrichment.build import build
from enrichment.common import ROOT, read
from enrichment.tests import test_catalogue as fixtures
from enrichment.work_credits import reviewed_credits


class CreditedWorks(unittest.TestCase):
    setUp = fixtures.TestCatalogue.setUp
    put = fixtures.TestCatalogue.put

    def test_scoped_journal_issuer(self):
        for dataset, pid in (("relations_firth", "P000001"), ("relations_englund", "P000002")):
            pub = next(read(ROOT / f"evidence/{dataset}.jsonl.gz"))["publications"][0]
            self.put(dataset, [dict(source_id=pid, publications=[pub]),
                               dict(source_id="P000003", publications=[
                                   dict(pub, key="cdln:2011:5", designation="CDLN 2011:5", year="2011")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            hits = c.find_work("1546-6566")
            self.assertEqual({r["key"] for r in hits}, {"cdln:2015:10", "cdln:2010:4"})
            self.assertEqual({(r["scope"], r["status"]) for r in hits}, {("journal", "asserted")})
            self.assertFalse(c.find("1546-6566"))

    def test_attested_work_credits_and_source_variants(self):
        keys = set("""cdli:167342 bdtns:B006274 cdli:1776079 bdtns:B007324 cdli:110521 bdtns:B001114
                      cdli:48888 bdtns:B000906 cdli:6621 bdtns:B000392 cdli:40641 bdtns:B000414
                      cdli:231444 bdtns:B000049 cdli:49376 bdtns:B000738 cdli:52848 bdtns:B006089""".split())
        for dataset in ("cdli_works", "bdtns_works", "bibliography", "work_links"):
            self.put(dataset, [r for r in read(ROOT / f"evidence/{dataset}.jsonl.gz")
                               if r["key"] in keys and r.get("target", r["key"]) in keys])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for key, authors in (
                    ("cdli:167342", ["Notizia, Palmiro", "di Ludovico, Alessandro"]),
                    ("cdli:1776079", ["Földi, Zsombor J.", "Molina, Manuel"]),
                    ("cdli:110521", ["Mander, Pietro", "Notizia, Palmiro"]),
                    ("cdli:48888", ["Owen, David I.", "Wasilewska, Ewa"]),
                    ("cdli:6621", ["Levy, Selim J.", "Artzi, Pinhas"])):
                w = c.works.record(key)
                self.assertEqual(w["authors"], authors, key)
                self.assertEqual(w["credit_basis"][0]["kind"], "order")
                self.assertIn(authors[::-1], [s.get("authors") for s in w["sources"]])
            self.assertEqual(c.works.record("cdli:1776079")["designation"], "CDLB 2023/3")
            for label in ("CDLB 2023/3", "Molina CDLB 2023/003", "Földi 2023", "Molina 2023"):
                self.assertEqual(c.resolve_work(label), "cdli:1776079")
            tel = c.works.record("cdli:40641")
            self.assertEqual(tel["authors"], ["Virolleaud, Charles"])
            self.assertEqual(tel["editors"], ["Lambert, Maurice"])
            nft = c.works.record("cdli:231444")
            self.assertEqual(nft["authors"], ["Cros, Gaston"])
            self.assertEqual(nft["contributors"], ["Heuzey, Léon Alexandre", "Thureau-Dangin, François"])
            for label in ("Heuzey 1910", "Thureau-Dangin 1910", "Cros 1910"):
                self.assertEqual(c.resolve_work(label), "cdli:231444")
            # A library access point can precede the lead author in the
            # responsibility statement. Both title-page orders stand.
            self.assertEqual(c.works.record("cdli:49376")["authors"][0], "Snell, Daniel C.")
            self.assertEqual(c.works.record("cdli:52848")["authors"][0], "Gelb, Ignace Jay")

    def test_jras_year_is_a_designation_and_not_the_issue_number(self):
        from enrichment.display import authority
        keys = set("""cdli:19728 bdtns:B000036 cdli:81817 bdtns:B000063
                      cdli:1777517 bdtns:B006160 cdli:19740 bdtns:B000246""".split())
        self.put("literature", [r for r in read(ROOT / "evidence/literature.jsonl.gz")
                                if f"cdli:{r['publication_id']}" in keys])
        for dataset in ("cdli_works", "bdtns_works", "bibliography", "work_links"):
            self.put(dataset, [r for r in read(ROOT / f"evidence/{dataset}.jsonl.gz")
                               if r["key"] in keys and r.get("target", r["key"]) in keys])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for number, year, volume, issue in ((19728, 1905, 37, 4), (81817, 1911, 43, 4),
                                               (1777517, 1932, 64, 2), (19740, 1939, 71, 4)):
                key = f"cdli:{number}"
                w = c.works.record(key)
                self.assertIn(f"{volume}/{issue} ({year})", authority(w))
                for alias in (volume, year):
                    self.assertEqual({r["scope"] for r in c.find_work(f"JRAS {alias}")}, {"journal"})
            w = c.works.record("cdli:19728")
            self.assertIn("143 (1905)", w["citation"])
            self.assertNotIn("143 (1905)", authority(w))
            self.assertIn("Some Case-Tablets", authority(w))
            self.assertEqual(c.resolve_work("10.1017/S0035869X00033797"), "cdli:19728")
            contents = "https://doi.org/10.1017/S0035869X00033694"
            hit, = c.find_work(contents)
            self.assertEqual(hit["scope"], "issue")
            with self.assertRaises(ValueError):
                c.resolve_work(contents)

    def test_only_exact_article_bylines(self):
        article = dict(dataset="bibliography", scope="work", source="cdli_article", status="confirmed",
                       ref="cdli_article:cdlb/2023-3", url="https://cdli.earth/articles/cdlb/2023-3",
                       key="bdtns:B007324", year="2023", issue="3", title="Example",
                       names=["Zsombor J. Földi", "Manuel Molina"])
        raw = dict(authors=["Molina, Manuel", "Földi, Zsombor J."], year="2023", issue="3",
                   title="Example", designation="Molina CDLB 2023/003")
        for change in (dict(status="candidate"), dict(scope="host"), dict(issue="4"), dict(title="Other"),
                       dict(year="2022"), dict(url=article["url"] + "1"), dict(names=article["names"][:1]),
                       dict(names=["Zsombor J. Földi", "Other"])):
            display = raw.copy()
            reviewed_credits(display, [dict(article, **change)], {})
            self.assertEqual(display, raw)
        display = raw.copy()
        reviewed_credits(display, [article], {})
        self.assertEqual(display["authors"], raw["authors"][::-1])
        self.assertEqual(display["designation"], raw["designation"])  # no accepted short label

    def test_particle_has_two_witnesses(self):
        key = "bdtns:B007554"
        work = dict(key=key, scope="work", status="asserted")
        record = dict(work, dataset="bibliography", source="medra", year="2018",
                      ref="medra:10.2143/BIOR.75.3.3285888", names=["NGAN-TILLARD, D.J.M.", "DE BOER, R."],
                      title="Two Ur III Texts in the Liagre Böhl Collection at Leiden")
        reference = dict(work, dataset="bdtns_works", citation="Ngan-Tillard, D.J.M., and de Boer, R., …")
        byline = ["D. J. M. Ngan-Tillard", "R. Boer"]
        display = dict(authors=byline, year=record["year"], title=record["title"])
        for sources in ([record], [reference], [dict(record, scope="host"), reference],
                        [record, dict(reference, status="candidate")]):
            reviewed_credits(display, sources, {})
            self.assertEqual(display["authors"], byline)
        reviewed_credits(display, [record, reference], {})
        self.assertEqual(display["authors"][1], "R. de Boer")
        self.assertEqual(byline[1], "R. Boer")
