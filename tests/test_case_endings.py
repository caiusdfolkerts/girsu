"""Case-ending amendments use selected occurrences and their original phrases."""

from copy import deepcopy
import unittest

from maintenance import case_endings
from maintenance.storage import digest, encode


class CaseEndingTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P000001 = Test\n1. ki tul2-ta-ta\n2. tul2-ta\n"
        self.record = {
            "document": {
                "source_id": "P000001",
                "source_version": {"sha256": digest(self.raw), "bytes": len(self.raw)},
                "evidence": [
                    {"id": "name", "spans": [{"line": 2, "token_start": 1, "token_end": 2}]},
                    {"id": "source", "spans": [{"line": 2, "token_start": 0, "token_end": 2}]},
                    {"id": "other", "spans": [{"line": 3, "token_start": 0, "token_end": 1}]},
                ],
            },
            "mentions": [
                {"id": "m1", "literal": "tul2-ta-ta", "search_form": "tul2-ta-ta",
                 "kind": "person", "evidence": ["name"]},
                {"id": "m2", "literal": "tul2-ta", "search_form": "tul2-ta",
                 "kind": "person", "evidence": ["other"]},
            ],
            "entries": [{"participants": [
                {"id": "link", "ref": "m1", "role": "source", "evidence": ["source"]}
            ]}],
            "qualifications": [],
            "reasoning": [],
        }
        self.plan = [["m1", "tul2-ta-ta", "tul2-ta", ["name", "source"], "source:link"]]

    def test_exact_key_only_and_idempotence(self):
        old = deepcopy(self.record)
        changes = case_endings.repair(self.record, self.plan, self.raw)
        self.assertEqual(changes[0]["new"], "tul2-ta")
        before = encode(self.record)
        self.assertEqual(case_endings.repair(self.record, self.plan, self.raw), [])
        self.assertEqual(encode(self.record), before)
        old["mentions"][0]["search_form"] = "tul2-ta"
        q = self.record["qualifications"].pop()
        self.assertEqual(q["targets"], [{"record_id": "m1", "field": "/search_form"}])
        self.assertEqual(q["support"], "well_supported")
        self.assertEqual(self.record["reasoning"].pop()["evidence_refs"], ["name", "source"])
        self.assertEqual(self.record, old)

    def test_edited_literal_and_prior_assessment(self):
        self.raw = self.raw.replace(b"tul2-ta-ta", b"tul2-ta-ta#")
        self.record["document"]["source_version"] = {"bytes": len(self.raw), "sha256": digest(self.raw)}
        self.record["mentions"][0]["literal"] = "tul2-ta-ta#"
        q = dict(id="q1", targets=[dict(record_id="m1", field="/search_form")],
                 support="well_supported", reasoning_ref="why")
        self.record["qualifications"].append(q)
        case_endings.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.record["mentions"][0]["literal"], "tul2-ta-ta#")
        self.assertEqual(self.record["qualifications"][0], q)

    def test_changed_roles_and_held_readings(self):
        for role, support in [("recipient", "well_supported"), ("source", "ambiguous")]:
            with self.subTest(role=role, support=support):
                record = deepcopy(self.record)
                record["entries"][0]["participants"][0]["role"] = role
                record["qualifications"] = [dict(id="q1", support=support,
                                                targets=[dict(record_id="m1", field="/search_form")])]
                before = deepcopy(record)
                with self.assertRaises(ValueError):
                    case_endings.repair(record, self.plan, self.raw)
                self.assertEqual(record, before)

    def test_anchor_and_stale_bytes(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            case_endings.repair(self.record, self.plan, self.raw + b"\n")
        self.plan[0][3][1] = "other"
        with self.assertRaisesRegex(ValueError, "source phrase"):
            case_endings.repair(self.record, self.plan, self.raw)

    def test_lexical_and_already_segmented_boundaries(self):
        self.record["mentions"][0]["search_form"] = "tul2-ta"
        with self.assertRaisesRegex(ValueError, "changed key"):
            case_endings.repair(self.record, self.plan, self.raw)
        self.plan[0][:3] = ["m1", "tul2-ta", "tul2"]
        self.raw = self.raw.replace(b"tul2-ta-ta", b"tul2-ta")
        self.record["document"]["source_version"] = {"bytes": len(self.raw), "sha256": digest(self.raw)}
        self.record["mentions"][0]["literal"] = "tul2-ta"
        with self.assertRaisesRegex(ValueError, "lexical"):
            case_endings.repair(self.record, self.plan, self.raw)

    def test_other_case_requires_local_comparison(self):
        self.raw = b"&P000001 = Test\n1. mu tul2-ta-sze3\n2. tul2-ta\n"
        self.record["document"]["source_version"] = {"bytes": len(self.raw), "sha256": digest(self.raw)}
        self.record["mentions"][0].update(literal="tul2-ta-sze3", search_form="tul2-ta-sze3")
        self.plan = [["m1", "tul2-ta-sze3", "tul2-ta", ["name", "source"], "mu"]]
        with self.assertRaisesRegex(ValueError, "local comparison"):
            case_endings.repair(self.record, self.plan, self.raw)
        self.plan[0][3].append("other")
        self.assertEqual(case_endings.repair(self.record, self.plan, self.raw)[0]["new"], "tul2-ta")

    def test_unique_pinned_versions(self):
        plans = case_endings.decisions()
        self.assertTrue(plans)
        for version, plan in plans.values():
            self.assertRegex(version, r"^[0-9a-f]{64}$")
            self.assertEqual(len(plan), len({item[0] for item in plan}))


class DirectionalPlaces(unittest.TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. a-sza3 sa6-ta gen-na\n"
        self.place = dict(id="m", literal="a-sza3 sa6-ta", kind="place", evidence=["e"],
                          search_form="a-sza3 sa6-ta")
        self.link = dict(id="l", role="origin", evidence=["e"], ref="m")
        anchor = dict(id="e", spans=[dict(line=2, token_start=0, token_end=2)])
        source = dict(sha256=digest(self.text), bytes=len(self.text))
        doc = dict(source_id="P999998", source_version=source, evidence=[anchor])
        self.record = dict(document=doc, mentions=[self.place], entries=[dict(places=[self.link])],
                           qualifications=[], reasoning=[])
        self.plan = [["m", "a-sza3 sa6-ta", "a-sza3 sa6", ["e"], "l"]]

    def apply(self):
        return case_endings.place_keys(self.record, self.plan, self.text)

    def test_outer_suffix_without_change_to_evidence_or_links(self):
        prior = deepcopy(self.record)
        edit, = self.apply()
        self.assertEqual(edit["new"], "a-sza3 sa6")
        self.assertEqual(self.place["search_form"], "a-sza3 sa6")
        self.assertEqual(self.place["literal"], prior["mentions"][0]["literal"])
        self.assertEqual(self.record["entries"], prior["entries"])
        self.assertEqual(self.apply(), [])

    def test_conflicting_direction_or_existing_qualification(self):
        self.record["entries"].append(dict(places=[dict(self.link, id="l2", role="destination")]))
        with self.assertRaisesRegex(ValueError, "direction"):
            self.apply()
        self.record["entries"].pop()
        self.record["qualifications"] = [dict(support="well_supported",
                                               targets=[dict(record_id="m", field="/search_form")])]
        with self.assertRaisesRegex(ValueError, "qualified place"):
            self.apply()

    def test_wrong_boundary_is_rejected(self):
        self.plan[0][2] = "sa6"
        with self.assertRaisesRegex(ValueError, "unsupported place"):
            self.apply()

    def test_institution_key_requires_a_supported_source(self):
        self.text = self.text.replace(b"a-sza3 sa6", b"i3-dub sa6")
        self.record["document"]["source_version"] = dict(sha256=digest(self.text), bytes=len(self.text))
        self.place.update(kind="institution", literal="i3-dub sa6-ta", search_form="i3-dub sa6-ta")
        self.plan[0][1:3] = ["i3-dub sa6-ta", "i3-dub sa6"]
        self.record["entries"] = [dict(participants=[self.link])]
        apply = case_endings.institutions
        with self.assertRaisesRegex(ValueError, "direction"):
            apply(self.record, self.plan, self.text)
        self.link["role"] = "source"
        self.record["qualifications"] = [dict(support="ambiguous",
                                                targets=[dict(record_id="l", field="/role")])]
        with self.assertRaisesRegex(ValueError, "direction"):
            apply(self.record, self.plan, self.text)
        self.record["qualifications"].clear()
        edit, = apply(self.record, self.plan, self.text)
        self.assertEqual(edit["new"], "i3-dub sa6")
        self.assertEqual(self.place["literal"], "i3-dub sa6-ta")
        self.assertFalse(apply(self.record, self.plan, self.text))
