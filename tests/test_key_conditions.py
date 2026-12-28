from copy import deepcopy
from unittest import TestCase

from maintenance import key_conditions
from maintenance.author import RecordBuilder


class KeyConditions(TestCase):
    def make(self, word, key):
        raw = f"&P999998 = test\n1. giri3 {word}\n".encode()
        b = RecordBuilder("P999998", raw)
        name = b.anchor(2, 1, 2)
        clause = b.anchor(2, 0, 2)
        ref = b.mention("person", [name], "tablet", key)
        b.qualify([dict(record_id=ref, field="/search_form")], "well_supported",
                  ["meaning"], "Local spelling from the supplied occurrence.", [clause])
        return b.record, raw

    def test_scoped_restoration(self):
        record, raw = self.make("[di]-mi", "di-mi")
        old = deepcopy(record)
        plan = list(key_conditions.candidates(record, raw))
        key_conditions.repair(record, plan, raw)
        q, = record["qualifications"]
        self.assertEqual(q.pop("reading_marks"), [
            dict(condition="restored", evidence_ref=record["mentions"][0]["evidence"][0])])
        self.assertEqual(q["impact"].pop(), "evidence_dependence")
        self.assertEqual(record, old)

    def test_damage_is_distinct_from_support(self):
        record, raw = self.make("ur#-mes-ta", "ur-mes")
        plan = list(key_conditions.candidates(record, raw))
        key_conditions.repair(record, plan, raw)
        q, = record["qualifications"]
        self.assertEqual(q["reading_marks"][0]["condition"], "damaged")
        self.assertEqual(q["impact"], ["meaning"])
        self.assertEqual(q["support"], "well_supported")
        with self.assertRaises(ValueError):
            key_conditions.repair(record, plan, raw)

    def test_external_or_unresolved_marks(self):
        for literal, key in [("ur-mes-ta#", "ur-mes"), ("ur-mes-[ta]", "ur-mes"),
                             ("[ur-<<mes>>]", "ur-mes"), ("ur-[x]", "ur-x"),
                             ("[ur-<mes>]", "ur-mes"), ("ur-[mes", "ur-mes")]:
            with self.subTest(literal=literal):
                self.assertFalse(key_conditions._conditioned(literal, key))

    def test_reject_competing_assessment(self):
        record, raw = self.make("si#?-du3", "si-du3")
        plan = list(key_conditions.candidates(record, raw))
        self.assertEqual(plan[0][-1], ["damaged", "queried"])
        record["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            key_conditions.repair(record, plan, raw)
