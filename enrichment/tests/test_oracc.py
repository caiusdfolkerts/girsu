import gzip
import json
from pathlib import Path
import unittest

from enrichment.acquire.oracc import add_composites, edition_stats, inventory_difference, resources


class OraccTests(unittest.TestCase):
    def test_inventory_review(self):
        self.assertFalse(inventory_difference("MLC 01061 = BC 001066", "MLC 1061"))
        self.assertFalse(inventory_difference("L. 08937", "Ist L 08937"))
        self.assertTrue(inventory_difference("MLC 01061 = BC 001066", "MLC 01050"))

    def test_edition_evidence(self):
        data = {"project": "epsd2/admin/ur3", "textid": "P000001", "license": "CC0",
                "cdl": [{"cdl": [{"type": "line-start"}, {"node": "l", "f": {"form": "a"}},
                                 {"node": "l", "f": {"form": "b", "cf": "b"}}]}]}
        counts = edition_stats(data, "P000001", data["project"])
        self.assertEqual(counts, {"words": 2, "lines": 1, "citation_forms": 1})
        self.assertEqual(resources(data["project"], data["textid"], counts)[0]["kind"],
                         "annotated_edition")
        data["cdl"] = [{"type": "nonx"}]
        self.assertFalse(resources(data["project"], data["textid"],
                                   edition_stats(data, data["textid"], data["project"])))
        with self.assertRaises(ValueError):
            edition_stats(data, "P000002", data["project"])

    def test_dummy_seal_is_not_a_witness(self):
        rows = {}
        add_composites(rows, {"P100144": None}, "etcsri", "2026-10-15",
                       {"Q005026": {"id_composite": "Q005026", "seal_id": "Sx",
                                    "cdli_id_numbers": "P100144"}}, None)
        self.assertNotIn("resources", rows["P100144"])
        self.assertNotIn("relations", rows["P100144"])
        self.assertEqual(rows["P100144"]["issues"][0]["kind"], "dummy_seal_group")
        self.assertIn("seal edition", rows["P100144"]["issues"][0]["detail"])

    def test_collection(self):
        path = Path(__file__).resolve().parents[1] / "evidence/oracc.jsonl.gz"
        rows = {}
        with gzip.open(path) as stream:
            for line in stream:
                row = json.loads(line)
                p = row["source_id"]
                self.assertNotIn(p, rows)
                rows[p] = row
                for item in row.get("resources", []):
                    if item["kind"] == "translation":
                        self.assertEqual(item["scope"], "composite")
                        self.assertRegex(item["target"], r"^Q\d{6}$")
                    self.assertNotEqual(item.get("target"), "Q005026")
        self.assertIn("028614", [i["value"] for i in rows["P109033"]["identifiers"]])
        self.assertTrue(any(r["kind"] == "annotated_edition" for r in rows["P109033"]["resources"]))
        self.assertTrue(any(r.get("target") == "Q000952" and r["kind"] == "translation"
                            for r in rows["P226241"]["resources"]))
        self.assertEqual(len(rows), 30039)
        self.assertEqual({r["status"] for r in rows["P472746"]["relations"]}, {"candidate"})
        self.assertEqual(sum(r.get("target") == "Q000333"
                             for row in rows.values() for r in row.get("resources", [])), 1)
