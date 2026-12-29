"""Check Huber's citation links, alternative references and disputed passages."""
import unittest

from enrichment.acquire import istanbul_huber as huber
from enrichment.common import ROOT, read


class HuberIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs = huber.references()
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_huber.jsonl.gz")}

    def test_scopes_and_pagination(self):
        self.assertEqual(len(self.rows), 63)
        self.assertEqual(len(self.refs), 65)
        self.assertEqual(sum(len(x["publications"]) for x in self.rows.values()), 65)
        self.assertEqual(sum(x["details"]["cdli_museum_no"].startswith("Ist ") for x in self.rows.values()), 23)
        self.assertEqual(sum("supporting" in x["details"] for x in self.rows.values()), 9)
        self.assertTrue(all(x["status"] == "asserted" for x in self.rows.values()))
        for row in self.rows.values():
            for citation in row["publications"]:
                self.assertEqual(citation["url"], huber.PDF + f"#page={citation['page'] + 7}")
                self.assertEqual(citation["type"], "citation")
                self.assertEqual(citation["doi"], huber.DOI)

    def test_distinct_labels(self):
        items = self.rows["P114743"]["publications"]
        self.assertEqual([x["cdli_reference"] for x in items], ["300", "7309"])
        self.assertEqual([x["page"] for x in self.rows["P113319"]["publications"]], [271, 272])
        self.assertEqual(self.rows["P112956"]["details"]["supporting"]["designation"], "Mesopotamia 5-6, p. 300")
        self.assertNotIn("cdli_reference", self.rows["P112956"]["publications"][0])

    def test_passage_uncertainty(self):
        mvn = self.rows["P118619"]
        self.assertEqual(mvn["details"]["supporting"]["museum_no"], "SI 344991 H")
        self.assertEqual(mvn["details"]["supporting"]["provenience"], "Umma")
        self.assertEqual(mvn["publications"][0]["status"], "asserted")
        self.assertNotIn("passage_status", mvn["publications"][0])
        self.assertEqual(mvn["issues"][0]["kind"], "provenience_difference")
        self.assertNotIn("BDTNS give Girsu", mvn["issues"][0]["detail"])
        self.assertEqual(self.rows["P132866"]["publications"][0]["passage_status"], "candidate")
        self.assertEqual(self.rows["P132866"]["status"], "asserted")
        self.assertEqual(self.rows["P111565"]["publications"][0]["huber_text"], "211")
        self.assertEqual(self.rows["P274402"]["publications"][0]["huber_text"], "54")
        self.assertEqual(self.rows["P108470"]["publications"][0]["huber_text"], "121")

    def test_reference_collision(self):
        row = dict(id=111565, museum_no="Ist L 06857",
                   publications=[dict(publication_id=18567, exact_reference="6857")],
                   inscription={"profile": {"sha256": self.rows["P111565"]["details"]["cdli_inscription_sha256"]}})
        refs = [ref for ref in self.refs if ref["source_id"] == "P111565"]
        self.assertEqual(len(list(huber.build([row], refs, {}))), 1)
        with self.assertRaises(ValueError):
            list(huber.build([row, dict(row, id=1)], refs, {}))
        with self.assertRaises(ValueError):
            list(huber.build([dict(row, inscription={"atf": "different"})], refs, {}))


if __name__ == "__main__":
    unittest.main()
