"""Cross-check scholarly page locators, scope and exact catalogue matches."""
from collections import Counter
import unittest

from enrichment.acquire import sallaberger as s
from enrichment.common import ROOT, encode, read


class Calendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = s.load()
        cls.rows = list(read(ROOT / "evidence/sallaberger.jsonl.gz"))
        cls.by_id = {r["source_id"]: r for r in cls.rows}

    def test_exact_anchor(self):
        e = next(q for q in self.entries if q.pid == "P110661" and q.table == "28")
        ref = dict(publication_id=1648545, exact_reference="791")
        r = dict(id=110661, museum_no="Ist L 00791", publications=[ref, ref])
        self.assertEqual(s.verify([r], [e]), {"P110661": "Ist L 00791"})
        for pubs in ([], [dict(ref, publication_id=17906)], [dict(ref, exact_reference="0791")],
                     [dict(ref, publication={"id": 17906})]):
            with self.assertRaises(ValueError):
                s.verify([dict(r, publications=pubs)], [e])
        with self.assertRaises(ValueError):
            s.verify([r, dict(r, id=100000)], [e])
        with self.assertRaises(ValueError):
            s.verify([r, r], [e])

    def test_inventory(self):
        e = next(q for q in self.entries if q.pid == "P132242")
        self.assertEqual(e.anchor, (None, "Ist L 02631"))
        self.assertEqual(s.verify([dict(id=132242, museum_no=e.reference)], [e]),
                         {"P132242": "Ist L 02631"})
        for m in ("Ist L 02631 a", "Ist L 02631 + 02632", "LB 02631", "BM 02631"):
            with self.assertRaises(ValueError):
                s.verify([dict(id=132242, museum_no=m)], [e])

    def test_sources(self):
        self.assertEqual(len(self.entries), 512)
        self.assertEqual(Counter(q.volume for q in self.entries), {1: 304, 2: 208})
        self.assertEqual(len({q.pid for q in self.entries if q.index_page}), 259)
        self.assertEqual(sum(bool(q.index_page) for q in self.entries), 394)
        self.assertEqual(sum(bool(q.date) for q in self.entries), 198)
        self.assertEqual(sum(q.publication_id is None for q in self.entries), 56)
        self.assertEqual({q.table for q in self.entries if q.table}, set(s.TABLES))
        self.assertEqual(len({r["source_id"] for r in self.rows}), 301)
        self.assertEqual([r["source_id"] for r in self.rows], sorted(self.by_id))
        self.assertEqual(Counter(r["status"] for r in self.rows), {"asserted": 298, "candidate": 3})
        self.assertEqual(sum(r["details"].get("cdli_museum_no", "").startswith("Ist ")
                             for r in self.rows), 138)
        pubs = [p for r in self.rows for p in r["publications"] if p["type"] == "citation"]
        self.assertEqual(Counter(p["status"] for p in pubs), {"asserted": 504, "candidate": 8})
        self.assertTrue(all(p["key"] == s.KEY and p["cdli_publication_id"] == 1515097 for p in pubs))
        self.assertTrue(all(p["url"].endswith("#page=" + str(p["pdf_page"])) for p in pubs))
        self.assertTrue(all(p["pdf_page"] == p["page"] + (17 if p["volume"] == 1
                            else 5 if p["table"] == "6" else 8) for p in pubs))
        self.assertTrue(all(p["index_url"].endswith("#page=" + str(p["index_page"] + 8))
                            for p in pubs if p.get("index_page")))
        self.assertTrue(all("object" not in r and "relations" not in r and b'"atf"' not in encode(r)
                            for r in self.rows))

    def test_disagreements(self):
        self.assertEqual(self.by_id["P110631"]["status"], "candidate")
        self.assertEqual(self.by_id["P114377"]["status"], "candidate")
        self.assertEqual([(p["page"], p["status"]) for p in self.by_id["P110661"]["publications"]],
                         [(54, "asserted"), (58, "asserted")])
        r = self.by_id["P110606"]
        self.assertEqual(r["status"], "asserted")
        self.assertEqual([p["page"] for p in r["publications"] if p["status"] == "candidate"], [169])
        p, = self.by_id["P133635"]["publications"]
        self.assertEqual((p["page"], p["footnote"], p["index_note"]), (283, "1319", "1376"))
        r = self.by_id["P116120"]
        months = {p["table"]: p["date_label"] for p in r["publications"] if p.get("table")}
        self.assertEqual(months, {"57": "xii AS 3 – x AS 4", "104": "xi AS 3 – x AS 4"})
        self.assertEqual([i["kind"] for i in self.by_id["P202324"]["issues"]], ["registration_suffix"])
        self.assertEqual({r["source_id"]: p["registration_as_cited"] for r in self.rows
                          for p in r["publications"] if "registration_as_cited" in p}, s.REGISTRATIONS)

    def test_passages_and_concordances(self):
        resources = [x for r in self.rows for x in r.get("resources", ())]
        self.assertEqual(Counter(x["kind"] for x in resources), {"transliteration": 29, "translation": 17})
        self.assertTrue(all(x["scope"] == "excerpt" and x["work"] == s.KEY for x in resources))
        self.assertTrue(all(x["url"].endswith("#page=307") for x in self.by_id["P135701"]["resources"]))
        self.assertTrue(all(x["url"].endswith("#page=309") for x in self.by_id["P132594"]["resources"]))
        labels = {r["source_id"]: p["reference"] for r in self.rows
                  for p in r["publications"] if p["type"] == "cited_edition"}
        self.assertEqual(labels, {"P133507": "9848", "P133511": "9487", "P133581": "9501"})
        self.assertNotIn("P133788", labels)
        self.assertIn("9486?", self.by_id["P133788"]["publications"][0]["cited"])

    def test_sdu_and_the_unpublished_toronto_number(self):
        sdu = self.by_id["P130340"]
        self.assertEqual([(p["page"], p.get("footnote"), p.get("table")) for p in sdu["publications"]],
                         [(255, "1205", None), (259, "1219", None), (146, None, "84c")])
        self.assertEqual({i["kind"] for i in sdu["issues"]}, {"date_difference", "regional_context"})
        self.assertEqual(sdu["publications"][2]["date_label"], "— ŠS 8")
        self.assertEqual([x["kind"] for x in sdu["resources"]], ["transliteration"])
        self.assertNotIn("1219", self.by_id["P128330"]["publications"][0]["annotation"])
        toronto = self.by_id["P209838"]
        self.assertEqual(toronto["status"], "candidate")
        self.assertNotIn("resources", toronto)
        self.assertEqual([p["page"] for p in toronto["publications"]], [93, 294, 296, 54, 58])
        self.assertTrue(all(p["status"] == "candidate" and p["cited"].startswith("Toronto 652")
                            for p in toronto["publications"]))
        entry = next(e for e in self.entries if e.pid == "P209838")
        with self.assertRaises(ValueError):
            s.citation(entry._replace(cited="Toronto 653"))
        with self.assertRaises(ValueError):
            s.citation(entry._replace(reference="459"))
        self.assertNotIn("P543408", self.by_id)
        self.assertTrue(any(p.get("table") == "104" for p in self.by_id["P134286"]["publications"]))

    def test_offline_regeneration(self):
        rows = list(s.build(read(ROOT / "inputs/cdli.jsonl.gz"), self.entries))
        self.assertEqual([encode(r) for r in rows], [encode(r) for r in self.rows])
