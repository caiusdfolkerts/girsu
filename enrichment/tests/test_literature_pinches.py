"""Verify the exceptional entries and the page sequences in the Pinches editions."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "acquire"))
from literature_pinches import AMHERST, BERENS, comparisons, name_index, pinches_entries, pinches_rows, scan_index


class Pinches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = pinches_entries()
        cls.index = name_index(cls.entries)
        with gzip.open(ROOT / "evidence" / "literature_pages.jsonl.gz") as src:
            cls.rows = [r for r in map(json.loads, src) if r["publication_id"] in (AMHERST, BERENS)]

    def hits(self, pub, ref, section=None):
        return [r for r in self.rows if r["publication_id"] == pub and r["reference"] == ref
                and (section is None or r["details"]["section"] == section)]

    def test_printed_references_on_page_152_do_not_all_fit(self):
        for ref, status in (("022", "candidate"), ("028", "candidate"),
                            ("042", "asserted"), ("043", "candidate")):
            row, = self.hits(BERENS, ref, "corrections")
            self.assertEqual(row["status"], status)
            self.assertEqual(row["details"]["printed_page"], 152)
            self.assertEqual(row["issues"][0]["kind"], "printed_page_difference")
            self.assertTrue(row["url"].endswith("/page/n171/mode/1up"))
        row, = self.hits(BERENS, "042", "annotation")
        self.assertEqual(row["details"]["printed_page"], 90)
        self.assertIn("l. 7", row["details"]["historical_note"])

    def test_scope_and_descriptions(self):
        descriptions = [r for r in self.rows if r.get("object") and r["details"]["section"] == "entry"]
        self.assertEqual(Counter(r["publication_id"] for r in descriptions), {AMHERST: 108, BERENS: 79})
        self.assertEqual({(r["publication_id"], r["reference"]) for r in descriptions}, set(self.entries))
        for r in descriptions:
            pub, ref = r["publication_id"], r["reference"]
            self.assertEqual(r["details"]["scope"], "catalogue_entry")
            self.assertTrue(r["object"]["dimensions"])
            self.assertEqual(r["details"]["section"], "entry")
            pages = self.hits(pub, ref, "entry") + self.hits(pub, ref, "continuation")
            self.assertTrue(any("translation" in p["details"]["contents"] for p in pages))
            if (pub, ref) != (BERENS, "028"):
                self.assertTrue(any("hand_copy" in p["details"]["contents"] for p in pages))
        self.assertEqual(self.hits(BERENS, "069"), [])

    def test_amherst_chronology(self):
        readings = [r for r in self.rows if r["details"].get("printed_page") == "xvii"]
        self.assertEqual(len(readings), 42)
        self.assertTrue(all(r["details"]["scope"] == "historical" for r in readings))
        twins = [r for r in readings if r["reference"].startswith("080")]
        self.assertEqual([r["reference"] for r in twins], ["080a", "080b"])
        self.assertEqual(twins[0]["details"]["references"][0]["cited_pages"], [147])
        case, = (r for r in readings if r["reference"] == "119")
        self.assertEqual(case["details"]["references"][0]["cited_pages"], [195, 196])

    def test_amherst(self):
        self.assertEqual([scan_index(AMHERST, n) for n in range(98, 104)], [133, 136, 137, 134, 135, 138])
        notes = [r["details"] for r in self.hits(AMHERST, "052", "continuation")]
        self.assertEqual({d["printed_page"] for d in notes}, set(range(96, 106)))
        self.assertEqual(next(d for d in notes if d["printed_page"] == 101)["scan_index"], 134)
        for ref, measure in (("032", "93 × 49 cm"), ("080a", "28 × 3.4 mm")):
            r, = self.hits(AMHERST, ref, "entry")
            self.assertEqual(r["object"]["dimensions"], measure)
            self.assertEqual(r["issues"][0]["kind"], "unexpected_dimensions")
        for ref, day, position in (("080a", "08", "left"), ("080b", "10", "right")):
            r, = self.hits(AMHERST, ref, "entry")
            self.assertEqual((r["details"]["printed_day"], r["details"]["position"]), (day, position))
            self.assertEqual(r["status"], "asserted")
            artifact = {"id": 1, "publications": [{"publication_id": AMHERST, "exact_reference": ref}]}
            wrong_day = next(pinches_rows(artifact, self.entries, self.index))
            self.assertEqual(wrong_day["status"], "candidate")
        appendix, = self.hits(AMHERST, "p.199", "photo")
        self.assertEqual(appendix["details"]["printed_plate"], "V")
        self.assertEqual([d["component"] for d in appendix["details"]["captions"]], ["tablet", "envelope"])
        self.assertTrue(self.hits(AMHERST, "108", "corrections")[0]["url"].endswith("/page/n35/mode/1up"))

    def test_berens(self):
        self.assertEqual(self.hits(BERENS, "028", "frontispiece")[0]["details"]["scan_index"], 9)
        self.assertEqual(self.hits(BERENS, "090", "entry")[0]["details"]["description_pages"], [111, 112])
        self.assertIn("disintegrated", self.hits(BERENS, "047", "entry")[0]["object"]["preservation"])
        for ref in ("022", "064", "073", "079"):
            self.assertIn("repeated_heading_label", [i["kind"] for i in self.hits(BERENS, ref, "entry")[0]["issues"]])
        revision, = self.hits(BERENS, "019", "colophon_index")
        self.assertEqual(revision["details"]["historical_heading_date"], "Dungi, date 13")
        self.assertEqual(revision["details"]["historical_index_date"], "Dungi, 23")
        self.assertEqual(revision["issues"][0]["kind"], "historical_date_revision")
        self.assertTrue(self.hits(BERENS, "082", "corrections")[0]["url"].endswith("/page/n172/mode/1up"))

    def test_name_index(self):
        for (pub, ref), pages in self.index.items():
            for page, tags in pages.items():
                matches = [r for r in self.rows if r["publication_id"] == BERENS
                           and r["details"].get("printed_page") == page
                           and r["details"].get("historical_index_entries") == tags
                           and r["details"].get("via_reference", r["reference"]) == ref]
                self.assertEqual(len(matches), 1)
                if pub == AMHERST:
                    self.assertEqual(matches[0]["status"], "candidate")
                    self.assertEqual(matches[0]["details"]["via_publication_id"], AMHERST)
        self.assertEqual({r["details"]["printed_page"] for r in self.hits(BERENS, "052", "name_index")
                          if r["status"] == "candidate"}, {168})

    def test_comparative_references(self):
        examples = [r for r in self.rows if r["details"]["section"] == "annotations"]
        keys = {(r["details"]["via_publication_id"], r["details"]["via_reference"])
                for r in examples if "via_publication_id" in r["details"]}
        self.assertEqual(keys, set(comparisons()))
        self.assertTrue(all(r["status"] == "candidate" for r in examples))
        page, = [r for r in examples if r["details"].get("via_reference") == "276"]
        self.assertEqual(page["details"]["printed_page"], 42)
        self.assertEqual(page["details"]["contents"], ["transcription", "translation"])
        self.assertEqual({r["source_id"] for r in examples if r["details"].get("via_museum_no")},
                         {"P115703"})


if __name__ == "__main__":
    unittest.main()
