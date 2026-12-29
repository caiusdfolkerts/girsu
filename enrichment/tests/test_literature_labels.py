"""Check printed caption boundaries, qualifications, and catalogue joins."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "acquire"))
from literature_labels import (ITT2, ITT3, RTC, TCTI2, inventory_page, itt_tokens,
                               references, reviewed_labels, reviewed_rows)


class Labels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.labels = reviewed_labels()
        with gzip.open(ROOT / "evidence" / "literature_pages.jsonl.gz") as src:
            cls.rows = [json.loads(line) for line in src]

    def hits(self, number, ref, section=None):
        return [r for r in self.rows if r["publication_id"] == number and r["reference"] == ref
                and (section is None or r["details"]["section"] == section)]

    def test_inventory(self):
        with self.assertRaises(ValueError):
            inventory_page(616)
        with self.assertRaises(ValueError):
            inventory_page(1039)
        self.assertEqual(inventory_page(617), 14)
        self.assertEqual(inventory_page(1038), 67)
        pages = [m.index for m in self.labels[ITT2, "892"] if m.section in ("entry", "continuation")]
        self.assertEqual(pages, [45, 46, 47, 48])
        extra, = self.hits(ITT2, "3160", "entry")
        self.assertEqual((extra["details"]["part"], extra["details"]["printed_page"]), ("II/2", 18))
        for ref in ("814", "816", "818", "906"):
            item, = self.hits(ITT2, ref, "entry")
            self.assertEqual(item["issues"][0]["kind"], "plate_reference_conflict")
        self.assertEqual({r["status"] for r in self.hits(ITT2, "761")}, {"candidate"})

    def test_ranges(self):
        self.assertEqual(list(itt_tokens("345a=fr")), [("345", "345a", ("obverse", "reverse"))])
        self.assertEqual(list(itt_tokens("3478-3481"))[-1], ("3481", "3478-3481", ()))
        for raw in ("237-236", "239-8300", "342=d", "unknown"):
            with self.assertRaises(ValueError):
                list(itt_tokens(raw))

    def test_tcti(self):
        def artifact(n, *, museum=None, pub=TCTI2):
            return {"id": 132204, "museum_no": museum or f"Ist L {n:05}",
                    "publications": [{"publication_id": pub, "exact_reference": str(n)}]}
        for n in (2543, 2820, 3157, 3912, 4343, 4707, 4714):
            self.assertEqual(list(references(artifact(n))), [])
        for n in (2544, 2819, 3158, 4342, 4708, 4713):
            self.assertEqual(list(references(artifact(n)))[0][:2], (ITT2, str(n)))
        self.assertEqual(list(references(artifact(2590, museum="Ist L 02591"))), [])
        self.assertEqual(list(references(artifact(5530, pub=223528))), [])
        explicit = artifact(2590)
        explicit["publications"].append({"publication_id": ITT2, "exact_reference": "2590"})
        self.assertEqual(list(references(explicit)), [(ITT2, "2590", {})])
        for row in reviewed_rows(artifact(2590), self.labels):
            self.assertEqual(row["status"], "candidate")
            self.assertEqual(row["details"]["via_publication_id"], TCTI2)
        photos = [r for r in self.rows if r["details"].get("via_publication_id") == TCTI2
                  and r["details"]["section"] == "seal_photo"]
        self.assertEqual(len(photos), 23)
        photo, = self.hits(ITT2, "3912")
        self.assertEqual(photo["source_id"], "P499938")
        self.assertEqual(photo["status"], "candidate")
        self.assertEqual(photo["issues"][0]["kind"], "number_reuse")

    def test_captions(self):
        r, = self.hits(ITT3, "5630")
        self.assertEqual(r["resources"][0]["face"], "obverse")
        self.assertEqual(r["issues"][0]["kind"], "caption_conflict")
        self.assertEqual(self.hits(ITT3, "5530"), [])
        joined = self.hits(ITT3, "5246 + 6513")
        self.assertEqual({r["details"]["printed_plate"] for r in joined}, {16, 51})
        via, = self.hits(ITT3, "6543")
        self.assertEqual(via["status"], "candidate")
        self.assertEqual(via["details"]["via_reference"], "6518")

    def test_rtc(self):
        record, = self.hits(RTC, "326", "hand_copy_page")
        self.assertEqual(record["issues"][0]["kind"], "inventory_conflict")
        self.assertEqual(record["details"]["captions"][0]["printed_inventory"], "AO 3463")
        record, = self.hits(RTC, "418-419", "hand_copy_page")
        self.assertEqual({m["label"] for m in record["details"]["captions"]}, {"418", "419"})
        self.assertEqual(self.hits(RTC, "293", "inventory_index")[0]["status"], "candidate")
        self.assertEqual(self.hits(RTC, "293", "hand_copy_page")[0]["status"], "asserted")

    def test_american_copies(self):
        self.assertEqual(self.hits(17696, "14", "hand_copy"), [])
        self.assertNotIn((17696, "14"), self.labels)
        inner, = self.hits(17696, "155", "hand_copy")
        self.assertEqual({m["label"] for m in inner["details"]["captions"]}, {"155", "155A"})
        uncertain, = self.hits(30383, "161", "hand_copy")
        self.assertEqual(uncertain["status"], "candidate")
        self.assertIn("inferred_label", uncertain["details"]["captions"][0])
        self.assertEqual(self.hits(43123, "162a")[0]["details"]["captions"][0]["label"], "162A")
        copies = self.hits(37507, "6", "hand_copy")
        self.assertEqual({r["details"]["printed_plate"] for r in copies}, {11, 12, 13, 14})
        self.assertEqual(self.hits(37507, "12", "notes")[0]["details"]["printed_page"], 9)

    def test_indirect_references(self):
        supplements = [r for r in self.rows if "also_cited_by" in r["details"]]
        self.assertEqual(len(supplements), 7)
        self.assertEqual({(r["source_id"], r["details"]["also_cited_by"]) for r in supplements},
                         {("P124753", "P100935"), ("P133727", "P107537"), ("P133763", "P111357")})
        for r in supplements:
            self.assertEqual(r["status"], "candidate")
            self.assertNotIn("object", r)
            self.assertEqual(r["issues"][0]["kind"], "shared_reference")
            self.assertTrue(r["details"]["concordance_url"].endswith(r["details"]["bdtns_number"]))

    def test_annotations(self):
        row, = [r for r in self.hits(37507, "p. 5, annotations to no. 30")
                if r["details"].get("via_reference") == "3503"]
        self.assertEqual(row["details"]["annotated_lines"], [18])
        self.assertEqual(row["status"], "candidate")
        for r in self.rows:
            details, link = r["details"], r["resources"][0]
            self.assertTrue(link["authors"])
            self.assertTrue(link["rights_url"].startswith("https://"))
            if details.get("via_publication_id"):
                self.assertEqual(r["status"], "candidate")
                self.assertTrue(details["via_reference"])
            if "scan_index" in details:
                self.assertTrue(r["url"].endswith(f"/page/n{details['scan_index']}/mode/1up"))

    def test_virolleaud(self):
        number = 1649743
        self.assertEqual(self.hits(number, "06"), [])
        self.assertEqual({r["status"] for r in self.hits(number, "09")}, {"candidate"})
        self.assertEqual({r["status"] for r in self.hits(number, "009")}, {"asserted"})
        self.assertEqual({r["details"]["pdf_page"] for r in self.hits(number, "37")}, {82, 83, 84, 85})
        self.assertTrue(all(r["details"]["erratum_url"].endswith("#page=154") for r in self.hits(number, "07")))
        self.assertTrue(all(r["details"]["scope"] == "whole_entry" for r in self.hits(number, "18 (col. 2)")))
        for ref in ("32", "39", "41", "49"):
            self.assertTrue(self.hits(number, ref, "frontispiece")[0]["url"].endswith("#page=12"))


if __name__ == "__main__":
    unittest.main()
