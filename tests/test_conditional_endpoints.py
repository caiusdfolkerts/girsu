"""Synthetic tests for the pinned proposal replay."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import _witness, line_tokens, local_index

from maintenance import conditional_endpoints as replay


class EndpointTests(TestCase):
    def setUp(self):
        self.sid = "P102653"
        lines = [f"&{self.sid} = Synthetic", "1. parent", "2. child dumu-ni", "3. next dumu-ni"]
        self.raw = ("\n".join(lines) + "\n").encode()
        self.r = r = RecordBuilder(self.sid, self.raw).record
        words = [[i, line_tokens(lines[i - 1])] for i in range(2, 5)]
        r["document"]["evidence"] = [dict(id=f"ev{i}", spans=[dict(line=i, token_start=0,
                                    token_end=len(tokens))]) for i, tokens in words]
        literal, _ = _witness(r["document"], self.raw)
        for i in range(2, 5):
            r["mentions"].append(dict(id=f"m{i}", kind="person", literal=words[i - 2][1][0],
                                      evidence=[f"ev{i}"]))
        for i in (3, 4):
            r["relations"].append(dict(id=f"rel{i}", type="child_of", subject_id=f"m{i}",
                                       object_id="m2", evidence=[f"ev{i}", "ev2"]))
            r["reasoning"].append(dict(id=f"reason{i}", text="Proposed antecedent.",
                                       evidence_refs=["ev2", f"ev{i}"], premise_refs=[]))
            r["qualifications"].append(dict(id=f"q{i}", support="ambiguous", impact=["meaning"],
                                            reasoning_ref=f"reason{i}",
                                            targets=[dict(record_id=f"rel{i}", field="/object_id")]))
        self.step = deepcopy(dict(key="q3", kind="pair", hosts={}, reason="One proposed antecedent.",
                                  objects={x["id"]: x for x in r["mentions"] + r["relations"]},
                                  claims=list(zip(r["qualifications"], r["reasoning"])),
                                  words=words, evidence=[[k, literal[k]] for k in ("ev2", "ev3", "ev4")]))
        self.plan = [self.step]

    def apply(self):
        with patch.object(replay, "decisions", return_value={
                self.sid: (digest(encode(self.r)), deepcopy(self.plan))}):
            return replay.repair(self.r, self.plan, self.raw)

    def rejected(self):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, old)

    def test_paired_antecedent(self):
        edit, = self.apply()
        ix = local_index(self.r)
        for i in (3, 4):
            self.assertIsNone(ix[f"rel{i}"]["object_id"])
            self.assertEqual(ix[f"rel{i}"]["subject_id"], f"m{i}")
        q = ix[edit["qualification"]]
        self.assertFalse(q["alternatives"]["exhaustive"])
        option, = q["alternatives"]["options"]
        self.assertEqual(option["assignments"], edit["prior"])
        self.assertEqual([a["value"] for a in edit["prior"]], ["m2", "m2"])
        self.assertEqual(ix[q["reasoning_ref"]]["premise_refs"], ["reason3", "reason4"])

    def test_changed_word_or_claim(self):
        self.step["words"][-1][1][-1] = "dumu"
        self.rejected()
        self.step["words"][-1][1][-1] = "dumu-ni"
        self.r["qualifications"][0]["support"] = "well_supported"
        self.rejected()

    def test_competing_attachment(self):
        self.r["qualifications"].append(dict(id="q9", targets=[dict(record_id="rel3", field="/object_id")]))
        self.rejected()

    def test_different_antecedents_even_with_updated_snapshots(self):
        self.r["relations"][1]["object_id"] = "m3"
        self.step["objects"]["rel4"]["object_id"] = "m3"
        self.rejected()

    def test_wrong_version_or_source(self):
        with patch.object(replay, "decisions", return_value={self.sid: ("0" * 64, self.plan)}):
            with self.assertRaises(ValueError):
                replay.repair(self.r, self.plan, self.raw)
        self.raw += b" "
        self.rejected()

    def test_no_partial_edits(self):
        self.plan.append(deepcopy(self.step))
        self.plan[-1]["words"][0][1] = ["wrong"]
        self.rejected()
