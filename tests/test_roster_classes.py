"""Class controls can compare non-additive postings across an incomplete roster."""

from copy import deepcopy
from unittest import TestCase

from maintenance import roster_classes
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class RosterClassTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n"
                    b"1. 1/2(disz) ur-mes\n"
                    b"2. szunigin 4(disz) gurusz 2(disz) a2 1/2(disz)\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        refs = [b.anchor(2, 0, 2), b.anchor(3, 0, 6)]
        for n in (1, 2):
            item = dict(id=f"i{n}", type_id="personnel")
            k = 0 if n == 1 else 5
            m = dict(id=f"m{n}", subject_ref=item["id"], function="relative_work",
                     adopted=dict(dimension="relative_work", components={"atf:a2": "1/2"}),
                     evidence=[refs[n - 1]], expression=dict(terms=[dict(evidence=[b.anchor(n + 1, k, k + 1)])]))
            entry = dict(id=f"e{n}", kind="detail" if n == 1 else "subtotal",
                         measurements=[m], part_id="tablet", items=[item])
            self.r["entries"].append(entry)
        entry["measurements"].append(dict(id="head", function="amount", subject_ref="i2",
                                     expression=dict(terms=[dict(evidence=[b.anchor(3, 3, 4)])]),
                                     evidence=[refs[1]], adopted=dict(dimension="count", components={"count": "2"})))
        entry["membership"] = dict(id="members", state="unresolved", target_measurement_ref="head",
                                   member_measurement_ids=None)
        claim = b.qualify([dict(record_id="m1", field="/adopted")], "well_supported", ["meaning"],
                          "The half denotes a work grade.", refs)
        self.step = dict(details=["m1"], target="m2", count="head", refs=refs,
                         mode="grade", grounds=[claim], context=[], span=[3, 6], lines=[2, 3],
                         label="2(disz) a2 1/2(disz)", text="One grade is visible. Keep the headcount separate.")

    def apply(self, steps=None, raw=None, prior=None):
        p = dict(prior=prior or digest(encode(self.r)), steps=steps or [self.step])
        return roster_classes.repair(self.r, p, raw or self.raw)

    def rejected(self, **kw):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply(**kw)
        self.assertEqual(self.r, old)

    def test_scoped_comparison_keeps_membership_open(self):
        old = deepcopy(self.r["entries"])
        edit, = self.apply()
        self.assertEqual(self.r["entries"], old)
        i = local_index(self.r)
        z, q, note = map(i.get, edit["added"])
        self.assertEqual(z["native_label"], self.step["label"])
        self.assertEqual(z["scope_refs"], ["e1"])
        self.assertEqual(z["subject_id"], "e2")
        self.assertEqual(z["evidence"], [edit["new_anchor"]])
        self.assertEqual(i[edit["new_anchor"]]["spans"], [dict(line=3, token_start=3, token_end=6)])
        self.assertEqual(note["premise_refs"], [i[self.step["grounds"][0]]["reasoning_ref"]])
        self.assertEqual(q["support"], "well_supported")
        self.assertEqual([(t["record_id"], t["field"]) for t in q["targets"]],
                         [(z["id"], "/subject_id"), (z["id"], "/scope_refs"),
                          ("m1", "/adopted"), ("head", "/adopted"), ("m2", "/adopted")])
        self.rejected()

    def test_wrong_version_or_prior_scope(self):
        self.rejected(prior="0" * 64)
        self.rejected(raw=self.raw.replace(b"a2", b"u4"))
        self.rejected(steps=[self.step, self.step])
        self.r["relations"].append(dict(id="rel", subject_id="e2", scope_refs=["e1"]))
        self.rejected()

    def test_grade_and_context_must_agree(self):
        for change in (dict(mode="rate"), dict(details=["head"]), dict(details=["m2"]),
                       dict(count="m1"), dict(span=[0, 6]), dict(lines=[3, 2]), dict(grounds=[]),
                       dict(context=[4]), dict(refs=self.step["refs"][1:]), dict(text=" ")):
            with self.subTest(change=change):
                self.rejected(steps=[dict(self.step, **change)])

    def test_distinct_held_and_cross_part_cases(self):
        for key, path, value in (("i1", "type_id", "barley"), ("e2", "part_id", "seal"),
                                 ("m1", "function", "amount"), ("m1", "adopted", None),
                                 ("members", "state", "complete"), (self.step["grounds"][0], "support", "unresolved"),
                                 ("m1", "adopted", dict(dimension="relative_work", components={"atf:a2": "1/3"}))):
            obj = local_index(self.r)[key]
            prior = obj[path]
            obj[path] = value
            self.rejected()
            obj[path] = prior
