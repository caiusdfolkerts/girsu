import unittest

from enrichment.acquire.inventory_review import bm_number, bm_registration, observations, review
from enrichment.acquire.reviewed import museum_links
from enrichment.common import read
from enrichment.common import ROOT, normalize


class InventoryReviewTests(unittest.TestCase):
    def test_comparison_requires_one_complete_number(self):
        self.assertEqual(bm_number("BM.14852.A"), bm_number("014852,a"))
        self.assertNotEqual(bm_number("14852,a"), bm_number("14852"))
        self.assertEqual(bm_registration("1896-04-08, 0047A"), "1896,0408.47.a")
        for value in ("1896-04-08, nn", "1896,0408.47+a", "1896,0408.47 ?"):
            self.assertIsNone(bm_registration(value))
        self.assertIsNone(bm_number("BM 14852+A"))

    def test_accession_review_is_specific_to_the_reading(self):
        rows = {r["source_id"]:r for r in read(ROOT / "evidence/inventory_review.jsonl.gz")}
        issues = rows["P380656"]["issues"]
        self.assertEqual({i["provider"] for i in issues}, {"cdli", "history", "oracc", "factgrid"})
        self.assertTrue(all(i["museum_registration"] == "1906,0512.163"
                            and i["other_records"] == ["P204857"] for i in issues))
        self.assertEqual(next(i["field"] for i in issues if i["provider"] == "factgrid"), "factgrid_alias")
        self.assertEqual(rows["P381233"]["issues"][0]["provider"], "bdtns")

    def test_archived_pointers_can_repeat_a_wrong_registration(self):
        links = {r["source_id"]:r for r in museum_links(ROOT / "evidence")}
        for pid, target in (("P203745", "P380657"), ("P204857", "P380656")):
            row = links[pid]
            self.assertEqual(row["identifiers"][0]["value"], target)
            self.assertEqual(row["status"], "candidate")
            self.assertIn("inventory differs", row["issues"][0]["detail"])
            self.assertNotIn("relations", row)
            self.assertNotIn("object", row)

    @classmethod
    def setUpClass(cls):
        cls.data = observations(ROOT / "evidence")
        cls.rows = {row["source_id"]: row for row in review(cls.data)}

    def test_scoped_marks_and_distinct_keys(self):
        expected = {
            "P109949": 3, "P115793": 3, "P123058": 1, "P123085": 1,
            "P135746": 3, "P207832": 1, "P286094": 3, "P316705": 4,
            "P203410": 3, "P368705": 1, "P374249": 2, "P375009": 7,
        }
        self.assertEqual({p: len(row["issues"]) for p, row in self.rows.items()}, expected)
        for pid, row in self.rows.items():
            self.assertEqual((row["source"], row["scope"], row["status"]),
                             ("inventory_review", "cross_check", "asserted"))
            seen = set()
            for item in row["issues"]:
                if item["kind"] == "disputed_mark":
                    provider, field, value = item["provider"], item["field"], item["value"]
                    self.assertTrue(any(x.get("object", {}).get(field) == value
                                        for x in self.data[pid, provider]))
                    key = (provider, field, normalize(value))
                else:
                    self.assertEqual(item["kind"], "disputed_identifier")
                    key = (item["scheme"], item["value"])
                self.assertNotIn(key, seen)
                seen.add(key)

    def test_disputed_mark_does_not_remove_the_documentary_key(self):
        for pid, val, providers in (("P203410", "1895-11-11, 0004", {"cdli", "oracc", "history"}),
                                    ("P374249", "1901,0610.332.a", {"ebl", "ebl_search"})):
            self.assertEqual({(i["provider"], i["field"], i["value"]) for i in self.rows[pid]["issues"]},
                             {(p, "accession_no", val) for p in providers})
        self.assertEqual({i["value"] for i in self.rows["P368705"]["issues"]}, {"LB.2779"})
        issues = self.rows["P375009"]["issues"]
        self.assertTrue(all("Nisaba 18 no. 180" in i["detail"] for i in issues))
        self.assertFalse(any(i["value"] in ("066562", "067050", "BM.94745") for i in issues))
        self.assertEqual({i["value"] for i in self.rows["P316705"]["issues"]},
                         {"BM 015428", "1896,0410.154", "038937"})

    def test_changed_evidence_does_not_replay_stale_warnings(self):
        data = dict(self.data)
        data.pop(("P123085", "bdtns"))
        data.pop(("P109950", "american_isac"))
        data.pop(("P207833", "bm"))
        data.pop(("P203410", "british"))
        data.pop(("P374249", "bm"))
        data.pop(("P115794", "yale"))
        data.pop(("P543413", "cdli"))
        remaining = {row["source_id"] for row in review(data)}
        self.assertEqual(remaining, {"P135746", "P286094", "P316705", "P375009"})

    def test_leiden_description_depends_on_both_sources(self):
        pid = "P368705"
        self.assertIn("damage", self.rows[pid]["issues"][0]["detail"])
        self.assertEqual(self.rows[pid]["issues"][0]["description_key"], "LB.2779")
        self.assertTrue(self.rows[pid]["issues"][0]["description_date"])
        for key in (("P543413", "cdli"), (pid, "ebl")):
            data = dict(self.data)
            data[key] = [dict(r, details={}) for r in data[key]]
            issue, = next(r for r in review(data) if r["source_id"] == pid)["issues"]
            self.assertEqual(issue["value"], "LB.2779")
            self.assertNotIn("damage", issue["detail"])
            self.assertNotIn("description_key", issue)
            self.assertNotIn("description_date", issue)

    def test_registration_alone_does_not_dispute_a_description(self):
        pid = "P374249"
        self.assertTrue(all(i["description_key"] == "BM.94153" for i in self.rows[pid]["issues"]))
        data = dict(self.data)
        data[pid, "ebl"] = [dict(r, details={}) for r in data[pid, "ebl"]]
        issues = next(r for r in review(data) if r["source_id"] == pid)["issues"]
        self.assertEqual({i["provider"] for i in issues}, {"ebl", "ebl_search"})
        self.assertFalse(any("description_key" in i for i in issues))
        self.assertNotIn("description_key", self.rows["P207832"]["issues"][0])


if __name__ == "__main__":
    unittest.main()
