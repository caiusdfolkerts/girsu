from copy import deepcopy
import unittest

from maintenance import item_support
from maintenance.storage import digest, encode


class ItemSupportTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P000001 = Test\n1. 2(disz) ku6 x\n"
        self.anchor = dict(id="ev", spans=[dict(line=2, token_start=0, token_end=3)])
        self.subject = dict(id="fish", type_id="unclassified")
        self.target = dict(record_id="fish", field="/type_id")
        self.held = dict(record_id="count", field="/adopted")
        self.q = dict(id="q", support="unresolved", targets=[self.target], impact=["meaning"], reasoning_ref="note")
        self.note = dict(id="note", evidence_refs=["ev"], premise_refs=[], text="Incomplete qualifier.")
        self.record = dict(document=dict(source_id="P000001", evidence=[self.anchor],
                                        source_version=dict(bytes=len(self.raw), sha256=digest(self.raw))),
                           entries=[dict(id="entry", items=[self.subject],
                                         measurements=[dict(id="count", adopted=None)])],
                           qualifications=[self.q], reasoning=[self.note])

    def step(self):
        binding = [[self.subject], self.record["qualifications"], self.record["reasoning"], [self.anchor]]
        return dict(claim="q", types=[["fish", "unclassified"]], binding=digest(encode(binding)),
                    refs={"ev": "2(disz) ku6 x"}, text="Fish is explicit. The qualifier is lost.")

    def apply(self, *steps):
        return item_support.repair(self.record, steps, self.raw)

    def test_only_broad_class_is_supported(self):
        self.q["reading_marks"] = [dict(evidence_ref="ev", condition="unreadable")]
        prior = deepcopy(self.record["entries"])
        self.apply(self.step())
        self.assertEqual(self.q["support"], "well_supported")
        self.assertEqual(self.q["reading_marks"][0]["condition"], "unreadable")
        self.assertEqual(self.record["entries"], prior)

    def test_mixed_assessment_retains_quantity_and_reason(self):
        self.q.update(targets=[self.held, self.target], null_reason="unreadable")
        note = deepcopy(self.note)
        self.apply(self.step())
        self.assertEqual(self.q["targets"], [self.held])
        self.assertEqual(self.q["support"], "unresolved")
        self.assertEqual(self.q["null_reason"], "unreadable")
        self.assertEqual(self.note, note)
        added = self.record["qualifications"][-1]
        self.assertEqual(added["targets"], [self.target])
        self.assertEqual(added["support"], "well_supported")
        self.assertNotIn("null_reason", added)

    def test_merge_exact_redundant_target(self):
        prior = dict(self.q, id="p", support="well_supported", reasoning_ref="first")
        self.record["qualifications"].append(prior)
        self.record["reasoning"].append(dict(self.note, id="first"))
        self.apply(dict(self.step(), existing="p"))
        self.assertEqual(self.record["qualifications"], [prior])
        self.assertEqual([x["id"] for x in self.record["reasoning"]], ["first"])

    def test_refuse_competition_and_live_dependencies(self):
        before = self.step()
        for step in (dict(before, refs={"ev": "ku6"}), dict(before, types=[["fish", "barley"]])):
            with self.assertRaises(ValueError):
                self.apply(step)
        with self.assertRaises(ValueError):
            self.apply(before, before)
        self.note["text"] = "Changed premise."
        with self.assertRaises(ValueError):
            self.apply(before)
        self.q["alternatives"] = {}
        with self.assertRaises(ValueError):
            self.apply(self.step())
        del self.q["alternatives"]
        before = self.step()
        self.record["reasoning"].append(dict(self.note, id="another", premise_refs=["q"]))
        with self.assertRaises(ValueError):
            self.apply(before)
        self.assertEqual(self.q["support"], "unresolved")
