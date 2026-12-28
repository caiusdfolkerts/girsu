from copy import deepcopy
from unittest import TestCase

from maintenance import movement_contexts
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class MovementContextsTest(TestCase):
    def setUp(self):
        self.raw = (b"&P999999 = Test\n1. 5(disz) sila3 kasz a-bi2\n"
                    b"2. szuszin{ki}-sze3 du-ni\n3. iti [...]\n")
        b = RecordBuilder("P999999", self.raw)
        b.add("parts", dict(id="tablet", kind="tablet", parent_id=None,
                            line_ranges=[dict(start=2, end=5)]))
        goods, person = b.anchor(2, 0, 3), b.anchor(2, 3, 4)
        place, clause, close = b.anchor(3, 0, 1), b.anchor(3, 0, 2), b.anchor(4, 0, 2)
        b.add("dates", dict(id="month", kind="calendar", month_name=None, evidence=[close]))
        b.add("mentions", dict(id="abi", kind="person", literal="a-bi2", part_id="tablet",
                               evidence=[person], search_form="a-bi2"))
        b.add("mentions", dict(id="susa", kind="place", literal="szuszin{ki}-sze3",
                               part_id="tablet", evidence=[place], search_form="szuszin{ki}"))
        b.add("entries", dict(id="drink", kind="detail", part_id="tablet", evidence=[goods],
              measurements=[dict(id="amount", function="amount")],
              participants=[dict(id="party", role="beneficiary", ref="abi", evidence=[person])],
              dates=[dict(id="calendar", role="document_date", ref="month", evidence=[close])]))
        b.add("entries", dict(id="trip", kind="detail", part_id="tablet", evidence=[clause],
              participants=[dict(id="traveller", ref="abi", role="associated_person", evidence=[person])],
              action=dict(id="motion", state="referenced", type="other", evidence=[clause])))
        b.add("relations", dict(id="route", type="unclassified", subject_id="abi", object_id="susa",
                                scope_refs=["drink"], native_label="szuszin{ki}-sze3 du-ni",
                                evidence=[clause]))
        b.qualify([dict(record_id="month", field="/month_name")], "unresolved", ["meaning"],
                  "Month lost.", [close], null_reason="unreadable")
        q = b.qualify([dict(record_id="route", field="/scope_refs")], "well_supported",
                      ["meaning"], "This is the party's route.", [clause])
        self.r = b.record
        self.x = local_index(self.r)
        self.steps = [
            dict(mode="close", claim="trip", ref="month", entries=["drink"], basis="abi",
                 lines=[[3, ["szuszin{ki}-sze3", "du-ni"]], [4, ["iti", "[...]"]]],
                 reason="The documentary month is lost."),
            dict(mode="journey", claim="route", basis="abi", ref="susa", entries=["drink"],
                 line=3, words=["szuszin{ki}-sze3", "du-ni"], written="szuszin{ki}-sze3",
                 premises=[self.x[q]["reasoning_ref"]], reason="The place belongs to the traveller.")
        ]

    def apply(self):
        for step in self.steps:
            step["pin"] = movement_contexts.binding(self.r, step)
        return movement_contexts.repair(self.r, self.steps, self.raw)

    def test_scoped_contexts(self):
        before = deepcopy(self.r)
        self.apply()
        self.assertEqual(self.x["trip"]["dates"][0]["role"], "document_date")
        self.assertEqual(self.x["trip"]["dates"][0]["ref"], "month")
        self.assertEqual(self.x["drink"]["places"][0]["role"], "reference_location")
        self.assertEqual(self.x["drink"]["places"][0]["ref"], "susa")
        self.assertEqual(self.x["motion"]["state"], "referenced")
        self.assertEqual(self.r["document"], before["document"])
        self.assertEqual(self.r["relations"], before["relations"])
        self.assertEqual(self.x["drink"]["measurements"], before["entries"][0]["measurements"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_entry_date_cannot_supply_a_document_close(self):
        self.x["calendar"]["role"] = "entry_date"
        with self.assertRaises(ValueError):
            self.apply()

    def test_different_person_occurrence(self):
        self.x["traveller"]["ref"] = "other"
        with self.assertRaises(ValueError):
            self.apply()

    def test_no_propagation_through_uncertain_scope(self):
        self.r["qualifications"][-1]["support"] = "ambiguous"
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, before)

    def test_no_second_link_to_the_same_place(self):
        self.x["drink"]["places"] = [dict(id="existing", role="location", ref="susa")]
        with self.assertRaises(ValueError):
            self.apply()

    def test_temporal_collision(self):
        self.x["trip"]["dates"] = [dict(id="other", role="reference_date", ref="month")]
        with self.assertRaises(ValueError):
            self.apply()
