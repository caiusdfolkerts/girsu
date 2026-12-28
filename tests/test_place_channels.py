from copy import deepcopy
from unittest import TestCase

from maintenance import place_channels as pc
from maintenance.author import RecordBuilder


class PlaceChannels(TestCase):
    def make(self, role="source", suffix="-ta", destination=False):
        word = "ga-esz{ki}" + suffix
        self.raw = f"&P999998 = Example\n1. {word}\n".encode()
        b = RecordBuilder("P999998", self.raw)
        head = b.anchor(2, 0, 1)
        self.r = b.record
        self.m = b.mention("place", [head], "part1", "ga-esz{ki}")
        self.p = b.link(self.m, role, [head])
        self.e = dict(id="e1", part_id="part1", kind="detail", participants=[self.p],
                      evidence=[head])
        self.r["entries"].append(self.e)
        goal = "origin" if suffix else "reference_location"
        grounds = []
        if destination:
            self.p["native_label"] = word
            self.e["participants"].extend([b.link(None, k, [head]) for k in ("recipient", "intermediary")])
            self.e["action"] = dict(id="a1", type="receipt", state="source_asserts_completed",
                                    evidence=[head])
            goals = [dict(record_id=self.m, field="/search_form")]
            grounds = [b.qualify(goals, "well_supported", ["meaning"],
                                  "Gaesh remains the written destination.", [head])]
            goal = "destination"
        self.step = dict(source="P999998", rows=[["e1", self.p["id"], self.m, 2, goal]],
                         basis=grounds, text="This place is associated with the local posting.")

    def pin(self):
        return [dict(self.step, pin=pc.binding(self.r, self.step))]

    def reject(self, plan):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            pc.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, prior)

    def test_origin_does_not_remove_existing_source(self):
        self.make()
        plan = self.pin()
        pc.repair(self.r, plan, self.raw)
        link, = self.e["places"]
        self.assertEqual(self.e["participants"], [self.p])
        self.assertNotEqual(link["id"], self.p["id"])
        self.assertEqual((link["ref"], link["role"]), (self.m, "origin"))
        self.reject(plan)

    def test_location_instead_of_associated_person(self):
        self.make("associated_person", "")
        pc.repair(self.r, self.pin(), self.raw)
        self.assertNotIn("participants", self.e)
        self.assertEqual(self.e["places"], [dict(self.p, role="reference_location")])

    def test_goal_preserves_receiving_actors(self):
        self.make("unclassified", "-sze3", True)
        pc.repair(self.r, self.pin(), self.raw)
        self.assertEqual([p["role"] for p in self.e["participants"]], ["recipient", "intermediary"])
        self.assertEqual(self.e["places"][0]["role"], "destination")
        self.assertEqual(self.e["places"][0]["id"], self.p["id"])

    def test_wrong_direction_unknown_kind_and_detached_role(self):
        self.make(suffix="-sze3")
        self.reject(self.pin())
        self.make()
        self.r["mentions"][0]["kind"] = None
        self.reject(self.pin())
        self.make("recipient")
        self.reject(self.pin())
        self.make()
        self.e["places"] = [dict(self.p, id="place1", role="origin")]
        self.reject(self.pin())
