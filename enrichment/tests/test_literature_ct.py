"""British Museum plate sequences, accession checks and source discrepancies."""
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "acquire"))
from literature_ct import CT, CT_I, CT_III, CT_VII, CT_X, concordance, ct_rows, ct_url


class CuneiformTextsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(ROOT / "evidence" / "literature_pages.jsonl.gz") as src:
            cls.rows = [row for row in map(json.loads, src) if row["publication_id"] in CT]

    def test_caption_and_preface_coverage(self):
        copies, _, prefaces = concordance()
        self.assertEqual(len(copies), 264)
        self.assertEqual(len(prefaces), 264)
        self.assertEqual(Counter(row["details"]["section"] for row in self.rows),
                         {"preface": 264, "hand_copy_plate": 347})
        self.assertEqual(len({row["source_id"] for row in self.rows}), 263)
        self.assertEqual(Counter(row["object"]["size_class"] for row in self.rows
                                 if "size_class" in row.get("object", {})),
                         {"small tablet": 36, "large tablet": 9})
        self.assertEqual(sum(row.get("object", {}).get("material") == "baked clay" for row in self.rows), 164)
        with (ROOT / "acquire" / "literature_checksums.tsv").open(encoding="utf-8") as file:
            checksums = {row["scan_url"]: row["sha256"] for row in csv.DictReader(file, delimiter="\t")}
        for number in CT:
            self.assertRegex(checksums[ct_url(number)], r"^[a-f0-9]{64}$")
        for row in self.rows:
            number, info = row["publication_id"], row["details"]
            self.assertEqual(row["url"], f"{ct_url(number)}#page={info['pdf_page']}")
            self.assertEqual(info["scope"], "historical")
            if "printed_plate" in info:
                self.assertEqual(info["pdf_page"], info["printed_plate"] + CT[number][2])

    def test_continuations(self):
        beyond = {row["source_id"]: row["details"]["printed_plate"] for row in self.rows
                  if row["details"].get("beyond_cited_range")}
        self.assertEqual(beyond, {"P108554": 42, "P108558": 45, "P108564": 48, "P108568": 50,
                                  "P108610": 11, "P108611": 13, "P108620": 33, "P108624": 41})
        cols = {row["details"]["printed_plate"]: row["details"]["captions"][0]["columns"]
                for row in self.rows if row["publication_id"] == CT_III and "printed_plate" in row["details"]
                and "BM 021340" in row["reference"]}
        self.assertEqual(cols, {48: "I–III", 49: "III–V", 50: "V–VI"})

    def test_edition_conflicts(self):
        uncertain = {(row["source_id"], row["publication_id"], row["details"]["section"]): row
                     for row in self.rows if row["status"] == "candidate"}
        self.assertEqual(set(uncertain), {("P108609", CT_I, "hand_copy_plate"), ("P108609", CT_I, "preface"),
                                          ("P108630", CT_X, "preface")})
        self.assertEqual(uncertain["P108609", CT_I, "preface"]["details"]["printed_registration"], "96-3-30,25")
        self.assertEqual(uncertain["P108630", CT_X, "preface"]["details"]["printed_inventory"], "14355")
        actual = next(row for row in self.rows if row["source_id"] == "P108630"
                      and row["details"].get("printed_plate") == 43)
        self.assertEqual(actual["details"]["captions"][0]["printed_inventory"], "14335")
        self.assertEqual(actual["status"], "asserted")

    def test_plate_number_alone_is_insufficient(self):
        def artifact(number, reference, inventory, registration=""):
            return {"id": 0, "museum_no": inventory, "accession_no": registration,
                    "publications": [{"publication_id": number, "exact_reference": reference}]}
        self.assertFalse(list(ct_rows(artifact(CT_VII, "pl. 17, BM 012942", "BM 012942"))))
        self.assertFalse(list(ct_rows(artifact(CT_VII, "pl. 18, BM 012942", "BM 012944"))))
        self.assertFalse(list(ct_rows(artifact(CT_I, "pl. 02-03, BM 017743", "BM 017743", "1894-10-15, 0004"))))
        self.assertEqual(len(list(ct_rows(artifact(CT_I, "pl. 02-03, BM 017743", "BM 017743",
                                                   "1894-10-15, 0003")))), 3)


if __name__ == "__main__":
    unittest.main()
