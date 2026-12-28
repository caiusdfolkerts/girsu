from copy import deepcopy
from unittest import TestCase

from maintenance import witness_absence
from maintenance.storage import digest, encode


class WitnessAbsenceTests(TestCase):
    def setUp(self):
        words = "lu2-inim-ma-bi nu-mu-da-de6"
        self.text = ("&P999998 = Example\n1. " + words + "\n2. mu-bi-sze3\n3. ba-ne-gi-in\n").encode()
        anchors = [dict(id=k, spans=[dict(line=i + 2, token_start=0, token_end=2 if not i else 1)])
                   for i, k in enumerate(("n", "c", "v"))]
        state = "source_asserts_completed"
        e = dict(id="e", action=dict(id="a", type="other", state=state, native_label=words, evidence=["n"]))
        v = dict(id="v1", action=dict(id="a1", type="other", state=state, evidence=["v"]))
        q = dict(id="q", targets=[dict(record_id="a", field="/type"), dict(record_id="e", field="/participants")],
                 support="well_supported", reasoning_ref="why", impact=["meaning", "permitted_use"])
        reason = dict(id="why", evidence_refs=["n", "c"], text="The claimant did not bring witnesses.")
        doc = dict(source_id="P999998", evidence=anchors, document_type="legal_record",
                   source_version=dict(sha256=digest(self.text), bytes=len(self.text)))
        self.r = dict(document=doc, entries=[e, v], qualifications=[q], reasoning=[reason])
        self.plan = [dict(entry="e", ruling="v1", claim="q", line=2, pin=digest(encode([e, v, q, reason])))]

    def test_only_negative_statement_changes_stage(self):
        before = deepcopy(self.r)
        witness_absence.repair(self.r, self.plan, self.text)
        before["entries"][0]["action"]["state"] = "stated"
        before["qualifications"][0]["targets"].append(dict(record_id="a", field="/state"))
        self.assertEqual(self.r, before)
        with self.assertRaises(ValueError):
            witness_absence.repair(self.r, self.plan, self.text)

    def test_changed_predicate_or_disputed_stage(self):
        text = self.text.replace(b"nu-mu", b"ba-mu")
        r = deepcopy(self.r)
        r["document"]["source_version"] = dict(sha256=digest(text), bytes=len(text))
        with self.assertRaisesRegex(ValueError, "witness statement"):
            witness_absence.repair(r, self.plan, text)
        self.r["qualifications"].append(dict(id="new", targets=[dict(record_id="e", field="/action/state")]))
        before = deepcopy(self.r)
        with self.assertRaisesRegex(ValueError, "competing"):
            witness_absence.repair(self.r, self.plan, self.text)
        self.assertEqual(before, self.r)
