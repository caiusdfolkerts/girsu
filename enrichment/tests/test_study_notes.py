"""Editorial observations belong to the cited passage and version."""
from collections import Counter
import unittest

from enrichment.citations import study_fields
from enrichment.common import ROOT, read
from enrichment.display import publication, study_note
from enrichment.publications import extra_citations


def evidence(name):
    return read(ROOT / "evidence" / (name + ".jsonl.gz"))


def occurrences(name):
    for record in evidence(name):
        for i, p in enumerate(record.get("publications", ())):
            row = dict(evidence_id=record["source_id"], source=name, position=i,
                       type=p.get("type"), reference=p.get("reference"),
                       work_key=p.get("key"), designation=p.get("designation"), data=p)
            yield record, row, study_fields(row, record)


class StudyNotes(unittest.TestCase):
    def test_pottorf_row_and_credit(self):
        counts = Counter()
        for r, row, fields in occurrences("zenodo"):
            counts[row["type"], fields["version_role"]] += 1
            self.assertEqual(row["data"]["csv_row"], fields["source_row"]["row"])
            self.assertEqual(fields["rights"], "CC BY 4.0")
            self.assertEqual(fields["credit"], "Andrew Pottorf")
            if r["source_id"] == "P100902" and row["reference"] == "obv. i 6":
                text = publication(dict(row, **fields, csv_row=row["data"]["csv_row"],
                                        status="asserted", citation_class="reference"))
                self.assertIn("CSV row ", text)
                self.assertEqual("Andrew Pottorf" in text, fields["version_role"] == "selected")
        self.assertEqual(counts["edit", "selected"], 180)
        self.assertEqual(counts["collation", "selected"], 152)

    def test_wrong_version_rejected(self):
        r, row, _ = next(occurrences("zenodo"))
        row["data"] = dict(row["data"], csv_row=0)
        with self.assertRaisesRegex(ValueError, "CSV citation mismatch"):
            study_fields(row, r)

    def test_errata_preserve_line_and_register(self):
        errata = [(r["source_id"], v) for r in evidence("american_nies")
                  for v in extra_citations(r) if v["type"] == "correction"]
        self.assertEqual(len(set(p for p, _ in errata)), 43)
        self.assertEqual(Counter(x["section"] for _, x in errata),
                         {"Translations": 39, "Catalogue": 2, "Corrections in the Texts": 12})
        lines = {p: v for p, v in errata if v.get("lines_discussed")}
        self.assertEqual(lines["P136173"]["lines_discussed"], "10, 32, 64")
        self.assertIn("No. 41, p. 194", lines["P136172"]["reference"])
        self.assertIn("/page/n205/", lines["P136172"]["url"])

    def test_negative_collation_and_cast(self):
        checks = {}
        for r, row, f in occurrences("edition_nsgu"):
            if row["position"] != 0:
                self.assertFalse(f)
            elif "collation" in r["details"]:
                checks[r["source_id"]] = f
        self.assertEqual(len(checks), 6)
        self.assertEqual({p for p, f in checks.items() if f.get("additional_roles")},
                         {"P111343", "P128389"})
        self.assertIn("plaster cast", str(checks["P128389"]["study_notes"]))
        self.assertIn("not collated", str(checks["P111218"]["study_notes"]))

    def test_article_author_and_collator(self):
        credits = [study_note(note) for _, _, fields in occurrences("relations_jagersma")
                   for note in fields.get("study_notes", ())]
        self.assertEqual(credits, ["col. 294 n. 17 · collated by Mark Geller"] * 3)

    def test_review_locators_stay_on_the_review(self):
        notes = []
        for _, row, f in occurrences("istanbul_reviews"):
            self.assertEqual(bool(f), row["type"] == "review")
            notes.extend(f.get("study_notes", ()))
        self.assertEqual(len(notes), 101)
        note = next(v for v in notes if v.get("parallel_in_review") == "RT 18 66b")
        self.assertIn("parallel RT 18 66b", study_note(note))
        self.assertIn("#page=7", study_note(note))
        self.assertIn("p. 138", study_note(note))

    def test_study_topical_heading_cannot_spread_to_other_sources(self):
        for _, row, f in occurrences("relations_groups"):
            self.assertEqual("study_subject" in f, row["position"] == 0)
