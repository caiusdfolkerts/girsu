from copy import deepcopy
import unittest

from maintenance import period_guards
from maintenance.storage import digest


class PeriodGuardTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P123456 = example\n1. 2(ban2) sze\n2. iti 1(disz)-kam\n3. sze-bi 8(ban2) iti 4(disz)-kam\n"
        self.record = dict(document=dict(source_id="P123456",
            source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)), evidence=[]),
            entries=[], qualifications=[], reasoning=[], relations=[])
        for n, key, size in [(2, "short", 2), (3, "basis", 2), (4, "long", 4)]:
            self.record["document"]["evidence"].append(
                dict(id=key, spans=[dict(line=n, token_start=0, token_end=size)]))
        for key, number in (("short", "2"), ("long", "8")):
            item = dict(id="item_" + key, type_id="barley")
            measure = dict(id="measure_" + key, subject_ref=item["id"],
                           function="amount", evidence=[key], expression=dict(terms=[]),
                           adopted=dict(dimension="capacity", components=dict(ban2=number)))
            self.record["entries"].append(dict(id="entry_" + key, kind="detail",
                               items=[item], measurements=[measure]))
        self.ids = ["measure_short", "measure_long"]
        self.row = [self.ids, ["short", "basis", "long"], [], "Use each account representation separately."]

    def apply(self):
        return period_guards.repair(self.record, [self.row], self.raw)

    def test_checked_in_plans_have_distinct_targets(self):
        for _, plan in period_guards.decisions().values():
            self.assertEqual(len(plan), len({step[0][0] for step in plan}))

    def test_only_qualifications_and_reasoning_change(self):
        before = deepcopy(self.record)
        result, = self.apply()
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(self.record["document"], before["document"])
        self.assertEqual(self.record["relations"], before["relations"])
        claim, = self.record["qualifications"]
        self.assertEqual(claim["id"], result["assessment"])
        self.assertEqual(claim["targets"], [dict(record_id=k, field="/adopted") for k in self.ids])
        self.assertIn("permitted_use", claim["impact"])
        self.assertEqual(self.record["reasoning"][0]["evidence_refs"], self.row[1])
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_held_or_different_quantities(self):
        measure = self.record["entries"][0]["measurements"][0]
        prior = deepcopy(measure)
        for field, value in [("adopted", None), ("function", "rate"), ("expression", None)]:
            measure[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.apply()
            measure.update(prior)
        self.record["entries"][0]["items"][0]["type_id"] = "bread"
        with self.assertRaises(ValueError):
            self.apply()

    def test_protect_membership_and_independent_qualification(self):
        target = self.record["entries"][1]
        target["membership"] = dict(id="members", member_measurement_ids=self.ids[:1],
                                    target_measurement_ref=self.ids[1])
        with self.assertRaises(ValueError):
            self.apply()
        del target["membership"]
        self.record["qualifications"].append(dict(id="q1", support="ambiguous",
            impact=["permitted_use"], targets=[dict(record_id=self.ids[0], field="/adopted")]))
        with self.assertRaises(ValueError):
            self.apply()

    def test_require_exact_anchors_and_local_premises(self):
        self.row[1].remove("long")
        with self.assertRaises(ValueError):
            self.apply()
        self.row[1].append("long")
        self.row[2].append("unbound")
        with self.assertRaises(ValueError):
            self.apply()
        self.row[2].clear()
        with self.assertRaises(ValueError):
            period_guards.repair(self.record, [self.row], self.raw + b"\n")
