"""Use the cited tablet and the actual chapter text to settle conflicting references."""
from unittest import TestCase
from unittest.mock import patch

from enrichment.acquire.bdtns_verified import tablet_checks, verify_numbered_work
from enrichment.acquire.reviewed import hanel
from enrichment.catalogue import reference_matches
from enrichment.common import ROOT, read


class TabletReferences(TestCase):
    @classmethod
    def setUpClass(cls):
        wanted = set(tablet_checks()) | {"P117890", "P114614", "P109048", "P143194"}
        cls.rows = {r["source_id"]: r for r in read(ROOT / "evidence/bdtns.jsonl.gz")
                    if r["source_id"] in wanted}

    @staticmethod
    def before(row, key):
        pub, = (p for p in row["publications"] if p.get("key") == key)
        if pub["key_status"] == "candidate":
            return pub
        original = dict(pub, key_status="candidate", key_issues=pub["key_evidence"]["source_differences"])
        original.pop("key_evidence")
        return original

    def test_exact_published_locator_and_cdli_link(self):
        for pid, key, link in (("P111747", "B006556", 276478510), ("P114606", "B001202", 276978943),
                               ("P116762", "B001019", 276481066), ("P320487", "B005673", 275164471)):
            row = self.rows[pid]
            pub = self.before(row, "bdtns:" + key)
            checked = verify_numbered_work(pid, pub, row)
            self.assertEqual(checked["key_status"], "asserted")
            self.assertEqual(checked["key_evidence"]["link_id"], link)
            self.assertEqual(checked["key_evidence"]["source_differences"], pub["key_issues"])
            for field in ("year", "authors", "designation", "reference", "citation"):
                self.assertEqual(checked[field], pub[field])
                altered = dict(pub, **{field: pub[field] + "?"})
                self.assertIs(verify_numbered_work(pid, altered, row), altered)
            for changed in (dict(row, source_id="P111112"), dict(row, status="candidate"),
                            dict(row, identifiers=[]), dict(row, object={})):
                self.assertIs(verify_numbered_work(pid, pub, changed), pub)
            with patch("enrichment.acquire.bdtns_verified.cdli_entries", return_value={}):
                self.assertIs(verify_numbered_work(pid, pub, row), pub)

    def test_textile_figure_needs_the_waetzoldt_number(self):
        row = self.rows["P111747"]
        pub = self.before(row, "bdtns:B006556")
        result = verify_numbered_work("P111747", pub, row)
        self.assertEqual((result["year"], result["key_year"]), ("1921", "2013"))
        self.assertEqual(result["key_evidence"]["cdli_reference"], "32")
        self.assertIs(verify_numbered_work("P111747", pub, dict(row, publications=[pub])), pub)

    def test_a_journal_or_an_incompatible_locator_is_insufficient(self):
        for pid, key in (("P117890", "B006582"), ("P114614", "B000844"),
                         ("P109048", "B000333"), ("P143194", "B000662")):
            row = self.rows[pid]
            pub = self.before(row, "bdtns:" + key)
            self.assertIs(verify_numbered_work(pid, pub, row), pub)

    def test_hanel_text_numbers_are_not_line_numbers(self):
        rows = {r["source_id"]: r for r in hanel(ROOT / "evidence")}
        pages = {}
        for pid, row in rows.items():
            pages[pid] = {n for n in (20, 201, 202, 203, 204, 207, 220)
                          for item in row.get("publications", ())
                          if reference_matches(item["reference"], f"p. {n}", item["designation"],
                                               key=item["key"], source="reviewed", role="study")}
        self.assertEqual(pages, {"P110818": {201, 202, 204}, "P111314": {201, 202, 204},
                                 "P111342": {207}, "P111540": set()})
        self.assertEqual(rows["P110818"]["publications"][1]["reference"], "p. 202 n. 73")
        self.assertIn("lines of NG 203", rows["P111540"]["issues"][0]["detail"])
        self.assertEqual(rows["P111342"]["details"]["nsgu_number"], 28)
        bad = dict(status="confirmed", details=dict(number=28, ng2_link=dict(source_id="P110818", link_id=1)))
        with patch("enrichment.acquire.reviewed.selected", return_value={"P111342": bad}):
            self.assertFalse(list(hanel(ROOT / "evidence")))
