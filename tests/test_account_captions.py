from copy import deepcopy
from unittest import TestCase

from maintenance import account_captions as captions
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class AccountCaptionTests(TestCase):
    def setUp(self):
        self.original = (b"&P999998 = Example\n"
                         b"1. 3(disz) u8 2(disz) sila4\n"
                         b"2. zi-ga\n"
                         b"3. szunigin 5(disz) zi-ga\n")
        b = RecordBuilder("P999998", self.original)
        self.r = b.record
        self.word = b.anchor(4, 2, 3)
        self.detail, self.header, self.total = b.anchor(2, 0, 4), b.anchor(3, 0, 1), b.anchor(4, 0, 3)
        self.item = dict(id="item3", designation=[self.word], native_term_id="atf:zi-ga",
                         type_id="unclassified")
        self.amount = dict(id="m3", subject_ref="item3", function="amount",
                           adopted={"dimension": "count", "components": {"count": "5"}}, evidence=[self.total])
        self.host = dict(id="entry3", kind="total", items=[self.item],
                         measurements=[self.amount], evidence=[self.total])
        self.r["entries"].extend([dict(id="entry1", kind="detail", items=[
            dict(id="item1", type_id="sheep"), dict(id="item2", type_id="lamb")]), self.host])
        self.step = dict(entry="entry3", item="item3", line=4, label="zi-ga", designation=[self.word],
                         add_status=True, measure="m3", claims=[], relations=[],
                         refs=[self.detail, self.total, self.word],
                         text="The ewe and lamb counts identify a mixed livestock issue.")
        self.bind()

    def bind(self):
        self.step["pin"] = captions.binding(self.r, local_index(self.r), self.step)

    def apply(self, steps=None):
        return captions.repair(self.r, steps or [self.step], self.original)

    def test_move_status_only(self):
        before = deepcopy(self.amount)
        edit, = self.apply()
        self.assertIsNone(self.item["designation"])
        self.assertIsNone(self.item["native_term_id"])
        self.assertEqual(self.item["attributes"]["status"], dict(value="atf:zi-ga", evidence=[self.word]))
        self.assertEqual(self.r["qualifications"][-1]["id"], edit["assessment"])
        self.assertEqual(self.amount, before)

    def test_relation_must_preserve_same_occurrence(self):
        self.r["relations"].append(dict(id="rel3", type="unclassified", subject_id="entry3",
                                        native_label="zi-ga", evidence=[self.header]))
        self.step.update(add_status=False, relations=["rel3"])
        self.bind()
        with self.assertRaises(ValueError):
            self.apply()
        self.r["relations"][0]["evidence"] = [self.total]
        self.bind()
        self.apply()
        self.assertNotIn("attributes", self.item)

    def test_changed_label_status_or_subject_rejected(self):
        for bad in (dict(label="u8"), dict(measure=None), dict(add_status=False),
                    dict(refs=[self.word]), dict(line=2)):
            step = dict(self.step, **bad)
            step["pin"] = captions.binding(self.r, local_index(self.r), step)
            before = deepcopy(self.r)
            with self.assertRaises(ValueError):
                self.apply([step])
            self.assertEqual(self.r, before)
        self.item["attributes"] = {"status": dict(value="atf:zi-ga", evidence=[self.header])}
        self.bind()
        with self.assertRaises(ValueError):
            self.apply()

    def test_duplicate_changed_amount_and_wrong_witness_rejected(self):
        with self.assertRaises(ValueError):
            self.apply([self.step, self.step])
        with self.assertRaises(ValueError):
            captions.repair(self.r, [self.step], self.original + b" ")
        self.amount["adopted"]["components"]["count"] = "6"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.item["designation"], [self.word])
