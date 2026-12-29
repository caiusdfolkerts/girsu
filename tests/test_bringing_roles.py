from copy import deepcopy
from unittest import TestCase

from maintenance import bringing_roles
from maintenance.author import RecordBuilder


class BringingRoleTests(TestCase):
    def setUp(self):
        self.raw = (b"&P205820 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. ur-nigar{gar}-ke4\n@reverse\n1. tum3-dam\n2. giri3 ka-sa6-sa6\n")
        b = RecordBuilder("P205820", self.raw)
        self.r = r = b.record
        for line, k, stop in ((5, "ev1", 1), (7, "ev2", 1), (8, "ev3", 2)):
            b.add("evidence", dict(id=k, spans=[dict(line=line, token_start=0, token_end=stop)]))
        r["mentions"].append(dict(id="m1", literal="ur-nigar{gar}-ke4", kind="person",
                                  part_id="part1", evidence=["ev1"]))
        r["entries"].append(dict(id="e1", part_id="part1",
             action=dict(id="a1", type="obligation", state="owed", evidence=["ev1", "ev2"]),
             participants=[dict(id="p1", ref="m1", evidence=["ev1"], role="intermediary"),
                           dict(id="p2", ref="m2", evidence=["ev3"], role="intermediary")]))
        q = b.qualify([dict(record_id="a1", field="/state")], "well_supported", ["meaning"],
                      "Ur-Nigar is to bring the amount via Kasagsag.", ["ev1", "ev2", "ev3"])
        self.step = dict(actor="m1", line=5, end=7, predicate="ev2", basis=q, reading="is to bring",
                         reason="Ur-Nigar has the duty to bring. Kasagsag follows giri3.",
                         evidence=["ev1", "ev2", "ev3"], prior="intermediary", anchors=["ev1"],
                         entries=["e1"], links=["p1"])
        self.step["pin"] = bringing_roles._pin(self.r, self.step)

    def rejected(self, repin=True):
        if repin:
            self.step["pin"] = bringing_roles._pin(self.r, self.step)
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            bringing_roles.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, before)

    def test_only_the_bringing_actor_changes(self):
        prior = deepcopy(self.r)
        event, = bringing_roles.repair(self.r, [self.step], self.raw)
        self.assertEqual(event["prior"], prior["entries"][0]["participants"][0])
        prior["entries"][0]["participants"][0].update(role="unclassified", native_label="tum3-dam",
                                                        evidence=["ev1", "ev2"])
        self.assertEqual(self.r["entries"], prior["entries"])
        self.assertEqual(self.r["qualifications"][-1]["targets"], [dict(record_id="p1", field="/role")])
        self.rejected()

    def test_held_role(self):
        self.r["qualifications"].append(dict(id="q2", targets=[dict(record_id="p1", field="/role")],
                                              support="ambiguous"))
        self.rejected()

    def test_competing_assignment(self):
        assignment = dict(target=dict(record_id="p1", field="/ref"), value="m2")
        self.r["qualifications"].append(dict(id="q2", targets=[], support="ambiguous",
            alternatives=dict(options=[dict(assignments=[assignment])])))
        self.rejected()

    def test_completed_action(self):
        self.r["entries"][0]["action"]["state"] = "source_asserts_completed"
        self.rejected()

    def test_giri3_party_instead_of_actor(self):
        self.step["links"] = ["p2"]
        self.rejected()

    def test_partial_panel(self):
        extra = deepcopy(self.r["entries"][0])
        extra["id"] = "e2"
        extra["action"]["id"] = "a2"
        extra["participants"] = [dict(extra["participants"][0], id="p3")]
        self.r["entries"].append(extra)
        self.rejected()

    def test_changed_reason(self):
        self.step["reason"] = "Different interpretation"
        self.rejected(False)

    def test_changed_witness(self):
        self.raw = self.raw.replace(b"tum3-dam", b"tum3#-dam")
        self.rejected()
