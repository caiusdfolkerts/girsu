"""A work, one of its contributions and a page on one tablet are distinct."""
from unittest import TestCase

from enrichment.acquire.bdtns_matches import EVIDENCE, agrees, match
from enrichment.acquire.bdtns_verified import DOI, verify_numbered_work
from enrichment.common import read


class ReviewedWorks(TestCase):
    @classmethod
    def setUpClass(cls):
        wanted = {"P201513", "P102547", "P102666", "P111790", "P211373", "P375914",
                  "P110724", "P339442"}
        cls.rows = {r["source_id"]: r for r in read(EVIDENCE / "bdtns.jsonl.gz")
                    if r["source_id"] in wanted}

    @staticmethod
    def by_key(row, key):
        selected, = (p for p in row["publications"] if p.get("key") == key)
        return selected

    def test_part_requires_a_matching_item_on_the_same_tablet(self):
        row = self.rows["P201513"]
        pub = self.by_key(row, "cdli:53470")
        self.assertEqual((pub["key_scope"], pub["reference"]), ("part", "53"))
        self.assertEqual(pub["container"]["key"], "bdtns:B000903")
        # Reconstruct the short reference before the review, with the
        # discrepancy recorded on the source's volume-level identification.
        original = {k: v for k, v in pub.items() if k not in (
            "container", "key_scope", "key_evidence", "title")}
        original.update(pub["container"], key_issues=pub["key_evidence"]["source_differences"])
        self.assertEqual(match(row, original), pub)
        for change in (dict(reference="52"), dict(reference="53a"), dict(year="2004"),
                       dict(key_issues=[]), dict(citation=original["citation"] + " ?")):
            other = dict(original, **change)
            self.assertIs(match(row, other), other)
        for change in (dict(identifiers=[]), dict(status="candidate"), dict(source_id="P211373")):
            self.assertIs(match(dict(row, **change), original), original)

    def test_complete_page_list_and_text_number(self):
        pages = self.by_key(self.rows["P211373"], "bdtns:B000397")
        self.assertEqual(pages["key_status"], "asserted")
        self.assertEqual(self.by_key(self.rows["P102547"], pages["key"])["key_status"], "candidate")
        cdli = dict(reference=pages["key_evidence"]["cdli_reference"])
        self.assertTrue(agrees(dict(match="pages"), "p. 36, 341", cdli, None))
        self.assertFalse(agrees(dict(match="pages"), "p. 36", cdli, None))
        pub = self.by_key(self.rows["P102666"], "bdtns:B005762")
        numbered = dict(match="numbered", work=pub["key"])
        cdli = dict(reference=pub["key_evidence"]["cdli_reference"])
        self.assertTrue(agrees(numbered, "p. 16 no. 3", cdli, None))
        self.assertFalse(agrees(numbered, "p. 20 no. 3", cdli, None))
        self.assertFalse(agrees(numbered, "p. 16 no. 33", cdli, None))

    def test_a_redirect_has_to_reach_the_same_inventory(self):
        pub = self.by_key(self.rows["P111790"], "bdtns:B000737")
        self.assertEqual(pub["key_evidence"]["redirected_p_ids"], {"P128253": "P111790"})
        self.assertEqual(pub["reference"], "148")

    def test_appendix_number_does_not_reuse_the_paragraph_sequence(self):
        row = self.rows["P375914"]
        pub = self.by_key(row, "bdtns:B007499")
        self.assertEqual((pub["key_status"], pub["doi"], pub["year"], pub["key_year"]),
                         ("confirmed", DOI, "2025", "2026"))
        self.assertEqual(pub["key_evidence"]["appendix"]["pages"], "312–313")
        before = dict(pub, key_status="candidate", key_issues=["year differs from bibliography"])
        self.assertEqual(verify_numbered_work("P375914", before, row)["key_status"], "confirmed")
        self.assertIs(verify_numbered_work("P375914", before, dict(row, identifiers=[])), before)
        self.assertIs(verify_numbered_work("P339442", before, row), before)
        # A separate paragraph and a note both give the exact BPOA number.
        matched = self.by_key(self.rows["P339442"], pub["key"])
        self.assertEqual((matched["key_status"], matched["year"], matched["key_year"]),
                         ("confirmed", "2025", "2026"))
        self.assertEqual(matched["key_evidence"]["paragraphs"][0]["cited_as"], "BPOA 1, 786")

    def test_remark_with_a_volume_witness_has_no_page_attestation(self):
        row = next(r for r in read(EVIDENCE / "bdtns_remarks.jsonl.gz") if r["source_id"] == "P110724")
        itt = self.by_key(row, "bdtns:B000050")
        self.assertEqual(itt["key_evidence"]["scope"], "work")
        self.assertEqual(itt["key_evidence"]["direct_designation"], "ITT 2 00854")
        self.assertEqual(self.by_key(row, "bdtns:B000976")["key_status"], "candidate")
