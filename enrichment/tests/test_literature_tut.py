"""Reisner hand copies, contents and errata in the Toronto scan."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "acquire"))
from literature_tut import TUT, ERRATA, edition, index_items, indexes, label, matches


class ReisnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalogue, cls.copies = edition()
        with gzip.open(ROOT / "evidence" / "literature_pages.jsonl.gz") as src:
            cls.rows = [row for row in map(json.loads, src) if row["publication_id"] == TUT]

    def by_ref(self, ref, section):
        return [r for r in self.rows if r["reference"] == ref and r["details"]["section"] == section]

    def test_caption_sequence(self):
        self.assertEqual(len(self.copies), 330)
        pages = [c for group in self.copies.values() for c in group]
        self.assertEqual(len(pages), 370)
        self.assertEqual({int(c["printed_page"]) for c in pages}, set(range(1, 150)))
        for c in pages:
            p = int(c["printed_page"])
            n = {3: 85, 4: 87, 12: 103}.get(p, 2 * p + (78 if p < 39 else 80))
            self.assertEqual(int(c["scan_index"]), n)
        self.assertEqual(self.copies["032"][0]["printed_page"], "34")
        self.assertEqual(self.copies["193"][0]["printed_page"], "138")
        self.assertEqual(self.copies["119"][1]["printed_page"], "78")
        self.assertEqual(self.copies["100a"][0]["printed_page"], "61")
        self.assertEqual(self.catalogue["100a"]["listed_pages"], "")
        for ref in ("179", "202", "296", "164"):
            self.assertNotIn(ref, self.copies)

    def test_errata(self):
        for ref, correction in ERRATA.items():
            for copy in self.copies[ref]:
                if int(copy["printed_page"]) not in correction["corrected_pages"]:
                    continue
                if correction["field"] == "number":
                    self.assertEqual(copy["printed_number"], correction["printed"])
                    self.assertEqual(label(ref), correction["corrected"])
                elif correction["field"] == "V.A.Th.":
                    self.assertEqual(copy["vath"], correction["printed"])
                    self.assertEqual(self.catalogue[ref]["vath"], correction["corrected"])
            entry, = self.by_ref(ref, "errata")
            self.assertEqual(entry["details"]["scan_index"], 79)
            self.assertEqual(entry["details"]["corrected"], correction["corrected"])
        self.assertEqual(label("164-03"), "164³")

    def test_conflicts(self):
        self.assertTrue(matches({"accession_no": "GIS 12; VAT 02267"}, "2267"))
        self.assertTrue(matches({"museum_no": "VAT 02589a-b"}, "2589"))
        self.assertFalse(matches({"museum_no": "VAT 02589bis"}, "2589"))
        self.assertFalse(matches({"museum_no": "VAT 02589"}, "258"))
        copies = [r for r in self.rows if r["details"]["section"] == "hand_copy_page"]
        self.assertEqual(len(copies), 370)
        self.assertEqual([r["reference"] for r in copies if r["status"] == "candidate"], ["118"])
        register = [r for r in self.rows if r["details"]["section"] == "entry"]
        self.assertEqual(len({r["source_id"] for r in register}), 330)
        self.assertEqual(Counter(i["kind"] for r in register for i in r.get("issues", [])),
                         Counter(inventory_conflict=5, page_conflict=2, unexpected_dimensions=1, unexpected_date=1))
        self.assertEqual(self.by_ref("124", "entry")[0]["object"]["dimensions"], "88 × 14.2 cm")
        disputed, = self.by_ref("124", "entry")
        self.assertEqual(disputed["details"]["printed_dimensions"], "88 × 14,2 cm")
        self.assertEqual(disputed["status"], "candidate")
        self.assertIn("Possible misprint", disputed["issues"][0]["detail"])
        self.assertEqual(self.by_ref("263", "entry")[0]["details"]["dating_column"], "Bur-Sin 52")
        self.assertNotIn("dimensions", self.by_ref("161", "entry")[0]["object"])
        self.assertEqual(self.by_ref("007", "entry")[0]["object"]["dimensions"], "greatest diameter 11.0 cm")
        self.assertEqual(self.by_ref("306", "hand_copy_page")[0]["details"]["captions"][0]["components"],
                         ["2589 A", "2589 B"])
        self.assertTrue(all(r["status"] == "candidate" for r in self.rows
                            if r["details"]["section"] == "preface"))

    def test_name_indexes(self):
        names = indexes()
        references = [(ref, page, e["index"], e["heading"], e["locus"]) for ref in names
                      for page, entries in names[ref].items() for e in entries if e["index"] != "words"]
        self.assertEqual({p for _, p, *_ in references}, set(range(36, 58)))
        self.assertEqual(len(references), 3351)
        self.assertEqual(len({r[0] for r in references}), 299)
        self.assertIn(("006", 36, "male_names", "A-ab-ba", "iv6a"), references)
        self.assertIn(("303", 37, "male_names", "Al-la", "s"), references)
        self.assertIn(("203", 56, "place_names", "A-dam-dun-ki", "r8"), references)
        self.assertNotIn("165-15", names)
        self.assertNotIn("168-17", names)
        self.assertNotIn("179", names)

    def test_word_index(self):
        hits = [(r, entry) for r in self.rows for entry in r["details"].get("entries", [])
                if entry["index"] == "words"]
        self.assertEqual(len(hits), 4354)
        self.assertEqual(len({r["source_id"] for r, _ in hits}), 328)
        self.assertEqual(len({(r["source_id"], r["url"]) for r, _ in hits}), 2804)
        self.assertEqual({r["details"]["printed_page"] for r, _ in hits}, set(range(1, 37)))
        self.assertEqual(set(self.catalogue) - {r["reference"] for r, _ in hits}, {"041", "305"})
        self.assertTrue(all(r["details"]["scan_index"] == 21 + r["details"]["printed_page"]
                            for r, _ in hits))
        groups = [entry for _, entry in hits if "printed_item_range" in entry]
        self.assertEqual(len(groups), 199)
        self.assertTrue(all(entry["status"] == "candidate" for entry in groups))
        self.assertEqual(set(indexes()), set(self.catalogue))
        # Hilprecht's nos. 124 and 126 in the GUD-APIN entry belong to another edition.
        self.assertEqual({r["reference"] for r, e in hits if e["heading"] == "GUD-APIN"},
                         {"017", "026", "043", "101", "129"})
        self.assertFalse(any(e["heading"] == "ŠUKKAL" for e in indexes()["193"][35]))

    def test_word_ranges(self):
        self.assertEqual(index_items("164-01–164-06"), tuple(f"164-0{i}" for i in range(1, 7)))
        self.assertEqual(index_items("099–101"), ("099", "100", "101"))
        for invalid in ("164-01–164-20", "163–165", "009–003", "000–002", "310–312", "003–"):
            with self.assertRaises(ValueError):
                index_items(invalid)
        first, = indexes()["164-01"][26]
        self.assertEqual(first["heading"], "MAL-DUB-BA")
        self.assertEqual(first["printed_item_range"], "164¹–164⁶")
        range_row, = [r for r in self.by_ref("164-01", "word_index")
                      if r["details"]["printed_page"] == 26]
        self.assertEqual(range_row["status"], "candidate")
        self.assertEqual(range_row["issues"][0]["kind"], "group_attribution")
        self.assertNotIn("167-17", indexes())
        self.assertNotIn("164", indexes())
        self.assertNotIn("202", indexes())

    def test_page_breaks(self):
        for ref, page, heading, locus in (("140", 21, "KAL", "iii20"),
                                          ("123", 27, "MU", "ii6"),
                                          ("016", 40, "Ur-dingir-Ba-u", "vii26"),
                                          ("132", 42, "Ur-nigin-gar", "f13")):
            hit, = [e for e in indexes()[ref][page] if (e["heading"], e["locus"]) == (heading, locus)]
            self.assertEqual(hit["heading_begins_page"], page - 1)
            self.assertEqual(hit["reference_begins_page"], page - 1)
        # The word and name indexes share the same printed p. 36.
        both, = [r for r in self.rows if r["reference"] == "006" and r["details"].get("printed_page") == 36
                 and r["details"]["section"] == "index"]
        self.assertEqual({e["index"] for e in both["details"]["entries"]}, {"male_names", "words"})


if __name__ == "__main__":
    unittest.main()
