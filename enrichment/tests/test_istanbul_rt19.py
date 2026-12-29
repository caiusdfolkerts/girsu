"""Preserve printed citations, historical claims and unresolved carriers."""
import unittest

from enrichment.common import ROOT, read


class RT19(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_rt19.jsonl.gz")}

    def test_pagination(self):
        self.assertEqual(len(self.rows), 11)
        self.assertEqual(self.rows["P110871"]["publications"][0]["reference"], "p. 50 no. 9")
        self.assertEqual(self.rows["P128382"]["details"]["cdli_reference"], "049 8")
        self.assertEqual(self.rows["P128384"]["details"]["cdli_reference"], "062 2")
        self.assertEqual(self.rows["P128384"]["publications"][0]["reference"], "p. 63 no. 2")
        self.assertTrue(self.rows["P110663"]["url"].endswith("#page=206"))

    def test_seal(self):
        for p, q in (("P128382", "P132345"), ("P132345", "P128382")):
            self.assertEqual(self.rows[p]["relations"][0]["target"], q)
            self.assertEqual(self.rows[p]["relations"][0]["status"], "candidate")
        self.assertEqual(self.rows["P132345"]["status"], "candidate")
        self.assertEqual(self.rows["P110606"]["status"], "candidate")

    def test_inventory(self):
        self.assertEqual(self.rows["P110663"]["details"]["height_mm"]["itt_1910"], 40)
        self.assertEqual(self.rows["P128569"]["details"]["historical_inventory"], "1107")
        self.assertEqual(self.rows["P128569"]["details"]["bdtns_museum_no"], "L 01107")
        self.assertEqual(self.rows["P128383"]["details"]["historical_origin"], "Djokha")
        self.assertNotIn("object", self.rows["P128383"])


if __name__ == "__main__":
    unittest.main()
