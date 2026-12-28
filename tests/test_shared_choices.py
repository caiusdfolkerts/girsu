from copy import deepcopy
from unittest import TestCase

from maintenance import shared_choices
from maintenance.author import RecordBuilder


class SharedChoiceTests(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. ki a-a-mu\n2. ki a-a-mu\n"
        b = RecordBuilder("P999998", self.text)
        self.refs = [b.anchor(2, 0, 2)]
        self.later = b.anchor(3, 0, 2)
        self.record = b.record
        self.links = []
        for n in range(3):
            key = f"link{n}"
            self.links.append(dict(id=key, ref="party", role=None, evidence=self.refs))
            target = dict(record_id=key, field="/role")
            options = [dict(id=f"option{n}_{i}", assignments=[dict(target=target, value=role)])
                       for i, role in enumerate(["custodian", "source"])]
            reason = f"reason{n}"
            self.record["reasoning"].append(dict(id=reason, evidence_refs=self.refs, premise_refs=[],
                                                 text="One party with a disputed function."))
            self.record["qualifications"].append(dict(id=f"q{n}", targets=[target], reasoning_ref=reason,
                                                      support="ambiguous", impact=["meaning"], null_reason="unresolved",
                                                      alternatives=dict(options=options, exhaustive=False)))
        self.record["entries"] = [dict(id="entry", participants=self.links)]
        self.step = dict(first="q0", peers=["q1", "q2"], refs=self.refs, basis="One shared ki clause.")

    def apply(self):
        return shared_choices.repair(self.record, [self.step], self.text)

    def test_only_the_shared_readings_and_no_default(self):
        before = deepcopy(self.record)
        self.apply()
        self.assertEqual(self.record["entries"], before["entries"])
        choice, = self.record["qualifications"]
        self.assertEqual(len(choice["targets"]), 3)
        self.assertFalse(choice["alternatives"]["exhaustive"])
        for i, opt in enumerate(choice["alternatives"]["options"]):
            self.assertEqual(opt["assignments"], [q["alternatives"]["options"][i]["assignments"][0]
                                                  for q in before["qualifications"]])
        self.assertEqual(self.record["reasoning"], before["reasoning"][:1])

    def test_do_not_couple_different_occurrences_or_people(self):
        self.links[1]["evidence"] = [self.later]
        with self.assertRaisesRegex(ValueError, "clause"):
            self.apply()
        self.links[1].update(evidence=self.refs, ref="other")
        with self.assertRaisesRegex(ValueError, "incompatible"):
            self.apply()

    def test_distinct_qualifications_remain_independent(self):
        peer = self.record["qualifications"][1]
        opt = peer["alternatives"]["options"][1]
        for obj, change in [(peer, {"support": "well_supported"}),
                            (peer["alternatives"], {"exhaustive": True}),
                            (self.record["reasoning"][1], {"text": "Other assessment."}),
                            (opt, {"reasoning_ref": "reason0"}), (opt, {"assignments": []}),
                            (opt["assignments"][0], {"value": "recipient"})]:
            with self.subTest(change=change):
                old = obj.copy()
                obj.update(change)
                before = deepcopy(self.record)
                with self.assertRaises(ValueError):
                    self.apply()
                self.assertEqual(self.record, before)
                obj.clear()
                obj.update(old)
