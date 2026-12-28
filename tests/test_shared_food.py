from copy import deepcopy
from unittest import TestCase

from maintenance import shared_food
from maintenance.author import RecordBuilder


class SharedFoodTests(TestCase):
    def setUp(self):
        self.raw = (b"&P133422 = Example\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 3(ban2) ninda du\n2. u4 1(disz)-kam\n"
                    b"3. 3(ban2) u4 2(disz)-kam\n4. 3(ban2) u4 3(disz)-kam\n"
                    b"5. 3(ban2) u4 4(disz)-kam\n6. 3(ban2) u4 5(disz)-kam\n")
        b = RecordBuilder("P133422", self.raw)
        self.record = b.record
        ref = b.anchor(5, 1, 3)
        basis = "The explicit bread class governs these five postings."
        self.plan = dict(literal=[dict(item="item1", entry="e1", ref=ref, type="bread", at=[5, 1],
                                       label="ninda du", measure="measure1")], shared=[])
        targets, evidence = [], []
        for i, n in enumerate((5, 7, 8, 9, 10), 1):
            item = dict(id=f"item{i}", type_id="bread", designation=[ref], native_term_id="atf:ninda%20du")
            num = b.anchor(n, 0, 1)
            evidence.append(num)
            term = dict(id=f"term{i}", op="add", number="3", unit="ban2", evidence=[num])
            value = dict(components={"ban2": "3"}, dimension="capacity", standard_ref=None)
            measure = dict(id=f"measure{i}", function="amount", subject_ref=item["id"],
                           expression=dict(id=f"expr{i}", rule="native_vector", terms=[term]), adopted=value)
            self.record["entries"].append(dict(id=f"e{i}", kind="detail", items=[item], measurements=[measure]))
            targets.append(dict(record_id=item["id"], field="/type_id"))
            if i > 1:
                self.plan["shared"].append(dict(item=item["id"], entry=f"e{i}", measure=measure["id"],
                                                line=n, words=["3(ban2)", "u4", f"{i}(disz)-kam"],
                                                source="item1", claim="q2", basis=basis, quantity=deepcopy(value)))
        self.record["qualifications"].append(dict(id="q2", support="well_supported", reasoning_ref="note",
                                                  targets=targets))
        self.record["reasoning"].append(dict(id="note", text=basis, evidence_refs=[ref, *evidence]))

    def test_one_anchor_across_five_distinct_postings(self):
        prior = deepcopy(self.record["entries"])
        edits = shared_food.repair(self.record, self.plan, self.raw)
        self.assertEqual(len(edits), 5)
        self.assertEqual(len({x["evidence"] for x in edits}), 1)
        self.assertEqual(sum(x["added"] for x in edits), 1)
        for e in self.record["entries"]:
            self.assertEqual(e["items"][0].pop("attributes")["quality"]["value"], "atf:du")
        self.assertEqual(self.record["entries"], prior)
        q = self.record["qualifications"][0]
        self.assertEqual(q["targets"][-4:], [dict(record_id=f"item{i}", field="/attributes/quality/value")
                                              for i in range(2, 6)])

    def test_refuse_changed_scope_or_unknown_amount(self):
        for changed in (dict(line=8), dict(source="item2"), dict(basis="Changed."), dict(quantity=None)):
            plan = deepcopy(self.plan)
            plan["shared"][0].update(changed)
            prior = deepcopy(self.record)
            with self.assertRaises(ValueError):
                shared_food.repair(self.record, plan, self.raw)
            self.assertEqual(self.record, prior)
        self.record["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            shared_food.repair(self.record, self.plan, self.raw)
