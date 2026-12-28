from copy import deepcopy
from unittest import TestCase

from maintenance import vessel_counts
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class VesselCountTests(TestCase):
    def setUp(self):
        self.raw = b"&P500360 = test\n#atf: lang sux\n@tablet\n@obverse\n1. 1(disz) dug dida\n"
        b = RecordBuilder("P500360", self.raw, document_type="account")
        num, ref, row = b.anchor(5, 0, 1), b.anchor(5, 2, 3), b.anchor(5, 0, 3)
        self.r = b.record
        self.item = dict(id="item4", type_id="unclassified", native_term_id="atf:dida", designation=[ref])
        self.term = dict(id="term4", op="add", number="1", unit="count", evidence=[num])
        self.m = dict(id="measure4", subject_ref="item4", function="amount", evidence=[row],
                      adopted=dict(dimension="count", components={"count": "1"}, standard_ref=None),
                      expression=dict(id="expr4", rule="entity_count", terms=[self.term]))
        self.e = dict(id="entry4", kind="detail", items=[self.item], measurements=[self.m])
        self.r["entries"].append(self.e)
        self.step = dict(entry="entry4", item="item4", measure="measure4", ref=ref, at=[5, 1], literal="dida")
        self.bind()

    def bind(self):
        self.step["pin"] = vessel_counts.binding(local_index(self.r), self.step)

    def reject(self, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            vessel_counts.repair(self.r, [self.step], raw or self.raw)
        self.assertEqual(self.r, old)

    def test_preserves_quantity_and_uses_whole_vessel_label_once(self):
        old = deepcopy(self.m)
        edit, = vessel_counts.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.m, old)
        self.assertEqual(self.item["native_term_id"], "atf:dug%20dida")
        self.assertEqual(self.item["designation"], edit["result"])
        self.assertEqual(local_index(self.r)[edit["result"][0]]["spans"],
                         [dict(line=5, token_start=1, token_end=3)])
        self.reject()

    def test_generic_count_only(self):
        self.term["unit"] = "atf:dug"
        self.bind()
        self.reject()
        self.term["unit"] = "count"
        self.m["adopted"] = None
        self.bind()
        self.reject()

    def test_shifted_anchor_or_changed_witness(self):
        self.reject(self.raw.replace(b"dug", b"kasz"))
        self.step["at"] = [5, 2]
        self.bind()
        self.reject()

    def test_shared_subject_or_dispute(self):
        self.e["measurements"].append(dict(id="measure5", subject_ref="item4"))
        self.reject()
        self.e["measurements"].pop()
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
                                             targets=[dict(record_id="item4", field="/type_id")]))
        self.reject()

    def test_no_rate_without_personnel_basis(self):
        self.m["function"] = "rate"
        self.m["adopted"] = dict(numerator=self.m["adopted"], denominator=deepcopy(self.m["adopted"]),
                                 population_ref="item4")
        self.bind()
        self.reject()
