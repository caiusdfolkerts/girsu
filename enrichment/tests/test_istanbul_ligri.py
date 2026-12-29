"""Coverage, dates and reading changes in the Ligri dossier."""
import unittest

from enrichment.acquire import istanbul_ligri as ligri
from enrichment.common import ROOT, read


class Ligri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_ligri.jsonl.gz")}

    def test_scope(self):
        self.assertEqual(len(ligri.TABLE), 28)
        self.assertEqual(len(self.rows), 24)
        self.assertEqual(sum("group" in row["details"] for row in self.rows.values()), 22)
        self.assertEqual(sum("proposed_edition" in row["details"] for row in self.rows.values()), 9)
        self.assertEqual(sum(row["details"]["cdli_museum_no"].startswith("Ist ") for row in self.rows.values()), 19)
        self.assertEqual(sum("cdli_passage" in row["details"] for row in self.rows.values()), 15)
        self.assertEqual(sum(row["status"] == "candidate" for row in self.rows.values()), 1)
        self.assertEqual(self.rows["P111112"]["status"], "candidate")

    def test_dates(self):
        row = self.rows["P133547"]
        self.assertEqual(row["details"]["study_date"], "SS2/v/20!")
        self.assertEqual(row["details"]["cdli_date"], "Šū-Suen.02.05.02")
        self.assertEqual(row["details"]["cdli_day_passage"], "rev. 7")
        self.assertEqual(self.rows["P110517"]["details"]["study_date"], "SS2/v/22")
        self.assertEqual(self.rows["P110529"]["details"]["study_date"], "SS2/iv/10")
        self.assertEqual(self.rows["P110568"]["details"]["study_date"], "SS2/iv/18")

    def test_reading_differences(self):
        self.assertEqual(sum(any(x["kind"] == "reading_difference" for x in row.get("issues", []))
                             for row in self.rows.values()), 10)
        self.assertEqual(self.rows["P129706"]["details"]["cdli_passage"], "obv. ii 5")
        self.assertEqual(self.rows["P132563"]["issues"][0]["kind"], "form_difference")
        self.assertEqual(self.rows["P501557"]["details"]["recipients"],
                         ["people of Huhnuri", "people of Marhaši", "people of Ligri"])
        self.assertNotIn("palace personnel", self.rows["P110529"]["details"]["recipients"])


if __name__ == "__main__":
    unittest.main()
