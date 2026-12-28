import unittest
from copy import deepcopy

from maintenance import giri_scope
from maintenance.author import RecordBuilder


class GiriScopeTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P999998 = witness\n1. 1(disz) a\n2. 1(disz) b\n3. giri3 ur-mes\n"
        self.record = RecordBuilder("P999998", self.raw).record
        d = self.record["document"]
        d["parts"].append(dict(id="p", kind="tablet", line_ranges=[dict(start=1, end=5)]))
        for key, line, start, end in (("first", 2, 0, 2), ("second", 3, 0, 2),
                                      ("clause", 4, 0, 2), ("name", 4, 1, 2)):
            d["evidence"].append(dict(id=key, spans=[dict(line=line, token_start=start, token_end=end)]))
        self.record["mentions"] = [dict(id="m1", kind="person", literal="ur-mes", search_form="ur-mes",
                                        part_id="p", evidence=["name"])]
        self.record["entries"] = [
            dict(id=host, part_id="p", kind="detail", evidence=[anchor],
                 participants=[dict(id=link, role="intermediary", ref="m1", evidence=["clause"])])
            for host, anchor, link in (("e1", "first", "l1"), ("e2", "second", "l2"))]
        self.plan = [dict(person="m1", literal="ur-mes", name=["name"], hosts=["e1", "e2"],
                          links=["l1", "l2"], citations=[["clause"], ["clause"]],
                          clauses={"2": "1(disz) a", "3": "1(disz) b", "4": "giri3 ur-mes"},
                          refs=["first", "second", "clause", "name"],
                          basis="The closing attribution follows the two adjacent postings.")]

    def apply(self):
        return giri_scope.repair(self.record, self.plan, self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_existing_links_only(self):
        before = deepcopy(self.record)
        self.apply()
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(self.record["mentions"], before["mentions"])
        self.assertEqual(self.record["relations"], before["relations"])
        claim, = self.record["qualifications"]
        self.assertEqual(claim["targets"], [dict(record_id=k, field="/role") for k in ("l1", "l2")])
        self.assertEqual(self.record["reasoning"][0]["evidence_refs"], self.plan[0]["refs"])
        self.rejected()

    def test_reject_changed_scope_or_prior_qualification(self):
        self.record["entries"][1]["part_id"] = "envelope"
        self.rejected()
        self.record["entries"][1]["part_id"] = "p"
        self.record["qualifications"] = [dict(id="q", support="ambiguous",
                                             targets=[dict(record_id="l2", field="/role")])]
        self.rejected()

    def test_reject_missing_closing_evidence(self):
        self.plan[0]["refs"].remove("clause")
        self.rejected()
        self.plan[0]["refs"].append("clause")
        self.plan[0]["clauses"]["3"] = "1(disz) a"
        self.rejected()

    def test_reject_new_or_moved_participant(self):
        self.record["entries"][1]["participants"][0]["role"] = "recipient"
        self.rejected()
        self.record["entries"][1]["participants"][0]["role"] = "intermediary"
        self.record["entries"][1]["participants"][0]["evidence"] = ["second"]
        self.rejected()
