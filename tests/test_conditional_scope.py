"""Synthetic fixtures for anchored conditional scopes."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import _witness, line_tokens, local_index

from maintenance import conditional_scope as replay


class ScopeTests(TestCase):
    def prepare(self, sid, rows):
        lines = [f"&{sid} = Synthetic"] + ["#"] * (max(rows) - 1)
        for n, (key, text) in rows.items():
            lines[n - 1] = "1. " + text
        self.raw = ("\n".join(lines) + "\n").encode()
        self.r = r = RecordBuilder(sid, self.raw).record
        words = [[n, line_tokens(lines[n - 1])] for n in rows]
        r["document"]["evidence"] = [dict(id=rows[n][0], spans=[dict(line=n, token_start=0,
                                    token_end=len(tokens))]) for n, tokens in words]
        literal, _ = _witness(r["document"], self.raw)
        self.step = dict(words=words, evidence=[[k, literal[k]] for k, text in rows.values()],
                         reason="Retain the conditional reading.")
        self.sid = sid
        self.plan = [self.step]

    def uncertain(self, claim, targets):
        q = dict(id=claim, support="ambiguous", impact=["meaning"], targets=targets,
                 reasoning_ref="note")
        note = dict(id="note", evidence_refs=[x[0] for x in self.step["evidence"]],
                    premise_refs=[], text="Original conditional scope.")
        self.r["reasoning"].append(note)
        self.r["qualifications"].append(q)
        self.step.update(claim=claim, old_targets=deepcopy(targets), prior_note=note["text"],
                         old_evidence=deepcopy(note["evidence_refs"]))

    def replay(self):
        pin = (digest(encode(self.r)), deepcopy(self.plan))
        with patch.object(replay, "decisions", return_value={self.sid: pin}):
            return replay.repair(self.r, self.plan, self.raw)

    def rejected(self, message):
        old = deepcopy(self.r)
        with self.assertRaisesRegex(ValueError, message):
            self.replay()
        self.assertEqual(self.r, old)

    def intermediary(self):
        self.prepare("P110899", {26: ("ev50", "[giri3?] szu-i3-li2 [...]"),
                                 39: ("ev85", "giri3 szu-i3-li2")})
        link = dict(id="link23", role="intermediary", ref="m14", evidence=["ev50"])
        self.r["entries"].append(dict(id="entry8", kind="detail", participants=[link],
                                      evidence=["ev50"], part_id="tablet"))
        self.uncertain("q16", [dict(record_id="entry8", field="/participants")])
        self.step.update(mode="party", key="link23", entry="entry8",
                         fields=["role"], values=["intermediary"])

    def test_intermediary_only_role_is_conditional(self):
        self.intermediary()
        edit, = self.replay()
        ix = local_index(self.r)
        self.assertIsNone(ix["link23"]["role"])
        self.assertEqual(ix["link23"]["ref"], "m14")
        q = ix["q16"]
        self.assertEqual(q["targets"], [dict(record_id="link23", field="/role")])
        self.assertEqual(q["alternatives"]["options"][0]["assignments"][0]["value"], "intermediary")
        self.assertEqual(edit["prior"], dict(role="intermediary"))

    def test_changed_role_or_qualification_rejected(self):
        self.intermediary()
        self.step["words"][-1][1][0] = "other"
        self.rejected("changed wording")
        self.step["words"][-1][1][0] = "giri3"
        self.r["qualifications"][0]["support"] = "well_supported"
        self.rejected("changed conditional assessment")
        self.r["qualifications"][0]["support"] = "ambiguous"
        local_index(self.r)["link23"]["role"] = "source"
        self.rejected("changed adopted value")

    def test_family_caption_is_independent_of_group_candidates(self):
        self.prepare("P110605", {59: ("ev19", "lugal-inim-gi-na"), 60: ("ev22", "lu2-e2-an-ka"),
                                 61: ("ev57", "dumu-ni-me"), 62: ("ev25", "ur-{d}nin-gesz-zi-da"),
                                 63: ("ev28", "ur-{d}lu2-lal3"), 64: ("ev58", "dumu lu2-e2-an-ka-me")})
        names = ["m7", "m8", "m9", "m10"]
        for k, ev in zip(names, ["ev19", "ev22", "ev25", "ev28"], strict=True):
            self.r["mentions"].append(dict(id=k, kind="person", literal="lu2-e2-an-ka" if k == "m8" else k,
                                           evidence=[ev]))
        self.r["entries"].append(dict(id="e21", kind="group", group_members=names, evidence=["ev58"]))
        label = "dumu lu2-e2-an-ka-me"
        self.r["relations"].append(dict(id="rel8", type="unclassified", native_label=label,
                                        subject_id="e21", evidence=["ev58"],
                                        value=dict(code="unclassified", native_term=label)))
        self.uncertain("q20", [dict(record_id="rel8", field="/value"),
                               dict(record_id="e21", field="/group_members")])
        self.step.update(mode="family", key="e21", relation="rel8", parent="m8",
                         fields=["group_members"], values=[names])
        edit, = self.replay()
        ix = local_index(self.r)
        self.assertIsNone(ix["e21"]["group_members"])
        self.assertEqual(ix["q20"]["targets"], [dict(record_id="rel8", field="/value")])
        self.assertEqual(ix["rel8"]["value"]["native_term"], label)
        self.assertEqual(ix[edit["qualification"]]["alternatives"]["options"][0]["assignments"][0]["value"], names)

    def test_conditional_membership_holds_only_member_set(self):
        self.prepare("P205539", {5: ("ev9", "1(disz) udu 1(disz) [1/2(disz) sila3]"),
                                  8: ("ev24", "2(disz) udu"), 11: ("ev34", "3(disz)? udu"),
                                  14: ("ev44", "4(disz) udu"), 18: ("ev54", "szunigin 1(u) udu")})
        keys = ["measure1", "measure6", "measure11", "measure16", "measure21"]
        measures = [dict(id=k, adopted=None if k == "measure11" else {"count": 1}, evidence=[ev])
                    for k, (ev, text) in zip(keys, self.rows(), strict=True)]
        membership = dict(id="membership1", target_measurement_ref="measure21", state="complete",
                          member_measurement_ids=keys[:-1])
        self.r["entries"].append(dict(id="panel", measurements=measures, membership=membership))
        self.uncertain("q25", [dict(record_id="membership1", field="/state"),
                               dict(record_id="membership1", field="/member_measurement_ids")])
        self.step.update(mode="membership", key="membership1",
                         fields=["state", "member_measurement_ids"], values=["complete", keys[:-1]])
        measures[2]["adopted"] = {"count": 3}
        self.rejected("changed conditional rate class")
        measures[2]["adopted"] = None
        self.replay()
        ix = local_index(self.r)
        self.assertEqual(ix["membership1"]["state"], "unresolved")
        self.assertIsNone(ix["membership1"]["member_measurement_ids"])
        self.assertEqual(ix["measure21"]["adopted"], {"count": 1})
        self.assertEqual(ix["q25"]["alternatives"]["options"][0]["assignments"][1]["value"], keys[:-1])

    def rows(self):
        return self.step["evidence"]

    def test_exact_hash_and_atomicity(self):
        self.intermediary()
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
