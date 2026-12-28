from copy import deepcopy
from unittest import TestCase

from maintenance import counterpart_use
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CounterpartUseTests(TestCase):
    def setUp(self):
        self.raw = b"&P999999 = Test\n1. 1(disz) udu\n2. ku3-bi 2(disz) gin2\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        first, full, sign = b.anchor(2, 0, 2), b.anchor(3, 0, 3), b.anchor(3, 0, 1)
        item = b.item("silver", [sign])
        self.m = m = b.quantity(item, [b.term([b.anchor(3, 1, 2)], "gin2")], [full],
                                dimension="mass", rule="native_vector", adopt=True)
        self.r = r = b.record
        r["entries"].extend([dict(id="goods", kind="detail", evidence=[first], part_id="tablet"),
                             dict(id="price", kind="detail", evidence=[full], part_id="tablet",
                                  items=[item], measurements=[m])])
        r["relations"].append(dict(id="rel", type="unclassified", subject_id="price",
                                   scope_refs=["goods"], native_label="ku3-bi", evidence=[sign],
                                   value=dict(code="unclassified", native_term="ku3-bi")))
        q = b.qualify([dict(record_id="rel", field="/scope_refs")], "well_supported",
                      ["permitted_use", "meaning"], "This price establishes no payment.", [full])
        self.step = dict(claim=q, measurement=m["id"], relation="rel", line=3,
                         marker="ku3-bi", wording="ku3-bi 2(disz) gin2")
        self.pin()

    def pin(self):
        self.step["pin"] = counterpart_use.binding(self.r, local_index(self.r), self.step)

    def reject(self, plan=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            counterpart_use.repair(self.r, plan or [self.step], self.raw)
        self.assertEqual(self.r, old)

    def test_only_subject_amount_and_same_reason(self):
        old = deepcopy(self.r)
        counterpart_use.repair(self.r, [self.step], self.raw)
        self.reject()
        q = self.r["qualifications"].pop()
        self.assertEqual(self.r, old)
        self.assertEqual(q["impact"], ["permitted_use"])
        self.assertEqual(q["targets"], [dict(record_id=self.m["id"], field="/adopted/components")])
        self.assertEqual(q["reasoning_ref"], self.r["qualifications"][0]["reasoning_ref"])

    def test_no_reverse_or_self_scope(self):
        z = self.r["relations"][0]
        z.update(subject_id="goods", scope_refs=["price"])
        self.pin()
        self.reject()
        z["subject_id"] = "price"
        self.pin()
        self.reject()

    def test_no_rate_or_completed_transfer(self):
        self.m["function"] = "rate"
        self.pin()
        self.reject()
        self.m["function"] = "amount"
        self.r["entries"][1]["action"] = dict(type="receipt", state="source_asserts_completed")
        self.pin()
        self.reject()

    def test_no_reinterpretation(self):
        self.reject([self.step, self.step])
        self.r["reasoning"][0]["text"] = "Other limit."
        self.reject()
        self.r["qualifications"][0]["impact"] = ["meaning"]
        self.pin()
        self.reject()

    def test_material_and_expression(self):
        self.step["marker"] = "sze-bi"
        self.pin()
        self.reject()
        self.step["marker"] = "ku3-bi"
        self.m["adopted"]["components"]["gin2"] = "3"
        self.pin()
        self.reject()
