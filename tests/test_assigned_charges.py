from copy import deepcopy
from unittest import TestCase

from maintenance import assigned_charges as ac
from maintenance.author import RecordBuilder


class AssignedCharges(TestCase):
    def make(self, future=False):
        phrase = "ugu2-a ga2-ga2-dam#" if future else "ugu2 lu2-gi-na ba-a-gar"
        self.raw = f"&P999998 = Example\n1. 1(asz) gur\n2. {phrase}\n".encode()
        b = RecordBuilder("P999998", self.raw)
        quantity, cue = b.anchor(2, 0, 2), b.anchor(3, 0, len(phrase.split()))
        self.r = b.record
        self.e = dict(id="e1", part_id="part1", kind="group", evidence=[cue])
        self.r["entries"].append(self.e)
        self.z = dict(id="rel1", type="unclassified", subject_id="e1", native_label=phrase,
                      evidence=[cue])
        self.r["relations"].append(self.z)
        if future:
            self.z["scope_refs"] = ["e1"]
            tag = b.anchor(3, 1, 2)
            target = dict(record_id="rel1", field="/scope_refs")
            options = [dict(id="o" + key, assignments=[dict(target=target, value=["e1", key])])
                       for key in ("e2", "e3")]
            b.qualify([target], "ambiguous", ["meaning"], "Only the instruction itself is secure.",
                      [cue], alternatives=dict(exhaustive=False, options=options),
                      reading_marks=[dict(condition="damaged", evidence_ref=tag)])
        else:
            self.r["mentions"].append(dict(id="person1", literal="lu2-gi-na", kind="person"))
            self.e.update(kind="detail", evidence=[quantity],
                          action=dict(id="a1", type="reference", state="stated", evidence=[quantity]),
                          participants=[dict(id="p1", role="document_party", ref="person1", evidence=[cue])],
                          items=[dict(id="item1", type_id="barley")],
                          measurements=[dict(id="m1", function="amount", subject_ref="item1",
                                     evidence=[quantity], adopted=dict(components={"gur": "1"}))])
            b.qualify([dict(record_id="p1", field="/role")], "well_supported", ["meaning"],
                      "The account places this native barley obligation on the named party.",
                      [quantity, cue])
        self.step = dict(entry="e1", line=3, cue=cue, marker="rel1", claim="q1",
                         text="The predicate controls the state of the charge alone.")

    def pin(self):
        return [dict(self.step, pin=ac.binding(self.r, self.step))]

    def reject(self, plan):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            ac.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, prior)

    def test_instruction_and_posting(self):
        for future, state in ((True, "intended"), (False, "source_asserts_completed")):
            self.make(future)
            plan = self.pin()
            prior = deepcopy(self.r)
            ac.repair(self.r, plan, self.raw)
            self.assertEqual((self.e["action"]["type"], self.e["action"]["state"]),
                             ("assessment", state))
            self.assertEqual(self.e.get("measurements"), prior["entries"][0].get("measurements"))
            self.assertEqual(self.r["relations"], prior["relations"])
            self.assertEqual(self.r["qualifications"][:-1], prior["qualifications"])
            if future:
                self.assertEqual(self.r["qualifications"][-1]["reading_marks"],
                                 prior["qualifications"][0]["reading_marks"])
            self.reject(plan)

    def test_changed_party_or_other_action(self):
        self.make()
        self.r["mentions"][0]["literal"] = "ur-mes"
        self.reject(self.pin())
        self.make()
        self.e["action"]["type"] = "receipt"
        self.reject(self.pin())
        self.make()
        self.e["participants"][0]["role"] = "recipient"
        self.reject(self.pin())

    def test_firm_scope_or_different_condition(self):
        self.make(True)
        self.z["scope_refs"].append("e2")
        self.reject(self.pin())
        self.make(True)
        self.r["qualifications"][0]["reading_marks"][0]["condition"] = "uncertain"
        self.reject(self.pin())
