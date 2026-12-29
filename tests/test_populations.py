"""Mutation tests for the active V1 rate population contract."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import encoding, populations
from maintenance.storage import canonical, digest, encode
from maintenance.validator import publication, reference_errors


class PopulationTests(TestCase):
    def setUp(self):
        self.text = b"&P123456 = Test\n1. a-tu\n"
        source = dict(bytes=len(self.text), sha256=digest(self.text))
        span = dict(line=2, token_start=0, token_end=1)
        doc = dict(source_id="P123456", source_version=source, revision=1,
                   coverage=dict(status="complete", gaps=[]),
                   parts=[dict(id="part", parent_id=None, kind="tablet", line_ranges=[dict(start=2, end=3)])],
                   evidence=[dict(id="ev", spans=[span])], dates=[], purposes=[])
        person = dict(id="m", part_id="part", kind="person", literal="a-tu",
                      search_form="a-tu", evidence=["ev"])
        self.rate = dict(id="rate", subject_ref="bread", function="rate",
                         adopted=dict(population_ref="m", denominator=dict(dimension="time")))
        self.entry = dict(id="e", kind="detail", part_id="part", evidence=["ev"],
                          participants=[dict(id="p", role="beneficiary", ref="m", evidence=["ev"])],
                          measurements=[self.rate], items=[dict(id="bread", type_id="bread")])
        self.record = dict(document=doc, mentions=[person], entries=[self.entry],
                           qualifications=[], relations=[], reasoning=[])

    def plan(self, mode, count=1):
        pin = digest(encode(self.record))
        return patch.object(populations, "decisions", return_value={"P123456": (pin, mode, count)})

    def test_publication_requires_item_or_group(self):
        self.record["entries"].append(dict(id="g", kind="group", part_id="part", group_members=["m"]))
        for ref in ("m", "rate", "part", "e", "ev", "unknown", "g", "bread", None):
            with self.subTest(ref=ref):
                self.rate["adopted"]["population_ref"] = ref
                if ref in ("m", "rate"):
                    self.assertFalse(reference_errors(self.record))
                problems = list(publication.errors(self.record, self.text))
                if ref in ("g", "bread", None):
                    self.assertFalse(problems)
                else:
                    self.assertIn("rate/adopted/population_ref", problems[0])

    def test_shared_occurrence_is_one_group_without_a_new_count(self):
        self.entry["measurements"].append(dict(deepcopy(self.rate), id="rate2"))
        raw = encode(self.record)
        with self.plan("mention", 2):
            after, edits = encoding.successor(raw, self.text)
            self.assertIsNone(encoding.successor(after, self.text))
            self.assertEqual((after, edits), encoding.successor(raw, self.text))
        record = canonical(after)
        self.assertEqual(record["entries"][1:], [dict(
            id="population_m", kind="group", group_members=["m"], evidence=["ev"], part_id="part")])
        self.assertEqual(len(edits["populations"]), 2)
        for i, change in enumerate(edits["populations"]):
            self.assertEqual(change["path"], f"/entries/0/measurements/{i}/adopted/population_ref")
            self.assertEqual(change["prior"], "m")
            self.assertEqual(change["result"], "population_m")
            self.entry["measurements"][i]["adopted"]["population_ref"] = "population_m"
        self.assertEqual(record["entries"][0], self.entry)
        self.assertFalse(list(publication.errors(record, self.text)))

    def test_existing_population_even_with_held_count(self):
        self.entry["items"].append(dict(id="workers", type_id="personnel"))
        self.entry["measurements"].append(dict(
            id="base", subject_ref="workers", function="amount",
            expression=dict(rule="entity_count", terms=[dict(number=None, evidence=["ev"])]),
            adopted=None))
        for ref in ("m", "base"):
            with self.subTest(ref=ref):
                self.rate["adopted"]["population_ref"] = ref
                with self.plan("count"):
                    after, _ = encoding.successor(encode(self.record), self.text)
                self.rate["adopted"]["population_ref"] = "workers"
                self.assertEqual(canonical(after)["entries"], [self.entry])

    def test_changed_predecessor_cannot_inherit_a_decision(self):
        raw = encode(self.record)
        with self.plan("mention"):
            self.record["document"]["revision"] += 1
            self.assertIsNone(encoding.successor(encode(self.record), self.text))
            with self.assertRaisesRegex(ValueError, "unmodified predecessor"):
                populations.repair(self.record, raw, self.text)
            with self.assertRaisesRegex(ValueError, "original byte count"):
                encoding.successor(raw, self.text + b"\n")
        self.record["entries"].append(dict(id="population_m", kind="group"))
        with self.plan("mention"), self.assertRaisesRegex(ValueError, "occupied population ID"):
            encoding.successor(encode(self.record), self.text)

    def test_decision_cannot_create_a_missing_count(self):
        with self.plan("count"), self.assertRaisesRegex(ValueError, "local personnel count"):
            encoding.successor(encode(self.record), self.text)
        with self.plan("mention", 2), self.assertRaisesRegex(ValueError, "unexpected rate"):
            encoding.successor(encode(self.record), self.text)
