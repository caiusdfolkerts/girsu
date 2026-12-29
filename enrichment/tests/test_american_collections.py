"""Regression checks for the reviewed US institutional and publication evidence."""
from collections import Counter
import unittest

from enrichment.acquire import american_collections as collections
from enrichment.acquire import american_eames as eames
from enrichment.common import ROOT, read, status_of


def records(name):
    rows = list(read(ROOT / "evidence" / f"american_{name}.jsonl.gz"))
    if [r["source_id"] for r in rows] != sorted({r["source_id"] for r in rows}):
        raise AssertionError("Expected unique P-numbers in order")
    return {r["source_id"]: r for r in rows}


class TestAmericanCollections(unittest.TestCase):
    def test_eames_serials_and_scans(self):
        rows = records("eames")
        self.assertEqual(len(rows), 17)
        self.assertEqual({r["details"]["serial"] for r in rows.values()}, set(eames.ITEMS))
        self.assertEqual(rows["P122928"]["url"], eames.page(101))
        self.assertIn("date_difference", {i["kind"] for i in rows["P122928"]["issues"]})
        self.assertEqual(rows["P122890"]["details"]["sauren_1978"], "352 & 371")
        resources = [x for r in rows.values() for x in r.get("resources", ())]
        self.assertEqual(Counter(x["kind"] for x in resources),
                         {"hand_copy": 5, "transliteration": 10, "translation": 10})
        self.assertEqual(sum(len(r.get("relations", ())) for r in rows.values()), 5)
        for row in rows.values():
            for relation in row.get("relations", ()):
                self.assertIn(relation["target"], rows)
                self.assertFalse(relation["identity_merge"])

    def test_eames_references(self):
        rows = records("eames_refs")
        self.assertEqual(len(rows), 446)
        self.assertEqual(sum(len(r["publications"]) for r in rows.values()), 622)
        self.assertEqual(rows["P110050"]["details"]["citations"][0]["pages"], [6, 25, 54])
        self.assertNotIn("P110814", rows)  # ITT II 944b, not 944
        self.assertNotIn("P136206", rows)  # UDT 73A, not 73
        self.assertEqual(rows["P108620"]["issues"][0]["kind"], "plate_difference")
        self.assertTrue(all(pub["type"] == "citation" for r in rows.values() for pub in r["publications"]))

    def test_michigan_photos(self):
        rows = records("collections")
        self.assertEqual(len(rows), 533)
        for p, count in (("P234806", 2), ("P115808", 3)):
            self.assertEqual(len(rows[p]["resources"]), count)
            self.assertEqual(len(rows[p]["identifiers"]), count)
            self.assertTrue(all(x["rights"] == collections.POLICY for x in rows[p]["resources"]))
        self.assertEqual(rows["P115808"]["issues"][0]["kind"], "object_type_difference")
        self.assertEqual(rows["P234808"]["details"]["described_part"], "envelope")
        self.assertEqual(rows["P111896"]["status"], "confirmed")
        self.assertIsNone(collections.michigan({"museum_no": "KM 89104"}))

    def test_collection_scope_and_dates(self):
        rows = records("collections")
        self.assertEqual(sum(r["url"] == collections.PTS for r in rows.values()), 84)
        self.assertEqual(sum(r["url"] == collections.FLP for r in rows.values()), 110)
        self.assertNotIn("P117152", rows)
        self.assertEqual(status_of(rows["P117598"], rows["P117598"]["resources"][0]), "candidate")
        self.assertEqual(sum(r["url"] == collections.AWOL for r in rows.values()), 334)
        self.assertEqual(rows["P406556"]["details"]["date_review"][0],
                         {"face": "reverse", "line": "2", "formula": "month"})
        self.assertEqual(rows["P116115"]["url"], collections.HMANE)
        self.assertNotIn("P406340", rows)
        self.assertIsNone(collections.harvard({"id": 1, "dates_referenced": "Šulgi.44.00.00"}, {}))

    def test_reid(self):
        rows = records("reid")
        self.assertEqual(set(rows), {"P110244", "P108616", "P117014", "P110281"})
        hlc = rows["P110244"]
        self.assertEqual(hlc["relations"][0]["target"], "P108616")
        self.assertFalse(hlc["relations"][0]["identity_merge"])
        self.assertEqual(hlc["resources"][1]["locator"], "p. 30 n. 71, rev. i 4–16 and ii 6")
        self.assertTrue(rows["P117014"]["url"].endswith("#page=8"))

    def test_letter(self):
        rows = records("letter")
        self.assertEqual(len(rows), 48)
        self.assertEqual(rows["P405912"]["object"]["dimensions"], "50 × 40 × 18 mm")
        self.assertEqual(rows["P405912"]["resources"][2]["credit"], "Alessandro Di Ludovico")
        self.assertEqual(rows["P102605"]["issues"][0]["kind"], "field_identification")
        self.assertIn("obv. 7′", rows["P110141"]["publications"][0]["reference"])
        self.assertIn("n. 19", rows["P115258"]["publications"][0]["reference"])
        self.assertEqual(sum(r["status"] == "confirmed" for r in rows.values()), 1)
