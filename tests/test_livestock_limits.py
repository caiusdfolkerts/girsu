from copy import deepcopy
from unittest import TestCase

from maintenance import livestock_limits
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import line_tokens, local_index


class LivestockLimitTests(TestCase):
    def fixture(self, label="gu4 [...]"):
        self.raw = f"&P999998 = Example\n1. [n] {label}\n".encode()
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.tokens = line_tokens(b.lines[1])
        self.name = b.anchor(2, 1, len(self.tokens))
        value = b.native_unit([self.name])
        self.item = dict(id="item", type_id="ox", designation=[self.name], native_term_id=value,
                         attributes=dict(status=dict(value=value, evidence=[self.name])))
        self.record["entries"].append(dict(id="entry", items=[self.item]))
        self.qid = b.qualify([dict(record_id="item", field="/attributes/status/value"),
                              dict(record_id="item", field="/type_id")],
                             "well_supported", ["meaning"], "Earlier reading.", [self.name])
        self.step = ["item", 2, 1, label, self.qid]

    def bind(self):
        index = local_index(self.record)
        q = index[self.qid]
        reason = index[q["reasoning_ref"]]
        bound = ["P999998", self.step, self.tokens, self.item, index[self.name], q, reason]
        return self.step + [digest(encode(bound))]

    def test_only_status_held(self):
        self.fixture("gu4 [x x]")
        event, = livestock_limits.repair(self.record, [self.bind()], self.raw)
        self.assertEqual(self.item["designation"], [self.name])
        self.assertEqual(self.item["attributes"]["status"], dict(value=None, evidence=[event["gap"]]))
        self.assertEqual(local_index(self.record)[event["gap"]]["spans"],
                         [dict(line=2, token_start=2, token_end=4)])
        retained, new = self.record["qualifications"]
        self.assertEqual(retained["targets"], [dict(record_id="item", field="/type_id")])
        self.assertEqual(retained["support"], "well_supported")
        self.assertEqual(new["targets"], [dict(record_id="item", field="/attributes/status/value")])
        self.assertEqual(new["support"], "unresolved")
        self.assertEqual(new["null_reason"], "unreadable")

    def test_keep_written_status_and_ordinal_despite_count_loss(self):
        for label in ("gu4 su-ga", "gu4 su-[x]", "gu4 2(disz)", "gu4 mu [n(asz)]",
                      "gu4 [...] su-ga", "gu4-nita2 [...]"):
            self.fixture(label)
            before = deepcopy(self.record)
            with self.assertRaises(ValueError):
                livestock_limits.repair(self.record, [self.bind()], self.raw)
            self.assertEqual(before, self.record)

    def test_reject_contested_or_changed_targets(self):
        self.fixture()
        step = self.bind()
        with self.assertRaises(ValueError):
            livestock_limits.repair(self.record, [step, step], self.raw)
        self.record["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            livestock_limits.repair(self.record, [self.bind()], self.raw)
        self.fixture()
        self.record["qualifications"][0]["targets"][1]["field"] = "/designation"
        with self.assertRaises(ValueError):
            livestock_limits.repair(self.record, [self.bind()], self.raw)
        self.fixture()
        self.record["reasoning"][0]["text"] = "A revised interpretation."
        with self.assertRaises(ValueError):
            livestock_limits.repair(self.record, [step], self.raw)
