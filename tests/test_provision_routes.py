from copy import deepcopy
from unittest import TestCase

from maintenance import provision_routes as pr
from maintenance.author import RecordBuilder


class ProvisionRoutes(TestCase):
    def make(self, suffix="ta"):
        self.word = "uri5{ki}-" + suffix
        clause = self.word + " du-ni"
        self.raw = f"&P999998 = Example\n1. lu2-gi-na\n2. {clause}\n".encode()
        b = RecordBuilder("P999998", self.raw)
        party, site, route = b.anchor(2, 0, 1), b.anchor(3, 0, 1), b.anchor(3, 0, 2)
        who = b.mention("person", [party], "part1", "lu2-gi-na")
        where = b.mention("place", [site], "part1", "uri5{ki}")
        self.r = b.record
        for n in ("1", "2"):
            self.r["entries"].append(dict(id="e" + n, part_id="part1", kind="detail", evidence=[party],
                measurements=[dict(id="amount" + n, function="amount")],
                participants=[b.link(who, "beneficiary", [party])]))
        self.z = dict(id="rel1", subject_id=who, object_id=where, type="unclassified",
                      native_label=clause, evidence=[route], scope_refs=["e1", "e2"])
        self.r["relations"].append(self.z)
        b.qualify([dict(record_id="rel1", field="/scope_refs")], "well_supported", ["meaning"],
                  "The route belongs to this beneficiary.", [route])
        self.step = dict(place=where, line=3, clause=clause, routes=["rel1"], entries=["e1", "e2"],
                         text="One route is shared across the two provision postings.")

    def pin(self):
        return [dict(self.step, pin=pr.binding(self.r, self.step))]

    def reject(self, plan):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            pr.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, prior)

    def test_reference_only_in_both_directions(self):
        for suffix in ("ta", "sze3"):
            self.make(suffix)
            before = deepcopy(self.z)
            plan = self.pin()
            pr.repair(self.r, plan, self.raw)
            for e in self.r["entries"]:
                link, = e["places"]
                self.assertEqual((link["ref"], link["role"]), (self.z["object_id"], "reference_location"))
            self.assertEqual(self.z, before)
            self.reject(plan)

    def test_held_or_mismatched_scope(self):
        self.make()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject(self.pin())
        self.make()
        self.z["scope_refs"].pop()
        self.reject(self.pin())
        self.make()
        self.r["entries"][1]["participants"][0]["role"] = "source"
        self.reject(self.pin())

    def test_not_a_place_or_preexisting_route(self):
        self.make()
        self.r["mentions"][1]["kind"] = "institution"
        self.reject(self.pin())
        self.make()
        self.r["entries"][1]["places"] = [dict(id="old", ref=self.z["object_id"], role="origin")]
        self.reject(self.pin())
