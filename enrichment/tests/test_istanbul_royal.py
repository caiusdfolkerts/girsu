"""ORACC royal catalogue scope and RIME locator checks."""
import unittest

from enrichment.acquire import istanbul_royal as royal
from enrichment.common import ROOT, read


class Royal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_royal.jsonl.gz")}

    def test_composition_scope(self):
        self.assertEqual(len(self.rows), 94)
        self.assertEqual(len({r["details"]["oracc_composite"] for r in self.rows.values()}), 26)
        self.assertEqual(sum("page" in r["publications"][0] for r in self.rows.values()), 77)
        self.assertEqual(sum("Ist EŞEM" in r["details"]["cdli_museum_no"] for r in self.rows.values()), 14)
        self.assertEqual(self.rows["P226529"]["publications"][0]["page"], "119")
        self.assertNotIn("page", self.rows["P226530"]["publications"][0])
        self.assertNotIn("object", self.rows["P226530"])

    def test_no_atf(self):
        missing = {p for p, r in self.rows.items() if not r["details"]["cdli_numbered_lines"]}
        self.assertEqual(missing, {"P226944", "P227480", "P227482"})
        for p in missing | {"P227481"}:
            details = self.rows[p]["details"]
            self.assertEqual(details["inventory_check"], "unpaired")
            self.assertNotIn("etcsri_listing", details)
            self.assertEqual(details["etcsri_composite_text"]["numbered_lines"], 29)
            self.assertEqual(self.rows[p]["publications"][0]["page"], "323")

    def test_inventory_and_length(self):
        self.assertEqual(self.rows["P226950"]["details"]["etcsri_listing"], "AO 11924 (TG 1027)")
        self.assertEqual(self.rows["P226572"]["details"]["inventory_check"], "placeholder")
        self.assertEqual(self.rows["P226980"]["details"]["cdli_numbered_lines"], 22)
        self.assertEqual(self.rows["P226530"]["details"]["cdli_numbered_lines"], 9)
        self.assertEqual(self.rows["P226530"]["details"]["etcsri_composite_text"]["numbered_lines"], 10)
        self.assertEqual(royal.labels({"exemplar_info": "AO 1"}, ["P000001", "P000002"]), {})
        with self.assertRaises(ValueError):
            royal.compare_inventory("P226950", "AO 11924", "AO 11925 (TG 0070)", [])


if __name__ == "__main__":
    unittest.main()
