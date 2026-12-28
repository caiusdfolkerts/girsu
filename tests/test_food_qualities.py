from copy import deepcopy
from unittest import TestCase

from maintenance import food_qualities
from maintenance.author import RecordBuilder


class FoodQualityTests(TestCase):
    def setUp(self):
        self.original = (b"&P999998 = Example\n"
                         b"1. 1(ban2) kasz saga 1(barig) kasz du\n")
        b = RecordBuilder("P999998", self.original)
        self.record = b.record
        self.plan = []
        entry = dict(id="entry1", part_id="part1", kind="detail", items=[], measurements=[])
        self.record["entries"].append(entry)
        for k, start, word, unit in [(1, 0, "saga", "ban2"), (2, 3, "du", "barig")]:
            ref = b.anchor(2, start + 1, start + 3)
            number = b.anchor(2, start, start + 1)
            item = dict(id=f"item{k}", type_id="beer", designation=[ref],
                        native_term_id=f"atf:kasz%20{word}")
            term = dict(id=f"term{k}", number="1", unit=unit, evidence=[number], op="add")
            amount = dict(id=f"measure{k}", function="amount", subject_ref=item["id"],
                          expression=dict(id=f"expr{k}", rule="native_vector", terms=[term]),
                          adopted=dict(components={unit: "1"}, dimension="capacity", standard_ref=None))
            entry["items"].append(item)
            entry["measurements"].append(amount)
            self.plan.append(dict(item=item["id"], entry="entry1", ref=ref, type="beer",
                                  at=[2, start + 1], measure=amount["id"], label="kasz " + word))
        self.known = b.anchor(2, 5, 6)

    def test_quality_keeps_whole_label_and_reuses_evidence(self):
        expected = deepcopy(self.record)
        edits = food_qualities.repair(self.record, self.plan, self.original)
        self.assertEqual([e["added"] for e in edits], [True, False])
        self.assertEqual(edits[1]["evidence"], self.known)
        self.assertEqual(self.record["document"]["evidence"].pop(),
                         dict(id=edits[0]["evidence"], spans=[dict(line=2, token_start=2, token_end=3)]))
        for item, word, edit in zip(self.record["entries"][0]["items"], ["saga", "du"], edits):
            self.assertEqual(item.pop("attributes"),
                             dict(quality=dict(evidence=[edit["evidence"]], value="atf:" + word)))
        self.assertEqual(self.record, expected)

    def test_reject_confused_neighbours(self):
        old = deepcopy(self.record)
        for change in (dict(at=[2, 1]), dict(type="bread"), dict(label="kasz saga"),
                       dict(measure="measure1"), dict(ref=self.plan[0]["ref"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                food_qualities.repair(self.record, [self.plan[0], {**self.plan[1], **change}],
                                      self.original)
            self.assertEqual(self.record, old)

    def test_no_second_classification(self):
        self.record["entries"][0]["items"][0]["attributes"] = dict(grade=dict(value=None))
        with self.assertRaises(ValueError):
            food_qualities.repair(self.record, self.plan, self.original)

    def test_no_one_sided_repetition(self):
        self.record["relations"].append(dict(id="rel1", type="repeated_representation",
                                             members=["measure1", "measure2"]))
        with self.assertRaises(ValueError):
            food_qualities.repair(self.record, self.plan[:1], self.original)

    def test_no_reclassification_under_hold(self):
        self.record["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id="item2", field="/type_id")]))
        with self.assertRaises(ValueError):
            food_qualities.repair(self.record, self.plan, self.original)
