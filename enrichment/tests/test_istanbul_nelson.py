"""Check Nelson and Toledo catalogue coverage and exceptions."""
import unittest

from enrichment.common import ROOT, read


def evidence(name):
    return {r["source_id"]: r for r in read(ROOT / f"evidence/istanbul_{name}.jsonl.gz")}


class Labels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nelson = evidence("nelson")
        cls.toledo = evidence("toledo")

    def test_scope_and_exclusions(self):
        self.assertEqual(len(self.nelson), 180)
        self.assertEqual(sum(r["details"]["comparison"] == "CDLI and BDTNS"
                             for r in self.nelson.values()), 150)
        self.assertEqual(sum(r["details"]["cdli_museum_no"].startswith("Ist ")
                             for r in self.nelson.values()), 81)
        historical = {p for p, r in self.nelson.items() if r["publications"][0]["type"] == "history"}
        self.assertEqual(historical, {"P104927", "P116272", "P119715", "P129850"})
        self.assertNotIn("reference", self.nelson["P104927"]["publications"][0])

    def test_catalogue_and_inventory(self):
        for p in ("P129824", "P316280"):
            self.assertEqual(self.nelson[p]["publications"][0]["reference"], "no. 180")
            self.assertEqual(self.nelson[p]["issues"][0]["kind"], "shared_reference")
        item = self.nelson["P234868"]
        self.assertEqual(item["details"]["cdli_reference"], "p. 037 KM 89078")
        self.assertEqual(item["details"]["published_inventory"], "UofM 89078")
        self.assertEqual(item["publications"][0]["reference"], "183 037")
        self.assertEqual(self.nelson["P315760"]["details"]["cdli_reference"], "no. 182`")

    def test_toledo(self):
        self.assertEqual(set(self.toledo), {"P104756", "P128047", "P128049"})
        self.assertEqual(self.toledo["P104756"]["object"]["museum_no"], "1908.89")
        self.assertEqual(self.toledo["P128047"]["object"]["museum_no"], "1930.197")
        self.assertEqual(self.toledo["P128049"]["object"]["museum_no"], "1908.91")
        self.assertEqual(self.toledo["P128047"]["publications"][1]["reference"], "p. 10 lot 9")
        self.assertEqual(self.nelson["P104756"]["details"]["museum_citation"]["reference"], "pp. 308–309")
        self.assertTrue(all(r["object"]["acquisition"] == "Museum Purchase" for r in self.toledo.values()))


if __name__ == "__main__":
    unittest.main()
