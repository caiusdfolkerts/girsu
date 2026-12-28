"""Portable replay checks using deliberately small local witnesses."""
from copy import deepcopy
import unittest

from maintenance import purpose_functions as pf
from maintenance.author import RecordBuilder


class PurposeFunctionsTest(unittest.TestCase):
    def setup_case(self, term="a2 hun-ga2", family="hire", material="barley"):
        self.raw = f"&P999998 = Example\n1. {term}\n".encode()
        self.builder = b = RecordBuilder("P999998", self.raw)
        head = b.anchor(2, 0, len(term.split()))
        self.r = r = b.record
        self.p = dict(id="purpose1", category="other", native_term=term,
                      evidence=[head], entity_refs=[])
        r["document"]["purposes"].append(self.p)
        self.e = dict(id="e1", part_id="part1", kind="detail",
                      items=[dict(id="item1", type_id=material)],
                      purposes=[b.link("purpose1", "purpose", [head])], evidence=[head])
        r["entries"].append(self.e)
        self.step = dict(purpose="purpose1", category=pf.READINGS[family][0], count=1,
                         line=2, cue=head, reading=family, basis=[], text="Reviewed purpose.")

    def pin(self):
        return [dict(self.step, pin=pf.binding(self.r, self.step))]

    def reject(self, plan=None, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            pf.repair(self.r, plan or self.pin(), raw or self.raw)
        self.assertEqual(self.r, old)

    def test_hire_does_not_change_posting(self):
        self.setup_case()
        entries = deepcopy(self.r["entries"])
        plan = self.pin()
        pf.repair(self.r, plan, self.raw)
        self.assertEqual(self.p["category"], "remuneration")
        self.assertEqual(self.r["entries"], entries)
        self.assertEqual(self.r["qualifications"][0]["targets"],
                         [dict(record_id="purpose1", field="/category")])
        self.reject(plan)

    def test_work_alone_mixed_caption_and_missing_pay_context(self):
        for term in ("lu2 hun-ga2", "a2 gesz-gar-ra", "a2 hun-ga2 sze-numun"):
            self.setup_case(term)
            self.reject()
        self.setup_case(material="unclassified")
        self.reject()

    def test_context_and_pin_changes(self):
        self.setup_case()
        self.reject(raw=self.raw + b"\n")
        plan = self.pin()
        self.e["items"][0]["type_id"] = "bread"
        self.reject(plan)
        self.e["items"][0]["type_id"] = "barley"
        self.step["count"] += 1
        self.reject()
        self.step["count"] -= 1
        self.e["purposes"][0]["role"] = "other"
        self.reject()

    def test_distinguish_people_from_animals(self):
        for term, family, result, wrong in (
            ("sza3-gal simug", "crews", "subsistence", "animals"),
            ("sza3-gal ur-ra", "animals", "animal_feed", "crews"),
        ):
            self.setup_case(term, wrong)
            self.reject()
            self.setup_case(term, family)
            pf.repair(self.r, self.pin(), self.raw)
            self.assertEqual(self.p["category"], result)

    def test_prior_scope_and_dispute(self):
        for support in ("well_supported", "ambiguous"):
            self.setup_case("sze-numun-sze3", "seed")
            key = self.builder.qualify([dict(record_id="purpose1", field="/category")],
                                        support, ["meaning"], "Seed designation under other.",
                                        [self.step["cue"]])
            self.reject()
            self.step["basis"] = [key]
            if support == "ambiguous":
                self.reject()
            else:
                edits = pf.repair(self.r, self.pin(), self.raw)
                self.assertEqual(edits[0]["previous_reason"], "Seed designation under other.")
                self.assertEqual(len(self.r["qualifications"]), 1)
                self.assertEqual(self.r["reasoning"][0]["text"], self.step["text"])
                self.assertEqual(self.p["category"], "production")

    def test_damage_is_local(self):
        self.setup_case("a2 hun#-ga2#")
        self.reject()
        self.step["marks"] = [["damaged", 0, 1]]
        self.reject()
        self.step["marks"] = [["damaged", 1, 2]]
        pf.repair(self.r, self.pin(), self.raw)
        q = self.r["qualifications"][0]
        self.assertIn("evidence_dependence", q["impact"])
        mark, = q["reading_marks"]
        self.assertEqual(self.builder.literal([mark["evidence_ref"]]), "hun#-ga2#")
