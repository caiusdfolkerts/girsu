from copy import deepcopy
from unittest import TestCase

from maintenance import caption_candidates as cc
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CaptionCandidateTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. dub-sar i7-ba#-me\n2. lu2?-ba-ta\n"
        editor = RecordBuilder("P999998", self.raw)
        head, name = editor.anchor(2, 0, 2), editor.anchor(3, 0, 1)
        group = editor.mention("collective", [head], "part", "dub-sar i7-ba")
        actor = editor.mention("person", [name], "part", "lu2-ba")
        link = editor.link(actor, "source", [name])
        entry = editor.add("entries", dict(participants=[link], group_members=[group]), "entry")
        slots = [dict(record_id=k, field="/search_form") for k in (group, actor)]
        joint = editor.qualify([slots[0], dict(record_id=entry, field="/group_members")],
                               "ambiguous", ["meaning"], "Heading and group.", [head])
        spelling = editor.qualify([slots[1]], "ambiguous", ["meaning"], "Name.", [name])
        ending = editor.qualify([slots[1]], "well_supported", ["meaning"], "Ending.", [name])
        attach = editor.qualify([dict(record_id=link["id"], field="/ref")], "ambiguous",
                                ["meaning"], "Attachment.", [name])
        self.record = editor.record
        self.plan = [dict(mention=group, claim=joint, text="The ending is damaged.",
                          notes={joint: "The heading groups the visible postings."}),
                     dict(mention=actor, claim=spelling, ending=ending,
                          notes={spelling: "The first sign is queried.",
                                 ending: "The source ending is clear.",
                                 attach: "The source remains attached here."})]
        ix = local_index(self.record)
        for step in self.plan:
            step["pin"] = cc.binding(self.record, ix, step)

    def test_only_the_spellings_are_candidates(self):
        record = deepcopy(self.record)
        changes = cc.repair(record, self.plan, self.raw)
        ix = local_index(record)
        self.assertEqual(self.record["entries"], record["entries"])
        for change in changes:
            self.assertIsNone(ix[change["id"]]["search_form"])
            q = ix[change["candidate"]]
            self.assertEqual(q["null_reason"], "unresolved")
            self.assertFalse(q["alternatives"]["exhaustive"])
            option, = q["alternatives"]["options"]
            self.assertEqual(option["assignments"], [dict(target=dict(
                record_id=change["id"], field="/search_form"), value=change["prior"])])
        self.assertEqual(ix["q1"]["targets"], [dict(record_id="entry1", field="/group_members")])
        self.assertEqual(ix["q3"]["targets"], [dict(record_id="link1", field="/role")])
        self.assertEqual(ix["q4"]["support"], "well_supported")
        self.assertEqual(ix["q4"]["targets"], [dict(record_id="link1", field="/ref")])
        with self.assertRaises(ValueError):
            cc.repair(record, self.plan, self.raw)

    def test_reject_drift_without_partial_changes(self):
        for key, update in (("link1", dict(role="recipient")), ("q3", dict(support="ambiguous")),
                            ("m1", dict(search_form="dub-sar")), ("reason4", dict(text="Revised."))):
            record = deepcopy(self.record)
            local_index(record)[key].update(update)
            before = deepcopy(record)
            with self.assertRaises(ValueError):
                cc.repair(record, self.plan, self.raw)
            self.assertEqual(record, before)

    def test_competing_claim_duplicate_and_stale_original(self):
        for steps, raw in ((self.plan, self.raw + b" "), (self.plan * 2, self.raw)):
            with self.assertRaises(ValueError):
                cc.repair(self.record, steps, raw)
        self.record["qualifications"].append(dict(id="another", reasoning_ref="other",
            targets=[dict(record_id="m2", field="/search_form")]))
        with self.assertRaises(ValueError):
            cc.repair(self.record, self.plan, self.raw)
