"""Only the ordinal belongs to the branch in a shearing caption."""
from unittest import TestCase

from maintenance import calendar_scope
from maintenance.storage import digest, encode


class ShearingDate(TestCase):
    def setUp(self):
        day = {"record_id": "d", "field": "/day"}
        self.claim = dict(id="q", support="ambiguous", impact=["meaning"], reasoning_ref="note",
                          targets=[dict(day, field="/kind"), day,
                                   {"record_id": "p", "field": "/role"}])
        self.date = dict(id="d", kind="calendar", day=7, evidence=["ordinal"])
        self.link = dict(id="p", role="document_date", ref="d")
        note = dict(id="note", evidence_refs=["caption"], text="Shearing day or calendar day.")
        self.record = dict(document=dict(dates=[self.date]), entries=[dict(dates=[self.link])],
                           qualifications=[self.claim], reasoning=[note])
        self.index = {"d": self.date, "q": self.claim, "note": note, "p": self.link}
        self.step = dict(id="d", day=7, claim="q", option="reading",
                         binding=digest(encode([self.claim, note, [self.link]])), text=note["text"])
        self.words = dict(ordinal="u4 7(disz)-kam", caption="udu ba-ur4 u4 7(disz)-kam")

    def test_candidate_cannot_withhold_document_links(self):
        calendar_scope._shearing(self.record, self.step, self.index, self.words)
        scope, day = self.record["qualifications"]
        self.assertEqual(day["targets"], [{"record_id": "d", "field": "/day"}])
        self.assertEqual(day["alternatives"]["options"][0]["assignments"],
                         [dict(target=day["targets"][0], value=7)])
        self.assertIsNone(self.date["day"])
        self.assertNotIn("alternatives", scope)
        self.assertEqual(scope["targets"], [{"record_id": "d", "field": "/kind"},
                                             {"record_id": "p", "field": "/role"}])

    def test_reject_changed_scope(self):
        self.link["role"] = "reference_date"
        with self.assertRaises(ValueError):
            calendar_scope._shearing(self.record, self.step, self.index, self.words)
