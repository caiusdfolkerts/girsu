"""Check the Istanbul edition crosswalk and catalogue-only cases."""
import unittest

from enrichment.common import ROOT, read


class Remaining(unittest.TestCase):
    def test_inventory(self):
        rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_remaining.jsonl.gz")}
        self.assertEqual(len(rows), 29)
        self.assertEqual(rows["P127270"]["details"]["catalogue_label"], "Vd 67")
        self.assertNotIn("year", rows["P127270"]["publications"][0])
        self.assertEqual(rows["P127723"]["publications"][0]["reference"], "p. 44 MIO 08671")
        self.assertEqual(rows["P126173"]["details"]["bdtns_provenience"], "Puzriš-Dagān")
        self.assertEqual(rows["P126173"]["details"]["oracc_provenience"], "Girsu")
        for pid in ("P126173", "P126634"):
            self.assertTrue(rows[pid]["details"]["cdli_provenience_uncertain"])
            self.assertEqual(rows[pid]["details"]["cdli_provenience"], "Girsu (mod. Tello)")
        self.assertEqual(rows["P499938"]["publications"][0]["status"], "candidate")
        self.assertEqual(len(set(rows["P499938"]["details"]["separate_seals"].values())), 3)
        self.assertEqual(rows["P274435"]["publications"][0]["reference"], "10065, pl. I")
        self.assertEqual({p for p, r in rows.items() if r["details"].get("cdli_atf") == "absent"},
                         {"P274317", "P274435", "P429435"})


if __name__ == "__main__":
    unittest.main()
