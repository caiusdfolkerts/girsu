from copy import deepcopy
from unittest import TestCase

from maintenance import conditional_parties
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ConditionalPartiesTest(TestCase):
    def fixture(self, marker="[giri3?]"):
        words = marker + " lu2-ba"
        self.raw = f"&P999999 = Example\n1. {words}\n".encode()
        b = RecordBuilder("P999999", self.raw)
        head = b.anchor(2, 0, 2)
        self.r = r = b.record
        r["mentions"].append(dict(id="person", literal="lu2-ba", part_id="tablet",
                                  evidence=[b.anchor(2, 1, 2)], kind="person"))
        self.step = dict(mode="carrier", actor="person", line=2, words=words, claims=[],
                         entries=[], links=[], reason="Two postings depend on one supplied marker.")
        for n in ("1", "2"):
            party = dict(id="party" + n, role="intermediary", ref="person", evidence=[head])
            entry = dict(id="posting" + n, part_id="tablet", kind="detail", participants=[party])
            r["entries"].append(entry)
            q = b.qualify([dict(record_id=party["id"], field="/role")], "ambiguous", ["meaning"],
                          "Disputed reading.", [head])
            self.step["claims"].append(q)
            self.step["entries"].append(entry["id"])
            self.step["links"].append(party["id"])

    def bind(self):
        self.step["pin"] = conditional_parties.binding(self.r["document"], local_index(self.r), self.step)

    def apply(self):
        return conditional_parties.repair(self.r, [self.step], self.raw)

    def test_one_marker_one_choice(self):
        self.fixture()
        self.bind()
        edit, = self.apply()
        q, = self.r["qualifications"]
        option, = q["alternatives"]["options"]
        self.assertFalse(q["alternatives"]["exhaustive"])
        self.assertEqual(edit["assignments"], option["assignments"])
        ix = local_index(self.r)
        for link, a in zip(["party1", "party2"], option["assignments"], strict=True):
            self.assertIsNone(ix[link]["role"])
            self.assertEqual(ix[link]["ref"], "person")
            self.assertEqual(a, dict(value="intermediary", target=dict(record_id=link, field="/role")))
        with self.assertRaises(ValueError):
            self.apply()

    def test_intact_marker_and_changed_assessment(self):
        for marker in ("giri3", "[giri3]"):
            self.fixture(marker)
            if marker == "[giri3]":
                self.r["qualifications"][0]["support"] = "well_supported"
            self.bind()
            old = deepcopy(self.r)
            with self.assertRaises(ValueError):
                self.apply()
            self.assertEqual(old, self.r)
