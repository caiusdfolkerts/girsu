from copy import deepcopy
from unittest import TestCase

from maintenance import caption_assessments as captions
from maintenance.author import RecordBuilder
from maintenance.validator import _witness, local_index


class CaptionAssessmentTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. a-sza3 da-ze2#\n"
                    b"2. a-sza3 da-ze2\n3. a-sza3 nin#-[...]\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        self.refs = [b.anchor(n, 0, 2) for n in (2, 3, 4)]
        self.keys = [b.mention("place", [ref], "part", key)
                     for ref, key in zip(self.refs, (None, "a-sza3 da-ze2", None), strict=True)]
        self.qids = []
        for pos in (0, 2):
            target = dict(record_id=self.keys[pos], field="/search_form")
            self.qids.append(b.qualify([target], "unresolved", ["meaning"],
                                      "The personal name is incomplete.", [self.refs[pos]], [],
                                      null_reason="unreadable"))
        self.plan = [dict(mention=self.keys[0], claim=self.qids[0], parallels=[self.keys[1]],
                          text="The marked final ze2 matches the intact field name.",
                          context=[], value="a-sza3 da-ze2"),
                     dict(mention=self.keys[2], claim=self.qids[1], parallels=[],
                          text="The field designation ends in a gap.",
                          context=[], value=None, null_reason="unreadable")]
        self.bind()

    def bind(self):
        idx = local_index(self.r)
        literals, _ = _witness(self.r["document"], self.raw)
        for step in self.plan:
            step["binding"] = captions._binding(self.r, idx, step, literals)

    def rejected(self):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            captions.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r, old)

    def test_select_only_the_complete_marked_spelling(self):
        edits = captions.repair(self.r, self.plan, self.raw)
        idx = local_index(self.r)
        self.assertEqual([e["id"]for e in edits], [self.keys[0], self.keys[2]])
        self.assertEqual(idx[self.keys[0]]["search_form"], "a-sza3 da-ze2")
        self.assertIsNone(idx[self.keys[2]]["search_form"])
        self.assertEqual(idx[self.qids[0]]["support"], "well_supported")
        self.assertEqual(idx[self.qids[1]]["null_reason"], "unreadable")
        self.assertEqual(self.r["document"]["important_uncertainty"], [self.qids[1]])
        for pos, conditions in enumerate((["damaged"], ["damaged", "unreadable"])):
            marks = idx[self.qids[pos]]["reading_marks"]
            self.assertEqual([m["condition"] for m in marks], conditions)
            self.assertTrue(all(idx[m["evidence_ref"]]["spans"][0]["token_start"] == 1
                                for m in marks))
        self.rejected()

    def test_preserve_broad_prior_citation_and_marks(self):
        idx = local_index(self.r)
        old = dict(evidence_ref=self.refs[2], condition="damaged")
        idx[self.qids[1]]["reading_marks"] = [old]
        self.bind()
        captions.repair(self.r, self.plan, self.raw)
        self.assertIn(old, idx[self.qids[1]]["reading_marks"])
        self.assertIn(self.refs[2], idx[idx[self.qids[1]]["reasoning_ref"]]["evidence_refs"])

    def test_missing_sign_or_changed_comparator_rejected_before_mutation(self):
        self.plan[1]["value"] = "a-sza3 nin-gu"
        self.rejected()
        self.setUp()
        local_index(self.r)[self.keys[1]]["search_form"] = "a-sza3 other"
        self.bind()
        self.rejected()

    def test_changed_reason_and_new_competing_branch(self):
        idx = local_index(self.r)
        idx[idx[self.qids[1]]["reasoning_ref"]]["text"] += " Revised."
        self.rejected()
        self.setUp()
        local_index(self.r)[self.qids[1]]["alternatives"] = dict(exhaustive=False, options=[{}])
        self.bind()
        self.rejected()

    def test_no_silent_change_in_extent_or_marked_source(self):
        self.plan[0]["value"] = "da-ze2"
        self.rejected()
        self.setUp()
        self.raw = self.raw.replace(b"da-ze2#", b"da-ze2?")
        self.rejected()
        self.setUp()
        self.plan[1]["text"] = " "
        self.rejected()
