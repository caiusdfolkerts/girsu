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

    def test_explicit_decision_preserves_a_reading_hold(self):
        target = dict(record_id="m1", field="/search_form")
        q = dict(id="q1", support="ambiguous", targets=[target], reasoning_ref="why")
        reason = dict(id="why", text="The spelling is uncertain.", evidence_refs=["name"])
        self.record["qualifications"].append(q)
        self.record["reasoning"].append(reason)
        step = ["m1", "tul2-ta-ta", "tul2-ta", "tul2-ta-ta", ["name", "source"],
                ["link"], "q1", "Only the outer ta marks the source."]
        original = deepcopy(q)
        case_endings.reviewed_keys(self.record, [step], self.raw)
        self.assertEqual(self.record["qualifications"], [original])
        self.assertEqual(reason["evidence_refs"], ["name", "source"])
        self.assertEqual(reason["text"], "The spelling is uncertain. Only the outer ta marks the source.")
        self.assertEqual(self.record["mentions"][0]["literal"], "tul2-ta-ta")
        self.assertEqual(self.record["mentions"][0]["search_form"], "tul2-ta")

    def test_reviewed_key_requires_exact_source_and_outer_suffix(self):
        step = ["m1", "tul2-ta-ta", "tul2-ta", "tul2-ta-ta", ["name", "source"],
                ["link"], None, "Only the last ta is the case ending."]
        for field, altered in [(2, "tul2"), (3, "tul2-ta"), (4, ["source"]),
                               (5, []), (6, "q1")]:
            with self.subTest(field=field):
                other = step.copy()
                other[field] = altered
                with self.assertRaises(ValueError):
                    case_endings.reviewed_keys(self.record, [other], self.raw)
        self.assertFalse(self.record["qualifications"])
        case_endings.reviewed_keys(self.record, [step], self.raw)
        q, = self.record["qualifications"]
        self.assertEqual(q["targets"], [dict(record_id="m1", field="/search_form")])
        self.assertEqual(q["support"], "well_supported")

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


class ContextualPlaceTests(unittest.TestCase):
    def setUp(self):
        from maintenance.author import RecordBuilder
        self.raw = b"&P999998 = Example\n1. szuszin{ki}-ta du-ni\n"
        builder = RecordBuilder("P999998", self.raw)
        mention = builder.anchor(2, 0, 1)
        phrase = builder.anchor(2, 0, 2)
        key = builder.mention("place", [mention], "body", "szuszin{ki}-ta")
        self.record = builder.record
        self.rel = dict(id="route", native_label="szuszin{ki}-ta du-ni", type="unclassified",
                        object_id=key, evidence=[phrase])
        self.record["relations"].append(self.rel)
        self.plan = [[key, "szuszin{ki}-ta", "szuszin{ki}", [mention, phrase], "route:route"]]

    def apply(self):
        return case_endings.place_keys(self.record, self.plan, self.raw)

    def test_preserve_direction_on_native_clause(self):
        old = deepcopy(self.rel)
        edit, = self.apply()
        self.assertEqual(edit["new"], "szuszin{ki}")
        self.assertEqual(self.rel, old)
        self.assertIn("origin", self.record["reasoning"][0]["text"])

    def test_do_not_strip_ambiguous_mismatched_or_layered_ending(self):
        self.rel["object_id"] = "other"
        with self.assertRaises(ValueError):
            self.apply()
        self.rel["object_id"] = self.plan[0][0]
        self.record["qualifications"] = [dict(support="ambiguous", targets=[
            dict(record_id="route", field="/object_id")])]
        with self.assertRaises(ValueError):
            self.apply()
        self.record["qualifications"] = []
        self.plan[0][-1] = "granary:no_link"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record["mentions"][0]["search_form"], "szuszin{ki}-ta")


class PersonalClauseTests(unittest.TestCase):
    def make_clause(self, *clauses):
        lines = [f"{i}. {clause}" for i, clause in enumerate(clauses, 1)]
        self.raw = ("&P000001 = Test\n" + "\n".join(lines) + "\n").encode()
        self.r = dict(document=dict(source_id="P000001", evidence=[],
                                    source_version=dict(sha256=digest(self.raw), bytes=len(self.raw))),
                      entries=[], relations=[], mentions=[], qualifications=[], reasoning=[])
        for i, clause in enumerate(clauses, 1):
            self.anchor("a" + str(i), i, 0, len(clause.split()))

    def anchor(self, key, line, left, right):
        self.r["document"]["evidence"].append(dict(
            id=key, spans=[dict(line=line + 1, token_start=left, token_end=right)]))

    def name(self, key, word, ref):
        self.r["mentions"].append(dict(id=key, literal=word, search_form=word, kind="person", evidence=[ref]))

    def apply(self):
        return case_endings.repair(self.r, [self.step], self.raw)

    def test_source_suffix_is_on_the_kin_phrase(self):
        self.make_clause("ki lu2 dumu ur-mes-ta")
        self.anchor("owner", 1, 1, 2)
        self.anchor("parent", 1, 3, 4)
        self.name("son", "lu2", "owner")
        self.name("m", "ur-mes-ta", "parent")
        p = dict(id="p", role="source", ref="son", evidence=["a1"])
        self.r["entries"].append(dict(participants=[p]))
        self.r["relations"].append(dict(id="r", type="child_of", subject_id="son", object_id="m", evidence=["a1"]))
        self.step = ["m", "ur-mes-ta", "ur-mes", ["parent", "a1"], "kin_source:p:r"]
        p["role"] = "recipient"
        with self.assertRaisesRegex(ValueError, "source heading"):
            self.apply()
        p["role"] = "source"
        self.assertEqual(self.apply()[0]["new"], "ur-mes")
        self.assertEqual(self.r["mentions"][1]["literal"], "ur-mes-ta")

    def test_multiple_children_are_required_for_plural(self):
        self.make_clause("lu2", "ba-zi", "dumu ab-ba-me")
        self.anchor("parent", 3, 1, 2)
        self.name("m", "ab-ba-me", "parent")
        for i, word in enumerate(("lu2", "ba-zi"), 1):
            self.name(f"c{i}", word, f"a{i}")
            self.r["relations"].append(dict(id=f"r{i}", type="child_of", subject_id=f"c{i}",
                                            object_id="m", evidence=["a3"]))
        self.step = ["m", "ab-ba-me", "ab-ba", ["parent", "a3", "a1", "a2"], "plural:r1:r1"]
        with self.assertRaisesRegex(ValueError, "plural dumu"):
            self.apply()
        self.step[-1] = "plural:r1:r2"
        self.assertEqual(self.apply()[0]["new"], "ab-ba")

    def test_receipt_requires_a_local_predicate_and_a_live_name(self):
        self.make_clause("ur-mes-ke4", "szu ba-ti")
        self.name("m", "ur-mes-ke4", "a1")
        p = dict(id="p", role="recipient", ref="m", evidence=["a1"])
        self.r["entries"].append(dict(participants=[p]))
        self.step = ["m", "ur-mes-ke4", "ur-mes", ["a1", "a2"], "receiver:p"]
        with self.assertRaisesRegex(ValueError, "receipt"):
            self.apply()
        p["evidence"].append("a2")
        self.r["qualifications"].append(dict(support="ambiguous", targets=[dict(record_id="m", field="/kind")]))
        with self.assertRaisesRegex(ValueError, "qualified personal"):
            self.apply()
        self.r["qualifications"].clear()
        self.assertEqual(self.apply()[0]["new"], "ur-mes")


class MarkedEndingTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. ki lu2-<ta>\n"
        self.plan = [["m", "lu2-ta", "lu2", "ev", "lu2-<ta>", 2,
                      "The inserted ablative is external to the name."]]
        self.record = dict(
            document=dict(source_id="P999998", source_version=dict(sha256=digest(self.raw), bytes=len(self.raw)),
                          evidence=[dict(id="ev", spans=[dict(line=2, token_start=1, token_end=2)])]),
            mentions=[dict(id="m", literal="lu2-<ta>", evidence=["ev"], search_form="lu2-ta")],
            qualifications=[], reasoning=[])

    def test_outer_mark_preserved(self):
        case_endings.exact(self.record, self.plan, self.raw)
        mention, = self.record["mentions"]
        self.assertEqual(mention["literal"], "lu2-<ta>")
        self.assertEqual(mention["search_form"], "lu2")
        self.assertEqual(self.record["qualifications"][0]["targets"], [dict(record_id="m", field="/search_form")])
        with self.assertRaises(ValueError):
            case_endings.exact(self.record, self.plan, self.raw)

    def test_existing_hold_wrong_evidence_or_internal_change(self):
        change = self.plan[0]
        change[2] = "lu"
        with self.assertRaisesRegex(ValueError, "ending"):
            case_endings.exact(self.record, self.plan, self.raw)
        change[2] = "lu2"
        change[5] = 3
        with self.assertRaisesRegex(ValueError, "evidence"):
            case_endings.exact(self.record, self.plan, self.raw)
        change[5] = 2
        self.record["qualifications"].append(dict(id="hold", targets=[dict(record_id="m", field="/search_form")]))
        with self.assertRaisesRegex(ValueError, "assessed"):
            case_endings.exact(self.record, self.plan, self.raw)


class RestoredFieldTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P000001 = Test\n1. a-sza3 du6\n2. a-sza3 du6\n3. a-[sza3 du6]\n"
        anchors = [dict(id=key, spans=[dict(line=line, token_start=start, token_end=2)])
                   for key, line, start in (("l1", 2, 0), ("n1", 2, 1),
                                            ("l2", 3, 0), ("n2", 3, 1), ("l3", 4, 0))]
        doc = dict(source_id="P000001", source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)),
                   evidence=anchors)
        places = [dict(id=key, kind="place", search_form="du6", literal="du6", evidence=[ref])
                  for key, ref in [("m1", "n1"), ("m2", "n2")]]
        places.append(dict(id="m3", kind="place", search_form="a-sza3 du6",
                           literal="a-[sza3 du6]", evidence=["l3"]))
        q = dict(id="q", support="well_supported", reasoning_ref="note",
                 targets=[dict(record_id="m3", field="/search_form")],
                 reading_marks=[dict(condition="restored", evidence_ref="l3")])
        note = dict(id="note", evidence_refs=["l1", "l2", "l3"], text="Parallel field phrase.")
        self.record = dict(document=doc, mentions=places, qualifications=[q], reasoning=[note])
        self.plan = [["m3", "q", [["m1", "l1"], ["m2", "l2"]], "Same field boundary."]]

    def test_existing_restoration_keeps_evidence_and_literal(self):
        old = deepcopy(self.record)
        case_endings.field_name(self.record, self.plan, self.raw)
        old["mentions"][2]["search_form"] = "du6"
        old["reasoning"][0]["text"] += " Same field boundary."
        self.assertEqual(self.record, old)

    def test_held_or_different_word(self):
        for obj, change in [(self.record["qualifications"][0], dict(support="ambiguous")),
                            (self.record["mentions"][1], dict(search_form="a-sza3 du6"))]:
            old = obj.copy()
            obj.update(change)
            with self.assertRaises(ValueError):
                case_endings.field_name(self.record, self.plan, self.raw)
            obj.update(old)
