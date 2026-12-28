"""Independent synthetic predecessor for the marginal scope replay."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import _witness, line_tokens, local_index

from maintenance import marginal_scope as replay


class MarginTests(TestCase):
    def setUp(self):
        sid = "P102266"
        lines = [f"&{sid} = Synthetic"] + ["#"] * 34 + [
            "1. szunigin 4(asz) gur", "2. ugula ur-{d}ig-alim",
            "3. gu4 {d}nin-gesz-zi-da", "4. ku-li sa12-du5 u3",
            "5. ur-{gesz}gigir-ke4 ib2-[gid2]", "6. mu test",
            "@left", "1. [...] 4(asz) <gur> [...] 1(iku) <GAN2>"]
        self.raw = ("\n".join(lines) + "\n").encode()
        self.r = r = RecordBuilder(sid, self.raw).record
        refs = ["ev128", "ev163", "ev168", "ev165", "ev169", "ev171", "ev154"]
        pos = [36, 37, 38, 39, 40, 41, 43]
        words = [[n, line_tokens(lines[n - 1])] for n in pos]
        r["document"]["evidence"] = [dict(id=k, spans=[dict(line=n, token_start=0, token_end=len(tokens))])
                                    for k, (n, tokens) in zip(refs, words, strict=True)]
        r["mentions"] = [dict(id=k, kind="person", literal=name, part_id="part1", evidence=[e])
                          for k, name, e in [("m9", "ur-{d}ig-alim", "ev163"),
                                             ("m10", "ku-li", "ev165"),
                                             ("m11", "ur-{gesz}gigir-ke4", "ev169")]]
        r["relations"] = [dict(id="rel22", subject_id="m9", type="title",
                                value=dict(code="overseer", native_term="ugula"), evidence=["ev163"]),
                           dict(id="rel23", subject_id="m10", type="title", evidence=["ev165"])]
        ox = "gu4 {d}nin-gesz-zi-da"
        for k, host in [("rel42", "entry19"), ("rel43", "entry20"), ("rel45", "entry22")]:
            r["relations"].append(dict(id=k, subject_id=host, type="unclassified", native_label=ox,
                                        value=dict(code="unclassified", native_term=ox), evidence=["ev168"]))
        links = [["entry19", "link67", "link68", "link69", "rel42", "q49"],
                 ["entry20", "link70", "link71", "link72", "rel43", "q50"]]
        for j, (host, lead, first, second, relation, claim) in enumerate(links):
            people = [dict(id=lead, ref="m9", role="supervisor", evidence=["ev163"])]
            for k, ref in [(first, "m10"), (second, "m11")]:
                people.append(dict(id=k, ref=ref, role="unclassified", native_label="ib2-[gid2]",
                                   evidence=["ev165", "ev169"]))
            r["entries"].append(dict(id=host, part_id="part1", evidence=["ev154"],
                                      participants=people, measurements=[dict(id=f"measure{j}", adopted=None)],
                                      dates=[dict(id=f"link{91 + j}", ref="date1", role="document_date",
                                                  evidence=["ev171"])]))
            r["qualifications"].append(dict(id=claim, support="unresolved", impact=["meaning"],
                                             targets=[dict(record_id=f"measure{j}", field="/adopted")],
                                             reasoning_ref=f"reason{49 + j}"))
            r["reasoning"].append(dict(id=f"reason{49 + j}", text="The marginal line has lost context."))
        for k in ["q48", "q52", "q58"]:
            r["qualifications"].append(dict(id=k, support="well_supported", targets=[],
                                             reasoning_ref="reason" + k[1:]))
        r["qualifications"][-1]["targets"] = [dict(record_id="item35", field="/type_id"),
                                                dict(record_id="rel45", field="/value")]
        r["reasoning"].append(dict(id="reason58", text="Prior native wording."))
        literal, _ = _witness(r["document"], self.raw)
        self.step = dict(holder="m9", title="rel22", links=links, words=words,
                         evidence=[[k, literal[k]] for k in refs], prior_note="Prior native wording.",
                         revised_note="Main account affiliation.", reason="The edge scope is uncertain.")
        self.plan = [self.step]
        self.sid = sid

    def replay(self):
        pin = (digest(encode(self.r)), deepcopy(self.plan))
        with patch.object(replay, "decisions", return_value={self.sid: pin}):
            return replay.repair(self.r, self.plan, self.raw)

    def rejected(self, message):
        old = deepcopy(self.r)
        with self.assertRaisesRegex(ValueError, message):
            self.replay()
        self.assertEqual(self.r, old)

    def test_candidate_bundle_and_original_clauses(self):
        old = local_index(deepcopy(self.r))
        edit, = self.replay()
        ix = local_index(self.r)
        q = ix[edit["id"]]
        self.assertEqual(q["support"], "unresolved")
        self.assertFalse(q["alternatives"]["exhaustive"])
        option, = q["alternatives"]["options"]
        self.assertEqual(len(option["assignments"]), 8)
        for k in ["m9", "m10", "m11", "rel22", "rel23", "rel45", "q49", "q50", "link91", "link92"]:
            self.assertEqual(old[k], ix[k])
        for k in ["rel42", "rel43"] + edit["created"]:
            self.assertIsNone(ix[k]["subject_id"])
        for k in edit["created"]:
            self.assertIn("ku-li sa12-du5", ix[k]["native_label"])
            self.assertIn("ur-{gesz}gigir-ke4", ix[k]["native_label"])
        for k in ["link67", "link70"]:
            self.assertIsNone(ix[k]["ref"])
            self.assertIsNone(ix[k]["role"])
        for k in ["link68", "link69", "link71", "link72"]:
            self.assertNotIn(k, ix)

    def test_unrelated_edge_and_date_protected(self):
        self.step["words"][-1][1][0] = "other"
        self.rejected("changed marginal context")
        self.step["words"][-1][1][0] = "[...]"
        local_index(self.r)["link91"]["role"] = "reference_date"
        self.rejected("changed marginal assignment")

    def test_competing_role_and_native_statement(self):
        ix = local_index(self.r)
        ix["link69"]["ref"] = "m10"
        self.rejected("changed marginal assignment")
        ix["link69"]["ref"] = "m11"
        ix["rel43"]["subject_id"] = "entry22"
        self.rejected("changed marginal assignment")
        ix["rel43"]["subject_id"] = "entry20"
        ix["q48"]["targets"].append(dict(record_id="link67", field="/role"))
        self.rejected("competing assessment")

    def test_exact_predecessor_and_atomicity(self):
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
