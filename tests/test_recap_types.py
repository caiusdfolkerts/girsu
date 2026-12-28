from copy import deepcopy
from unittest import TestCase

from maintenance.author import RecordBuilder
from maintenance.validator import local_index

from maintenance import recap_types


class RecapTypeTests(TestCase):
    def setUp(self):
        self.original = (b"&P999998 = Example\n"
                         b"1. 3(disz) u8\n"
                         b"2. 2(disz) udu-nita2\n"
                         b"3. szunigin 5(disz) udu hi-a\n")
        b = RecordBuilder("P999998", self.original)
        self.record = b.record
        refs = []
        for n, term in enumerate(("u8", "udu-nita2", "udu%20hi-a"), 1):
            start = int(n == 3)
            amount = b.anchor(n + 1, start, start + 1)
            word = b.anchor(n + 1, start + 1, start + 2 + start)
            refs.extend([amount, word])
            item = dict(id=f"item{n}", designation=[word],
                        native_term_id="atf:" + term, type_id="unclassified" if n == 3 else "sheep")
            m = dict(id=f"m{n}", function="amount", subject_ref=item["id"],
                     adopted=dict(dimension="count", components={"count": str((3, 2, 5)[n - 1])}),
                     evidence=[amount], expression=dict(terms=[dict(evidence=[amount])]))
            self.record["entries"].append(dict(id=f"entry{n}", part_id="tablet",
                kind="total" if n == 3 else "detail", items=[item], measurements=[m]))
        self.record["entries"][-1]["membership"] = dict(id="group", state="complete",
            member_measurement_ids=["m1", "m2"], target_measurement_ref="m3")
        self.step = dict(item="item3", measure="m3", entry="entry3", membership="group",
            members=["m1", "m2"], prior="unclassified", result="sheep", refs=refs,
            text="The two sheep classes share this control.")
        self.rebind()

    def rebind(self):
        self.step["binding"] = recap_types.binding(self.record, local_index(self.record), self.step)

    def apply(self, steps=None, original=None):
        return recap_types.repair(self.record, steps or [self.step], original or self.original)

    def test_exact_subject_only(self):
        before = deepcopy(self.record)
        edit, = self.apply()
        before["entries"][-1]["items"][0]["type_id"] = "sheep"
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(edit["target"], "m3")
        q = self.record["qualifications"][-1]
        self.assertEqual(q["targets"], [dict(record_id="item3", field="/type_id")])
        self.assertEqual(q["id"], edit["assessment"])
        self.assertEqual(self.record["reasoning"][-1]["evidence_refs"], self.step["refs"])

    def test_held_amount_and_disagreement_are_independent(self):
        index = local_index(self.record)
        index["m1"]["adopted"] = None
        index["m2"]["adopted"]["components"]["count"] = "11"
        self.rebind()
        self.apply()
        self.assertIsNone(index["m1"]["adopted"])
        self.assertEqual(index["m2"]["adopted"]["components"]["count"], "11")
        self.assertEqual(index["m3"]["adopted"]["components"]["count"], "5")

    def test_reuses_positive_assessment(self):
        reason = dict(id="reason1", text="Mixed flock.", evidence_refs=[self.step["refs"][-1]],
                      premise_refs=[])
        q = dict(id="q1", reasoning_ref=reason["id"], support="well_supported",
                 impact=["meaning"], targets=[dict(record_id="item3", field="/type_id")])
        self.record["reasoning"].append(reason)
        self.record["qualifications"].append(q)
        self.step["claim"] = "q1"
        self.rebind()
        self.apply()
        self.assertEqual(len(self.record["qualifications"]), 1)
        self.assertEqual(reason["text"], self.step["text"])
        self.assertIn("evidence_dependence", q["impact"])

    def test_preflight_is_atomic(self):
        before = deepcopy(self.record)
        for change in (dict(members=["m1", "m1"]), dict(members=["m2", "m1"]),
                       dict(measure="m2"), dict(result="goat"), dict(result="unclassified"),
                       dict(binding="0" * 64), dict(refs=self.step["refs"][2:]),
                       dict(text=""), dict(prior="sheep")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.apply([dict(self.step, **change)])
            self.assertEqual(self.record, before)
        with self.assertRaises(ValueError):
            self.apply([self.step, self.step])
        with self.assertRaises(ValueError):
            self.apply(original=self.original.replace(b"u8", b"xx"))
        self.assertEqual(self.record, before)

    def test_mixed_partial_and_competing_assessments_rejected(self):
        before = deepcopy(self.record)
        for key, field, value in (("item1", "type_id", "goat"), ("group", "state", "partial"),
                                  ("group", "state", "unresolved"), ("m2", "function", "rate")):
            self.record = deepcopy(before)
            local_index(self.record)[key][field] = value
            self.rebind()
            with self.assertRaises(ValueError):
                self.apply()
        self.record = deepcopy(before)
        self.record["qualifications"].append(dict(id="q1", reasoning_ref="reason1",
            support="unresolved", impact=["meaning"], targets=[dict(record_id="item3", field="/type_id")]))
        self.record["reasoning"].append(dict(id="reason1", text="Open reading.",
            evidence_refs=self.step["refs"], premise_refs=[]))
        self.rebind()
        with self.assertRaises(ValueError):
            self.apply()

    def test_source_anchored_operands_and_premises(self):
        index = local_index(self.record)
        index["item1"]["native_term_id"] = "atf:udu"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(index["item3"]["type_id"], "unclassified")
