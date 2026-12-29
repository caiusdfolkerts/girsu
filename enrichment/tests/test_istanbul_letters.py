"""Audit edition coverage and inventory exceptions for Istanbul letters."""
import unittest

from enrichment.acquire import istanbul_letters as letters
from enrichment.common import ROOT, read


class Letters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_letters.jsonl.gz")}

    def test_scopes_and_formats(self):
        self.assertEqual(len(self.rows), 88)
        self.assertEqual(sum(r["details"]["cdli_publication_id"] == letters.TCS for r in self.rows.values()), 84)
        self.assertEqual(sum(r["details"]["cdli_publication_id"] == letters.RA for r in self.rows.values()), 4)
        self.assertEqual(sum("hand_copy" in r["publications"][0]["formats"] for r in self.rows.values()), 23)
        self.assertTrue(all(r["details"]["edition_context"]["scope"].startswith("group")
                            for r in self.rows.values()))

    def test_composite_and_dispute(self):
        self.assertEqual(self.rows["P111360"]["details"]["cdli_museum_no"], "Ist L 06553 + 06591")
        self.assertEqual(self.rows["P145700"]["publications"][0]["reference"], "177 (tab.)")
        self.assertEqual(self.rows["P145705"]["details"]["inventory_correction"]["corrected"], "L. 11041")
        self.assertEqual(self.rows["P145705"]["details"]["inventory_correction"]["status"], "candidate")
        self.assertNotIn("object", self.rows["P145705"])

    def test_inventory_syntax(self):
        self.assertEqual(letters.inventory(145705, "Ist L 11051bis ?"), ("L 11041", "L. 11041"))
        with self.assertRaises(ValueError):
            letters.inventory(145705, "Ist L 11051")
        with self.assertRaises(ValueError):
            letters.inventory(145700, "Ist L 00866")
        with self.assertRaises(ValueError):
            letters.inventory(111360, "Ist L 06553")


if __name__ == "__main__":
    unittest.main()
