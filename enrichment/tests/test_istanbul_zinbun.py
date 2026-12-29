"""Verify the journal series, imprint and alternate locators."""
import unittest

from enrichment.acquire.istanbul_zinbun import locator
from enrichment.common import ROOT, read


class Zinbun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_zinbun.jsonl.gz")}

    def test_coverage_and_variants(self):
        self.assertEqual(len(self.rows), 25)
        self.assertEqual(sum(r["publications"][0]["volume"] == "18" for r in self.rows.values()), 10)
        self.assertEqual(self.rows["P142605"]["details"]["cdli_reference"], "p. 102 9")
        self.assertEqual(self.rows["P142605"]["publications"][0]["reference"], "p. 103 no. 9")
        self.assertEqual(self.rows["P142607"]["details"]["cdli_reference"], "pl. 1-4 37")
        self.assertEqual(self.rows["P142607"]["publications"][0]["reference"], "pl. 1 no. 37")
        with self.assertRaises(ValueError):
            locator(142605, "p. 102 9", "p. 103 no. 8")

    def test_kyoto(self):
        article = self.rows["P281692"]
        self.assertEqual(article["publications"][0]["year"], "2000")
        self.assertEqual(article["details"]["bdtns_year"], "1999")
        self.assertEqual(article["details"]["repository_access"], "Metadata only")
        self.assertNotIn("resources", article)


if __name__ == "__main__":
    unittest.main()
