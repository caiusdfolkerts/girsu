"""Check article divisions, copy locations and typeset passage locators."""
import unittest

from enrichment.acquire import istanbul_scheil as scheil
from enrichment.common import ROOT, read


class Scheil(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_scheil.jsonl.gz")}

    def test_scans_and_translation(self):
        self.assertEqual(len(self.rows), 6)
        scans = [r for row in self.rows.values() for r in row["resources"]]
        self.assertEqual(len(scans), 9)
        self.assertEqual(sum(r["kind"] == "translation" for r in scans), 1)
        for link in scans:
            self.assertEqual(link["url"], scheil.page_url(link["printed_page"]))
        row = self.rows["P142525"]
        self.assertEqual(row["publications"][0]["key"], "bdtns:B000011")
        self.assertEqual(row["details"]["cdli_publication_id"], 49494)
        self.assertEqual(row["resources"][-1]["language"], "French")
        self.assertEqual(row["resources"][-1]["printed_page"], 266)

    def test_historical_scope(self):
        values = {k: v["details"]["historical_report"] for k, v in self.rows.items()}
        self.assertEqual(values["P142520"]["inventory_status"], "unnumbered")
        self.assertEqual(values["P142522"]["inventory_status"], "unclassified")
        self.assertEqual(values["P142521"]["location_at_publication"], "unknown")
        self.assertEqual(values["P142525"]["copy_year"], "1894")
        self.assertEqual(values["P142526"]["copy_location"], "Mosul")
        self.assertEqual(values["P142527"], {"notebook_number": "66"})
        self.assertEqual(self.rows["P142526"]["details"]["history_url"], scheil.page_url(266))

    def test_cuneiform_layout(self):
        self.assertEqual(self.rows["P142521"]["details"]["printed_cuneiform_lines"], {"260": 2, "261": 4})
        self.assertEqual(self.rows["P142525"]["details"]["printed_cuneiform_lines"], {"265": 6, "266": 5})
        self.assertEqual(sum(sum(row["details"]["printed_cuneiform_lines"].values())
                             for row in self.rows.values()), 40)
        for item in self.rows.values():
            self.assertNotIn("object", item)
            self.assertEqual(item["details"]["scan_sha256"], scheil.DIGEST)


if __name__ == "__main__":
    unittest.main()
