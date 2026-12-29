"""Check the Istanbul journal concordances and their provenance limits."""
import unittest

from enrichment.acquire import istanbul_journals as journals
from enrichment.common import ROOT, read


class JournalConcordance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_journals.jsonl.gz")}

    def test_counts(self):
        self.assertEqual(len(self.rows), 41)
        self.assertEqual(sum(r["status"] == "candidate" for r in self.rows.values()), 4)
        self.assertEqual(sum(r["details"]["cdli_publication_id"] == journals.ZA_53 for r in self.rows.values()), 27)
        self.assertEqual(sum(r["details"]["cdli_publication_id"] == journals.JCS_54 for r in self.rows.values()), 8)
        self.assertEqual(sum(len(r["details"]["supporting"]) == 1 for r in self.rows.values()), 1)
        self.assertEqual(sum(any(x["source"] == "bdtns" for x in r["details"]["supporting"])
                             for r in self.rows.values()), 40)

    def test_provenience(self):
        conflicts = {k for k, v in self.rows.items() if v["details"].get("nippur_conflict")}
        self.assertEqual(conflicts, {"P142553", "P142555", "P142556", "P142561", "P332248"})
        for pid in conflicts:
            row = self.rows[pid]
            self.assertEqual(row["details"]["cdli_provenience"], "Girsu (mod. Tello)")
            self.assertEqual(row["details"]["supporting"][0]["provenience"], "Nippur")
            self.assertEqual(row["details"]["supporting"][1]["provenience"], "Nippur")
            self.assertNotIn("object", row)
        self.assertEqual(self.rows["P332248"]["details"]["bdtns_id"], "157786")
        self.assertEqual(self.rows["P332248"]["details"]["supporting"][1]["museum_no"], "Ni 02198")
        self.assertEqual([x["kind"] for x in self.rows["P332248"]["issues"]], ["provenience_difference"])
        for pid in ("P332260", "P332281"):
            self.assertEqual(self.rows[pid]["details"]["supporting"][1]["provenience"], "Ĝirsu (?)")
        self.assertNotIn("bdtns_id", self.rows["P142554"]["details"])

    def test_series_and_competing_references(self):
        self.assertEqual(self.rows["P332257"]["details"]["cdli_museum_no"], "Ist PD 0914")
        self.assertEqual(self.rows["P332257"]["details"]["supporting"][0]["museum_no"], "P. 914")
        self.assertEqual(self.rows["P142552"]["publications"][0]["reference"], "p. 75 no. 17a")
        self.assertEqual(self.rows["P500221"]["publications"][0]["reference"], "p. 75 no. 17b")
        self.assertEqual(self.rows["P142525"]["details"]["cdli_reference"], "265 1")
        self.assertEqual(self.rows["P142525"]["publications"][0]["key"], "bdtns:B000011")
        self.assertEqual(self.rows["P142525"]["status"], "candidate")

    def test_wrong_inventory_is_rejected(self):
        row = dict(details={"designation": "JCS 54, p. 9 no. 53 = P. 945"},
                   object={"museum_no": "P. 945", "provenience": "Girsu"},
                   status="asserted", url="example")
        with self.assertRaises(ValueError):
            journals.compare_oracc(332257, row, "Ist PD 0914", "JCS 54, p. 9 no. 53")


if __name__ == "__main__":
    unittest.main()
