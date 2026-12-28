from copy import deepcopy
from unittest import TestCase

from maintenance import product_equivalents as product
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ProductEquivalentTests(TestCase):
    def setUp(self):
        self.raw = b"&P999999 = Test\n1. 2(disz) gu4\n2. ku3-bi 1(u) gin2\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        first, full = b.anchor(2, 0, 2), b.anchor(3, 0, 3)
        ox = b.item("ox", [b.anchor(2, 1, 2)])
        silver = b.item("silver", [b.anchor(3, 0, 1)])
        self.a = b.quantity(ox, [b.term([b.anchor(2, 0, 1)], "count")], [first],
                            dimension="count", rule="native_vector", adopt=True)
        self.b = b.quantity(silver, [b.term([b.anchor(3, 1, 2)], "gin2")], [full],
                            dimension="mass", rule="native_vector", adopt=True)
        self.r = r = b.record
        for k, item, m in (("basis", ox, self.a), ("receipt", silver, self.b)):
            r["entries"].append(dict(id=k, kind="detail", items=[item], measurements=[m],
                                     evidence=m["evidence"], part_id="tablet"))
        q = b.qualify([dict(record_id=self.b["id"], field="/function")], "well_supported",
                      ["permitted_use"], "The ku3-bi receipt covers only the countervalue of the oxen.",
                      [first, full])
        self.step = dict(claim=q, amounts=[self.a["id"], self.b["id"]])
        self.pin()

    def pin(self):
        self.step["pin"] = product.binding(self.r["document"], local_index(self.r), self.step)

    def reject(self, plan=None, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            product.repair(self.r, plan or [self.step], raw or self.raw)
        self.assertEqual(self.r, old)

    def test_scoped_once(self):
        old = deepcopy(self.r)
        product.repair(self.r, [self.step], self.raw)
        self.reject()
        q = self.r["qualifications"].pop()
        self.assertEqual(self.r, old)
        self.assertEqual(q["impact"], ["permitted_use"])
        self.assertEqual(q["targets"], [dict(record_id=k, field="/adopted/components")
                                        for k in self.step["amounts"]])
        self.assertEqual(q["reasoning_ref"], self.r["qualifications"][0]["reasoning_ref"])

    def test_missing_or_reversed(self):
        self.reject([self.step, self.step])
        self.step["amounts"].reverse()
        self.pin()
        self.reject()
        self.step["amounts"].pop()
        self.pin()
        self.reject()

    def test_different_source_or_premise(self):
        self.reject(raw=self.raw.replace(b"ku3-bi", b"sze-bi"))
        self.r["reasoning"][0]["text"] += " Or otherwise."
        self.reject()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        self.reject()

    def test_changed_material(self):
        self.r["entries"][0]["items"][0]["type_id"] = "sheep"
        self.pin()
        self.reject()

    def test_wrong_expression_or_rate(self):
        self.a["adopted"]["components"]["count"] = "1"
        self.pin()
        self.reject()
        self.a["adopted"]["components"]["count"] = "2"
        self.b["function"] = "rate"
        self.pin()
        self.reject()
