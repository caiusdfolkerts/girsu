from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import direction_signs as module
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class DirectionSignTests(TestCase):
    def fixture(self, phrase="ki ur-mes-[ta]", role="source", sign="ta"):
        self.raw = ("&P111159 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    "1. 1(asz) sze gur\n2. " + phrase + "\n3. szu ba-ti\n").encode()
        b = self.editor = RecordBuilder("P111159", self.raw, document_type="receipt")
        self.r = b.record
        self.words = phrase.split()
        ref = b.anchor(6, 0, len(self.words))
        m = b.mention("person", [b.anchor(6, 1, len(self.words))], "tablet", None)
        p = self.party = b.link(m, role, [ref])
        self.r["entries"].append(dict(id="e1", part_id="tablet", kind="detail",
                                      participants=[p], evidence=[ref]))
        self.step = dict(line=6, index=len(self.words) - 1, token=self.words[-1], sign=sign,
                         role=role, mention=m, links=[p["id"]], peers=[],
                         text="The marked ending supplies the direction.",
                         context=[[6, self.words], [7, ["szu", "ba-ti"]]])
        self.pin()

    def pin(self):
        self.step.pop("pin", None)
        self.step["pin"] = digest(encode([digest(encode(self.r)), self.step]))

    def reject(self):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            module.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, prior)

    def test_exact_direction(self):
        for phrase, role, sign, start, condition in (
                ("ki ur-mes-[ta]", "source", "ta", 1, "restored"),
                ("[ki x x x-ta]", "source", "ta", 0, "restored"),
                ("mu ur-mes-<sze3>", "beneficiary", "sze3", 1, "editorial_correction")):
            self.fixture(phrase, role, sign)
            before = deepcopy(self.r)
            event, = module.repair(self.r, [self.step], self.raw)
            x = local_index(self.r)
            q = x[event["assessment"]]
            self.assertEqual(q["support"], "well_supported")
            self.assertEqual(q["impact"], ["evidence_dependence"])
            self.assertEqual(q["targets"], [dict(record_id=self.party["id"], field="/role")])
            self.assertEqual(q["reading_marks"], [dict(evidence_ref=event["mark"], condition=condition)])
            self.assertEqual(x[event["mark"]]["spans"],
                             [dict(line=6, token_start=start, token_end=len(self.words))])
            for key in ("mentions", "entries", "relations"):
                self.assertEqual(self.r[key], before[key])
            self.reject()

    def test_wrong_sign_or_unrelated_damage(self):
        for phrase in ("ki ur-[mes]-ta", "ki ur-mes-ta", "ki ur-mes-ta#",
                       "ki ur-mes-<<ta>>", "ki ur-mes-ta]", "ki ur-mes-[ra]"):
            self.fixture(phrase)
            self.reject()
        self.fixture("ki ur-mes-[ta]", "beneficiary")
        self.reject()

    def test_context_and_existing_assessment(self):
        self.fixture()
        self.step["text"] = "Unreviewed explanation."
        self.reject()
        self.fixture()
        self.step["context"][1][1] = ["ki", "ur-mes-ta"]
        self.pin()
        self.reject()
        self.fixture()
        self.party["evidence"] = [self.editor.anchor(6, 0, 1)]
        self.pin()
        self.reject()
        self.fixture()
        self.editor.qualify([dict(record_id="e1", field="/participants")], "ambiguous",
                            ["meaning"], "Party scope uncertain.", self.party["evidence"])
        self.pin()
        self.reject()

    def test_changed_comparison(self):
        self.fixture()
        raw = b"&P111160 = example\n1. ki ur-mes-ta\n"
        v = dict(sha256=digest(raw), bytes=len(raw), encoding="utf-8")
        self.step["peers"] = [["P111160", v, [[2, ["ki", "ur-mes-ta"]]]]]
        self.pin()
        with patch.object(module, "comparison_witnesses",
                          return_value={("P111160", v["sha256"]): raw + b"\n"}):
            self.reject()
