from copy import deepcopy
from unittest import TestCase

from maintenance import open_classes
from maintenance.storage import digest
from maintenance.validator import _witness, local_index


class OpenClassTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. hu-ba lu2-x\n"
        self.record = dict(
            document=dict(source_id="P999998",
                          source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)),
                          evidence=[dict(id=k, spans=[dict(line=2, token_start=a, token_end=b)])
                                    for k, a, b in (("name", 0, 1), ("word", 1, 2), ("all", 0, 2))]),
            entries=[], mentions=[dict(id="m", literal="hu-ba", evidence=["name"])],
            relations=[dict(id="r", type="title", subject_id="m", evidence=["word"],
                            value=dict(code="unclassified", native_term="lu2-x"))],
            qualifications=[dict(id="q", support="unresolved", reasoning_ref="note",
                                 targets=[dict(record_id="r", field="/value")])],
            reasoning=[dict(id="note", text="The qualifier is lost.",
                            evidence_refs=["all"], premise_refs=[])])
        ix = local_index(self.record)
        lit, _ = _witness(self.record["document"], self.raw)
        pin = open_classes.binding(self.record, ix, lit, ix["q"])
        self.step = dict(claim="q", pin=pin, kind="title", cause="unreadable",
                         term="lu2-x", text="The unread sign leaves the occupation open.")

    def test_fragment_and_bearer_retained(self):
        change, = open_classes.repair(self.record, [self.step], self.raw)
        ix = local_index(self.record)
        self.assertEqual(change["id"], "r")
        self.assertEqual(ix["r"]["value"], dict(code=None, native_term="lu2-x"))
        self.assertEqual(ix["r"]["subject_id"], "m")
        self.assertEqual(ix["q"]["targets"], [dict(record_id="r", field="/value/code")])
        self.assertEqual(ix["q"]["null_reason"], "unreadable")
        with self.assertRaises(ValueError):
            open_classes.repair(self.record, [self.step], self.raw)

    def test_changed_evidence_claim_or_bearer(self):
        for key, update in (("q", dict(support="well_supported")), ("m", dict(literal="a-a")),
                            ("note", dict(evidence_refs=["word"])),
                            ("r", dict(value=dict(code="messenger", native_term="lu2-x")))):
            row = deepcopy(self.record)
            local_index(row)[key].update(update)
            before = deepcopy(row)
            with self.assertRaises(ValueError):
                open_classes.repair(row, [self.step], self.raw)
            self.assertEqual(row, before)

    def test_stale_witness_and_repeated_step(self):
        for plan, original in (([self.step], self.raw + b"\n"), ([self.step] * 2, self.raw),
                               ([dict(self.step, cause="missing")], self.raw)):
            before = deepcopy(self.record)
            with self.assertRaises(ValueError):
                open_classes.repair(self.record, plan, original)
            self.assertEqual(self.record, before)

    def test_erased_oil_is_one_inactive_pair(self):
        raw = b"&P999998 = Example\n1. gesz\n# 2(disz) gin2 i3 erased before gesz\n"
        doc = self.record["document"]
        doc["source_version"] = dict(bytes=len(raw), sha256=digest(raw))
        doc["evidence"] = [dict(id=k, spans=[dict(line=line, token_start=0, token_end=end)])
                           for k, line, end in (("word", 2, 1), ("comment", 3, 7))]
        item = dict(id="item", type_id="oil", designation=["word"], native_term_id="atf:gesz",
                    attributes=dict(quality=dict(evidence=["word"], value="atf:gesz")))
        self.record.update(mentions=[], relations=[],
                           entries=[dict(id="entry", evidence=["word", "comment"], items=[item])])
        ix = local_index(self.record)
        ix["q"].update(support="ambiguous", targets=[
            dict(record_id="item", field=field) for field in ("/type_id", "/attributes/quality/value")])
        ix["note"]["evidence_refs"] = ["word", "comment"]
        lit, _ = _witness(doc, raw)
        step = dict(kind="erased", claim="q", text="The oil word was erased.",
                    pin=open_classes.binding(self.record, ix, lit, ix["q"]))
        open_classes.repair(self.record, [step], raw)
        self.assertIsNone(item["type_id"])
        self.assertIsNone(item["attributes"]["quality"]["value"])
        self.assertEqual(item["native_term_id"], "atf:gesz")
        options = ix["q"]["alternatives"]
        self.assertFalse(options["exhaustive"])
        option, = options["options"]
        self.assertEqual([a["value"] for a in option["assignments"]], ["oil", "atf:gesz"])
