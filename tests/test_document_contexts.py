import unittest
from copy import deepcopy

from maintenance import document_contexts
from maintenance.author import RecordBuilder


class DocumentContextTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P999998 = witness\n1. 1(disz) a\n2. uri5{ki}-sze3 du-ni\n3. iti sze-sag11-ku5#\n"
        self.record = RecordBuilder("P999998", self.raw).record
        d = self.record["document"]
        d["parts"].append(dict(id="p", kind="tablet", line_ranges=[dict(start=1, end=5)]))
        for i, key in enumerate(("goods", "clause", "month"), 2):
            d["evidence"].append(dict(id=key, spans=[dict(line=i, token_start=0, token_end=2)]))
        d["dates"].append(dict(id="d", kind="calendar", month_name="sze-sag11-ku5#",
                               evidence=["month"]))
        self.host = dict(id="posting", part_id="p", kind="detail", evidence=["goods", "clause"],
                         dates=[dict(id="dated", role="document_date", ref="d", evidence=["month"])],
                         participants=[dict(id="person", ref="m1")], places=[dict(id="to", ref="m2")],
                         measurements=[dict(id="m", evidence=["goods"])])
        self.child = dict(id="journey", part_id="p", kind="group", evidence=["clause"],
                          action=dict(id="move", type="other", state="intended", evidence=["clause"]),
                          participants=[dict(id="name", ref="m1")], places=[dict(id="there", ref="m2")])
        self.record["entries"] = [self.host, self.child]
        self.plan = [dict(entry="journey", ref="d", via="joint", host="posting", path="posting",
                          date_link="dated", clause=[3], closing=[4])]

    def apply(self):
        return document_contexts.repair(self.record, self.plan, self.raw)

    def rejected(self):
        expected = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, expected)

    def test_exact_common_clause_and_distinct_event(self):
        before = deepcopy(self.child)
        self.record["qualifications"].append(dict(id="q", support="ambiguous", impact=["meaning"],
                                                  targets=[dict(record_id="d", field="/month_name")]))
        result, = self.apply()
        self.assertEqual(self.child["dates"], [
            dict(id=result["link"], role="document_date", ref="d", evidence=["month"])])
        self.assertEqual(self.record["document"]["important_uncertainty"], ["q"])
        self.assertEqual(self.record["document"]["dates"][0]["month_name"], "sze-sag11-ku5#")
        self.rejected()
        self.child.pop("dates")
        self.assertEqual(before, self.child)

    def test_no_proximity_no_shared_person_alone(self):
        self.host["evidence"].remove("clause")
        self.rejected()
        self.host["evidence"].append("clause")
        self.host["places"][0]["ref"] = "elsewhere"
        self.rejected()

    def test_no_transfer_from_other_role_or_witness(self):
        self.host["dates"][0]["role"] = "entry_date"
        self.rejected()
        self.host["dates"][0]["role"] = "document_date"
        self.child["part_id"] = "envelope"
        self.rejected()

    def test_reject_held_target_or_competing_date(self):
        self.record["qualifications"] = [dict(id="q", support="ambiguous",
                                             targets=[dict(record_id="journey", field="/dates")])]
        self.rejected()
        self.record["qualifications"] = []
        self.record["document"]["dates"].append(dict(id="prior", kind="calendar", evidence=["clause"]))
        self.rejected()

    def test_no_scope_inference_through_held_relation(self):
        self.host["evidence"].remove("clause")
        self.record["relations"] = [dict(id="r", subject_id="journey", scope_refs=["posting"],
                                         native_label="uri5{ki}-sze3 du-ni", evidence=["clause"])]
        self.plan[0].update(via="scope", path="r")
        self.record["qualifications"] = [dict(id="q", support="unresolved",
                                             targets=[dict(record_id="r", field="/scope_refs")])]
        self.rejected()
        self.record["qualifications"] = []
        self.apply()

    def test_rate_population_must_survive(self):
        self.host["measurements"][0].update(function="rate", adopted=None)
        self.plan[0].update(via="population", path="m")
        self.rejected()
        self.host["measurements"][0]["adopted"] = {"population_ref": "journey"}
        self.apply()

    def test_direct_measured_subject_or_explicit_members(self):
        self.child["places"] = []
        self.child["group_members"] = ["m1"]
        self.plan[0].update(via="member")
        self.assertEqual(list(document_contexts.contexts(self.record, self.raw)), self.plan)
        self.host["measurements"][0]["subject_ref"] = "journey"
        self.plan[0].update(via="subject", path="m")
        self.apply()

    def test_duplicate_predicate_and_duplicate_decision(self):
        self.host["action"] = dict(id="a", type="issue", evidence=["clause"])
        self.child["action"]["type"] = "issue"
        self.rejected()
        self.host.pop("action")
        self.plan *= 2
        self.rejected()

    def test_wrong_original_and_bad_pin(self):
        self.plan[0]["clause"] = [2]
        self.rejected()
        self.plan[0]["clause"] = [3]
        self.raw += b"4. extra\n"
        self.rejected()
