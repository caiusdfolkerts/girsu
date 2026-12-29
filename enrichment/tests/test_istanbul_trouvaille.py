"""Verify the Dréhem plate and calendar references."""
import unittest

from enrichment.common import ROOT, read


class Trouvaille(unittest.TestCase):
    def test_links(self):
        rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_trouvaille.jsonl.gz")}
        self.assertEqual(set(rows), {"P134732", "P141771"})
        self.assertEqual(rows["P134732"]["publications"][0]["reference"], "pl. XII no. 59")
        self.assertEqual(rows["P141771"]["publications"][0]["reference"], "pl. XIV no. 63")
        self.assertEqual(rows["P141771"]["details"]["oracc_date"], "SH42+ - 01 - 00")
        self.assertEqual(rows["P141771"]["details"]["cdli_dates_referenced"], "Amar-Suen.06.11.00")
        self.assertTrue(rows["P141771"]["details"]["cdli_provenience_uncertain"])
        self.assertIn("group_provenience", [x["kind"] for x in rows["P141771"]["issues"]])
        for r in rows.values():
            self.assertEqual({x["face"] for x in r["resources"]}, {"obverse", "reverse"})
            self.assertEqual(r["details"]["collection_context"]["scope"], "group")


if __name__ == "__main__":
    unittest.main()
