from copy import deepcopy
from unittest import TestCase

from maintenance import menu_parties
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class MenuPartyTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = test\n@tablet\n1. 2(disz) sila3 kasz\n2. 1(disz) sila3 ninda\n3. a-tu\n4. zi-ga\n"
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = editor.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=7)])]
        name = editor.anchor(5, 0, 1)
        m = editor.mention("person", [name], "tablet", "a-tu")
        self.links = []
        for n in (3, 4):
            ref = editor.anchor(n, 0, 3)
            p = editor.link(m, "associated_person", [name])
            self.links.append(p["id"])
            r["entries"].append(dict(id="entry" + str(n), part_id="tablet", kind="detail",
                                     evidence=[ref], participants=[p],
                                     measurements=[dict(id="measure" + str(n), evidence=[ref])]))
        step = dict(first=self.links[0], links=self.links, lines=[3, 4, 5, 6],
                    text="The two portions close with A-tu before zi-ga.")
        step["pin"] = menu_parties._pin(r, step)
        self.plan = [step]

    def test_pair_keeps_both_postings(self):
        original = deepcopy(self.record)
        event, = menu_parties.repair(self.record, self.plan, self.raw)
        x = local_index(self.record)
        q = x[event["assessment"]]
        self.assertEqual(q["targets"], [dict(record_id=k, field="/role") for k in self.links])
        self.assertEqual([x[k]["role"] for k in self.links], ["beneficiary", "beneficiary"])
        note = x[q["reasoning_ref"]]
        self.assertEqual([x[k]["spans"][0]["line"] for k in note["evidence_refs"]], [3, 4, 5, 6])
        for e, prior in zip(self.record["entries"], original["entries"], strict=True):
            self.assertEqual(e["measurements"], prior["measurements"])
        with self.assertRaises(ValueError):
            menu_parties.repair(self.record, self.plan, self.raw)

    def test_witness_and_plan_bound(self):
        for raw, plan in ((self.raw + b"\n", self.plan),
                          (self.raw, [dict(self.plan[0], text="A different claim.")]),
                          (self.raw, [dict(self.plan[0], links=self.links[:1])])):
            with self.assertRaises(ValueError):
                menu_parties.repair(deepcopy(self.record), plan, raw)

    def test_competing_role_and_wrong_scope(self):
        for change in ("competing", "scope", "dispute"):
            r = deepcopy(self.record)
            step = deepcopy(self.plan[0])
            if change == "competing":
                r["entries"][1]["participants"][0]["role"] = "recipient"
            elif change == "scope":
                step["lines"] = [3, 5, 6]
            else:
                r["qualifications"].append(dict(id="q1", support="ambiguous",
                                                targets=[dict(record_id=self.links[1], field="/role")]))
            step["pin"] = menu_parties._pin(r, step)
            before = deepcopy(r)
            with self.assertRaises(ValueError):
                menu_parties.repair(r, [step], self.raw)
            self.assertEqual(r, before)
