from copy import deepcopy
from unittest import TestCase

from maintenance import contract_dates
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ContractDatesTest(TestCase):
    def setUp(self):
        self.raw = (b"&P999999 = Test\n1. 1(asz) sze gur\n2. szu ba-ti\n"
                    b"3. ba-mu gi-ne2-dam\n4. iti amar-a-a-si\n@seal 1\n1. du-du\n")
        b = RecordBuilder("P999999", self.raw)
        b.add("parts", dict(id="tablet", kind="tablet", parent_id=None,
                            line_ranges=[dict(start=2, end=8)]))
        b.add("parts", dict(id="seal", kind="seal", parent_id="tablet",
                            line_ranges=[dict(start=6, end=8)]))
        goods, receipt, confirmation, close = [b.anchor(j, 0, c) for j, c in
                                              [(2, 3), (3, 2), (4, 2), (5, 2)]]
        seal = b.anchor(7, 0, 1)
        b.add("dates", dict(id="month", kind="calendar", month_name="amar-a-a-si", evidence=[close]))
        b.add("dates", dict(id="deadline", kind="relative", evidence=[confirmation],
                            relation="after", base_ref="sale"))
        b.add("entries", dict(id="sale", kind="detail", part_id="tablet", evidence=[goods, receipt],
              measurements=[dict(id="amount", function="amount")],
              action=dict(id="take", type="receipt", state="source_asserts_completed", evidence=[receipt]),
              dates=[dict(id="calendar", role="document_date", ref="month", evidence=[close])]))
        b.add("entries", dict(id="future", kind="detail", part_id="tablet", evidence=[confirmation],
              action=dict(id="confirm", type="other", state="intended",
                          native_label="gi-ne2-dam", evidence=[confirmation])))
        b.add("relations", dict(id="scope", type="unclassified", subject_id="future",
                                scope_refs=["sale"], evidence=[confirmation]))
        q = b.qualify([dict(record_id="future", field="/action/state"),
                       dict(record_id="sale", field="/kind")], "well_supported", ["meaning"],
                      "The confirmation is prospective.", [goods, receipt, confirmation, close])
        self.step = dict(statement="future", hosts=["sale"], mode="confirmation", bridge=None,
                         premise=q, date="month", marks=[close], action=["other", "intended"],
                         lines=[[4, ["ba-mu", "gi-ne2-dam"]], [5, ["iti", "amar-a-a-si"]]],
                         reason="The month dates this document. Confirmation remains intended.")
        self.r = b.record
        self.x = local_index(self.r)
        self.seal = seal

    def apply(self):
        self.step["pin"] = contract_dates.binding(self.r, self.step)
        return contract_dates.repair(self.r, [self.step], self.raw)

    def test_calendar_before_seal(self):
        old = deepcopy(self.r)
        result, = self.apply()
        self.assertEqual(self.x["future"]["dates"], [
            dict(id=result["id"], role="document_date", ref="month", evidence=self.step["marks"])])
        self.assertEqual(self.x["confirm"]["state"], "intended")
        self.assertEqual(self.r["entries"][0], old["entries"][0])
        self.assertEqual(self.r["document"], old["document"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_deadline_and_document_distinct(self):
        self.step.update(mode="scope", bridge="scope")
        due = dict(id="due", role="due_date", ref="deadline", evidence=self.x["future"]["evidence"])
        self.x["future"]["dates"] = [deepcopy(due)]
        self.apply()
        self.assertEqual(self.x["future"]["dates"][0], due)
        self.assertEqual(self.x["future"]["dates"][1]["role"], "document_date")

    def test_wrong_scope(self):
        self.step.update(mode="scope", bridge="scope")
        self.x["scope"]["scope_refs"] = ["future"]
        with self.assertRaises(ValueError):
            self.apply()

    def test_internal_calendar(self):
        self.r["document"]["parts"].pop()
        with self.assertRaises(ValueError):
            self.apply()

    def test_different_dated_part(self):
        self.x["sale"]["part_id"] = "seal"
        with self.assertRaises(ValueError):
            self.apply()

    def test_already_linked(self):
        self.x["future"]["dates"] = [dict(id="same", ref="month", role="reference_date")]
        with self.assertRaises(ValueError):
            self.apply()

    def test_joint_assessment_required(self):
        self.r["reasoning"][0]["evidence_refs"] = self.x["future"]["evidence"]
        with self.assertRaises(ValueError):
            self.apply()

    def test_disputed_context(self):
        self.r["qualifications"][0]["support"] = "ambiguous"
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, before)

    def test_cannot_use_seal_evidence_for_date(self):
        self.step["marks"].append(self.seal)
        with self.assertRaises(ValueError):
            self.apply()

    def test_does_not_replace_an_internal_calendar(self):
        self.x["calendar"]["role"] = "entry_date"
        with self.assertRaises(ValueError):
            self.apply()
