from copy import deepcopy
import unittest
from unittest.mock import patch

from maintenance import context, selection
from maintenance.storage import digest, encode
from maintenance.validator import native


class NativeTests(unittest.TestCase):
    def setUp(self):
        self.original = b"&P123456 = Test\n1. kiszib3 ba-zi\n2. u3 na-mu\n"
        self.first = dict(line=2, token_start=0, token_end=1)
        self.next = dict(line=3, token_start=0, token_end=2)
        doc = dict(source_id="P123456", source_version=dict(
            bytes=len(self.original), sha256=digest(self.original)),
            evidence=[dict(id="name", spans=[self.next])])
        self.obj = dict(id="p", role="unclassified", native_label="kiszib3",
                        ref="m", evidence=["name"])
        self.rec = dict(document=doc, entries=[dict(id="e", participants=[self.obj])],
                        relations=[], qualifications=[])

    def test_attestation(self):
        source = ["kiszib3# lu2-{d}utu", "[ib2]-ra"]
        for phrase in ("kiszib3", "kiszib3 ib2-ra", "kiszib3 ... [ib2]-ra",
                       "kiszib3 / ib2-ra", "lu2", "kiszib3# lu2-{d}utu\n[ib2]-ra"):
            self.assertTrue(native.attested(phrase, source), phrase)
        for phrase in ("", " ", "lu", "iszib3", "ib2-ra kiszib3", "seal attribution",
                       "kiszib3 kiszib3", "lu2-utu"):
            self.assertFalse(native.attested(phrase, source), phrase)

    def test_extension_is_pinned_and_repeatable(self):
        version = self.rec["document"]["source_version"]
        pin = digest(encode([version, self.obj, [[self.next]]]))
        with patch.object(context, "_selections", return_value={"P123456": {"p": (pin, self.first)}}):
            other = deepcopy(self.rec)
            other["entries"][0]["participants"][0]["ref"] = "elsewhere"
            self.assertEqual(context.supplement(other, self.original), ([], []))
            self.assertTrue(list(native.errors(self.rec, self.original)))
            links, captions = context.supplement(self.rec, self.original)
            self.assertEqual(links[0]["evidence"]["spans"], [self.first])
            self.assertFalse(captions)
            self.assertEqual(self.obj["evidence"], ["name", "context_p"])
            self.assertFalse(list(native.errors(self.rec, self.original)))
            self.assertEqual(context.supplement(self.rec, self.original), ([], []))
            self.assertFalse(native.restore(self.rec, self.original))

    def test_historical_glosses_are_reversible(self):
        attr = dict(id="a", subject_id="e", type="unclassified", native_label="name qualified",
                    value=dict(code="name_of_person", native_term="na-mu"), evidence=["name"])
        self.rec["relations"].append(attr)
        self.obj["native_label"] = "no act of sealing implied"
        row = dict(source_id="P123456", record_json=encode(self.rec).decode())
        with self.assertRaisesRegex(ValueError, "unbound caption"):
            selection.check_publication(row, self.original)
        before = deepcopy(self.rec)
        changes = native.restore(self.rec, self.original)
        self.assertEqual(self.obj["native_label"], "u3 na-mu")
        self.assertEqual(attr["native_label"], "na-mu")
        self.assertEqual(attr["value"], {"native_term": "na-mu", "code": "unclassified"})
        self.assertFalse(native.restore(self.rec, self.original))
        self.assertFalse(list(native.errors(self.rec, self.original)))
        from girsu import resolve_pointer
        for path, old, new, why in changes:
            self.assertEqual(resolve_pointer(before, path), old)
            self.assertEqual(resolve_pointer(self.rec, path), new)
            self.assertTrue(why)

    def test_proposed_values_checked_together_and_never_edited(self):
        self.obj["native_label"] = "na-mu"
        value = dict(code="unclassified", native_term="na-mu")
        self.rec["relations"] = [dict(id="a", subject_id="e", type="unclassified",
                                     value=value, native_label="na-mu", evidence=["name"])]
        bundle = [dict(target=dict(record_id="a", field="/value/code"), value="unclassified"),
                  dict(target=dict(record_id="a", field="/value/native_term"), value="invented")]
        self.rec["qualifications"] = [dict(id="q", alternatives=dict(
            options=[dict(id="option", assignments=bundle)]))]
        self.assertIn("q/option", next(native.errors(self.rec, self.original)))
        bundle[1]["value"] = "na-mu"
        self.assertFalse(list(native.errors(self.rec, self.original)))
        bundle[0]["value"] = "unlicensed"
        self.assertIn("unlicensed", next(native.errors(self.rec, self.original)))
        value["code"] = "unlicensed"
        original = deepcopy(self.rec)
        self.assertFalse(native.restore(self.rec, self.original))
        self.assertEqual(self.rec, original)

    def test_standard_requires_its_designation(self):
        attr = dict(native_label="metrological_standard",
                    value=dict(native_term="gur lugal", code="gur_lugal"))
        self.assertFalse(list(native._issues(attr, ["3(asz) sze gur lugal"])))
        self.assertFalse(list(native._issues(attr, ["3(asz) sze gur lugal-ta"])))
        for text in ["gur lugal-mu", "gur", "lugal gur", "gur ur-dam lugal"]:
            self.assertIn(("value/code", "gur_lugal"), list(native._issues(attr, [text])))
