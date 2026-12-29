from copy import deepcopy
from unittest import TestCase

from maintenance import duty_parties
from maintenance.author import RecordBuilder


class DutyPartyTests(TestCase):
    def setUp(self):
        self.raw = (b"&P203826 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. ur-nigar{gar} sanga {d}ga2-tum3-du10\n@reverse\n1. ib2-su-su\n"
                    b"2. giri3 na-bi2-{d}en-lil2\n")
        b = RecordBuilder("P203826", self.raw)
        self.r = r = b.record
        for line, k, stop in ((5, "ev1", 1), (5, "ev2", 3), (7, "ev3", 1), (8, "ev4", 2)):
            b.add("evidence", dict(id=k, spans=[dict(line=line, token_start=0, token_end=stop)]))
        r["mentions"].append(dict(id="m1", literal="ur-nigar{gar}", kind="person",
                                  part_id="part1", evidence=["ev1"]))
        r["entries"].append(dict(id="e1", part_id="part1",
             action=dict(id="a1", type="return", state="owed", evidence=["ev3"]),
             participants=[dict(id="p1", ref="m1", evidence=["ev2"], role="document_party"),
                           dict(id="p2", ref="m2", evidence=["ev4"], role="intermediary")]))
        q = b.qualify([dict(record_id="a1", field="/state")], "well_supported", ["meaning"],
                      "Ur-Nigar is responsible for the return.", ["ev2", "ev3", "ev4"])
        self.step = dict(entry="e1", actor="m1", start=5, end=7, predicate="ev3", basis=[q],
                         reading="is responsible for the return", name="ur-nigar{gar} sanga {d}ga2-tum3-du10",
                         reason="Ur-Nigar must return it. The separate giri3 names the intermediary.",
                         evidence=["ev1", "ev2", "ev3", "ev4"], prior="document_party", anchors=["ev2"],
                         link="p1", label="ib2-su-su", words="ib2-su-su", phrase="ib2-su-su")
        self.step["pin"] = duty_parties.binding(self.r, [self.step])

    def rejected(self, repin=True):
        if repin:
            self.step["pin"] = duty_parties.binding(self.r, [self.step])
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            duty_parties.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, before)

    def test_only_the_return_actor_changes(self):
        prior = deepcopy(self.r)
        event, = duty_parties.repair(self.r, [self.step], self.raw)
        self.assertEqual(event["prior"], prior["entries"][0]["participants"][0])
        prior["entries"][0]["participants"][0].update(role="unclassified", native_label="ib2-su-su",
                                                        evidence=["ev2", "ev3"])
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
        self.step["link"] = "p2"
        self.rejected()

    def test_duplicate_actor(self):
        links = self.r["entries"][0]["participants"]
        links.append(dict(links[0], id="p3"))
        self.rejected()

    def test_changed_reason(self):
        self.step["reason"] = "Different interpretation"
        self.rejected(False)

    def test_changed_witness(self):
        self.raw = self.raw.replace(b"ib2-su-su", b"ib2-su#-su")
        self.rejected()

    def test_lost_predicate(self):
        self.r["entries"][0]["action"]["evidence"] = ["ev4"]
        self.rejected()

    def test_no_positive_basis(self):
        self.r["reasoning"][0]["text"] = "The account names Ur-Nigar."
        self.rejected()

    def test_new_participant_without_bound_clause(self):
        del self.r["entries"][0]["participants"]
        self.step.update(prior=None, link="link_duty1", anchors=["ev1"])
        self.rejected()

    def test_partial_plan(self):
        other = dict(self.step, link="p2")
        self.step["pin"] = duty_parties.binding(self.r, [self.step, other])
        self.rejected(False)
