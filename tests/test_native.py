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
            coverage=dict(status="complete", gaps=[]),
            parts=[dict(id="part", parent_id=None, kind="tablet", line_ranges=[dict(start=2, end=4)])],
            purposes=[], evidence=[dict(id="name", spans=[self.next])])
        self.obj = dict(id="p", role="unclassified", native_label="kiszib3",
                        ref="m", evidence=["name"])
        self.rec = dict(document=doc, entries=[dict(id="e", participants=[self.obj])],
                        mentions=[], relations=[], qualifications=[], reasoning=[])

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

    def test_purpose_may_select_signs_but_not_english_explanation(self):
        self.obj["native_label"] = "na-mu"
        purpose = dict(id="purpose", native_term="na-mu provision", evidence=["name"])
        self.rec["document"]["purposes"] = [purpose]
        self.assertIn("unbound native term", next(native.errors(self.rec, self.original)))
        purpose["native_term"] = "na-mu"
        self.assertFalse(list(native.errors(self.rec, self.original)))

    def test_candidate_office_can_cite_the_alternate_edition_only_in_its_reason(self):
        self.obj["native_label"] = "na-mu"
        self.rec["document"]["evidence"].append(dict(id="other", spans=[self.first]))
        self.rec["relations"] = [dict(id="r", type="title", value=None, evidence=["name"])]
        target = dict(record_id="r", field="/value")
        alt = dict(target=target, value=dict(code="unclassified", native_term="kiszib3"))
        self.rec["qualifications"] = [dict(id="q", targets=[target], reasoning_ref="note",
            alternatives=dict(options=[dict(id="choice", assignments=[alt])]))]
        self.rec["reasoning"] = [dict(id="note", evidence_refs=["other"])]
        self.assertFalse(list(native.errors(self.rec, self.original)))
        alt["value"]["native_term"] = "unrelated office"
        self.assertIn("q/choice", next(native.errors(self.rec, self.original)))

    def test_require_the_bound_term_and_preserve_every_purpose_link(self):
        from maintenance import native_terms
        purpose = dict(id="a", category="other", native_term="na-mu provision", evidence=["name"])
        self.rec["document"]["purposes"] = [purpose]
        postings = self.rec["entries"]
        postings[0]["purposes"] = [dict(id="link", role="purpose", ref="a", evidence=["name"])]
        before = deepcopy(postings)
        edit = ["purpose", "a", "na-mu provision", "na-mu", ["name"], "Retain the designation."]
        for new, evidence in [("unrelated", ["name"]), ("na-mu", [])]:
            bad = [*edit[:3], new, evidence, edit[-1]]
            with self.assertRaises(ValueError):
                native_terms.repair(self.rec, [bad], self.original)
        native_terms.repair(self.rec, [edit], self.original)
        self.assertEqual(purpose["native_term"], "na-mu")
        self.assertEqual(postings, before)
        with self.assertRaises(ValueError):
            native_terms.repair(self.rec, [edit], self.original)

    def test_only_the_proposed_title_receives_the_office_code(self):
        from maintenance import native_terms
        self.original += b"# edition has ensi2\n"
        self.rec["document"]["source_version"] = dict(bytes=len(self.original), sha256=digest(self.original))
        self.rec["document"]["evidence"].append(dict(id="other", spans=[
            dict(line=4, token_start=0, token_end=4)]))
        rel = dict(id="r", type="title", value=None, evidence=["name"])
        self.rec["relations"] = [rel]
        target = dict(record_id="r", field="/value")
        alt = dict(target=target, value=dict(code="unclassified", native_term="ensi2"))
        self.rec["qualifications"] = [dict(id="q", support="ambiguous", targets=[target], reasoning_ref="note",
            alternatives=dict(options=[dict(id="choice", assignments=[alt])]))]
        self.rec["reasoning"] = [dict(id="note", evidence_refs=["other"])]
        step = ["option", "r", "q", "choice", "ensi2", "Second edition reads ensi2."]
        native_terms.repair(self.rec, [step], self.original)
        self.assertEqual(alt["value"], dict(code="governor", native_term="ensi2"))
        self.assertIsNone(rel["value"])
        self.assertEqual(self.rec["qualifications"][0]["support"], "ambiguous")

    def test_partial_edition_reading_changes_just_the_cited_sign(self):
        basis = "esz3-esz3 e2-u4-7(disz)?"
        candidate = "esz3-esz3 e2-u4-8(disz)"
        note = ["# edition has 8(disz)"]
        self.assertTrue(native._variant(basis, candidate, note))
        self.assertFalse(native._variant(basis, candidate.replace("e2", "e3"), note))
        self.assertFalse(native._variant(basis, candidate, ["other 8(disz)"]))
        self.assertFalse(native._variant(basis, candidate, ["# edition has 18(disz)"]))
