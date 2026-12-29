"""Check the historical collection numbers, plate pairs and line totals."""
import unittest

from enrichment.common import ROOT, read


class Hilprecht(unittest.TestCase):
    def test_collection_and_dimensions(self):
        rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_hilprecht.jsonl.gz")}
        self.assertEqual(set(rows), {"P105554", "P132415"})
        self.assertEqual(rows["P105554"]["identifiers"][0]["value"], "256")
        self.assertEqual(rows["P132415"]["identifiers"][0]["value"], "242")
        self.assertNotIn("museum_no", rows["P105554"]["object"])
        self.assertEqual(rows["P132415"]["details"]["itt_dimensions"]["height_mm"], 105)
        self.assertEqual(rows["P132415"]["object"]["dimensions"]["height"], 20.1)
        self.assertEqual(rows["P105554"]["details"]["printed_totals"], {"obverse": 196, "reverse": 142})
        self.assertEqual(rows["P132415"]["details"]["printed_totals"], {"obverse": 157, "reverse": 126})
        self.assertEqual([x["plate"] for x in rows["P132415"]["resources"]], ["53", "54"])
        self.assertEqual([x["plate"] for x in rows["P105554"]["resources"]], ["56", "57"])


if __name__ == "__main__":
    unittest.main()
