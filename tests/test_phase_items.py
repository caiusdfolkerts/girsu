from copy import deepcopy
from unittest import TestCase

from maintenance.author import RecordBuilder
from maintenance.validator import local_index

from maintenance import phase_items


class PhaseItemTests(TestCase):
    def setUp(self):
        self.original = (b"&P999998 = Example\n"
                         b"1. 3(disz) u8 2(disz) udu-nita2\n"
                         b"2. zi-ga\n"
                         b"3. szunigin 5(disz) zi-ga\n")
        b = RecordBuilder("P999998", self.original)
        self.record = b.record
        refs = [b.anchor(2, 0, 4), b.anchor(3, 0, 1), b.anchor(4, 0, 3)]
        word = b.anchor(4, 2, 3)
        refs.append(word)
        self.item = dict(id="item3", designation=[word], native_term_id="atf:zi-ga",
                         type_id="unclassified")
        self.amount = dict(id="m3", subject_ref="item3", function="amount",
                           adopted={"components": {"count": "5"}}, evidence=[refs[2]])
        self.host = dict(id="entry3", kind="total", items=[self.item],
                         measurements=[self.amount], evidence=[refs[2]])
        self.record["entries"].append(self.host)
        self.step = dict(entry="entry3", item="item3", mode="status", prior="unclassified",
                         result="sheep", term="atf:zi-ga", designation=[word],
                         measures=["m3"], membership=None, relations=[], refs=refs,
                         claims=[], text="The two sheep classes share this issue heading.")
        self.rebind()

    def rebind(self):
        self.step["binding"] = phase_items.binding(self.record, local_index(self.record), self.step)

    def apply(self, steps=None, original=None):
        return phase_items.repair(self.record, steps or [self.step], original or self.original)

    def test_move_caption(self):
        self.item["attributes"] = {"quality": {"value": "atf:u8", "evidence": self.step["refs"][:1]}}
        self.rebind()
        before = deepcopy(self.amount)
        edit, = self.apply()
        self.assertEqual(self.amount, before)
        self.assertEqual(self.item["attributes"]["status"],
                         {"value": "atf:zi-ga", "evidence": self.step["designation"]})
        self.assertIn("quality", self.item["attributes"])
        self.assertIsNone(self.item["designation"])
        self.assertIsNone(self.item["native_term_id"])
        self.assertEqual(self.item["type_id"], "sheep")
        q = self.record["qualifications"][-1]
        self.assertEqual(q["targets"], [dict(record_id="item3", field="/type_id")])
        self.assertEqual(edit["assessments"], [q["id"]])

    def test_existing_status_is_retained(self):
        self.item["attributes"] = {"status": {"value": "atf:zi-ga", "evidence": self.step["designation"]}}
        self.step["mode"] = "existing"
        self.rebind()
        before = deepcopy(self.item["attributes"])
        self.apply()
        self.assertEqual(self.item["attributes"], before)

    def test_held_marker_preserves_qualification(self):
        marker = self.step["refs"][2]
        self.item.update(designation=[marker], native_term_id="atf:szunigin%205%28disz%29%20zi-ga",
                         type_id=None)
        self.step.update(mode="marker", prior=None, result=None, term=self.item["native_term_id"],
                         designation=[marker], claims=["q1"], text=None)
        self.record["qualifications"].append(dict(id="q1", support="unresolved", null_reason="unresolved",
            impact=["meaning"], reasoning_ref="reason1", targets=[dict(record_id="item3", field="/type_id")]))
        self.record["reasoning"].append(dict(id="reason1", evidence_refs=[marker], premise_refs=[],
                                               text="The material heading is lost."))
        self.rebind()
        before = deepcopy(self.record["qualifications"])
        self.apply()
        self.assertEqual(self.record["qualifications"], before)
        self.assertIsNone(self.item["type_id"])
        self.assertNotIn("attributes", self.item)

    def test_claim_rewrite_preserves_joint_fields(self):
        self.record["qualifications"].append(dict(id="q1", support="well_supported",
            impact=["meaning"], reasoning_ref="reason1", targets=[dict(record_id="item3", field="/type_id"),
                                                                 dict(record_id="m3", field="/adopted")]))
        self.record["reasoning"].append(dict(id="reason1", evidence_refs=self.step["refs"][:1], premise_refs=[],
                                               text="The account has mixed classes."))
        self.step.update(claims=["q1"], revise="q1")
        self.rebind()
        before = deepcopy(self.record["qualifications"])
        self.apply()
        self.assertEqual(self.record["qualifications"], before)
        self.assertEqual(self.record["reasoning"][0]["text"], self.step["text"])

    def test_wrong_version_and_duplicate_are_atomic(self):
        before = deepcopy(self.record)
        for change in (dict(mode="marker"), dict(result="goat"), dict(mode="local"),
                       dict(entry="item3"), dict(measures=[]), dict(claims=["q1"]),
                       dict(binding="0" * 64), dict(term="atf:la2-ia3"),
                       dict(designation=self.step["refs"][:1]), dict(text="")):
            with self.subTest(change=change), self.assertRaises((ValueError, KeyError)):
                self.apply([dict(self.step, **change)])
            self.assertEqual(self.record, before)
        with self.assertRaises(ValueError):
            self.apply([self.step, self.step])
        with self.assertRaises(ValueError):
            self.apply(original=self.original.replace(b"u8", b"xx"))
        self.assertEqual(self.record, before)

    def test_competing_status_and_hold_rejected(self):
        self.item["attributes"] = {"status": {"value": "atf:la2-ia3", "evidence": self.step["designation"]}}
        self.rebind()
        with self.assertRaises(ValueError):
            self.apply()
        self.item.pop("attributes")
        self.record["qualifications"].append(dict(id="q1", support="unresolved", reasoning_ref="reason1",
            impact=["meaning"], targets=[dict(record_id="item3", field="/type_id")]))
        self.record["reasoning"].append(dict(id="reason1", evidence_refs=self.step["refs"][:1], premise_refs=[],
                                               text="The material is uncertain."))
        self.step.update(claims=["q1"], revise="q1")
        self.rebind()
        with self.assertRaises(ValueError):
            self.apply()

    def test_two_level_scope_must_resolve_to_named_sheep(self):
        self.item.update(designation=None, native_term_id=None)
        self.record["entries"].extend([
            dict(id="entry1", kind="detail", items=[dict(id="item1", type_id="sheep")]),
            dict(id="entry2", kind="detail", items=[dict(id="item2", type_id="sheep")]),
            dict(id="heading", kind="group")])
        self.record["relations"].extend([
            dict(id="close", subject_id="entry3", scope_refs=["heading"], native_label="szunigin 5(disz) zi-ga"),
            dict(id="topic", subject_id="heading", scope_refs=["entry1", "entry2"], native_label="zi-ga")])
        self.step.update(mode="index", term=None, designation=None, scope=["entry1", "entry2"],
                         relations=["close", "topic"])
        self.rebind()
        local_index(self.record)["item1"]["type_id"] = "goat"
        with self.assertRaises(ValueError):
            self.apply()
        local_index(self.record)["item1"]["type_id"] = "sheep"
        self.apply()
        self.assertEqual(self.item["type_id"], "sheep")
        self.assertNotIn("membership", self.host)
