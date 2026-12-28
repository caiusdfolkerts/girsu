from copy import deepcopy
from unittest import TestCase

from maintenance import dated_issue
from maintenance.author import RecordBuilder


class DatedIssueTest(TestCase):
    def setUp(self):
        self.raw = b"&P999999 = Example\n1. zi-ga u4 1(u) 6(disz)-kam\n2. iti GAN2-masz\n3. mu x\n"
        b = RecordBuilder("P999999", self.raw)
        line, mark = b.anchor(2, 0, 4), b.anchor(2, 0, 1)
        self.r = r = b.record
        self.date = dict(id="date", kind="calendar", day=16, month_name="GAN2-masz", year_formula=None,
                         evidence=[line, b.anchor(3, 0, 2), b.anchor(4, 0, 2)])
        r["document"]["dates"].append(self.date)
        self.issue = dict(id="caption", part_id="tablet", kind="group", evidence=[line],
                          action=dict(id="act", type="issue", state="source_asserts_completed", evidence=[mark]))
        self.posting = dict(id="posting", part_id="tablet", measurements=[dict(id="amount")],
                            dates=[dict(id="link", role="document_date", ref="date", evidence=[line])])
        r["entries"].extend([self.issue, self.posting])
        r["relations"].append(dict(id="scope", subject_id="caption", scope_refs=["posting"],
                                   evidence=[mark], native_label="zi-ga"))
        b.qualify([dict(record_id="date", field="/year_formula")], "ambiguous", ["meaning"],
                  "Queried year.", self.date["evidence"], null_reason="unresolved")
        self.plan = [dict(entry="caption", scope="scope", date="date", line=2, postings=1,
                          reason="Day on the same caption.")]

    def test_leave_year_and_measurements_alone(self):
        old = deepcopy(self.r)
        dated_issue.repair(self.r, self.plan, self.raw)
        with self.assertRaises(ValueError):
            dated_issue.repair(self.r, self.plan, self.raw)
        link, = self.issue.pop("dates")
        self.assertEqual(link["role"], "document_date")
        self.assertEqual(link["ref"], "date")
        self.assertEqual(self.r, old)

    def test_held_day(self):
        self.r["qualifications"][0]["targets"][0]["field"] = "/day"
        with self.assertRaises(ValueError):
            dated_issue.repair(self.r, self.plan, self.raw)

    def test_missing_posting_link(self):
        del self.posting["dates"]
        with self.assertRaises(ValueError):
            dated_issue.repair(self.r, self.plan, self.raw)
