"""Tests for an extended common caption and an independent near association."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import posting_references as replay
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class PostingReferences(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. a\n2. b\n3. giri3 c\n"
        b = RecordBuilder("P999998", self.raw)
        ev = b.anchor(4, 0, 2)
        ref = b.mention("person", [b.anchor(4, 1, 2)], "body", "c")
        for i in (1, 2):
            link = dict(id=f"link{i}", ref=ref, role=None, evidence=[ev])
            b.record["entries"].append(dict(id=f"e{i}", kind="detail", participants=[link],
                                             evidence=[b.anchor(i + 1, 0, 1)], part_id="body"))
        targets = [dict(record_id=k, field="/role") for k in ("link1", "link2")]
        opts = [dict(id="o1", assignments=[dict(target=targets[1], value="intermediary")]),
                dict(id="o2", assignments=[dict(target=t, value="intermediary") for t in targets])]
        qid = b.qualify(targets, "ambiguous", ["meaning"], "Earlier extension uncertain.", [ev],
                        null_reason="unresolved", alternatives=dict(exhaustive=False, options=opts))
        self.r = b.record
        self.ix = ix = local_index(self.r)
        self.q = ix[qid]
        bound = [self.q, ix[self.q["reasoning_ref"]], ix["e1"], ix[ref]]
        self.plan = [dict(claim=qid, basis="The second posting is nearer.", words=[[4, ["giri3", "c"]]],
                          links=[["e1", "participants", "link1", ref]], binding=digest(encode(bound)))]
        self.ref = ref
        self.pin = {"P999998": (digest(encode(self.r)), deepcopy(self.plan))}

    def apply(self):
        with patch.object(replay, "decisions", return_value=self.pin):
            replay.repair(self.r, self.plan, self.raw)

    def test_only_extension_moves_into_its_option(self):
        self.apply()
        self.assertIsNone(self.ix["link1"]["ref"])
        self.assertEqual(self.ix["link2"]["ref"], self.ref)
        shorter, wider = self.q["alternatives"]["options"]
        self.assertEqual(len(shorter["assignments"]), 1)
        self.assertEqual(wider["assignments"][-1], dict(
            target=dict(record_id="link1", field="/ref"), value=self.ref))
        self.assertRaises(ValueError, self.apply)

    def test_changed_role_or_coverage_is_rejected(self):
        self.ix["link1"]["role"] = "source"
        self.assertRaises(ValueError, self.apply)
        self.ix["link1"]["role"] = None
        self.q["alternatives"]["options"].reverse()
        self.assertRaises(ValueError, self.apply)
        self.assertEqual(self.ix["link1"]["ref"], self.ref)

    def test_changed_plan_rejected(self):
        self.plan[0]["links"][0][2] = "link2"
        self.assertRaises(ValueError, self.apply)
        self.assertEqual(self.ix["link2"]["ref"], self.ref)
