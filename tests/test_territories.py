from copy import deepcopy
from unittest import TestCase

from maintenance import territories
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class TerritoryTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. szul-gi\n2. lugal uri5{ki}-ma\n3. lugal ki-en-gi ki-uri-ke4\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        self.actor = b.mention("person", [b.anchor(2, 0, 1)], "tablet", "szul-gi")
        self.r["entries"].append(dict(id="account", kind="detail", part_id="tablet",
                                      evidence=[b.anchor(2, 0, 1)]))
        self.steps = []
        for n, names in [(3, ["uri5{ki}-ma"]), (4, ["ki-en-gi", "ki-uri-ke4"])]:
            phrase = "lugal " + " ".join(names)
            title = f"title{n}"
            self.r["relations"].append(dict(id=title, type="title", subject_id=self.actor,
                value=dict(code="unclassified", native_term="lugal"), evidence=[b.anchor(n, 0, 1)]))
            for j, name in enumerate(names, 1):
                pid = b.mention("place", [b.anchor(n, j, j + 1)], "tablet", name)
                rid = f"edge{n}_{j}"
                self.r["relations"].append(dict(id=rid, type="unclassified", subject_id=self.actor,
                    object_id=pid, evidence=[b.anchor(n, 0, len(names) + 1)], native_label=phrase,
                    scope_refs=["account"]))
                self.steps.append(dict(relation=rid, title=title, place=pid, bearer=self.actor,
                                       start=0, lines=[n, n], phrase=phrase))
        self.pin()

    def pin(self):
        index = local_index(self.r)
        for step in self.steps:
            step["binding"] = territories.binding(index, step)

    def rejected(self):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            territories.repair(self.r, self.steps, self.raw)
        self.assertEqual(self.r, prior)

    def test_exact_office_and_existing_context(self):
        subjects = deepcopy(self.r["mentions"])
        edits = territories.repair(self.r, self.steps, self.raw)
        self.assertEqual(self.r["mentions"], subjects)
        for step, edit in zip(self.steps, edits, strict=True):
            result = edit["result"]
            self.assertEqual(result["scope_refs"], ["account", step["title"]])
            self.assertEqual(result["type"], "affiliation")
            self.assertNotIn("native_label", result)
            for field in ("evidence", "subject_id", "object_id"):
                self.assertEqual(result[field], edit["prior"][field])

    def test_different_title_on_same_person(self):
        self.steps[-1]["title"] = "title3"
        self.pin()
        self.rejected()

    def test_contested_office_and_required_label(self):
        for field, support in [("/native_label", "well_supported"), ("/object_id", "ambiguous")]:
            self.r["qualifications"] = [dict(id="q1", support=support,
                targets=[dict(record_id="edge4_2", field=field)])]
            self.rejected()

    def test_conflicting_title_scope(self):
        self.r["relations"][-1]["scope_refs"] = ["title3"]
        self.pin()
        self.rejected()

    def test_institution_is_not_a_territory(self):
        self.r["mentions"][-1]["kind"] = "institution"
        self.pin()
        self.rejected()
