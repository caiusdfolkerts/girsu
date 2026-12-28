from copy import deepcopy
from unittest import TestCase

from maintenance import travel_contexts
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class TravelContextTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. a sukkal szuszin{ki}-ta du-ni\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        name, place, route = b.anchor(2, 0, 1), b.anchor(2, 2, 3), b.anchor(2, 2, 4)
        person = b.mention("person", [name], "pt", "a")
        city = b.mention("place", [place], "pt", "szuszin{ki}")
        party = b.link(person, "beneficiary", [name])
        entry = b.add("entries", dict(part_id="pt", participants=[party]))
        clause = b.literal([route])
        rel = b.add("relations", dict(type="unclassified", subject_id=person, object_id=city,
                    scope_refs=[entry], native_label=clause, evidence=[route]))
        self.step = dict(entry=entry, key=rel, party=party["id"], person=person,
                         place=city, clause=clause, line=2)

    def test_reference_only(self):
        edit, = travel_contexts.repair(self.r, [self.step], self.raw)
        ix = local_index(self.r)
        self.assertEqual(ix[edit["link"]]["role"], "reference_location")
        self.assertEqual(ix[edit["link"]]["ref"], self.step["place"])
        with self.assertRaises(ValueError):
            travel_contexts.repair(self.r, [self.step], self.raw)

    def test_require_the_same_scoped_route(self):
        for step in (dict(self.step, line=1), dict(self.step, person=self.step["place"]),
                     dict(self.step, clause="szuszin{ki}-sze3 du-ni")):
            with self.assertRaises(ValueError):
                travel_contexts.repair(deepcopy(self.r), [step], self.raw)
        ix = local_index(self.r)
        ix[self.step["key"]]["scope_refs"].append("another")
        with self.assertRaises(ValueError):
            travel_contexts.repair(self.r, [self.step], self.raw)
