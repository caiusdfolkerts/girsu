from copy import deepcopy
from unittest import TestCase

from maintenance import ration_actions
from maintenance.author import RecordBuilder


class RationActionTests(TestCase):
    def setUp(self):
        self.raw = (b"&P133094 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 2(gesz'u) erin2 2(ban2) sze-ta\n2. sze-bi 1(gesz2) 2(u) gur\n"
                    b"3. erin2 gu2-ab-ba{ki}-ka tusz-a\n4. ki lu2-usz-gi-na-ta\n@reverse\n1. ba-zi\n")
        b = RecordBuilder("P133094", self.raw)
        self.r = r = b.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        basis, grain, payee, source, act = [b.anchor(i, 0, k) for i, k in
                                          [(5, 4), (6, 4), (7, 1), (8, 2), (10, 1)]]
        party = b.mention("person", [source], "tablet", "lu2-usz-gi-na")
        beneficiary = b.mention("collective", [payee], "tablet", "erin2")
        a = dict(id="action1", type="issue", state="source_asserts_completed", evidence=[act])
        count = dict(id="count", subject_ref="person", function="amount", adopted=dict(components={"count": "1200"}))
        rate = dict(id="rate", subject_ref="portion", function="rate",
                    adopted=dict(denominator=dict(components={"count": "1"}), population_ref="person",
                                 numerator=dict(components={"ban2": "2"})))
        self.basis = dict(id="e1", kind="detail", part_id="tablet", evidence=[basis], action=a,
                          items=[dict(id="person", type_id="personnel"), dict(id="portion", type_id="barley")],
                          measurements=[count, rate], participants=[b.link(party, "source", [source]),
                                                                     b.link(beneficiary, "beneficiary", [payee])])
        total = dict(id="total", subject_ref="barley", function="amount", adopted=dict(components={"gur": "80"}))
        self.grain = dict(id="e2", kind="total", part_id="tablet", evidence=[grain], action=dict(a, id="action2"),
                          items=[dict(id="barley", type_id="barley")], measurements=[total],
                          participants=[b.link(party, "source", [source])],
                          membership=dict(id="membership1", state="complete",
                                          member_measurement_ids=["measure4"], target_measurement_ref="total"))
        product = dict(id="measure4", subject_ref="portion", function="amount",
                       derivation=dict(id="calc1", mode="calculate", operation="multiply",
                                       input_measurement_ids=["count", "rate"]))
        r["entries"].extend([self.basis, self.grain, dict(id="e3", kind="calculation", measurements=[product])])
        b.qualify([dict(record_id=k, field=path) for k, path in (
            ("rate", "/adopted/denominator"), ("rate", "/adopted/population_ref"),
            ("membership1", "/member_measurement_ids"), ("measure4", "/derivation"))],
            "well_supported", ["meaning"], "The count and rate give the basis of the grain total.", [basis, grain])
        self.plan = [ration_actions._plan(r, self.raw)]

    def apply(self):
        return ration_actions.repair(self.r, self.plan, self.raw)

    def reject(self):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, before)

    def test_only_one_completed_grain_issue(self):
        entries = deepcopy(self.r["entries"])
        entries[0].pop("action")
        entries[0]["participants"].pop(0)
        self.apply()
        self.assertEqual(self.r["entries"], entries)
        self.assertEqual(self.r["qualifications"][-1]["targets"], [dict(record_id="action2", field="/state")])
        self.reject()

    def test_different_source(self):
        self.basis["participants"][0]["ref"] = "other"
        self.reject()

    def test_different_act(self):
        self.basis["action"]["type"] = "allocation"
        self.reject()

    def test_unsettled_membership(self):
        self.grain["membership"]["state"] = "partial"
        self.reject()

    def test_held_premise(self):
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject()

    def test_prior_action_claim(self):
        self.r["qualifications"][0]["targets"].append(dict(record_id="action1", field="/type"))
        self.reject()

    def test_changed_rate(self):
        self.basis["measurements"][1]["adopted"]["numerator"]["components"]["ban2"] = "1"
        self.reject()

    def test_witness(self):
        self.raw = self.raw.replace(b"ba-zi", b"zi-ga")
        self.reject()
