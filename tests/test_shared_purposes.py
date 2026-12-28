from copy import deepcopy
from unittest import TestCase

from maintenance import native_terms
from maintenance.storage import digest


class SharedPurposeTests(TestCase):
    def setUp(self):
        old = "sze-bi# 1(barig) lu2"
        self.text = f"&P999998 = Example\n1. {old}\n".encode()
        self.plan = [["p", old, "sze-bi#", "e", 2, 2, "Both entries share the grain cue."]]
        version = dict(sha256=digest(self.text), bytes=len(self.text))
        ev = dict(id="e", spans=[dict(line=2, token_start=0, token_end=3)])
        purpose = dict(id="p", native_term=old, category="animal_feed", evidence=["e"], entity_refs=[])
        doc = dict(source_id="P999998", source_version=version, evidence=[ev], purposes=[purpose])
        entries = [dict(id=entry, purposes=[dict(id="link" + entry, ref="p")]) for entry in ("a", "b")]
        self.record = dict(document=doc, qualifications=[], entries=entries)

    def test_only_shared_label_changes(self):
        expected = deepcopy(self.record)
        expected["document"]["purposes"][0]["native_term"] = "sze-bi#"
        native_terms.shared(self.record, self.plan, self.text)
        self.assertEqual(self.record, expected)

    def test_refuse_lost_mark_or_link(self):
        self.plan[0][2] = "sze-bi"
        with self.assertRaisesRegex(ValueError, "common term"):
            native_terms.shared(self.record, self.plan, self.text)
        self.plan[0][2] = "sze-bi#"
        self.record["entries"].pop()
        with self.assertRaisesRegex(ValueError, "purpose links"):
            native_terms.shared(self.record, self.plan, self.text)

    def test_preserve_disputed_or_held_label(self):
        target = dict(record_id="p", field="/native_term")
        self.record["qualifications"].append(dict(id="q", targets=[target], support="unresolved"))
        with self.assertRaisesRegex(ValueError, "assessed purpose"):
            native_terms.shared(self.record, self.plan, self.text)
