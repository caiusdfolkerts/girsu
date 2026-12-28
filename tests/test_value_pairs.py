from copy import deepcopy
from unittest import TestCase

from maintenance import value_pairs
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ValuePairTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Test\n1. 2(disz) gin2 ku3\n2. sze-bi 3(asz) gur\n"
        b = RecordBuilder("P999998", self.raw, document_type="account")
        self.r = r = b.record
        refs = [b.anchor(2, 0, 3), b.anchor(3, 0, 3)]
        for n, (unit, axis, material, start, end) in enumerate(
                [("gin2", "mass", "silver", 0, 2), ("gur", "capacity", "barley", 1, 3)], 1):
            term = b.term([b.anchor(n + 1, start, end)], unit)
            expr = b.expression("native_vector", [term])
            item = dict(id=f"i{n}", type_id=material)
            m = dict(id=f"m{n}", subject_ref=item["id"], evidence=[refs[n - 1]], function="amount",
                     expression=expr, adopted=b.native_value(expr, axis))
            r["entries"].append(dict(id=f"e{n}", kind="detail", part_id="tablet",
                                     evidence=[refs[n - 1]], items=[item], measurements=[m]))
        q = b.qualify([dict(record_id="m2", field="/adopted")], "well_supported", ["meaning"],
                      "The barley counterpart refers to the silver.", refs)
        self.row = dict(value="e2", base="e1", relation="value_of_e2", label="sze-bi",
                        anchor=b.anchor(3, 0, 1), lines=[2, 3], amounts=["m1", "m2"],
                        claims=[q], evidence=refs, reason="Keep the two valuation media separate.")

    def plan(self):
        return dict(rows=[self.row], pin=value_pairs.binding(self.r, [self.row]))

    def prior(self):
        self.row["relation"] = "r1"
        self.r["relations"].append(dict(id="r1", type="unclassified", subject_id="e2",
            evidence=[self.row["anchor"]], native_label="sze-bi",
            value=dict(code="unclassified", native_term="sze-bi")))

    def reject(self, plan=None, source=None):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            value_pairs.repair(self.r, plan or self.plan(), source or self.raw)
        self.assertEqual(self.r, before)

    def test_scoped_pair(self):
        old = deepcopy(self.r)
        change, = value_pairs.repair(self.r, self.plan(), self.raw)
        self.assertEqual(self.r["entries"], old["entries"])
        self.assertEqual(self.r["qualifications"][:-1], old["qualifications"])
        self.assertEqual(self.r["relations"][0]["scope_refs"], ["e1"])
        self.assertEqual(self.r["qualifications"][-1]["targets"],
                         [dict(record_id=change["id"], field="/scope_refs")])
        self.assertEqual(self.r["reasoning"][-1]["premise_refs"], ["m1", "m2"] + self.row["claims"])
        self.reject()

    def test_scope_existing_caption(self):
        self.prior()
        old = deepcopy(self.r["relations"][0])
        value_pairs.repair(self.r, self.plan(), self.raw)
        self.assertEqual(self.r["relations"], [dict(old, scope_refs=["e1"])])

    def test_existing_scope_and_duplicate_caption(self):
        self.prior()
        self.r["relations"][0]["scope_refs"] = ["e1"]
        self.reject()
        self.row["relation"] = "value_of_e2"
        self.reject()

    def test_changed_source_and_plan(self):
        self.reject(source=self.raw + b" ")
        plan = self.plan()
        self.row["reason"] = "A different decision."
        self.reject(plan)
        self.row["label"] = "ku3-bi"
        self.reject()

    def test_claim_and_amount(self):
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject()
        self.r["qualifications"][0]["support"] = "well_supported"
        local_index(self.r)["m2"]["adopted"]["components"]["gur"] = "99"
        self.reject()

    def test_reversed_or_wrong_material(self):
        self.row["amounts"].reverse()
        self.reject()
        self.row["amounts"].reverse()
        local_index(self.r)["i1"]["type_id"] = "wool"
        self.reject()
