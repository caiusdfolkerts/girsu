from copy import deepcopy
from unittest import TestCase

from maintenance import stated_conditions
from maintenance.storage import digest
from maintenance.validator import local_index


class StatedConditionsTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. pisan-dub-ba\n2. ma2-u4-zal-la\n3. i3-gal2\n"
        self.record = dict(
            document=dict(source_id="P999998",
                          source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)),
                          evidence=[dict(id=k, spans=[dict(line=line, token_start=0, token_end=1)])
                                    for k, line in (("basket", 2), ("label", 3), ("present", 4))]),
            entries=[dict(id=k, action=dict(id="a" + k, type="reference",
                                            state="source_asserts_completed", evidence=refs))
                     for k, refs in (("one", ["basket", "present"]), ("two", ["label"]))],
            mentions=[], relations=[],
            qualifications=[dict(id="q", support="well_supported", reasoning_ref="note",
                                 impact=["meaning", "permitted_use"],
                                 targets=[dict(record_id="one", field="/action/state")])],
            reasoning=[dict(id="note", text="The tag indicates the presence of field records.",
                            evidence_refs=["basket", "label", "present"], premise_refs=[])])
        ix = local_index(self.record)
        self.step = dict(claim="q", entries=["one", "two"],
                         pin=stated_conditions.binding(ix, ix["q"], self.record["entries"]))

    def test_two_notices_reuse_existing_stage_target(self):
        changes = stated_conditions.repair(self.record, [self.step], self.raw)
        self.assertEqual([c["id"] for c in changes], ["aone", "atwo"])
        ix = local_index(self.record)
        self.assertEqual([ix[k]["state"] for k in ("aone", "atwo")], ["stated"] * 2)
        self.assertEqual(ix["q"]["targets"], [dict(record_id="one", field="/action/state"),
                                              dict(record_id="atwo", field="/state")])
        with self.assertRaises(ValueError):
            stated_conditions.repair(self.record, [self.step], self.raw)

    def test_competing_stage_on_last_entry_is_atomic(self):
        self.record["qualifications"].append(dict(id="other", targets=[
            dict(record_id="two", field="/action/state")]))
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            stated_conditions.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record, before)

    def test_drift_rejected(self):
        for key, update in (("note", dict(text="Another claim.")),
                            ("atwo", dict(type="receipt")), ("q", dict(support="ambiguous"))):
            record = deepcopy(self.record)
            local_index(record)[key].update(update)
            before = deepcopy(record)
            with self.assertRaises(ValueError):
                stated_conditions.repair(record, [self.step], self.raw)
            self.assertEqual(record, before)
        with self.assertRaises(ValueError):
            stated_conditions.repair(self.record, [self.step], self.raw + b" ")
