from copy import deepcopy
from unittest import TestCase

from maintenance import paired_weights
from maintenance.author import RecordBuilder


class PairedWeightsTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 3(disz) tug2 hi-a ki-la2-bi 1(asz) gu2\n"
        builder = RecordBuilder("P999998", self.raw)
        self.record = builder.record
        self.row = builder.anchor(2, 0, 6)
        name = builder.anchor(2, 1, 3)
        for dimension in ("count", "mass"):
            item = dict(id="item_" + dimension, designation=[name], type_id="textile",
                        native_term_id="atf:tug2%20hi-a")
            measure = dict(id="measure_" + dimension, function="amount",
                           subject_ref=item["id"], adopted=dict(dimension=dimension))
            self.record["entries"].append(dict(id="entry_" + dimension, kind="total",
                measurements=[measure], items=[item], evidence=[self.row], part_id="part1"))
        self.plan = [dict(count="entry_count", mass="entry_mass", anchors=[self.row],
                          anchor=self.row, text="The closing weight qualifies the three textiles.")]
        self.bind()

    def bind(self):
        self.plan[0]["binding"] = paired_weights.binding(self.record, self.plan)

    def test_explicit_scope_without_merge(self):
        original = deepcopy(self.record)
        edits = paired_weights.repair(self.record, self.plan, self.raw)
        rel = self.record["relations"].pop()
        self.assertEqual(rel["id"], edits[0]["id"])
        self.assertEqual(rel["scope_refs"], ["entry_count"])
        self.assertEqual(rel["subject_id"], "entry_mass")
        self.assertEqual(rel["native_label"], "3(disz) tug2 hi-a ki-la2-bi 1(asz) gu2")
        self.assertEqual(self.record["qualifications"].pop()["targets"],
                         [dict(record_id=rel["id"], field="/scope_refs")])
        self.assertEqual(self.record["reasoning"].pop()["evidence_refs"], [self.row])
        self.assertEqual(self.record, original)

    def test_other_side_already_linked(self):
        self.record["relations"].append(dict(id="other", subject_id="entry_count",
                                             scope_refs=["entry_mass"]))
        self.check_rejected()

    def test_no_rate_or_held_amount(self):
        for change in (dict(function="rate"), dict(adopted=None)):
            with self.subTest(change=change):
                measure = self.record["entries"][1]["measurements"][0]
                before = deepcopy(measure)
                measure.update(change)
                self.bind()
                self.check_rejected()
                measure.update(before)

    def test_different_designation_span(self):
        self.record["entries"][1]["items"][0]["designation"] = [self.row]
        self.bind()
        self.check_rejected()

    def check_rejected(self):
        original = deepcopy(self.record)
        with self.assertRaises(ValueError):
            paired_weights.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.record, original)
