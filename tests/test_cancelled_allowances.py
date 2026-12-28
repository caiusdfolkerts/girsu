from copy import deepcopy
from unittest import TestCase

from maintenance import cancelled_allowances
from maintenance.accounts import expression_components
from maintenance.storage import digest, encode


class CancelledAllowanceTests(TestCase):
    def setUp(self):
        self.text = (b"&P999998 = Example\n"
                     b"1. <<2(disz) sila3 kasz 2(disz) sila3 ninda 2(disz) gin2 i3>>\n"
                     b"#atfclean (#erased#)\n")
        anchors = [dict(id="line", spans=[dict(line=2, token_start=0, token_end=9)])]
        terms = []
        for i, unit in enumerate(("sila3", "sila3", "atf:gin2")):
            key = "num" + str(i)
            span = dict(line=2, token_start=i * 3, token_end=i * 3 + 1)
            if not i:
                span.update(character_start=2, character_end=9)
            anchors.append(dict(id=key, spans=[span]))
            term = dict(id="term" + str(i), evidence=[key], number="2", op="add", unit=unit)
            terms.append(dict(id="m" + str(i), evidence=["line"], adopted=dict(components={unit: "2"}),
                              expression=dict(rule="native_vector", terms=[term])))
        entry = dict(id="e", action=dict(type="reference"), evidence=["line"], measurements=terms)
        q = dict(id="q", targets=[dict(record_id="m2", field="/adopted/dimension")],
                 support="unresolved", reasoning_ref="why")
        basis = dict(id="b", support="well_supported", reasoning_ref="note",
                     targets=[dict(record_id="e", field="/action")])
        reason = dict(id="why", premise_refs=[])
        note = dict(id="note", premise_refs=[], evidence_refs=["line"], text="A cancelled reference.")
        doc = dict(source_id="P999998", evidence=anchors,
                   source_version=dict(sha256=digest(self.text), bytes=len(self.text)))
        self.r = dict(document=doc, entries=[entry], qualifications=[q, basis], reasoning=[reason, note])
        self.plan = [dict(entry="e", claim="q", basis="b", line=2,
                          pin=digest(encode([entry, q, reason, basis, note])))]

    def test_no_operands_or_amounts_survive_as_active(self):
        self.assertEqual(len(cancelled_allowances.repair(self.r, self.plan, self.text)), 3)
        for m in self.r["entries"][0]["measurements"]:
            self.assertIsNone(m["adopted"])
            term, = m["expression"]["terms"]
            self.assertTrue(term["deleted"])
            self.assertEqual(term["number"], "2")
            self.assertIsNone(expression_components(m["expression"]))
        with self.assertRaises(ValueError):
            cancelled_allowances.repair(self.r, self.plan, self.text)

    def test_refuse_partial_deletion_and_competing_assessment(self):
        text = self.text.replace(b"kasz ", b"kasz>> ").replace(b"i3>>", b"i3")
        r = deepcopy(self.r)
        r["document"]["source_version"] = dict(sha256=digest(text), bytes=len(text))
        with self.assertRaisesRegex(ValueError, "whole-line"):
            cancelled_allowances.repair(r, self.plan, text)
        self.r["qualifications"].append(dict(id="new", targets=[dict(record_id="m0", field="/adopted")]))
        before = deepcopy(self.r)
        with self.assertRaisesRegex(ValueError, "competing"):
            cancelled_allowances.repair(self.r, self.plan, self.text)
        self.assertEqual(before, self.r)
