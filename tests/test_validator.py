"""Mutation tests for the shipped V1 conventions and runtime refinements."""

from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if find_spec("jsonschema_rs"):
    from maintenance.storage import encode
    from maintenance.validator.labels import repair_labels
    from maintenance.defaults import materialize
    from maintenance.validator.common import local_index
    from maintenance.validator.search import (
        _reading_binding, repair_ambiguous_search, repair_search, search_warnings,
    )
    from maintenance.validator import (
        extract_evidence, line_tokens, native_term_id, source_lines, validate,
        written_coefficient,
    )


ORIGINAL = "&P000001 = test\r\n@tablet\r\n1′. 2(disz) udu nita2\n2. [lu2]-ta\n$ end broken\n".encode()


def version(data):
    return {"sha256": sha256(data).hexdigest(), "bytes": len(data), "encoding": "utf-8"}


def anchor(key, line, left, right, **extra):
    return {"id": key, "spans": [{"line": line, "token_start": left, "token_end": right, **extra}]}


def minimal():
    return {
        "document": {
            "id": "d1", "schema": "ur.source_record.v1", "source_id": "P000001",
            "source_version": version(ORIGINAL), "edition": None, "revision": 1,
            "supersedes": None, "document_type": "inventory",
            "parts": [{"id": "p", "kind": "tablet", "parent_id": None,
                       "line_ranges": [{"start": 2, "end": 6}]}],
            "evidence": [
                anchor("count", 3, 0, 1), anchor("noun", 3, 1, 2), anchor("sex", 3, 2, 3),
                anchor("name", 4, 0, 1, character_start=0, character_end=5),
                anchor("lost", 5, 0, 3),
            ],
            "dates": [], "purposes": [], "coverage": {"status": "complete", "gaps": []},
            "important_uncertainty": [],
        },
        "entries": [{
            "id": "e", "part_id": "p", "kind": "detail", "evidence": ["count", "noun"],
            "items": [{"id": "i", "designation": ["noun"], "native_term_id": "atf:udu",
                       "type_id": "sheep", "attributes": {"sex": {"value": "atf:nita2",
                                                                  "evidence": ["sex"]}}}],
            "measurements": [{
                "id": "m", "subject_ref": "i", "function": "amount", "evidence": ["count"],
                "expression": {"id": "x", "rule": "entity_count",
                               "terms": [{"id": "t", "number": "2", "op": "add",
                                          "unit": None, "evidence": ["count"]}]},
                "adopted": {"components": {"count": "2"}, "dimension": "count",
                            "standard_ref": None},
            }],
        }],
        "mentions": [{"id": "a", "kind": "person", "literal": "[lu2]", "search_form": "lu2",
                      "part_id": "p", "evidence": ["name"]}],
        "relations": [], "qualifications": [], "reasoning": [],
    }


def qualify(record, key, field):
    record["qualifications"].append({
        "id": "q", "support": "unresolved", "impact": ["meaning"], "null_reason": "unreadable",
        "targets": [{"record_id": key, "field": field}], "reasoning_ref": "r",
        "reading_marks": [{"condition": "unreadable", "evidence_ref": "lost"}],
    })
    record["reasoning"].append({"id": "r", "text": "The closing line is lost.",
                                "evidence_refs": ["lost"], "premise_refs": []})
    record["document"]["important_uncertainty"] = ["q"]


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.record = minimal()
        self.doc = self.record["document"]
        self.entry = self.record["entries"][0]

    def fails(self, fragment, raw=ORIGINAL, **kwargs):
        self.assertIn(fragment, "\n".join(validate(self.record, raw, **kwargs)))

    def passes(self, **kwargs):
        before = deepcopy(self.record)
        self.assertEqual(validate(self.record, ORIGINAL, **kwargs), [])
        self.assertEqual(before, self.record)

    def test_inapplicable_geometric_population(self):
        measure = self.entry["measurements"][0]
        denominator = dict(dimension="area", components={"sar": "1"}, standard_ref=None)
        measure.update(function="rate", adopted=dict(numerator=measure["adopted"],
                                                     denominator=denominator, population_ref=None))
        self.passes()
        denominator.update(dimension="count", components={"count": "1"})
        self.fails("missing null qualification m/adopted/population_ref")

    def test_exact_source(self):
        self.passes()
        self.fails("SHA-256", ORIGINAL.replace(b"udu", b"udu#"))
        self.doc["source_id"] = "P000002"
        self.fails("header")
        raw = ORIGINAL + b"\xff"
        self.doc["source_version"] = version(raw)
        self.fails("decode", raw)

    def test_concatenated_witness_cannot_bind_either_tablet(self):
        raw = ORIGINAL + b"&P000002 = other\n1. udu\n"
        self.doc["source_version"] = version(raw)
        for sid in ("P000001", "P000002"):
            with self.subTest(source_id=sid):
                self.doc["source_id"] = sid
                self.fails("header", raw)

    def test_schema_and_integer_spelling(self):
        self.doc["revision"] = 1.0
        self.fails("floating-point")
        self.doc["revision"] = 1
        self.entry["certainty"] = 99
        self.fails("schema")

    def test_revision(self):
        old = encode(self.record)
        self.doc["revision"] = 2
        self.doc["supersedes"] = {"bytes": len(old), "sha256": sha256(old).hexdigest(),
                                  "source_id": "P000001", "revision": 1}
        self.passes(predecessor=old)
        self.fails("predecessor", predecessor=old + b"\n")
        self.doc["revision"] = 3
        self.fails("predecessor")

    def test_supporting_evidence_is_separate(self):
        other = b"&P000002\n1. udu\n"
        key = ("P000002", sha256(other).hexdigest())
        self.record["supporting_sources"] = [{
            "id": "s", "source_id": key[0], "source_version": version(other),
            "evidence": [anchor("parallel", 2, 0, 1)],
        }]
        self.fails("missing original")
        self.fails("SHA-256", witnesses={key: other.upper()})
        self.passes(witnesses={key: other})
        self.entry["evidence"] = ["parallel"]
        self.fails("invalid endpoint", witnesses={key: other})

    def test_physical_addressing(self):
        lines = source_lines("one\r\n\n  7a′?.\tšu₂\u00a0#  foo\n".encode())
        self.assertEqual(len(lines), 3)
        self.assertEqual(line_tokens(lines[2]), ["šu₂\u00a0#", "foo"])
        ref = anchor("v", 3, 0, 1, character_start=0, character_end=3)
        self.assertEqual(extract_evidence(ref, lines), "šu₂")
        self.assertEqual(native_term_id(["v"], {"v": "šu₂\n#"}), "atf:%C5%A1u%E2%82%82%20%23")
        self.doc["evidence"][3]["spans"][0]["character_end"] = 8
        self.fails("strict substring")

    def test_spans(self):
        spans = self.doc["evidence"][0]["spans"]
        spans.append({"line": 3, "token_start": 1, "token_end": 2})
        self.fails("must merge")
        spans[1]["token_start"] = 0
        self.fails("overlapping")
        spans[1]["line"] = 500
        self.fails("line out of bounds")

    def test_parts(self):
        part = self.doc["parts"][0]
        part["parent_id"] = "p"
        self.fails("cycle parts")
        part["parent_id"] = None
        part["line_ranges"][0]["end"] = 4
        self.fails("outside p")
        self.doc["parts"].append({"id": "b", "parent_id": "p", "kind": "block",
                                  "line_ranges": [{"start": 1, "end": 2}]})
        self.fails("part containment")

    def test_global_ids_and_endpoints(self):
        self.entry["measurements"][0]["expression"]["terms"][0]["id"] = "d1"
        self.fails("duplicate")
        self.entry["measurements"][0]["expression"]["terms"][0]["id"] = "t"
        self.entry["measurements"][0]["subject_ref"] = "a"
        self.fails("subject_ref")
        self.entry["measurements"][0]["subject_ref"] = "i"
        self.entry["places"] = [{"id": "link", "ref": "a", "role": "location", "evidence": ["name"]}]
        self.fails("invalid endpoint")

    def test_membership_even_without_a_recipe(self):
        self.entry["kind"] = "subtotal"
        self.entry["membership"] = {"id": "ms", "state": "partial",
                                    "target_measurement_ref": "m", "member_measurement_ids": ["i"]}
        self.fails("member_measurement_ids")

    def test_temporal_and_group_cycles(self):
        self.doc["dates"] = [{"id": "when", "kind": "relative", "base_ref": "when",
                              "relation": "after", "evidence": ["name"]}]
        self.fails("cycle temporal")
        self.doc["dates"][0].update(base_ref="e", offset={"unit": "month", "value": "2/4"})
        self.fails("nonreduced")
        self.entry.update(kind="group", group_members=["e"])
        self.fails("cycle groups")

    def test_actor_scope_and_attachment_uniqueness(self):
        self.entry["kind"] = "group"
        self.record["relations"] = [{"id": "rel", "type": "on_behalf_of",
                                     "subject_id": "e", "object_id": "a", "evidence": ["name"]}]
        self.fails("missing scope")
        self.record["relations"][0]["scope_refs"] = ["e"]
        self.passes()
        self.entry["participants"] = [{"id": k, "role": "beneficiary", "ref": "a",
                                       "evidence": ["name"]} for k in ("b", "c")]
        self.fails("duplicate attachment")

    def test_literal_and_normalization(self):
        mention = self.record["mentions"][0]
        mention["literal"] = "lu2"
        self.fails("literal")
        mention.update(literal="[lu2]", search_form="lu")
        self.fails("search_form")

    def test_native_labels_and_unsupported_inference(self):
        item = self.entry["items"][0]
        item["attributes"]["sex"]["evidence"] = ["noun"]
        self.fails("native attribute")
        item["native_term_id"] = "atf:udu%20nita2"
        self.fails("native term")
        item.update(designation=None, native_term_id=None)
        self.fails("inferred item")

    def test_coverage_absence_and_assessed_null(self):
        self.doc["document_type"] = None
        self.fails("missing null qualification")
        self.doc["coverage"] = {"status": "partial", "gaps": [
            {"id": "g", "reason": "unprocessed", "evidence": ["lost"]}]}
        self.passes()
        self.doc["coverage"]["status"] = "complete"
        self.fails("schema")

    def test_unreadable_material_and_uncertainty(self):
        self.entry["items"] = None
        self.entry.pop("measurements")
        qualify(self.record, "e", "/items")
        self.passes()
        self.doc["important_uncertainty"].clear()
        self.fails("important_uncertainty")
        self.record["qualifications"][0]["reading_marks"][0]["evidence_ref"] = "name"
        self.fails("reading mark")
        self.record["qualifications"][0].pop("reading_marks")
        self.fails("lost content")

    def test_targets(self):
        qualify(self.record, "e", "/items/0/type_id")
        self.fails("traverses array")
        target = self.record["qualifications"][0]["targets"][0]
        target.update(record_id="i", field="/native_term_id")
        self.fails("immutable target")
        target.update(record_id="i", field="/attributes/sex/value")
        self.entry["items"][0]["attributes"]["sex"]["value"] = None
        self.passes()

    def test_numeral_decoder(self):
        for text, unit, expected in (
            ("1(u) 2(disz)-a-kam", "month", "12"), ("2(disz)-a-bi#", "count", "2"),
            ("1(szargal){gal}", "atf:szargal", "1"), ("1(szargal){gal}", None, "216000"),
            ("igi-1(u) 2(disz)-gal2", None, "1/12"), ("4(disz)-gal2", None, "None"),
            ("3(asz)+[2(asz)]", "gur", "5"), ("1(u)+[(1(u))]+3(disz)", "count", "23"),
            ("1(u) la2 1(disz@t)-ta", None, "9"), ("[n] 2(asz)", "gur", "None"),
        ):
            with self.subTest(text=text, unit=unit):
                self.assertEqual(str(written_coefficient(text, unit)), expected)

    def test_numeric_cache_and_candidate(self):
        measure = self.entry["measurements"][0]
        measure["adopted"]["components"]["count"] = "3"
        self.fails("arithmetic")
        measure["adopted"]["components"]["count"] = "2"
        qualify(self.record, "m", "/subject_ref")
        measure["subject_ref"] = None
        self.record["qualifications"][0]["alternatives"] = {
            "exhaustive": False, "options": [{"id": "opt", "assignments": [
                {"target": {"record_id": "m", "field": "/subject_ref"}, "value": "name"}]}]}
        self.fails("candidate_reference")


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class LabelTests(unittest.TestCase):
    def setUp(self):
        self.record = minimal()
        self.attribute = {
            "id": "rel", "type": "unclassified", "subject_id": "e",
            "native_label": "animal_class", "evidence": ["noun", "sex"],
            "value": {"code": "unclassified", "native_term": "udu nita2"},
        }
        self.record["relations"].append(self.attribute)

    def test_exact_native_term_with_history(self):
        before = deepcopy(self.record)
        changes = repair_labels(self.record, ORIGINAL)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0][:3], ("/relations/0/native_label", "animal_class", "udu nita2"))
        self.assertTrue(changes[0][3])
        before["relations"][0]["native_label"] = "udu nita2"
        self.assertEqual(before, self.record)
        self.assertEqual(repair_labels(self.record, ORIGINAL), [])
        with self.assertRaises(ValueError):
            repair_labels(self.record, ORIGINAL + b" ")

    def test_visible_prefix_requires_an_independent_complete_phrase(self):
        link = {"id": "l", "ref": "a", "role": "unclassified",
                "native_label": "nita2 native account designation", "evidence": ["sex"]}
        self.record["entries"][0]["participants"] = [link]
        self.attribute["native_label"] = "udu"
        changes = repair_labels(self.record, ORIGINAL)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0][:3], ("/entries/0/participants/0/native_label",
                                        "nita2 native account designation", "nita2"))
        for label in ["nita2 no receipt", "nita2 ba-a-gar", "nita2 ... status",
                      "nita2-gal2 account designation", "nita2 unclear", "account holder"]:
            link["native_label"] = label
            self.assertEqual(repair_labels(self.record, ORIGINAL), [])
        link["native_label"] = "nita2 designation"
        qualify(self.record, "l", "/role")
        self.assertEqual(repair_labels(self.record, ORIGINAL), [])

    def test_skip_missing_or_unsafe_terms(self):
        for label, term, evidence in [
            ("stock_status", "u", "noun"), ("stock_status", "udu", "sex"),
            ("metrological_standard", "udu", "noun"), ("stock_status", "2(disz)", "count"),
            ("stock_status", "$ end broken", "lost"), ("no further stock", "udu", "noun"),
            ("lu2", "[lu2]", "name"), ("udu", "udu", "noun"),
        ]:
            with self.subTest(label=label, term=term):
                self.attribute.update(native_label=label, evidence=[evidence])
                self.attribute["value"]["native_term"] = term
                self.assertEqual(repair_labels(self.record, ORIGINAL), [])

    def test_skip_qualified_or_candidate_caption(self):
        qualify(self.record, "rel", "/native_label")
        self.assertEqual(repair_labels(self.record, ORIGINAL), [])
        q = self.record["qualifications"][0]
        q["targets"][0]["field"] = "/value"
        self.assertEqual(repair_labels(self.record, ORIGINAL), [])
        q["targets"][0]["field"] = "/subject_id"
        q["alternatives"] = {"options": [{"assignments": [
            {"target": {"record_id": "rel", "field": "/native_label"}, "value": "udu"},
        ]}]}
        self.assertEqual(repair_labels(self.record, ORIGINAL), [])


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class SearchKeyTests(unittest.TestCase):
    def setUp(self):
        self.record = minimal()
        self.mention = self.record["mentions"][0]
        self.mention["search_form"] = "[lu2]"
        qualify(self.record, "a", "/search_form")
        self.q = self.record["qualifications"][0]
        self.q.pop("null_reason")
        self.q["support"] = "well_supported"

    def test_exact_key_only(self):
        self.assertEqual(search_warnings(self.record), ["/mentions/0/search_form"])
        expected = deepcopy(self.record)
        expected["mentions"][0]["search_form"] = "lu2"
        changes = repair_search(self.record, ORIGINAL)
        self.assertEqual(changes[0][:3], ("/mentions/0/search_form", "[lu2]", "lu2"))
        self.assertEqual(self.record, expected)
        self.assertEqual(search_warnings(self.record), [])
        self.assertEqual(repair_search(self.record, ORIGINAL), [])

    def test_preserve_authored_segmentation(self):
        self.record["document"]["evidence"][3] = anchor("name", 4, 0, 1)
        self.mention["literal"] = "[lu2]-ta"
        for old, expected in [("[lu2]", "lu2"), ("[lu2]-ta", "lu2-ta"), ("[lu]", "[lu]")]:
            self.mention["search_form"] = old
            repair_search(self.record, ORIGINAL)
            self.assertEqual(self.mention["search_form"], expected)

    def test_keep_disputed_or_unassessed_readings(self):
        self.q["support"] = "ambiguous"
        self.assertEqual(repair_search(self.record, ORIGINAL), [])
        self.q["support"] = "well_supported"
        self.q["alternatives"] = {"options": [{"assignments": [
            {"target": {"record_id": "a", "field": "/search_form"}, "value": "lu2"},
        ]}]}
        self.assertEqual(repair_search(self.record, ORIGINAL), [])
        self.record["qualifications"].clear()
        self.assertEqual(repair_search(self.record, ORIGINAL), [])

    def test_no_silent_deletion_or_misattribution(self):
        with self.assertRaises(ValueError):
            repair_search(self.record, ORIGINAL + b" ")
        self.mention["literal"] = "lu2"
        with self.assertRaises(ValueError):
            repair_search(self.record, ORIGINAL)
        deleted = ORIGINAL.replace(b"[lu2]", b"<<u>>")
        self.record["document"]["source_version"] = version(deleted)
        self.mention.update(literal="<<u>>", search_form="<<u>>")
        self.assertEqual(repair_search(self.record, deleted), [])
        self.assertTrue(search_warnings(self.record))


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class AmbiguousSearchTests(unittest.TestCase):
    def setUp(self):
        self.record = minimal()
        m = self.record["mentions"][0]
        qualify(self.record, "a", "/search_form")
        q = self.record["qualifications"][0]
        q.update(support="ambiguous", reading_marks=[dict(condition="restored", evidence_ref="name")])
        q.pop("null_reason")
        self.record["reasoning"][0].update(text="The printed name is supplied. Its spelling "
                                               "is only a proposal.", evidence_refs=["name"])
        fingerprint = _reading_binding(self.record["document"], local_index(self.record), m, q)
        self.screened = {"P000001": {"a": ("q", "lu2", fingerprint)}}

    def apply(self, record, original=ORIGINAL):
        with patch("maintenance.validator.search._screened", return_value=self.screened):
            return repair_ambiguous_search(record, original)

    def test_preserve_spelling_only_as_one_open_candidate(self):
        changes = self.apply(self.record)
        self.assertEqual(changes[0][:3], ("/mentions/0/search_form", "lu2", None))
        self.assertEqual(self.apply(self.record), [])
        self.assertEqual(validate(self.record, ORIGINAL), [])
        q = self.record["qualifications"][0]
        self.assertEqual(q["support"], "ambiguous")
        self.assertEqual(q["null_reason"], "unresolved")
        self.assertEqual(q["alternatives"], {
            "exhaustive": False, "options": [{"id": "spelling_a", "assignments": [
                {"target": {"record_id": "a", "field": "/search_form"}, "value": "lu2"},
            ]}],
        })
        raw = encode(self.record)
        envelope = dict(source_id="P000001", record_json=raw.decode(), current=True,
                        version_hash=sha256(raw).hexdigest(), original_hash=sha256(ORIGINAL).hexdigest())
        row = materialize(envelope, ORIGINAL)
        self.assertEqual(row["branches"][0]["status"], "held")
        self.assertIsNone(row["record"]["mentions"][0]["search_form"])

    def test_screened_only_and_never_split_assignments(self):
        self.assertEqual(repair_ambiguous_search(self.record, ORIGINAL), [])
        with self.assertRaises(ValueError):
            self.apply(self.record, ORIGINAL + b" ")
        for update in (
            lambda r: r["mentions"][0].update(kind="place"),
            lambda r: r["document"]["evidence"][3]["spans"][0].update(character_end=4),
            lambda r: r["reasoning"][0].update(text="A different assessment."),
            lambda r: r["qualifications"][0].update(support="well_supported"),
            lambda r: r["qualifications"][0].update(alternatives={"options": []}),
            lambda r: r["qualifications"][0]["targets"].append({"record_id": "a", "field": "/kind"}),
            lambda r: r["qualifications"].append(dict(r["qualifications"][0], id="q2")),
        ):
            record = deepcopy(self.record)
            update(record)
            self.assertEqual(self.apply(record), [])


if __name__ == "__main__":
    unittest.main()
