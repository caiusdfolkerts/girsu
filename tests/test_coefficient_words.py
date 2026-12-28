from copy import deepcopy
from unittest import TestCase

from maintenance import coefficient_words as cw
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CoefficientWordTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. 1(disz) tug2 aktum 3(disz)-kam us2\n"
                    b"2. geme2 1(disz)-e u4 1(disz)-sze3 1(disz) kusz3\n")
        editor = RecordBuilder("P999998", self.raw)
        head, day, line = editor.anchor(2, 0, 5), editor.anchor(3, 3, 4), editor.anchor(3, 0, 6)
        garment = editor.item("textile", [editor.anchor(2, 1, 3)])
        term = editor.term([editor.anchor(2, 0, 1)], "count")
        count = dict(id="m1", subject_ref=garment["id"], function="amount",
                     expression=dict(terms=[term]), adopted=dict(components=dict(count="1")))
        editor.add("entries", dict(evidence=[head], items=[garment], measurements=[count]))
        rate = editor.item("textile", [head])
        editor.add("entries", dict(evidence=[line], items=[rate], measurements=[
            dict(id="m2", subject_ref=rate["id"], function="rate", evidence=[line], adopted=None)]))
        period = editor.item("unclassified", [day])
        editor.add("entries", dict(evidence=[line], items=[period], measurements=[
            dict(id="m3", subject_ref=period["id"], function="duration",
                 expression=dict(terms=[editor.term([day], "u4")]), adopted=dict(components=dict(u4="1")))]))
        self.record = editor.record
        self.plan = [dict(item=rate["id"], anchor=head, measure="m2", count="m1",
                          literal=editor.literal([head]), selection="tug2 aktum 3(disz)-kam us2"),
                     dict(item=period["id"], anchor=day, measure="m3",
                          literal=editor.literal([day]), selection="u4")]
        self.bind()

    def bind(self):
        for step in self.plan:
            step["pin"] = cw.binding(self.record, local_index(self.record), step)

    def reject(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            cw.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.record, before)

    def test_strip_count_and_preserve_grade_and_day(self):
        old = deepcopy(self.record["entries"])
        cw.repair(self.record, self.plan, self.raw)
        ix = local_index(self.record)
        self.assertEqual(ix["item2"]["native_term_id"], "atf:tug2%20aktum%203%28disz%29-kam%20us2")
        self.assertEqual(ix["item3"]["native_term_id"], "atf:u4")
        for a, b in zip(self.record["entries"], old):
            self.assertEqual(a["measurements"], b["measurements"])
        self.reject()

    def test_wrong_unit_rejects_both(self):
        local_index(self.record)["m3"]["expression"]["terms"][0]["unit"] = "count"
        self.bind()
        self.reject()

    def test_grade_loss_or_missing_count_rejected(self):
        self.plan[0]["selection"] = "tug2 aktum"
        self.bind()
        self.reject()
        self.plan[0]["selection"] = "tug2 aktum 3(disz)-kam us2"
        local_index(self.record)["m1"]["expression"]["terms"][0]["number"] = None
        self.bind()
        self.reject()
