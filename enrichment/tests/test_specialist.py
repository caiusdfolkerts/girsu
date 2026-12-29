import gzip
import json
from pathlib import Path
import unittest

from enrichment.acquire.specialist_aggt import inventory


class SpecialistTests(unittest.TestCase):
    @staticmethod
    def rows(name):
        path = Path(__file__).resolve().parents[1] / "evidence" / f"specialist_{name}.jsonl.gz"
        with gzip.open(path) as stream:
            return {r["source_id"]: r for r in map(json.loads, stream)}

    def test_inventory(self):
        self.assertEqual(inventory("L7080"), inventory("Ist L 07080"))
        self.assertNotEqual(inventory("L7662a"), inventory("Ist L 07662"))
        self.assertIsNone(inventory("BM 02384 + BM 05677"))

    def test_aggt(self):
        rows = self.rows("aggt")
        self.assertEqual(len(rows), 16)
        self.assertEqual(rows["P114559"]["details"]["catalogue_page"], 23)
        self.assertEqual(rows["P114559"]["resources"][0]["page"], 251)
        self.assertEqual(rows["P114992"]["status"], "candidate")

    def test_mesopoil(self):
        rows = self.rows("mesopoil")
        self.assertEqual(len(rows), 103)
        self.assertEqual(rows["P110276"]["identifiers"][0]["value"], "3560")
        self.assertEqual(sum(bool(row.get("resources")) for row in rows.values()), 12)
        self.assertEqual(sum(any(x.get("scope") == "excerpt" for x in row.get("resources", []))
                             for row in rows.values()), 7)
        self.assertNotIn("resources", rows["P100153"])

    def test_selected_links(self):
        self.assertEqual(set(self.rows("leiden")), {"P525001", "P525003"})
        self.assertEqual(len(self.rows("palaeography")), 21)
        links = self.rows("etcsl")["P492733"]["resources"]
        self.assertTrue(all(x["scope"] == "composite" and x["target"] == "Q000333" for x in links))

    def test_adab(self):
        rows = self.rows("adab")
        self.assertEqual(len(rows), 37)
        self.assertEqual(rows["P209919"]["status"], "candidate")
        self.assertEqual(rows["P209876"]["details"]["table"], "B.2")

    def test_armep(self):
        rows = self.rows("armep")
        self.assertEqual(len(rows), 199)
        self.assertEqual(sum(r["status"] == "confirmed" for r in rows.values()), 105)
        self.assertEqual(rows["P226241"]["relations"][0]["target"], "Q000952")
        self.assertEqual(rows["P234639"]["status"], "asserted")
        self.assertEqual(rows["P472746"]["status"], "candidate")
        self.assertTrue(all("resources" not in row for row in rows.values()))

    def test_seal_sections(self):
        rows = self.rows("seals")
        self.assertEqual(len(rows), 5330)
        parts = rows["P203399"]["details"]["portions"]
        self.assertEqual([x["surface"] for x in parts], ["obverse", "reverse", "seal 1"])
        self.assertEqual(parts[-1]["numbered_lines"], 4)
        self.assertEqual(parts[-1]["first_line"], "P203399.11")
        sealed = rows["P205561"]["details"]["portions"][0]
        self.assertEqual(sealed["nontext_states"], {"illegible": 1})
        self.assertEqual(sealed["words"], 0)
        self.assertEqual(rows["P123154"]["details"]["portions"][0]["role"], "sealing_object")
        self.assertTrue(all("resources" not in row for row in rows.values()))
