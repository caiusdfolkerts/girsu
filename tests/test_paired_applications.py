from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import paired_applications as replay
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class PairedApplications(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. a\n2. b\n3. c\n4. giri3 d\n5. kiszib3 e\n"
        b = RecordBuilder("P999998", self.raw)
        words = [[5, ["giri3", "d"]], [6, ["kiszib3", "e"]]]
        marks = [b.anchor(n, 0, 2) for n, _ in words]
        refs = [b.mention("person", [b.anchor(n, 1, 2)], "body", tokens[-1]) for n, tokens in words]
        roles = ["intermediary", "document_party"]
        targets, rows = [], []
        for i in (1, 2, 3):
            links = [dict(id=f"link{i}_{j}", role=roles[j] if i == 3 else None,
                          ref=refs[j], evidence=[marks[j]]) for j in (0, 1)]
            b.record["entries"].append(dict(id=f"e{i}", participants=links, kind="detail",
                                             part_id="body", evidence=[b.anchor(i + 1, 0, 1)]))
            if i < 3:
                rows.append([f"e{i}", links[0]["id"], links[1]["id"]])
                targets.extend(dict(record_id=z["id"], field="/role") for z in links)
        options = [dict(id=f"opt{i}", assignments=[
            dict(target=t, value=roles[j % 2] if i else None) for j, t in enumerate(targets)
        ]) for i in (0, 1)]
        qid = b.qualify(targets, "ambiguous", ["meaning"], "Earlier extension uncertain.", marks,
                        null_reason="unresolved", alternatives=dict(exhaustive=False, options=options))
        self.r = b.record
        self.ix = local_index(self.r)
        self.q = self.ix[qid]
        self.plan = [dict(claim=qid, refs=refs, near="e3", rows=rows, scopes=[[], ["e1", "e2"]],
                          clear=["link3_0", "link3_1"], words=words, captions=[["giri3 d"], ["kiszib3 e"]],
                          reason="The roles describe the two captions alone.")]

    def apply(self):
        pin = (digest(encode(self.r)), deepcopy(self.plan))
        with patch.object(replay, "decisions", return_value={"P999998": pin}):
            replay.repair(self.r, self.plan, self.raw)

    def test_scopes_and_distinct_roles(self):
        prior = deepcopy(self.ix["e3"])
        self.apply()
        self.assertEqual(self.ix["e3"], prior)
        self.assertEqual([z["ref"] for z in self.ix["e1"]["participants"]], [None, None])
        self.assertEqual([z["role"] for z in self.ix["e1"]["participants"]], ["intermediary", "document_party"])
        options = self.q["alternatives"]["options"]
        self.assertTrue(all(t["field"] == "/ref" for t in self.q["targets"]))
        self.assertEqual([a["value"] for a in options[0]["assignments"]], [None] * 4)
        self.assertEqual([a["value"] for a in options[1]["assignments"]], self.plan[0]["refs"] * 2)

    def test_single_party_change_rejected_before_edit(self):
        self.q["alternatives"]["options"][-1]["assignments"][-1]["value"] = None
        before = deepcopy(self.r)
        self.assertRaisesRegex(ValueError, "changed scope", self.apply)
        self.assertEqual(before, self.r)

    def test_changed_near_clause_rejected(self):
        self.ix["link3_0"]["role"] = "source"
        self.assertRaisesRegex(ValueError, "changed closing captions", self.apply)
