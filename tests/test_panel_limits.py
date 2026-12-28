from copy import deepcopy
from unittest import TestCase

from maintenance import panel_limits
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class PanelLimitTests(TestCase):
    def setUp(self):
        self.raw = (b"&P123456 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 3(disz) gu4\n2. du-du engar\n3. ugula ur-mes\n"
                    b"4. la2-ia3 7(disz) gu4\n5. gub-ba libir-am3\n")
        b = RecordBuilder("P123456", self.raw, document_type="account")
        b.coverage("complete")
        self.r = r = b.record
        self.refs = [b.anchor(i, 0, n) for i, n in enumerate((2, 2, 2, 3, 2), 5)]
        for n, k in enumerate(self.refs, 1):
            r["entries"].append(dict(id=f"e{n}", evidence=[k], kind="group", part_id="part1"))
        for n, label, scope in [(2, "du-du engar", ["e4"]),
                                (4, "la2-ia3 7(disz) gu4", ["e1"]),
                                (5, "gub-ba libir-am3", ["e1", "e4"])]:
            r["relations"].append(dict(id=f"r{n}", evidence=[self.refs[n - 1]],
                                       type="unclassified", native_label=label,
                                       subject_id=f"e{n}", scope_refs=scope))
        r["relations"].append(dict(id="ref1", type="unclassified", subject_id="e2", object_id=None))
        def options(key, rel, field, values):
            target = dict(record_id=rel, field=field)
            choices = [dict(id=key + str(i), assignments=[dict(target=target, value=v)])
                       for i, v in enumerate(values)]
            r["reasoning"].append(dict(id="why" + key, evidence_refs=self.refs, premise_refs=[],
                                       text="Earlier caption."))
            r["qualifications"].append(dict(id=key, support="ambiguous", targets=[target],
                                            reasoning_ref="why" + key, impact=["meaning"],
                                            alternatives=dict(exhaustive=False, options=choices)))
        options("q2", "ref1", "/object_id", ["e1", "e2"])
        options("q5", "r5", "/scope_refs", [["e1", "e4"], ["e3"]])
        qid = b.qualify([dict(record_id="r5", field="/scope_refs")], "well_supported",
                        ["meaning"], "Earlier scope.", self.refs)
        self.plan = [dict(rel="r2", scope=[], claim="q2", mode="candidate"),
                     dict(rel="r4", scope=["e4"], claim="limit4", mode="local"),
                     dict(rel="r5", scope=["e4"], claim=qid, mode="stock", branch="q5", other=["e3"])]
        for step in self.plan:
            step.update(text="Separate the two groups.", refs=self.refs)
            step["pin"] = panel_limits.binding(local_index(r), step)

    def reject(self):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            panel_limits.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r, before)

    def test_scopes_and_alternatives(self):
        ix = local_index(self.r)
        original = deepcopy(ix["q2"])
        panel_limits.repair(self.r, self.plan, self.raw)
        self.assertNotIn("scope_refs", ix["r2"])
        self.assertEqual(ix["q2"], original)
        self.assertEqual(ix["r4"]["scope_refs"], ["e4"])
        options = ix["q5"]["alternatives"]["options"]
        self.assertEqual(ix["r5"]["scope_refs"], ["e4"])
        self.assertEqual([o["assignments"][0]["value"] for o in options], [["e4"], ["e3"]])
        self.reject()

    def test_stale_review(self):
        self.plan[1]["text"] = "Another decision."
        self.reject()

    def test_changed_branch_is_atomic(self):
        local_index(self.r)["q5"]["alternatives"]["options"][1]["assignments"][0]["value"] = ["e2"]
        self.reject()

    def test_duplicate(self):
        self.plan.append(self.plan[0])
        self.reject()

    def test_unrelated_scope(self):
        step = self.plan[1]
        step["scope"] = ["e3"]
        step["pin"] = panel_limits.binding(local_index(self.r), step)
        self.reject()

    def test_wrong_witness(self):
        self.raw += b"\n"
        self.reject()
