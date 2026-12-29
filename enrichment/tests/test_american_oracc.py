"""Verify alternate historical catalogue keys and the limits on their attachment."""
from collections import Counter
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from enrichment.acquire import american_oracc as a
from enrichment.common import ROOT, read


class TestAlternateOracc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = list(read(ROOT / "evidence/american_oracc.jsonl.gz"))
        cls.data = {r["source_id"]: r for r in source}
        assert len(cls.data) == len(source)

    def test_selective_catalogue(self):
        # Exercise a ZIP member that spans chunk boundaries, including the
        # last entry. Never turn a collection range into a list of IDs.
        data = {"project": a.INDEX, "license": "CC0", "UTC-timestamp": "stamp", "members": {
            "P100001": {"id_text": "P100001", "n": "x" * 524288},
            "P100002": {"id_text": "P100002", "museum_no": "PUL Ex 0001"},
            "P100003": {"id_text": "P100003"},
            "P100004": {"id_text": "P100004"},
        }}
        with ZipFile(BytesIO(), "w") as archive:
            archive.writestr(a.INDEX + "/catalogue.json", json.dumps(data, indent=2))
            stamp, rows = a.extract_catalogue(archive, a.INDEX, {"P100001", "P100004"})
        self.assertEqual(stamp, "stamp")
        self.assertEqual(set(rows), {"P100001", "P100002", "P100004"})

    def test_publication_keys(self):
        record = {"museum_no": "PUL Ex 0266", "primary_publication": "Nisaba 33, 0829 & 830"}
        self.assertEqual(a.pul_key(record), ("266", "829 and 830"))
        for mark in ("PUL Ex 0266A", "PUL Ex 266A+B", "Ex 266", "PUL Ex —"):
            self.assertIsNone(a.pul_key(dict(record, museum_no=mark)))
        self.assertIsNone(a.pul_key(dict(record, primary_publication="Nisaba 31, 0829 & 830")))

    def test_edition_boundaries(self):
        self.assertEqual(len(self.data), 366)
        self.assertEqual(Counter(r["status"] for r in self.data.values()),
                         {"confirmed": 353, "candidate": 6, "unresolved": 7})
        editions = 0
        groups = 0
        for p, r in self.data.items():
            self.assertFalse(r["details"]["identity_merge"])
            self.assertNotIn("object", r)
            for item in r.get("identifiers", []):
                self.assertEqual(item["scheme"], "oracc")
                self.assertFalse(item["value"].endswith("/" + p))
            by_key = {i["oracc_key"]: i for i in r["details"].get("concordances", [])}
            for item in r.get("resources", []):
                editions += 1
                self.assertEqual(item["scope"], "edition")
                self.assertFalse(item["identity_merge"])
                self.assertGreater(item["citation_forms"], 0)
                entry = by_key[item["oracc_key"]]
                self.assertEqual(len(entry["member_sha256"]), 64)
                self.assertEqual(sum(g["lines"] for g in entry["line_groups"]), item["lines"])
                q = item["oracc_key"].split("/")[-1]
                for group in entry["line_groups"]:
                    self.assertTrue(group["first_ref"].startswith(q + "."))
                    self.assertTrue(group["last_ref"].startswith(q + "."))
                    groups += 1
        self.assertEqual((editions, groups), (355, 976))

    def test_princeton_concordances(self):
        pul = {p: r for p, r in self.data.items() if "nisaba_33" in r["details"]}
        self.assertEqual(len(pul), 350)
        self.assertEqual({p for p, r in pul.items() if r["status"] == "candidate"},
                         {"P361847", "P361861", "P362379"})
        self.assertEqual(pul["P200512"]["resources"][0]["oracc_key"], "epsd2/admin/ur3/P517988")
        self.assertNotIn("P518000", pul)
        self.assertEqual([x.get("object") for x in pul["P361841"]["details"]["concordances"][0]["line_groups"]],
                         ["tablet", "tablet", "envelope", "envelope", "envelope"])
        self.assertIn("exclude", pul["P361893"]["details"]["concordances"][0]["component_note"])
        self.assertNotIn("face", pul["P361777"]["details"]["concordances"][0]["line_groups"][0])

    def test_missing_originals(self):
        lacking = {p for p, r in self.data.items() for x in r["details"].get("concordances", [])
                   if x.get("text_check", {}).get("comparison") == "no_atf"}
        self.assertEqual(lacking, {"P361796", "P361847", "P361861"})
        fields = self.data["P361796"]
        self.assertEqual(fields["status"], "confirmed")
        self.assertEqual(fields["resources"][0]["lines"], 33)
        self.assertEqual([g["lines"] for g in fields["details"]["concordances"][0]["line_groups"]],
                         [7, 8, 8, 10])
        self.assertEqual([x["lines"] for x in self.data["P361861"]["resources"]], [5, 8])
        self.assertIn("bronze", self.data["P361847"]["issues"][0]["detail"])

    def test_two_entries_preserved(self):
        item = self.data["P362379"]
        self.assertEqual([e["lines"] for e in item["resources"]], [9, 19])
        barley, flocks = item["details"]["concordances"]
        self.assertEqual(barley["museum_no"], "PUL Ex 0929")
        self.assertEqual(flocks["museum_no"], "PUL Ex 0930")
        self.assertEqual(barley["text_check"]["comparison"], "low_overlap")
        self.assertEqual(flocks["text_check"]["shared_words"], 43)

    def test_other_catalogues(self):
        for p in a.ROSEN:
            self.assertNotIn("resources", self.data[p])
            self.assertIn("Nisaba 34", self.data[p]["details"]["bdtns_reference"])
        for p in a.COMPONENTS:
            self.assertNotIn("resources", self.data[p])
            self.assertEqual(self.data[p]["details"]["scope"], "component")
        self.assertIn("172943", self.data["P388391"]["details"]["bdtns_url"])
        self.assertEqual(self.data["P499281"]["status"], "candidate")
        self.assertEqual(self.data["P100876"]["resources"][0]["lines"], 106)
        for p in a.CONFLICTS:
            self.assertNotIn("resources", self.data[p])
            self.assertNotIn("identifiers", self.data[p])
            self.assertEqual(self.data[p]["status"], "unresolved")
        self.assertIn("144 cattle", self.data["P480065"]["issues"][0]["detail"])


if __name__ == "__main__":
    unittest.main()
