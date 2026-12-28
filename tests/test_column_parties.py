from copy import deepcopy
from unittest import TestCase

from maintenance import column_parties
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ColumnPartyTest(TestCase):
    def setUp(self):
        lines = ["&P999999 = Test"] + ["$ blank space"] * 186
        for n, value in [(54, "1. 2(gesz2) 2(asz)"), (56, "@column 3"), (57, "1. an-ne2"),
                         (115, "2. 2(gesz2) 5(asz)"), (116, "@column 5"),
                         (182, "1. 4(gesz2) 3(u) 2(asz)"), (183, "@reverse"),
                         (184, "@column 1"), (187, "3. lu2-{d}[nin-szubur]")]:
            lines[n - 1] = value
        self.raw = ("\n".join(lines) + "\n").encode()
        b = RecordBuilder("P999999", self.raw)
        self.r, self.steps = b.record, []
        ev = {n: b.anchor(n, 0, len(lines[n - 1].split()) - 1) for n in (54, 57, 115, 182, 187)}
        for n, p in ((54, 57), (182, 187)):
            ref = b.add("mentions", dict(evidence=[ev[p]], kind="person", literal=lines[p - 1].split()[1]))
            link = dict(id="link" + str(n), evidence=[ev[p]], role="associated_person", ref=ref)
            e = b.add("entries", dict(kind="detail", participants=[link], evidence=[ev[n]],
                      action=dict(type="reference", state="referenced"), measurements=[dict(adopted=None)]))
            q = b.qualify([dict(record_id=e, field="/kind")], "well_supported", ["meaning"],
                          "Scope unresolved.", [ev[n]])
            self.steps.append(dict(entry=e, link=link["id"], claim=q, party=ref,
                                   evidence=list(ev.values()), reason="Possible summary."))
        for s in self.steps:
            s["pin"] = column_parties.binding(self.r, s)

    def test_exact_candidates(self):
        before = deepcopy(self.r)
        edits = column_parties.repair(self.r, self.steps, self.raw)
        ix = local_index(self.r)
        for edit in edits:
            q = ix[edit["assessment"]]
            self.assertFalse(q["alternatives"]["exhaustive"])
            option, = q["alternatives"]["options"]
            for assignment in option["assignments"]:
                t = assignment["target"]
                self.assertIsNone(ix[t["record_id"]][t["field"][1:]])
                ix[t["record_id"]][t["field"][1:]] = assignment["value"]
        self.assertEqual(self.r["entries"], before["entries"])
        self.assertEqual(self.r["mentions"], before["mentions"])
        self.assertEqual(self.r["qualifications"][:2], before["qualifications"])

    def test_other_party(self):
        self.steps[1]["party"] = self.steps[0]["party"]
        self.steps[1]["pin"] = column_parties.binding(self.r, self.steps[1])
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            column_parties.repair(self.r, self.steps, self.raw)
        self.assertEqual(self.r, before)
