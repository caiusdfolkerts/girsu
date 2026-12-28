from copy import deepcopy
from unittest import TestCase

from maintenance import route_occurrences
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class RouteOccurrenceTests(TestCase):
    def setUp(self):
        stem = "sa-bu-um{ki}"
        self.raw = b"&P999998 = Example\n1. a ensi2 sa-bu-um{ki}\n2. sa-bu-um{ki}-ta du-ni\n"
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        caption = b.anchor(2, 0, 3)
        occurrence = b.anchor(2, 2, 3)
        route = b.anchor(3, 0, 2)
        bearer = b.mention("person", [b.anchor(2, 0, 1)], "p", "a")
        place = b.mention("place", [occurrence], "p", stem)
        title = b.add("relations", dict(type="title", subject_id=bearer,
                     value=dict(native_term="ensi2", code="governor"), evidence=[caption]))
        office = b.add("relations", dict(type="unclassified", subject_id=bearer,
                      object_id=place, evidence=[caption]))
        link = b.link(place, "origin", [route])
        entry = b.add("entries", dict(part_id="p", participants=[b.link(bearer, "beneficiary", [caption])],
                                      places=[link]))
        self.step = dict(entry=entry, link=link["id"], office=office, title=title, bearer=bearer,
                         place=place, name="a", stem=stem, lines=[2, 3], role="origin",
                         caption=caption, occurrence=occurrence, route=route)

    def test_distinct_occurrences(self):
        changes = route_occurrences.repair(self.record, [self.step], self.raw)
        index = local_index(self.record)
        old = self.step["place"]
        new = index[self.step["link"]]["ref"]
        self.assertNotEqual(old, new)
        self.assertEqual(index[self.step["office"]]["object_id"], old)
        self.assertEqual(index[changes[0]["same"]]["members"], [old, new])
        span, = index[index[new]["evidence"][0]]["spans"]
        self.assertEqual((span["line"], span["character_end"]), (3, len(self.step["stem"])))
        with self.assertRaises(ValueError):
            route_occurrences.repair(self.record, [self.step], self.raw)

    def test_require_the_distinct_route_and_undisputed_attachment(self):
        for change in (dict(lines=[3, 2]), dict(role="destination"), dict(route=self.step["caption"])):
            with self.assertRaises(ValueError):
                route_occurrences.repair(deepcopy(self.record), [dict(self.step, **change)], self.raw)
        self.record["qualifications"].append(dict(id="q", targets=[
            dict(record_id=self.step["link"], field="/role")]))
        with self.assertRaises(ValueError):
            route_occurrences.repair(self.record, [self.step], self.raw)
