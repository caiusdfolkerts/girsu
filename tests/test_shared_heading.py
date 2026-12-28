from copy import deepcopy
from unittest import TestCase

from maintenance import shared_heading
from maintenance.author import RecordBuilder


class SharedHeadingTests(TestCase):
    def setUp(self):
        words = ["2(barig) nig2-ar3-ra saga", "5(asz) gur", "5(asz) gur", "5(asz) gur",
                 "3(ban2) kasz du", "3(asz) gur"]
        self.raw = (b"&P123110 = Example\n#atf: lang sux\n@tablet\n@obverse\n$ broken\n1. [...]\n"
                    + "".join(f"{i}. {line}\n" for i, line in enumerate(words, 2)).encode())
        b = RecordBuilder("P123110", self.raw)
        self.record = b.record
        self.plan = []
        refs, targets = [], []
        for n, line in enumerate(words, 1):
            if n in (1, 5):
                ref = b.anchor(n + 6, 1, 3)
            num = b.anchor(n + 6, 0, 1)
            refs.append(num)
            item = dict(id=f"item{n}", designation=[ref], native_term_id=b.native_unit([ref]),
                        type_id="flour" if n < 5 else "beer")
            measure = dict(id=f"measure{n}", function="amount", subject_ref=item["id"],
                           adopted=dict(components={"ban2": "3"}),
                           expression=dict(terms=[dict(evidence=[num])]))
            self.record["entries"].append(dict(id=f"e{n}", items=[item], measurements=[measure]))
            self.plan.append(dict(item=item["id"], line=n + 6, ref=ref, words=line.split(), measure=measure["id"],
                                  quantity=deepcopy(measure["adopted"]), entry=f"e{n}", basis="Two headings."))
            if n not in (1, 5):
                targets.append(dict(record_id=item["id"], field="/type_id"))
        self.record["qualifications"].append(dict(id="q10", support="well_supported", reasoning_ref="reason10",
                                                  targets=targets))
        self.record["reasoning"].append(dict(id="reason10", text="Two headings.", evidence_refs=refs))

    def test_limit_two_classes(self):
        edits = shared_heading.repair(self.record, self.plan, self.raw)
        self.assertEqual([x["quality"] for x in edits], ["atf:saga"] * 4 + ["atf:du"] * 2)
        self.assertEqual(sum(x["added"] for x in edits), 2)
        self.assertEqual(len(self.record["qualifications"][0]["targets"]), 8)

    def test_reject_crossing_the_switch(self):
        self.plan[-1]["ref"] = self.plan[0]["ref"]
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            shared_heading.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.record, before)
