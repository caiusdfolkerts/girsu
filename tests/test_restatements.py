import unittest
from copy import deepcopy

from maintenance import restatements
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class RestatementTests(unittest.TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = witness\n1. [szunigin x] ansze# 1(disz)\n"
                    b"2. [szunigin n(asz) ...] su-su\n3. ud5 gub-ba\n")
        self.record = RecordBuilder("P999998", self.raw).record
        d = self.record["document"]
        d["parts"].append(dict(id="p", kind="tablet", line_ranges=[dict(start=1, end=5)]))
        for n, key in enumerate(("recap", "replacement"), 2):
            d["evidence"].append(dict(id=key, spans=[dict(line=n, token_start=0, token_end=4)]))
        self.detail = dict(id="line", kind="detail", part_id="p", evidence=["recap"],
                           items=[dict(id="animal")],
                           measurements=[dict(id="m1", adopted=None, subject_ref="animal",
                                              function="amount", evidence=["recap"])])
        self.group = dict(id="group", kind="group", part_id="p", evidence=["replacement"],
                          measurements=[dict(id="m2", adopted=None, subject_ref="group",
                                             function="amount", evidence=["replacement"])])
        self.record["entries"] = [self.detail, self.group]
        self.plan = [
            dict(line=2, entry="line", evidence="recap", mode="subtotal",
                 label="[szunigin x] ansze# 1(disz)", reason="Supplied class recap."),
            dict(line=3, entry="group", evidence="replacement", mode="label",
                 label="[szunigin n(asz) ...] su-su", reason="Replacement wording survives."),
            dict(line=4, entry=None, evidence=None, mode="caption",
                 label="ud5 gub-ba", reason="The standing heading is independent.")]
        for step in self.plan:
            step["words"] = step["label"].split()
        self.pin()

    def pin(self):
        for step in self.plan:
            step["prior"] = digest(encode(self.record))

    def apply(self):
        return restatements.repair(self.record, self.plan, self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_native_labels_and_held_amounts(self):
        old = deepcopy(self.record)
        self.assertEqual(len(self.apply()), 3)
        ix = local_index(self.record)
        self.assertEqual(self.detail["kind"], "subtotal")
        self.assertEqual(self.group, old["entries"][1])
        self.assertEqual(self.detail["measurements"], old["entries"][0]["measurements"])
        self.assertEqual(ix["caption_3"]["subject_id"], "group")
        self.assertEqual(ix["caption_3"]["native_label"], self.plan[1]["label"])
        self.assertEqual(ix["q_caption_2"]["reading_marks"],
                         [dict(evidence_ref="recap", condition="restored")])
        self.assertEqual(ix["caption_4"]["action"]["native_label"], "ud5 gub-ba")
        self.assertEqual(ix["ev_caption_4"]["spans"], [dict(line=4, token_start=0, token_end=2)])
        self.assertNotIn("measurements", ix["caption_4"])
        self.rejected()

    def test_wrong_source_and_stale_predecessor(self):
        self.raw += b"4. extra\n"
        self.rejected()
        self.raw = self.raw.removesuffix(b"4. extra\n")
        self.record["document"]["revision"] += 1
        self.rejected()

    def test_wrong_scope_and_late_error_are_atomic(self):
        self.plan[1]["entry"] = "line"
        self.rejected()
        self.plan[1]["entry"] = "group"
        self.plan[-1]["words"] = ["ud5"]
        self.rejected()

    def test_no_retyping_of_measured_group_or_valued_posting(self):
        self.detail["measurements"][0]["subject_ref"] = "line"
        self.pin()
        self.rejected()
        self.detail["measurements"][0].update(subject_ref="animal", adopted={"components": {"count": "1"}})
        self.pin()
        self.rejected()

    def test_competing_classification_and_duplicate_label(self):
        self.record["qualifications"].append(dict(id="q", support="ambiguous",
            targets=[dict(record_id="line", field="/kind")]))
        self.pin()
        self.rejected()
        self.record["qualifications"].clear()
        self.record["relations"].append(dict(id="r", subject_id="group",
            native_label=self.plan[1]["label"]))
        self.pin()
        self.rejected()

    def test_duplicate_line_and_already_anchored_heading(self):
        self.plan.append(self.plan[0])
        self.rejected()
        self.plan.pop()
        self.record["document"]["evidence"].append(
            dict(id="old", spans=[dict(line=4, token_start=0, token_end=2)]))
        self.pin()
        self.rejected()
