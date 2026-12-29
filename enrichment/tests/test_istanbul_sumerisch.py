"""Check the Sumerisch examples, photographic credits and measurements."""
import unittest

from enrichment.acquire import istanbul_sumerisch as study
from enrichment.common import ROOT, read


class Sumerisch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_sumerisch.jsonl.gz")}

    def test_examples(self):
        self.assertEqual(len(self.rows), 14)
        self.assertEqual(sum(r["status"] == "confirmed" for r in self.rows.values()), 6)
        for row in self.rows.values():
            item = row["publications"][0]
            volume = 1 if row["details"]["scope"] == "grammar_example" else 2
            self.assertEqual(row["url"], study.page_url(volume, item["page"]))
            self.assertEqual(item["rights"], study.RIGHTS)
            if volume == 1:
                self.assertEqual([x["kind"] for x in row["resources"]], ["transliteration", "translation"])
                self.assertEqual(row["resources"][1]["language"], "German")
                self.assertNotIn("object", row)

    def test_dimensions(self):
        self.assertEqual(self.rows["P145596"]["object"]["dimensions"]["values_mm"], [48, 42, 19])
        self.assertEqual(self.rows["P110613"]["object"]["dimensions"]["values_mm"], [93])
        self.assertEqual(self.rows["P129868"]["object"]["dimensions"]["values_mm"], [44, 38, 16])
        self.assertEqual(self.rows["P128443"]["details"]["measurements_reported"], "unknown")
        self.assertNotIn("object", self.rows["P128443"])

    def test_split_pair(self):
        row = self.rows["P145700"]
        self.assertNotIn("object", row)
        self.assertEqual(row["details"]["entry_dimensions"]["values_mm"], [40, 35])
        self.assertEqual(row["details"]["cited_bdtns"], "015139")
        self.assertEqual([r["component"] for r in row["resources"]],
                         ["tablet", "tablet", "envelope", "seal impression"])
        self.assertTrue(all(r["scope"] == "component" for r in row["resources"]))
        for r in row["resources"]:
            self.assertIn("publisher PDF", r["rights"])
            self.assertIn("Third-party images", r["rights"])
        self.assertEqual(row["resources"][2]["credit"], "H. de Genouillac, ITT 2 866, pl. II")


if __name__ == "__main__":
    unittest.main()
