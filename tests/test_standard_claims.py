from copy import deepcopy
from unittest import TestCase

from maintenance import standard_claims
from maintenance.author import RecordBuilder


class StandardClaimTests(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. 1(asz) sze gur lugal\n2. [...] 1(asz) gur\n"
        b = RecordBuilder("P999998", self.text)
        self.record = b.record
        self.ev = b.anchor(2, 2, 4)
        self.value = dict(native_term="gur lugal", code="unclassified")
        self.amount = dict(id="measure", function="amount", subject_ref="item",
                           expression=dict(id="expr", rule="native_vector", terms=[
                               dict(id="term", number=None, unit=None, op="add",
                                    evidence=[b.anchor(3, 0, 1)])]), adopted=None)
        self.record["entries"] = [dict(id="entry", measurements=[self.amount])]
        self.rel = dict(id="rel", type="unclassified", native_label="metrological_standard",
                        subject_id="entry", evidence=[self.ev], value=deepcopy(self.value))
        self.record["relations"] = [self.rel]
        self.target = dict(record_id="measure", field="/adopted")
        self.claim = dict(id="q", support="well_supported", targets=[deepcopy(self.target)],
                          reasoning_ref="why")
        self.hold = dict(id="held", support="unresolved", null_reason="unreadable",
                         targets=[deepcopy(self.target)], reasoning_ref="why_held")
        self.record["qualifications"] = [self.claim, self.hold]
        self.reason = "The opening standard applies to this held posting."
        self.record["reasoning"] = [dict(id="why", text=self.reason, evidence_refs=[self.ev],
                                          premise_refs=[])]
        self.plan = [dict(claim="q", reason=self.reason, basis="Explicit gur lugal.",
                          items=[dict(entry="entry", measure="measure", relation="rel", hold="held",
                                      evidence=[self.ev], value=self.value)])]

    def apply(self):
        standard_claims.repair(self.record, self.plan, self.text)

    def test_only_the_standard_target_moves(self):
        before = deepcopy(self.record)
        self.apply()
        self.assertEqual(self.claim["targets"], [dict(record_id="rel", field="/value")])
        self.assertEqual(self.hold, before["qualifications"][1])
        for key in ("entries", "relations", "reasoning"):
            self.assertEqual(self.record[key], before[key])

    def test_keep_independent_use_restrictions(self):
        other = dict(id="scope", targets=[deepcopy(self.target)], support="well_supported")
        self.record["qualifications"].append(other)
        self.apply()
        self.assertEqual(other["targets"], [self.target])

    def test_reject_already_adopted(self):
        self.amount["adopted"] = dict(components={"gur": "1"})
        with self.assertRaisesRegex(ValueError, "held measurement"):
            self.apply()

    def test_reject_changed_scope(self):
        self.rel["subject_id"] = "elsewhere"
        with self.assertRaisesRegex(ValueError, "standard or evidence"):
            self.apply()

    def test_reject_another_standard(self):
        self.record["relations"].append(dict(self.rel, id="other"))
        with self.assertRaisesRegex(ValueError, "competing standard"):
            self.apply()

    def test_reject_missing_quantity_hold(self):
        self.hold["targets"] = []
        with self.assertRaisesRegex(ValueError, "independent quantity hold"):
            self.apply()

    def test_reject_use_only_assessment(self):
        self.record["reasoning"][0]["text"] = "Do not add this posting to the recap."
        with self.assertRaisesRegex(ValueError, "changed standard assessment"):
            self.apply()

    def test_reject_different_native_evidence(self):
        self.rel["evidence"] = [self.amount["expression"]["terms"][0]["evidence"][0]]
        with self.assertRaisesRegex(ValueError, "standard or evidence"):
            self.apply()

    def test_reject_existing_relation_assessment(self):
        self.record["qualifications"].append(dict(
            id="other", targets=[dict(record_id="rel", field="/value")]))
        with self.assertRaisesRegex(ValueError, "existing standard assessment"):
            self.apply()
