from copy import deepcopy
from unittest import TestCase

from maintenance import proposed_readings
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ProposedReadingTests(TestCase):
    def make(self):
        raw = (b"&P999998 = test\n@tablet\n1. 5(u) masz2#\n2. 4(u) masz2-gal\n"
               b"3. gu4-e#-us2-sa [...]\n4. 6(disz) sila4 gaba\n5. [... udu 1(disz) sila3-ta]\n")
        ed = RecordBuilder("P999998", raw, document_type="account")
        r = ed.record
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                         line_ranges=[dict(start=2, end=8)])]
        steps = []
        for n, word, prior, label, mode in [(3, "masz2#", "goat", "damaged", "adopt"),
                                             (7, "[... udu", "sheep", "restored", "hold")]:
            key = "item" + str(n)
            start = 1 if n == 3 else 0
            refs = [ed.anchor(n, 1, 2)]
            item = dict(id=key, type_id=prior, designation=refs)
            r["entries"].append(dict(id="e" + str(n), kind="detail", items=[item], evidence=refs))
            target = dict(record_id=key, field="/type_id")
            claim = ed.qualify([target], "ambiguous", ["meaning"], "Proposed animal class.", refs)
            mark = [label, [dict(line=n, token_start=start, token_end=2)], word]
            steps.append(dict(claim=claim, target=target, prior=prior, mode=mode, line=n,
                              lines=[4, n], marks=[mark], text="The head and count have separate support."))
        for n in (5, 6):
            r["entries"].append(dict(id="e" + str(n), kind="group", evidence=[ed.anchor(n, 0, 2)]))
        refs = [ed.anchor(5, 0, 2)]
        scope = ["e5", "e6"]
        rel = dict(id="r1", type="unclassified", subject_id="e5", scope_refs=scope,
                   native_label="gu4-e#-us2-sa [...]", value=None, evidence=refs)
        r["relations"].append(rel)
        target = dict(record_id="r1", field="/scope_refs")
        claim = ed.qualify([dict(record_id="r1", field="/value"), target], "ambiguous", ["meaning"],
                           "Broken caption and provisional attachment.", refs, null_reason="unresolved")
        steps.append(dict(claim=claim, target=target, prior=scope.copy(), host="e5", mode="scope", line=5,
                          lines=[5, 6], options=[scope.copy()], text="The extension to the lambs is open."))
        for step in steps:
            step["pin"] = proposed_readings._pin(r, local_index(r), step)
        return r, steps, raw

    def test_separate_printed_condition_from_adoption(self):
        r, plan, raw = self.make()
        proposed_readings.repair(r, plan, raw)
        ix = local_index(r)
        self.assertEqual(ix["item3"]["type_id"], "goat")
        self.assertEqual(ix["q1"]["support"], "well_supported")
        self.assertEqual(ix["q1"]["reading_marks"][0]["condition"], "damaged")
        self.assertIsNone(ix["item7"]["type_id"])
        self.assertEqual(ix["q2"]["null_reason"], "unresolved")
        option, = ix["q2"]["alternatives"]["options"]
        self.assertEqual(option["assignments"], [dict(target=plan[1]["target"], value="sheep")])
        self.assertNotIn("q1", r["document"]["important_uncertainty"])

    def test_scope_extension_does_not_change_caption_reading(self):
        r, plan, raw = self.make()
        original = deepcopy(r["qualifications"][-1])
        event, = proposed_readings.repair(r, plan[-1:], raw)
        ix = local_index(r)
        self.assertEqual(ix["r1"]["scope_refs"], ["e5"])
        self.assertEqual(ix["q3"], dict(original, targets=original["targets"][:1]))
        q = ix[event["assessment"]]
        self.assertEqual(q["targets"], [plan[2]["target"]])
        self.assertFalse(q["alternatives"]["exhaustive"])
        option, = q["alternatives"]["options"]
        self.assertEqual(option["assignments"], [dict(target=plan[2]["target"], value=["e5", "e6"])])

    def test_stale_witness_or_changed_option_does_not_partly_apply(self):
        r, plan, raw = self.make()
        old = deepcopy(r)
        for changes, data in ((plan, raw + b"\n"), (plan + plan[:1], raw),
                              (plan[:2] + [dict(plan[2], options=[["e6"]])], raw)):
            with self.assertRaises(ValueError):
                proposed_readings.repair(r, changes, data)
            self.assertEqual(r, old)
        proposed_readings.repair(r, plan, raw)
        with self.assertRaises(ValueError):
            proposed_readings.repair(r, plan, raw)
