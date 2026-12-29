"""Checked HLC plates and errata, including distinctions between the volumes."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "acquire"))
from literature_hlc import HLC, hlc_entries, hlc_rows


def records(found, reference):
    artifact = {"id": 0, "publications": [{"publication_id": HLC, "exact_reference": reference}]}
    return list(hlc_rows(artifact, found))


class HaverfordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = hlc_entries()
        with gzip.open(ROOT / "evidence" / "literature_pages.jsonl.gz") as src:
            cls.rows = [row for row in map(json.loads, src) if row["publication_id"] == HLC]

    def test_components(self):
        found = self.entries
        self.assertEqual(found["1"]["2", 40]["printed_plate"], 51)
        self.assertEqual(found["159"]["3", 72]["printed_plate"], 103)
        self.assertEqual(found["139"]["3", 68]["printed_plate"], 101)
        self.assertEqual(found["152"]["3", 70]["printed_plate"], 102)
        self.assertEqual(found["27"]["2", 140]["printed_plate"], "I")
        self.assertEqual(found["53"]["2", 142]["printed_plate"], "II")
        self.assertEqual(found["27"]["2", 140]["illustration"], "photo")
        self.assertEqual(found["139"]["3", 68]["illustration"], "hand_copy")
        self.assertEqual(found["49"]["2", 78]["captions"][1]["component"], "case")
        self.assertEqual(found["299+357"]["3", 136]["printed_plate"], 135)
        self.assertEqual(found["Gould"]["2", 138]["printed_plate"], 100)

    def test_conflicts(self):
        for number, printed, cited in ((183, 18, 108), (276, 36, 306), (125, 97, 95)):
            reference = f"HLC {number:03d} (pl. {cited:03d})"
            plate, = [r for r in records(self.entries, reference) if r["details"]["section"] == "plate"]
            self.assertEqual(plate["reference"], reference)
            self.assertEqual(plate["status"], "candidate")
            self.assertEqual(plate["details"]["printed_plate"], printed)
        entries = self.entries
        self.assertNotIn(("3", 70), entries["56"])
        self.assertEqual(entries["156"]["3", 70]["captions"][0]["label"], "56")

    def test_errata(self):
        for number, rows in self.entries.items():
            plates = {r.get("printed_plate") for r in rows.values()}
            for row in rows.values():
                for correction in row.get("corrections", ()):
                    self.assertEqual(number, correction["number"])
                    self.assertIn(correction["corrected_plate"], plates)
        self.assertEqual(len(self.entries["92"]["3", 176]["corrections"]), 2)
        self.assertEqual(self.entries["18"]["2", 29]["printed_page"], 26)
        self.assertEqual(self.entries["18"]["1", 25]["printed_page"], 16)

    def test_index(self):
        counts = {"personal_name_index": 0, "place_name_index": 0}
        for number, rows in self.entries.items():
            captions = {(part, r.get("printed_plate")) for (part, _), r in rows.items()
                        if r["section"] == "plate"}
            for (part, index), row in rows.items():
                if row["section"] not in counts:
                    continue
                self.assertEqual((part, index), ("3", row["printed_page"] + 5))
                counts[row["section"]] += len(row["entries"])
                for entry in row["entries"]:
                    self.assertIn((entry["part"], entry["plate"]), captions, number)
                    self.assertTrue(entry["locus"])
        self.assertEqual(counts, {"personal_name_index": 4022, "place_name_index": 70})
        # Index III p. 53 gives 3, 103, 148, but 148 appears on plate 101.
        places = self.entries["148"]["3", 58]["entries"]
        self.assertIn("An-ša-anki", {e["heading"] for e in places})
        self.assertNotIn("Ù-kalam-aki", {e["heading"] for e in places})
        ambiguous, = [r for r in records(self.entries, "HLC 012 (pl. 044)")
                      if r["details"].get("printed_page") == 50]
        self.assertEqual(ambiguous["status"], "candidate")
        self.assertIn("11,1+s", {e["locus"] for e in ambiguous["details"]["entries"]})
        abbreviated, = [r for r in records(self.entries, "HLC 329 (pl. 047)")
                        if r["details"].get("section") == "personal_name_index"
                        and r["details"]["printed_page"] == 15]
        self.assertEqual(abbreviated["status"], "candidate")
        self.assertTrue(any(e.get("part_from_plate") for e in abbreviated["details"]["entries"]))

    def test_coverage(self):
        direct = [r for r in self.rows if r["details"]["section"] == "plate"]
        self.assertEqual(len({r["source_id"] for r in direct}), 391)
        self.assertEqual(len([r for r in direct if r["details"]["illustration"] == "photo"]), 2)
        self.assertEqual(len([r for r in self.rows if "paired_measurements" in r["details"]]), 2)
        self.assertTrue(any(r["details"].get("via_publication_id") == 1648732 for r in self.rows))


if __name__ == "__main__":
    unittest.main()
