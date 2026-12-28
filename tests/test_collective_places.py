from copy import deepcopy
from unittest import TestCase

from maintenance import collective_places
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CollectivePlaceTests(TestCase):
    def fixture(self, word="sa-bu-um{ki}-me", kind="collective"):
        self.raw = f"&P999999 = Example\n1. elam {word}\n".encode()
        b = RecordBuilder("P999999", self.raw)
        self.r = b.record
        self.key = b.anchor(2, 0, 2)
        self.gid = b.mention(kind, [self.key], "tablet", "elam sa-bu-um{ki}")
        self.link = dict(id="link", evidence=[self.key], role="beneficiary", ref=self.gid)
        self.r["entries"].append(dict(id="posting", kind="detail", part_id="tablet",
            evidence=[self.key], participants=[self.link]))
        self.step = dict(group=self.gid, place=None, edge=None, line=2, word=word,
                         words=["elam", word], links=["link"], reason="Local collective designation.")
        self.b = b

    def apply(self):
        self.step["binding"] = collective_places.binding(self.r, local_index(self.r), self.step)
        return collective_places.repair(self.r, [self.step], self.raw)

    def test_keep_group_literal_and_do_not_create_travel(self):
        self.fixture()
        original = deepcopy(self.r)
        edit, = self.apply()
        self.assertEqual(self.r["entries"], original["entries"])
        self.assertEqual(self.r["mentions"][0], original["mentions"][0])
        ix = local_index(self.r)
        place, rel = ix[edit["mention"]], ix[edit["id"]]
        self.assertEqual((place["kind"], place["literal"], place["search_form"]),
                         ("place", "sa-bu-um{ki}-me", "sa-bu-um{ki}"))
        self.assertEqual((rel["type"], rel["subject_id"], rel["object_id"]),
                         ("affiliation", self.gid, place["id"]))
        self.assertIn(dict(record_id=place["id"], field="/search_form"),
                      ix[edit["qualification"]]["targets"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_recode_only_at_the_prior_scope(self):
        self.fixture()
        pid = self.b.mention("place", [self.b.anchor(2, 1, 2)], "tablet", "sa-bu-um{ki}")
        self.r["relations"].append(dict(id="edge", type="unclassified",
            subject_id=self.gid, object_id=pid, evidence=[self.key],
            native_label="elam sa-bu-um{ki}-me", scope_refs=["posting"]))
        self.step.update(place=pid, edge="edge")
        prior = deepcopy(self.r["relations"][0])
        edit, = self.apply()
        self.assertEqual(edit["prior"], prior)
        prior.pop("native_label")
        prior["type"] = "affiliation"
        self.assertEqual(self.r["relations"], [prior])
        self.assertEqual(len(self.r["mentions"]), 2)

    def test_direction_damage_individual_or_missing_role(self):
        for word in ("sa-bu-um{ki}-ta", "sa-bu-um{ki}-sze3", "sa-<bu>-um{ki}-me"):
            self.fixture(word)
            with self.assertRaises(ValueError):
                self.apply()
        self.fixture(kind="person")
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.link["role"] = "intermediary"
        with self.assertRaises(ValueError):
            self.apply()
