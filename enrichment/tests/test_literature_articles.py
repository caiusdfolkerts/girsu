"""Published and comparative article locators use separate matching rules."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "acquire"))
from literature_articles import MOLINA, article_rows
from literature_build import VARIANTS, journal, verify_variant


class ArticleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(ROOT / "evidence" / "literature_pages.jsonl.gz") as src:
            cls.rows = [x for x in map(json.loads, src) if x["publication_id"] in (8213, 19728, 81817, MOLINA)]
        with gzip.open(ROOT / "evidence" / "literature.jsonl.gz") as src:
            cls.registry = {x["publication_id"]: x for x in map(json.loads, src)}

    def test_variant_guards(self):
        for n, data in VARIANTS.items():
            self.assertEqual(self.registry[n]["doi"].lower(), data["doi"].lower())
            self.assertEqual(self.registry[n]["details"]["match_note"], data["note"])
            pub = {"title": data["cdli_title"], "year": data["cdli_year"]}
            match = {**data, "title": data["crossref_title"]}
            verify_variant(n, pub, match)
            for field in ("year", "authors", "pages", "volume", "title"):
                with self.assertRaises(ValueError):
                    verify_variant(n, pub, {**match, field: "unexpected"})
            with self.assertRaises(ValueError):
                verify_variant(n, dict(pub, year="1800"), match)

    def test_reviews_and_variants(self):
        for n, author in ((19296, "Edmond Sollberger"), (MOLINA, "Manuel Molina")):
            self.assertEqual(self.registry[n]["type"], "book-review")
            self.assertEqual(self.registry[n]["authors"], author)
        self.assertEqual(self.registry[MOLINA]["pages"], "143–144")
        self.assertEqual(self.registry[MOLINA]["details"]["reviewed_publication_id"], 39298)
        self.assertEqual(self.registry[1644419]["status"], "asserted")
        self.assertEqual(self.registry[1644419]["issues"][0]["kind"], "pagination_conflict")
        self.assertIn("series", self.registry[86053]["details"])
        self.assertNotIn("journal", self.registry[86053])
        self.assertEqual(journal({"journal_id": 25, "year": "2000"})["issn"], "0772-1331")
        self.assertEqual(journal({"journal_id": 25, "year": "2001"})["issn"], "1378-5087")

    def test_molina(self):
        rows = [r for r in self.rows if r["publication_id"] == MOLINA]
        self.assertEqual(len(rows), 28)
        self.assertEqual(len({r["source_id"] for r in rows}), 27)
        self.assertEqual([r["source_id"] for r in rows if r["status"] == "asserted"], ["P211386"])
        direct, = [r for r in rows if r["source_id"] == "P211386"]
        self.assertEqual(direct["details"]["translation_language"], "English")
        self.assertEqual(direct["reference"], "p. 144, BM 27844")
        self.assertTrue(direct["url"].endswith("#page=3"))
        self.assertEqual({r["details"]["printed_page"] for r in rows if r["source_id"] == "P132285"},
                         {143, 144})
        self.assertEqual(sum("publications" in r for r in rows), 12)
        additional, = [r for r in rows if r["source_id"] == "P132815"]
        self.assertEqual(additional["publications"][0]["key"], "cdli:19883")
        self.assertEqual(additional["publications"][0]["reference"], "p. 60 no. 89")
        self.assertTrue(additional["url"].endswith("#page=2"))
        self.assertEqual(list(article_rows({"id": 132815, "museum_no": "Ist L 03601",
                                            "publications": [{"publication_id": 39298, "exact_reference": "3600"}]})), [])

    def test_amherst_unlisted_case(self):
        row, = [r for r in self.rows if r["source_id"] == "P114389" and r["publication_id"] == 8213]
        self.assertEqual(row["details"]["printed_page"], "xviii")
        self.assertEqual(row["details"]["loci"]["envelope"]["reverse"], "5–6")
        self.assertIn("1904", row["object"]["acquisition"])
        self.assertEqual(row["status"], "candidate")
        self.assertIn("/n29/", row["url"])

    def test_case_tablets(self):
        rows = [r for r in self.rows if r["publication_id"] == 19728]
        self.assertEqual(len(rows), 14)
        self.assertEqual({r["source_id"] for r in rows if r.get("object")}, {"P100924", "P100925"})
        self.assertTrue(all(r["details"]["printed_page"] + 28 == r["details"]["scan_index"] for r in rows))
        self.assertEqual({r["details"]["printed_page"] for r in rows if r["source_id"] == "P114389"},
                         {821, 822, 823, 824})
        self.assertEqual(sum("typeset_cuneiform" in r["details"].get("contents", []) for r in rows), 4)
        self.assertFalse(any("hand_copy" in r["details"].get("contents", []) for r in rows))

    def test_private_tablets(self):
        rows = [r for r in self.rows if r["publication_id"] == 81817]
        self.assertTrue(all(r["details"]["printed_page"] + 84 == r["details"]["scan_index"] for r in rows))
        examples = {r["reference"]: r for r in rows if r.get("object")}
        self.assertEqual(len(examples), 7)
        self.assertEqual({ref for ref, row in examples.items() if row["status"] == "asserted"},
                         {"1051", "1053 83", "1056 93"})
        self.assertEqual(examples["1047 9"]["details"]["via_reference"], "024")
        self.assertEqual(examples["1050 10"]["source_id"], "P105738")
        self.assertEqual(examples["1053 83"]["object"]["dimensions"], "53.5 × 47 mm")
        self.assertEqual(examples["1053 83"]["issues"][0]["kind"], "historical_dimensions")
        self.assertIn("?", examples["1056 93"]["object"]["dimensions"])
        self.assertEqual(examples["1056 93"]["object"]["colour"], "black")
        self.assertEqual(examples["1056 93"]["issues"][0]["kind"], "indistinct_measurement")
        self.assertTrue(all("hand_copy" in r["details"]["contents"] for r in examples.values()))


if __name__ == "__main__":
    unittest.main()
