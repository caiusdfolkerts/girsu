from copy import deepcopy
from unittest import TestCase

from maintenance import layered_members
from maintenance.author import RecordBuilder


class LayeredMembersTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 2(disz) udu\n2. 1(disz) sila4\n3. 3(disz) udu\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        refs = []
        for i, count in enumerate(("2", "1", "3")):
            key = "m" + str(i)
            ev = b.anchor(i + 2, 0, 1)
            refs.append(ev)
            self.r["entries"].append(dict(id="e" + str(i), part_id="side", kind="total",
                measurements=[dict(id=key, function="amount", subject_ref="item" + str(i),
                    expression=dict(terms=[dict(evidence=[ev])]), evidence=[ev],
                    adopted=dict(components=dict(count=count), dimension="count", standard_ref=None))]))
        self.r["relations"].append(dict(id="r", type="unclassified", subject_id="e2",
                                        scope_refs=["e0", "e1"], evidence=refs))
        self.p = dict(scope="r", target="m2", members=["m0", "m1"], premises=[], refs=refs,
                      text="Closing class recaps only.")

    def replay(self):
        self.p["binding"] = layered_members.binding(self.r, self.p)
        return layered_members.repair(self.r, [self.p], self.raw)

    def test_combine_only_the_written_totals(self):
        original = deepcopy(self.r["entries"])
        self.replay()
        after = deepcopy(self.r["entries"])
        self.assertEqual(after[-1].pop("membership")["member_measurement_ids"], ["m0", "m1"])
        self.assertEqual(after, original)
        with self.assertRaises(ValueError):
            self.replay()

    def test_same_sum_outside_scope(self):
        self.r["relations"][0]["scope_refs"].pop()
        with self.assertRaises(ValueError):
            self.replay()

    def test_same_sum_on_different_witness(self):
        self.r["entries"][1]["part_id"] = "envelope"
        with self.assertRaises(ValueError):
            self.replay()

    def test_no_reordering(self):
        self.p["members"].reverse()
        with self.assertRaises(ValueError):
            self.replay()

    def test_no_held_operand(self):
        self.r["qualifications"].append(dict(id="q", support="ambiguous",
            targets=[dict(record_id="m1", field="/adopted")]))
        with self.assertRaises(ValueError):
            self.replay()
