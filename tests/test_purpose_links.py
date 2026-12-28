from copy import deepcopy
from unittest import TestCase

from maintenance import purpose_links
from maintenance.storage import digest


class PurposeLinksTests(TestCase):
    def setUp(self):
        self.raw = (b"&P123456 = Test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 1(disz) sila3 zi3 kaskal-sze3\n2. nibru{ki}-ta du-ni\n"
                    b"3. nibru{ki}-ta du-ni\n4. siskur2 {d}ba-ba6\n")
        anchors = []
        for key, line, start, end in (("a", 5, 0, 4), ("b", 6, 0, 2), ("c", 6, 0, 1),
                                     ("d", 7, 0, 1), ("e", 8, 0, 2), ("f", 8, 1, 2)):
            span = dict(line=line, token_start=start, token_end=end)
            if key in {"c", "d"}:
                span.update(character_start=0, character_end=len("nibru{ki}"))
            anchors.append(dict(id=key, spans=[span]))
        source = dict(sha256=digest(self.raw), bytes=len(self.raw))
        self.road = dict(id="road", category="travel_provision", entity_refs=[],
                         native_term="1(disz) sila3 zi3 kaskal-sze3", evidence=["a"])
        self.route = dict(id="route", category="travel_provision", entity_refs=[],
                          native_term="nibru{ki}-ta du-ni", evidence=["b"])
        self.rite = dict(id="rite", category="ritual_or_festival", entity_refs=[],
                         native_term="siskur2 {d}ba-ba6", evidence=["e"])
        doc = dict(source_id="P123456", source_version=source, evidence=anchors,
                   purposes=[self.road, self.route, self.rite])
        self.town = dict(id="town", evidence=["c"], kind="place", literal="nibru{ki}")
        deity = dict(id="deity", evidence=["f"], kind="deity", literal="{d}ba-ba6")
        self.place = dict(id="where", ref="town", role="origin", evidence=["b"])
        links = [dict(id="use" + key, ref=key, role="purpose", evidence=[anchor])
                 for key, anchor in (("road", "a"), ("route", "b"), ("rite", "e"))]
        self.entry = dict(id="posting", places=[self.place], purposes=links)
        self.r = dict(document=doc, mentions=[self.town, deity], entries=[self.entry],
                      relations=[], qualifications=[])

        def step(p, at, add):
            return dict(purpose=p["id"], term=p["native_term"], category=p["category"],
                        refs=[], evidence=p["evidence"].copy(), at=at, add=add,
                        links=[["posting", "use" + p["id"]]], reason="Direct caption.")
        self.select = step(self.road, [5, 3], [])
        self.select["select"] = "kaskal-sze3"
        self.ref = step(self.route, [6, 0], [["town", "place", "nibru{ki}", 0, "origin"]])
        self.cult = step(self.rite, [8, 0],
                         [["deity", "deity", "{d}ba-ba6", 1, "ritual_caption"]])
        self.plan = [self.select, self.ref, self.cult]

    def apply(self):
        return purpose_links.repair(self.r, self.plan, self.raw)

    def rejected(self):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, prior)

    def test_only_the_selected_label_and_exact_occurrences_change(self):
        expected = deepcopy(self.r)
        road, route, rite = expected["document"]["purposes"]
        road["native_term"] = "kaskal-sze3"
        route["entity_refs"] = ["town"]
        rite["entity_refs"] = ["deity"]
        self.assertEqual([x["field"] for x in self.apply()],
                         ["native_term", "entity_refs", "entity_refs"])
        self.assertEqual(self.r, expected)
        self.rejected()

    def test_changed_source_scope_or_same_spelling_elsewhere(self):
        for obj, change in (
                (self.town, dict(evidence=["d"])), (self.place, dict(role="destination")),
                (self.route, dict(entity_refs=["town"])), (self.route, dict(category=None)),
                (self.entry, dict(places=[])), (self.entry, dict(purposes=self.entry["purposes"][:2])),
                (self.ref, dict(at=[7, 0])), (self.cult, dict(add=self.cult["add"] * 2)),
                (self.select, dict(select="zi3 kaskal-sze3")), (self.cult, dict(reason=""))):
            with self.subTest(change=change):
                old = obj.copy()
                obj.update(change)
                self.rejected()
                obj.update(old)
        self.raw += b"\n"
        self.rejected()

    def test_no_inheritance_from_another_application_or_family_link(self):
        self.r["relations"].append(dict(id="family", type="child_of", object_id="town"))
        self.rejected()
        self.r["relations"].clear()
        extra = dict(id="extra", ref="route", role="purpose", evidence=["b"])
        self.r["entries"].append(dict(id="second", purposes=[extra]))
        self.ref["links"].append(["second", "extra"])
        self.rejected()

    def test_held_or_independently_reviewed_fields_fail_closed(self):
        for key, field, support in (("town", "/kind", "ambiguous"),
                                    ("route", "/entity_refs", "well_supported"),
                                    ("road", "/native_term", "well_supported"),
                                    ("where", "/ref", "unresolved"),
                                    ("userite", "/role", "ambiguous")):
            with self.subTest(key=key):
                target = dict(record_id=key, field=field)
                self.r["qualifications"] = [dict(id="q", targets=[target], support=support)]
                self.rejected()
        self.r["qualifications"].clear()
        self.plan.append(self.cult)
        self.rejected()
