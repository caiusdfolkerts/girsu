"""V1 office mappings require an adopted title and an exact written office."""

from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if find_spec("jsonschema_rs"):
    from maintenance.validator.titles import repair_titles


def fixture(term, written=None):
    line = written or term
    raw = f"&P000001 = test\n@tablet\n1. ur-mes {line}\n".encode()
    record = {
        "document": {
            "source_id": "P000001",
            "source_version": {"bytes": len(raw), "sha256": sha256(raw).hexdigest()},
            "evidence": [{"id": "ev1", "spans": [
                {"line": 3, "token_start": 0, "token_end": 1 + len(line.split())}
            ]}],
        },
        "mentions": [{"id": "m1", "kind": "person"}],
        "relations": [{
            "id": "rel1", "type": "title", "subject_id": "m1", "evidence": ["ev1"],
            "value": {"code": "unclassified", "native_term": term},
        }],
        "qualifications": [],
    }
    return record, raw


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class TitleRepairTests(unittest.TestCase):
    def unchanged(self, record, raw):
        before = deepcopy(record)
        self.assertEqual(repair_titles(record, raw), [])
        self.assertEqual(record, before)

    def test_exact_titles_only_change_code(self):
        for office, code in [
            ("dub-sar", "scribe"), ("sagi", "cupbearer"), ("engar", "farmer"),
            ("ugula", "overseer"), ("nu-banda3", "overseer"),
            ("nu-banda3-gu4", "overseer"), ("ensi2", "governor"),
            ("gudu4", "gudu_priest"), ("szabra", "administrator"),
            ("muhaldim", "cook"), ("aszgab", "leatherworker"),
            ("lu2 kas4", "messenger"), ("lu2-kas4", "messenger"),
            ("lu2 kin-gi4-a", "messenger"), ("lu2 kin-gi4-a lugal", "messenger"),
            ("sukkal kas4", "messenger"), ("ugula kikken", "overseer"),
            ("ugula kikken2", "overseer"), ("ugula usz-bar", "overseer"),
            ("ugula-me", "overseer"), ("nu-banda3-ta", "overseer"),
            ("nu-banda3-gu4-me", "overseer"), ("dub-sar lugal", "scribe"),
            ("szabra-e2", "administrator"), ("szabra-ta", "administrator"),
            ("szabra-ne", "administrator"),
        ]:
            with self.subTest(office=office):
                record, raw = fixture(office)
                expected = deepcopy(record)
                expected["relations"][0]["value"]["code"] = code
                changes = repair_titles(record, raw)
                self.assertEqual(len(changes), 1)
                self.assertEqual(changes[0][:3], ("/relations/0/value/code", "unclassified", code))
                self.assertTrue(changes[0][3])
                self.assertEqual(record, expected)
                self.unchanged(record, raw)

    def test_open_or_qualified_terms(self):
        for term in ("sanga", "sukkal", "sukkal-mah", "ra2-gaba", "ra-gaba",
                     "sukkal lugal", "kas4", "lu2 kas4#",
                     "ugula kas4", "engar-ta", "dub-sar#", "[sagi]", "ensi2?"):
            self.unchanged(*fixture(term))
        for written in ("[engar]", "engar#", "engar?", "engar-ta", "lu2-engar", "engar engar"):
            self.unchanged(*fixture("engar", written))
        record, raw = fixture("engar", "lu2-engar")
        record["document"]["evidence"][0]["spans"][0].update(
            token_start=1, character_start=4, character_end=9)
        self.unchanged(record, raw)

    def test_phrase_must_be_contiguous_and_unique_in_evidence(self):
        for written in ("lu2 x kas4", "lu2 kas4?", "lu2 kas4 lu2 kas4", "lu2-kas4"):
            self.unchanged(*fixture("lu2 kas4", written))
        record, raw = fixture("lu2 kas4")
        record["document"]["evidence"][0]["spans"][0]["token_end"] = 2
        self.unchanged(record, raw)

    def test_existing_discussion_outside_title_targets(self):
        for term, text in (
            ("lu2 kas4", "Preserve the native LU2-KAS4 title without a controlled gloss."),
            ("nu-banda3", "The nu-banda3 office is outside the coarse categories."),
            ("nu-banda3-gu4", "The nu-banda office is retained in its native scope."),
            ("szabra-ne", "The SHABRA title remains native."),
            ("ugula kikken", "The ugula here is an unresolved office."),
            ("dub-sar", "The DUBSAR is a specific office in this proceeding."),
        ):
            record, raw = fixture(term)
            record["reasoning"] = [{"id": "r1", "text": text, "evidence_refs": ["ev1"]}]
            self.unchanged(record, raw)
        record, raw = fixture("lu2 kas4")
        record["reasoning"] = [{"id": "r1", "text": "The last month is damaged."}]
        self.assertEqual(len(repair_titles(record, raw)), 1)

    def test_existing_decisions_and_targets(self):
        for code in (None, "administrator", "governor"):
            record, raw = fixture("ensi2")
            record["relations"][0]["value"]["code"] = code
            self.unchanged(record, raw)
        for key, field in (("rel1", "/value"), ("rel1", "/value/code"),
                           ("rel1", "/subject_id"), ("m1", "/kind")):
            record, raw = fixture("sagi")
            record["qualifications"] = [{"targets": [{"record_id": key, "field": field}]}]
            self.unchanged(record, raw)
        record, raw = fixture("sagi")
        record["qualifications"] = [{"targets": [], "alternatives": {"options": [
            {"assignments": [{"target": {"record_id": "rel1", "field": "/value/code"}}]}
        ]}}]
        self.unchanged(record, raw)

    def test_missing_bearer_or_wrong_relation(self):
        record, raw = fixture("sagi")
        record["relations"][0]["subject_id"] = None
        self.unchanged(record, raw)
        record, raw = fixture("sagi")
        record["mentions"][0]["kind"] = "place"
        self.unchanged(record, raw)
        record, raw = fixture("sagi")
        record["relations"][0]["type"] = "unclassified"
        self.unchanged(record, raw)

    def test_bound_original_required(self):
        record, raw = fixture("dub-sar")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            repair_titles(record, raw.replace(b"ur-mes", b"ur-mu2"))
        self.assertEqual(record["relations"][0]["value"]["code"], "unclassified")


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class AssessedOfficeTests(unittest.TestCase):
    def setUp(self):
        self.record, self.raw = fixture("nu-banda3")
        self.title = self.record["relations"][0]
        self.title["subject_id"] = None
        self.step = ["rel1", "unclassified", "overseer", "nu-banda3", None,
                     {"ev1": "ur-mes nu-banda3"}, "The office is secure under both possible attachments."]
        target = dict(record_id="rel1", field="/subject_id")
        self.hold = dict(id="q1", support="ambiguous", targets=[target],
                         alternatives=dict(options=[dict(assignments=[dict(target=target, value=name)])
                                                    for name in ("m1", "m2")]))
        self.record["qualifications"].append(self.hold)

    def apply(self):
        from maintenance import office_codes
        return office_codes.repair(self.record, [self.step], self.raw)

    def test_title_does_not_decide_bearer_or_create_role(self):
        expected = deepcopy(self.record)
        expected["relations"][0]["value"]["code"] = "overseer"
        self.apply()
        self.assertEqual(self.record, expected)

    def test_do_not_decide_a_guarded_code(self):
        self.hold["targets"].append(dict(record_id="rel1", field="/value/code"))
        with self.assertRaisesRegex(ValueError, "adopted title"):
            self.apply()

    def test_assignment_on_whole_title_prevents_replay(self):
        option = self.hold["alternatives"]["options"][0]
        option["assignments"].append(dict(target=dict(record_id="rel1", field="/value"), value=None))
        with self.assertRaisesRegex(ValueError, "adopted title"):
            self.apply()

    def test_wrong_term_or_bearer_rejected(self):
        self.step[2] = "scribe"
        with self.assertRaisesRegex(ValueError, "classification"):
            self.apply()
        self.step[2] = "overseer"
        self.title["subject_id"] = "m1"
        with self.assertRaisesRegex(ValueError, "adopted title"):
            self.apply()
