"""A native counterpart does not supply a second independent issue."""
from copy import deepcopy
from unittest import TestCase

from maintenance import bala_pairs
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class BalaPairTests(TestCase):
    def setUp(self):
        self.fixture()

    def fixture(self, product="gu2-gal", quantity="1"):
        self.raw = (f"&P999998 = Example\n1. 2(barig) {product} ar3-ra\n"
                    f"2. gu2-gal bala-bi {quantity}(barig)\n").encode()
        b = RecordBuilder("P999998", self.raw, document_type="account")
        self.r = b.record
        refs = [b.anchor(n, 0, 3) for n in (2, 3)]
        for n, pos, label in ((2, 0, 1), (3, 2, 0)):
            ref = refs[n - 2]
            spec = dict(type_id="unclassified", designation=[b.anchor(n, label, label + 1)],
                        terms=[b.term([b.anchor(n, pos, pos + 1)], "barig")], evidence=[ref],
                        rule="native_vector", dimension="capacity", adopt=True)
            b.quantity_panel("part1", "detail", [ref], [spec])
        rid = b.entry_attribute("entry2", b.literal([refs[1]]), [refs[1]], code="unclassified")
        q = b.qualify([dict(record_id="entry2", field="/kind")], "well_supported",
                      ["permitted_use"], "The account states a counterpart.", refs)
        self.step = dict(line=2, base="entry1", host="entry2", relation=rid,
                         measures=["measure1", "measure2"], premises=[q], evidence=refs,
                         text="Keep the counterpart with the earlier product.")

    def plan(self):
        rows = [self.step]
        return dict(rows=rows, pin=digest(encode([self.r, rows])))

    def reject(self, plan=None, source=None):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            bala_pairs.repair(self.r, plan or self.plan(), source or self.raw)
        self.assertEqual(self.r, before)

    def test_equal_and_unequal_pairs_both_retain_separate_amounts(self):
        for quantity in ("1", "2"):
            self.fixture(quantity=quantity)
            before = deepcopy(self.r)
            change, = bala_pairs.repair(self.r, self.plan(), self.raw)
            self.assertEqual(self.r["entries"], before["entries"])
            self.assertEqual(self.r["relations"], [dict(before["relations"][0], scope_refs=["entry1"])])
            q = local_index(self.r)[change["assessment"]]
            self.assertIn("permitted_use", q["impact"])
            self.assertEqual(q["targets"], [dict(record_id=change["id"], field="/scope_refs"),
                                            dict(record_id="measure1", field="/adopted"),
                                            dict(record_id="measure2", field="/adopted")])
            self.reject()

    def test_equal_values_without_the_product(self):
        self.fixture(product="gu2-tur", quantity="2")
        self.reject()

    def test_changed_evidence_or_predecessor(self):
        self.reject(source=self.raw + b" ")
        plan = self.plan()
        self.step["text"] = "Changed."
        self.reject(plan)
        local_index(self.r)["measure1"]["adopted"] = None
        self.reject()

    def test_reversed_operands_or_unresolved_basis(self):
        self.step["measures"].reverse()
        self.reject()
        self.step["measures"].reverse()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject()
