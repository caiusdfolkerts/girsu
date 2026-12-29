"""Reconcile publication years with the dated authorities in the offline evidence."""
import json
import sqlite3
import unittest

from enrichment.acquire import europe_rouen
from enrichment.common import ROOT, read
from enrichment.display import authority
from enrichment.work_catalogue import WorkCatalogue, author_labels


class PublicationDates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db = cls.db = sqlite3.connect(":memory:")
        cls.addClassCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript((ROOT / "schema.sql").read_text())
        for dataset in ("cdli_works", "cdli_bibliography", "afo_articles", "bdtns_works", "bibliography"):
            for row in read(ROOT / f"evidence/{dataset}.jsonl.gz"):
                db.execute("INSERT OR IGNORE INTO work VALUES (?)", (row["key"],))
                db.execute("INSERT INTO work_record VALUES (?,?,?,?,?,?)",
                           (row["key"], dataset, row["source"], row.get("scope", "work"),
                            row["status"], json.dumps(row)))
        for dataset in ("work_links", "cdli_matches"):
            for row in read(ROOT / f"evidence/{dataset}.jsonl.gz"):
                if row["relation"].startswith("same_work"):
                    db.executemany("INSERT OR IGNORE INTO work VALUES (?)", [(row["key"],), (row["target"],)])
                    db.execute("INSERT INTO work_link VALUES (:key,:target,:relation,:status,:method,:basis)", row)
        cls.works = WorkCatalogue(db)

    @staticmethod
    def labels(work):
        return ({s["value"] for s in work.get("labels", ()) if s["field"] == "author_year"}
                | {s for s, status in author_labels(work) if status == "asserted"})

    def test_bad_catalogue_year_stays_at_source(self):
        for key, name, old, year in (("cdli:1642579", "Heimpel", "1977", "1987"),
                                     ("cdli:1775775", "Yıldız", "1986", "1987"),
                                     ("cdli:1506662", "Gütschow", "2018", "2012"),
                                     ("cdli:1790544", "Steinkeller", "2006", "2013")):
            w = self.works.record(key)
            self.assertEqual(w["year"], year)
            self.assertIn(f"{name} {year}", self.labels(w))
            self.assertNotIn(f"{name} {old}", self.labels(w))
            self.assertTrue(any(s.get("year_role") == "catalogue_error" and s["year"] == old
                                and s["status"] == "confirmed" for s in w["sources"]))
        self.assertEqual(self.works.record("cdli:1506662")["designation"], "Gütschow 2012")
        for key, year in (("cdli:1775775", "1988"), ("cdli:24972", "1989")):
            self.assertEqual(self.works.record(key)["date_basis"]["release_year"], year)

    def test_candidate_cannot_override_the_catalogue(self):
        self.db.execute("SAVEPOINT candidate")
        try:
            self.db.execute("UPDATE work_record SET status='candidate' WHERE key='cdli:1642579' AND dataset='afo_articles'")
            w = self.works.record("cdli:1642579")
            self.assertEqual(w["year"], "1977")
            self.assertNotIn("Heimpel 1987", self.labels(w))
        finally:
            self.db.execute("ROLLBACK TO candidate")
            self.db.execute("RELEASE candidate")

    def test_jcs_issue_and_volume(self):
        for key, issue, pages in (("cdli:19336", "3", "68-75"), ("cdli:19340", "4", "95-115")):
            w = self.works.record(key)
            self.assertEqual((w["year"], w["issue"], w["pages"]), ("1971", issue, pages))
            self.assertEqual(w["date_basis"]["volume_year"], "1970–71")
            self.assertEqual(self.labels(w), {"Owen 1970", "Owen 1971", "Young 1970", "Young 1971"})
        self.assertIn("plates 1–25", self.works.record("cdli:110387")["date_basis"]["detail"])

    def test_printed_volume_title_and_variants(self):
        book = self.works.record("cdli:110576")
        self.assertIn("messaggeri", book["title"])
        self.assertTrue(any("messageri" in s.get("title", "") for s in book["sources"]))
        for key in ("cdli:31756", "cdli:31750", "cdli:1597758"):
            work = self.works.record(key)
            self.assertIn("Mededelingen uit het", authority(work))
            self.assertNotIn(" nit het ", authority(work))
            self.assertIn(" nit het ", work["citation"])
        gomi = authority(self.works.record("cdli:1652451"))
        self.assertIn("139-140", gomi)
        self.assertIn("OrSP collations", gomi)
        paper = self.works.record("cdli:1644419")
        self.assertIn("John Nicholas Reid", authority(paper))
        self.assertIn("3/2 (2016) 81-115", authority(paper))
        self.assertIn("2017", paper["citation"])
        self.assertIn("1986", authority(self.works.record("cdli:1775775")))
        self.assertIn("Yıldız", authority(self.works.record("cdli:1775775")))

    def test_separate_print_and_electronic_dates(self):
        for key, printed, role, later in (
                ("cdli:207178", "2011", "digital", "2025"), ("cdli:1652640", "2012", "digital", "2025"),
                ("cdli:1644419", "2016", "online", "2018"), ("bdtns:B006717", "2017", "online", "2018"),
                ("bdtns:B006348", "2003", "online", "2018"), ("bdtns:B006863", "2011", "online", "2012"),
                ("cdli:9225", "1994", "repository", "2010"), ("cdli:1597583", "1994", "repository", "2023"),
                ("cdli:1648546", "1992", "repository", "2024"), ("bdtns:B001142", "2006", "repository", "2024"),
                ("bdtns:B007488", "1996", "repository", "2010"), ("bdtns:B007576", "2015", "repository", "2024")):
            w = self.works.record(key)
            self.assertEqual(w["year"], printed, key)
            self.assertEqual(w["date_basis"][role + "_year"], later, key)
            if role == "repository":
                self.assertFalse(any(label.endswith(later) for label in self.labels(w)))
        self.assertIn("Reid 2018", self.labels(self.works.record("cdli:1644419")))
        self.assertIn("Pomponio 2025", self.labels(self.works.record("cdli:1652640")))
        self.assertIn("Neumann 2025", self.labels(self.works.record("cdli:207178")))

    def test_andersson_imprint_and_stable_identifier(self):
        rows = list(read(ROOT / "evidence/europe_rouen.jsonl.gz"))
        hg = [r for r in rows if r["details"].get("siglum") == "HG"]
        self.assertEqual(len(hg), 3)
        for r in hg:
            self.assertEqual(r, europe_rouen.record(int(r["source_id"][1:])))
            p, = r["publications"]
            self.assertEqual((p["year"], p["key"]), ("2012", "andersson:2013:kingship"))
            self.assertTrue(r["details"]["imprint_source"].endswith("#page=4"))
            self.assertTrue(p["url"].endswith("#page=37"))
