"""A cited work, the register that reports it and the checked page remain distinct."""
from unittest import TestCase

from enrichment.acquire import afo, afo_passages
from enrichment.acquire.reported_works import apply_review, disputed_locator, legal_article, REVIEWS
from enrichment.common import ROOT, read


class ReportedWorks(TestCase):
    def test_exact_headings_pages_and_years(self):
        article = legal_article("Mercer", "37 no. 1", "1913")
        self.assertEqual(article["key"], "doi:10.2307/592815")
        self.assertFalse(legal_article("Mercer", "37"))
        self.assertFalse(legal_article("Mercer", "37", "1929"))
        self.assertFalse(legal_article("Mercer", "37ff", "1913"))
        self.assertFalse(legal_article("AHDO III", "119"))
        self.assertFalse(legal_article("AHDO III", "159f"))
        first = legal_article("AHDO 3", "146f")
        self.assertEqual(first["key"], legal_article("AHDO III", "p. 146 f.", "1948")["key"])
        self.assertNotEqual(first["key"], legal_article("RA XLII", "p. 119")["key"])
        self.assertNotIn("url", first)
        self.assertIn("authority_urls", first)

    def test_reviews_require_the_same_reading_and_tablet(self):
        pub = dict(designation="RCT", reference="293")
        apply_review("relations_culbertson", "P128389", pub)
        self.assertNotIn("key", pub)
        apply_review("relations_culbertson", "P128446", pub)
        self.assertEqual((pub["key"], pub["key_status"]), ("bdtns:B000030", "candidate"))
        pub["key"] = "other:record"
        apply_review("relations_culbertson", "P128446", pub)
        self.assertEqual(pub["key"], "other:record")

    def test_all_short_forms_check_against_their_source(self):
        checked = set()
        for source in {anchor[0] for anchor in REVIEWS}:
            for r in read(ROOT / "evidence" / (source + ".jsonl.gz")):
                for p in r.get("publications", ()):
                    key = (source, r["source_id"], p.get("designation"), p.get("reference"))
                    if key in REVIEWS:
                        self.assertTrue(REVIEWS[key].items() <= p.items())
                        self.assertNotIn(key, checked)
                        checked.add(key)
        self.assertEqual(checked, REVIEWS.keys())

    def test_uncertain_key_and_disputed_locator_are_separate(self):
        disputed = {"P102559", "P143194", "P102762", "P108555", "P110119", "P111564",
                    "P110971", "P111721"}
        seen = set()
        for (source, pid, name, ref), review in REVIEWS.items():
            if source != "relations_ast_bdtns":
                continue
            row = dict(source=source, source_id=pid)
            pub = dict(review, designation=name, reference=ref)
            self.assertEqual(disputed_locator(row, pub), pid in disputed)
            self.assertFalse(disputed_locator(row, dict(pub, key_status="asserted")))
            self.assertFalse(disputed_locator(row, dict(pub, reference="changed")))
            seen.add(pid)
        self.assertTrue(seen >= disputed | {"P206106", "P206111", "P315493"})


class Register(TestCase):
    def parts(self, s, text="HSS 4, 4"):
        entry = dict(discussedBy=s, page="12", afoNumber="AfO 1")
        return list(afo.discussions(entry, text, "https://example.org", afo.headings(), []))

    def test_compound_register_citation(self):
        full = "Englund, BBVO 10, 60ff.; Maekawa, ASJ 14, 209."
        a, b = self.parts(full)
        self.assertEqual([a["key"], b["key"]], ["bdtns:B000722", "bdtns:B000749"])
        self.assertEqual(a["reference"], "60ff.")
        self.assertEqual(b["reference"], "p. 209")
        self.assertEqual(a["combined_citation"], full)
        self.assertEqual(b["component"], 2)
        self.assertEqual(len(self.parts("Waetzoldt, ZA 65, 277 (Siegel; Koll.)")), 1)
        self.assertEqual(len(self.parts("Englund, BBVO 10, 60ff. (cf.; Maekawa, ASJ 14, 209.)")), 1)

    def test_typography_and_malformed_references(self):
        a, = self.parts("Maekawa, ASJ 20, 69⁴.")
        self.assertEqual(a["page"], "69")
        self.assertEqual(a["reference"], "69⁴.")
        a, = self.parts("Maeda, ASJ 4, 172ff.")
        self.assertNotIn("key", a)
        a, = self.parts("Maekawa, Mesopotamia 8/), 134")
        self.assertEqual(a["key_status"], "candidate")

    def test_reported_and_inspected_locator_are_separate(self):
        a, = self.parts("Vermaak, JSem 17, 561", "MVN 7, 420")
        self.assertEqual((a["reference_status"], a["reference"]), ("candidate", "p. 561"))
        specimen = next(r for r in read(ROOT / "evidence/afo_passages.jsonl.gz")
                        if r["source_id"] == "P115266")
        self.assertEqual(specimen["status"], "confirmed")
        self.assertEqual(specimen["publications"][0]["key"], a["key"])
        self.assertEqual(specimen["publications"][0]["reference"], "p. 462")
        self.assertTrue(specimen["url"].endswith("#page=10"))
        self.assertNotIn("key", self.parts("Vermaak, JSem 17, 561", "MVN 7, 421")[0])

    def test_scan_anchor_change(self):
        sample = dict(source_id="P115266", publications=[])
        with self.assertRaisesRegex(ValueError, "CDLI comparison"):
            list(afo_passages.passages([sample], afo.articles()))

    def test_passage_rebuild_and_scope(self):
        expected = list(read(ROOT / "evidence/afo_passages.jsonl.gz"))
        self.assertEqual(expected, list(afo_passages.passages(
            read(ROOT / "evidence/cdli.jsonl.gz"), afo.articles())))
        self.assertEqual(len(expected), 47)
        by_id = {r["source_id"]:r for r in expected}
        item = by_id["P111230"]
        links = [r for r in item["resources"] if r["kind"] == "translation"]
        self.assertEqual([x["printed_page"] for x in links], [107, 108])
        self.assertIn("seal", links[1]["coverage"])
        self.assertEqual(by_id["P108533"]["status"], "candidate")
        self.assertEqual(by_id["P108534"]["status"], "asserted")
        self.assertIn("31b", by_id["P108533"]["issues"][0]["detail"])
