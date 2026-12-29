"""Check the reference census, match boundaries and the delivered evidence."""
from collections import Counter
import unittest

from enrichment.acquire import jagersma as j
from enrichment.acquire import jagersma_source as source
from enrichment.common import ROOT, encode, read


def sample(museum, number, *, pid=1, key=52942):
    return dict(id=pid, museum_no=museum,
                publications=[dict(publication_id=key, exact_reference=str(number))])


class Locators(unittest.TestCase):
    def test_source_table(self):
        rows = source.load()
        self.assertEqual(len(rows), 673)
        self.assertEqual(sum(r[3:5] == ("L", "21") for r in rows), 656)
        self.assertEqual({(int(r[0]), r[5]) for r in rows if r[3:5] != ("L", "21") and r[4]},
                         source.EXTRA)
        self.assertEqual(len(set(rows)), len(rows))
        self.assertEqual(sum(len(j.PARALLELS.get(r[5], (r[5],))) for r in rows), 685)
        self.assertEqual(sum((int(r[0]), r[2]) in source.CROSS_PAGE for r in rows), 33)
        self.assertEqual([x[0] for x in rows if x[5] == "NG 46 5"], ["375", "555"])

    def test_equivalents_and_series(self):
        a = sample("Ist L 06410", "046")
        idx = j.index([a, sample("Ist L 00046", 46, pid=2, key=17906)])
        p, = list(j.match("NG 46 4", idx, {}))
        self.assertEqual(p[0], "P000001")
        self.assertEqual(p[1]["reference"], "046")
        self.assertFalse(list(j.match("NG 46a 4", idx, {})))
        self.assertFalse(list(j.match("NG 46:215", idx, {})))
        self.assertFalse(list(j.match("NG 146 4", idx, {})))
        # A repeated link on one artifact differs from a shared edition label.
        a["publications"] *= 2
        e = [("375", "15.4.2", "75", "L", "21", "NG 46 5")]
        one, = j.build([a], e, {})
        self.assertEqual(one["status"], "asserted")
        rows = list(j.build([a, sample("Ist L 06411", 46, pid=3)], e, {}))
        self.assertEqual([r["status"] for r in rows], ["candidate", "candidate"])

    def test_bm_component(self):
        a = sample("BM 020876", "0", pid=202279)
        a["accession_no"] = "1895-10-17, 0916a"
        ref = "BM 20876a 12"
        idx = j.index([a])
        self.assertFalse(list(j.match(ref, idx, {})))
        src = {("bm", "P202279"): dict(status="confirmed", details={"scope": "component"},
                                      object={"accession_no": "1895,1017.916.a", "museum_no": "20876,a"},
                                      url="https://example.org")}
        hit, = j.match(ref, idx, src)
        self.assertEqual(hit[1]["scope"], "component")
        a["accession_no"] = "1895-10-17, 0916"
        self.assertFalse(list(j.match(ref, j.index([a]), src)))
        self.assertFalse(list(j.match("BM 20876b 12", idx, src)))

    def test_status_and_scope(self):
        row = sample("HS 1271", 209)
        rows = [("216", "8.3.3", "", "N", "21", "NG 209 95"),
                ("350", "14.6", "", "L", "21", "NG 209 39")]
        one, = j.build([row], rows, {})
        self.assertEqual(one["status"], "asserted")
        self.assertEqual([p["status"] for p in one["publications"]], ["candidate", "asserted"])
        self.assertEqual(one["issues"][0]["kind"], "place_difference")
        self.assertNotIn("object", one)

    def test_release(self):
        rows = list(read(ROOT / "evidence/jagersma.jsonl.gz"))
        ids = [r["source_id"] for r in rows]
        self.assertEqual(len(rows), 407)
        self.assertEqual(ids, sorted(set(ids)))
        self.assertEqual(Counter(r["status"] for r in rows), {"confirmed": 2, "asserted": 393, "candidate": 12})
        items = [p for r in rows for p in r["publications"]]
        self.assertEqual(len(items), 656)
        self.assertEqual(Counter(p["status"] for p in items), {"confirmed": 2, "asserted": 630, "candidate": 24})
        self.assertEqual(Counter(p["via"]["source"] for p in items),
                         {"cdli": 646, "bm": 2, "oracc": 4, "edition_nsgu": 4})
        self.assertEqual(sum("example" in p for p in items), 466)
        self.assertEqual(sum("example_start_page" in p for p in items), 31)
        self.assertEqual(sum("combined_citation" in p for p in items), 18)
        self.assertTrue(all(p["page"] + 27 == p["pdf_page"] and p["key"] == "bdtns:B006242" for p in items))
        self.assertTrue(all(p["url"].endswith("#page=" + str(p["pdf_page"])) for p in items))
        self.assertTrue(all("object" not in r and "relations" not in r and b'"atf"' not in encode(r) for r in rows))
        old = next(r for r in rows if r["source_id"] == "P111305")
        self.assertEqual(old["status"], "candidate")
        self.assertTrue(all(p["via"]["disputed_by"] == "P111307" for p in old["publications"]))
        ng46 = next(r for r in rows if r["source_id"] == "P111307")
        self.assertEqual(ng46["status"], "asserted")
        self.assertTrue(all(p["via"]["inventory"] == "Ist L 06416" for p in ng46["publications"]))
        self.assertEqual([p["page"] for p in ng46["publications"]], [16, 33, 375, 555])
        self.assertEqual([p.get("example") for p in ng46["publications"]], [None, "1", "75", "22"])
        self.assertTrue(all("passive" in p["note"] for p in ng46["publications"][-2:]))
