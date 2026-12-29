"""Pinches and the distinction between printed and scanned pages."""
from unittest import TestCase

from enrichment.acquire.publication_review import pinches, suter
from enrichment.common import ROOT
from enrichment.report import page_link


class ReviewTests(TestCase):
    def test_seal_table_requires_both_inventory_and_previous_edition(self):
        rows = {r["source_id"]: r for r in suter(ROOT / "evidence")}
        self.assertEqual(set(rows), {"P202238", "P202260", "P511465"})
        data = rows["P202238"]
        table, = [p for p in data["publications"] if p["type"] == "catalogue"]
        drawing, = [r for r in data["resources"] if r["kind"] == "drawing"]
        self.assertEqual(table["registration_as_cited"], "BM 18207A")
        self.assertEqual(table["reference"], "p. 35, table 2, S 76")
        self.assertEqual(drawing["reference"], "p. 53, fig. 20")
        self.assertIn("fig. 2 ", data["issues"][0]["detail"])
        secondary, = [p for p in data["publications"] if p["type"] == "reported_reference"]
        self.assertEqual(secondary["reported_by"], table["key"])
        self.assertEqual(secondary["reported_at"], table["reference"])
        self.assertTrue(secondary["url"].endswith("#page=35"))

    def test_pinches_correction_is_separate_from_translation_and_plate(self):
        record, = pinches(ROOT / "evidence")
        self.assertEqual(record["source_id"], "P114494")
        self.assertEqual(record["object"]["dimensions_status"], "candidate")
        self.assertEqual([p["pdf_page"] for p in record["publications"] if p["type"] == "correction"], [213])
        self.assertEqual([p["printed_page"] for p in record["resources"]
                          if p["kind"] == "translation"], [164, 165])
        self.assertTrue(all(page_link(p["url"]) for p in record["resources"]))
        plate, = [p for p in record["resources"] if p["kind"] == "hand_copy"]
        self.assertEqual(plate["plate"], "II")
        self.assertTrue(plate["url"].endswith("#page=211"))

    def test_page_counts_require_a_specific_digital_leaf(self):
        for url in ("https://archive.org/details/a/page/n22/mode/1up",
                    "https://archive.org/details/b/page/xvi", "https://example.org/a.pdf#page=15&zoom=125"):
            self.assertTrue(page_link(url))
        for url in ("https://archive.org/details/a", "https://example.org/page/12",
                    "https://example.org/a.pdf#page=0", "https://example.org/a.pdf#page=1a", None):
            self.assertFalse(page_link(url))
