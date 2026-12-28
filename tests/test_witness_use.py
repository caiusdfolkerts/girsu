from copy import deepcopy
from unittest import TestCase

from maintenance import witness_use
from maintenance.author import RecordBuilder


class WitnessUseTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 1(ban2) kasz ninda\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        row, sign = b.anchor(2, 0, 3), b.anchor(2, 0, 1)
        ms = [dict(id=k, evidence=[row], function="amount", subject_ref=k + "_item",
                   expression=dict(terms=[dict(evidence=[sign])]),
                   adopted=dict(dimension="capacity", components=dict(ban2="1")))
              for k in ("a", "b")]
        self.r["entries"].append(dict(id="e", part_id="part", kind="detail",
            items=[dict(id="a_item", type_id="beer"), dict(id="b_item", type_id="bread")],
            measurements=ms))
        self.r["qualifications"].append(dict(id="basis", impact=["meaning"],
                                            support="well_supported", reasoning_ref="note"))
        self.r["reasoning"].append(dict(id="note", text="Shared sign.", evidence_refs=[row]))
        self.p = dict(kind="shared", claim="use", measures=["a", "b"],
                      evidence=[row], premises=["basis"], text="Apply once to each commodity.")

    def replay(self):
        self.p["binding"] = witness_use.binding(self.r, self.p)
        return witness_use.repair(self.r, [self.p], self.raw)

    def test_independent_commodities(self):
        old = deepcopy(self.r)
        edit, = self.replay()
        self.assertEqual(self.r["entries"], old["entries"])
        self.assertEqual(self.r["qualifications"][-1]["impact"], ["permitted_use"])
        self.assertEqual(edit["targets"], [dict(record_id=k, field="/adopted") for k in ("a", "b")])
        with self.assertRaises(ValueError):
            self.replay()

    def test_separate_numerals(self):
        self.r["entries"][0]["measurements"][1]["expression"]["terms"][0]["evidence"] = self.p["evidence"]
        with self.assertRaises(ValueError):
            self.replay()

    def test_same_item(self):
        self.r["entries"][0]["items"][1]["type_id"] = "beer"
        with self.assertRaises(ValueError):
            self.replay()

    def test_existing_limit(self):
        self.r["qualifications"][0].update(impact=["permitted_use"],
            targets=[dict(record_id=k, field="/adopted") for k in ("a", "b")])
        with self.assertRaises(ValueError):
            self.replay()

    def test_different_district(self):
        first = self.r["entries"][0]
        self.r["entries"].append(dict(id="total", kind="total", part_id="part",
            measurements=[first["measurements"].pop()], membership=dict(id="members",
                state="complete", member_measurement_ids=["c"], target_measurement_ref="b")))
        self.r["qualifications"][0].update(impact=["permitted_use"],
            targets=[dict(record_id="members", field="/member_measurement_ids")])
        self.p.update(kind="tier", contributors=1)
        with self.assertRaises(ValueError):
            self.replay()
