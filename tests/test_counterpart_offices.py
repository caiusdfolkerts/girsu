"""Synthetic tests of scope, local offices and exact replay guards."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index

from maintenance import counterpart_offices as replay


class CounterpartTests(TestCase):
    def setUp(self):
        self.sid = "P999999"
        self.raw = (f"&{self.sid} = Test\n1. 1(iku) GAN2\n2. sze-bi 1(asz) gur\n"
                    "3. da-da engar\n").encode()
        b = RecordBuilder(self.sid, self.raw)
        self.r = b.record
        self.field = b.anchor(2, 0, 2)
        self.amount = b.anchor(3, 0, 3)
        self.caption = b.anchor(4, 0, 2)
        self.person = b.mention("person", [b.anchor(4, 0, 1)], "tablet", "da-da")
        self.host = dict(id="field", kind="detail", evidence=[self.field], part_id="tablet")
        self.target = dict(id="crop", kind="detail", evidence=[self.amount], part_id="tablet",
                           items=[dict(id="item", native_term_id="atf:sze-bi")],
                           measurements=[dict(id="measure", function="amount")])
        self.link = dict(id="party", role="associated_person", evidence=[self.caption], ref=self.person)
        self.host["participants"] = [self.link]
        self.r["entries"].extend([self.host, self.target])
        self.title = dict(id="office", type="title", evidence=[b.anchor(4, 1, 2)],
                          subject_id=self.person, value=dict(code="farmer", native_term="engar"))
        self.recap = dict(id="recap", type="unclassified", evidence=[self.amount],
                          subject_id="crop", scope_refs=["field"], native_label="sze-bi 1(asz) gur")
        self.r["relations"].extend([self.title, self.recap])
        self.step = dict(entry="crop", holder=self.person, title="office", link="party",
                         host="field", recap="recap", mode="direct", reason="Local farmer caption.",
                         words=[[3, ["sze-bi", "1(asz)", "gur"]], [4, ["da-da", "engar"]]],
                         evidence=[[self.amount, "sze-bi 1(asz) gur"], [self.caption, "da-da engar"]])
        self.plan = [self.step]
        self.builder = b

    def replay(self):
        pin = (digest(encode(self.r)), deepcopy(self.plan))
        with patch.object(replay, "decisions", return_value={self.sid: pin}):
            return replay.repair(self.r, self.plan, self.raw)

    def rejected(self, message):
        old = deepcopy(self.r)
        with self.assertRaisesRegex(ValueError, message):
            self.replay()
        self.assertEqual(self.r, old)

    def test_existing_role_and_amount_are_preserved(self):
        self.target["participants"] = [dict(id="source", evidence=[self.field],
                                           role="source", ref="sender")]
        before = deepcopy(self.r)
        edit, = self.replay()
        ix = local_index(self.r)
        self.assertEqual(ix["crop"]["measurements"], before["entries"][1]["measurements"])
        self.assertEqual(ix["crop"]["participants"][0], before["entries"][1]["participants"][0])
        self.assertEqual(ix[edit["id"]]["role"], "associated_person")
        self.assertEqual(ix[edit["id"]]["ref"], self.person)
        self.assertEqual(self.r["relations"], before["relations"])
        self.assertEqual(ix[edit["qualification"]]["support"], "well_supported")

    def test_shared_line_is_independent_of_numeric_scope(self):
        self.step["mode"] = "shadow"
        self.host["evidence"] = [self.amount]
        self.builder.qualify([dict(record_id="recap", field="/scope_refs")], "unresolved",
                             ["meaning"], "Numerical scope uncertain.", [self.amount])
        edit, = self.replay()
        self.assertEqual(local_index(self.r)[edit["id"]]["ref"], self.person)
        self.assertEqual(self.r["qualifications"][0]["support"], "unresolved")

    def test_scope_retains_original_justification_and_rejects_mismatch(self):
        self.step.update(mode="scope", host="caption", office="closing")
        self.host.pop("participants")
        self.link.update(role="unclassified", native_label="da-da engar")
        self.r["entries"].append(dict(id="caption", kind="group", part_id="tablet",
                                      participants=[self.link], evidence=[self.caption]))
        closing = dict(id="closing", type="unclassified", subject_id="caption",
                       native_label="da-da engar", evidence=[self.caption], scope_refs=["other"])
        self.r["relations"].append(closing)
        q = self.builder.qualify([dict(record_id="closing", field="/scope_refs")], "well_supported",
                                 ["meaning"], "Original scope.", [self.caption])
        self.rejected("changed panel match")
        closing["scope_refs"] = ["field"]
        self.replay()
        ix = local_index(self.r)
        self.assertEqual(ix["closing"]["scope_refs"], ["field", "crop"])
        note = ix[ix[q]["reasoning_ref"]]
        self.assertTrue(note["text"].startswith("Original scope."))
        self.assertIn(self.amount, note["evidence_refs"])
        self.assertNotIn("participants", ix["crop"])

    def test_competing_context(self):
        self.r["entries"].append(dict(id="other", kind="detail", evidence=[self.field],
                                      part_id="tablet"))
        self.recap["scope_refs"].append("other")
        self.rejected("incomplete local attachment")
        self.recap["scope_refs"].pop()
        self.title["scope_refs"] = ["crop"]
        self.rejected("already scoped")
        self.title.pop("scope_refs")
        self.builder.qualify([dict(record_id="party", field="/role")], "ambiguous",
                             ["meaning"], "Competing role.", [self.caption])
        self.rejected("uncertain holder")

    def test_changed_evidence_and_duplicate_decisions(self):
        self.step["words"][-1][1][0] = "different"
        self.rejected("changed or interrupted passage")
        self.step["words"][-1][1][0] = "da-da"
        self.plan.append(deepcopy(self.step))
        self.rejected("duplicate counterpart")

    def test_exact_predecessor_and_plan(self):
        pin = (digest(encode(self.r)), deepcopy(self.plan))
        with patch.object(replay, "decisions", return_value={self.sid: pin}):
            for plan, raw in [(self.plan, self.raw + b" "), ([], self.raw)]:
                old = deepcopy(self.r)
                with self.assertRaises(ValueError):
                    replay.repair(self.r, plan, raw)
                self.assertEqual(self.r, old)
            replay.repair(self.r, self.plan, self.raw)
            old = deepcopy(self.r)
            with self.assertRaises(ValueError):
                replay.repair(self.r, self.plan, self.raw)
            self.assertEqual(self.r, old)
