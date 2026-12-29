"""Check the inventory scope and PDF page anchors in the thesis excerpts."""
import unittest

from enrichment.common import ROOT, read


class Savoi(unittest.TestCase):
    def test_references(self):
        rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_savoi.jsonl.gz")}
        self.assertEqual(len(rows), 6)
        self.assertTrue(rows["P110964"]["url"].endswith("#page=19"))
        self.assertEqual(rows["P110964"]["details"]["checked_cdli_lines"], "obv. 17–24")
        self.assertEqual(rows["P111445"]["details"]["thesis_inventory"], "L. 06724 + L. 06730")
        self.assertEqual(rows["P111545"]["details"]["cdli_reference"], "6837 + ?")
        self.assertEqual(rows["P128441"]["details"]["checked_cdli_lines"], "obv. 1–11")
        self.assertTrue(all(r["publications"][0]["type"] == "citation" for r in rows.values()))


if __name__ == "__main__":
    unittest.main()
