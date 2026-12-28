from copy import deepcopy
from unittest import TestCase

from maintenance import quality_limits
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import line_tokens, local_index


class QualityLimitTests(TestCase):
    def fixture(self, label, *, axis="quality", sid="P316487", shared=False,
                head=None, prefix="1(barig)"):
        self.raw = f"&{sid} = Example\n1. {prefix} {label}\n".encode()
        b = RecordBuilder(sid, self.raw)
        head = head or label.split()[0]
        self.record = b.record
        self.name = b.anchor(2, 1, 1 + len(head.split()))
        ref = b.anchor(2, 1, 1 + len(label.split()))
        tp = {"kasz": "beer", "tug2": "textile"}.get(head.split()[0], "unclassified")
        self.item = dict(id="item", type_id=tp, designation=[self.name],
                         native_term_id=b.native_unit([self.name]),
                         attributes={axis: dict(value=b.native_unit([ref]), evidence=[ref])})
        self.record["entries"].append(dict(id="entry", items=[self.item]))
        targets = [dict(record_id="item", field="/attributes/" + axis)]
        if shared:
            targets.append(dict(record_id="item", field="/type_id"))
        qid = b.qualify(targets, "well_supported", ["meaning"], "Earlier reading.", [ref])
        self.step = ["item", axis, 2, 1, label, head, qid, "hold"]
        self.tokens = line_tokens(b.lines[1])

    def bind(self, action):
        self.step[7] = action
        index = local_index(self.record)
        q = index[self.step[6]]
        reason = index[q["reasoning_ref"]]
        bound = [self.record["document"]["source_id"], self.step, self.tokens, self.item,
                 index[self.name], q, reason]
        return self.step + [digest(encode(bound))]

    def test_missing_grade_keeps_garment(self):
        label = "tug2 nig2-[lam2 ...] tug2 [...]"
        self.fixture(label, sid="P123193", axis="grade", head=label)
        quality_limits.repair(self.record, [self.bind("hold")], self.raw)
        grade = self.item["attributes"]["grade"]
        self.assertIsNone(grade["value"])
        self.assertEqual(self.item["designation"], [self.name])
        self.assertEqual([local_index(self.record)[ref]["spans"][0]["token_start"]
                          for ref in grade["evidence"]], [3, 5])
        claim, = self.record["qualifications"]
        self.assertEqual(claim["null_reason"], "unreadable")
        self.assertEqual(claim["targets"], [dict(record_id="item", field="/attributes/grade/value")])

    def test_shared_assessment_keeps_type(self):
        self.fixture("kasz [...]", shared=True)
        quality_limits.repair(self.record, [self.bind("hold")], self.raw)
        prior, new = self.record["qualifications"]
        self.assertEqual(prior["targets"], [dict(record_id="item", field="/type_id")])
        self.assertEqual(prior["support"], "well_supported")
        self.assertEqual(new["support"], "unresolved")
        self.assertIsNone(self.item["attributes"]["quality"]["value"])

    def test_product_and_unit_only(self):
        self.fixture("imgaga3# [gur]")
        quality_limits.repair(self.record, [self.bind("omit")], self.raw)
        self.assertNotIn("attributes", self.item)
        self.assertEqual(self.record["qualifications"], [])
        self.assertEqual(self.record["reasoning"], [])
        self.assertEqual(self.item["designation"], [self.name])

    def test_intact_descriptor_beside_loss(self):
        self.fixture("kasz du gur", prefix="[n]")
        quality_limits.repair(self.record, [self.bind("isolate")], self.raw)
        self.assertEqual(self.item["attributes"]["quality"]["value"], "atf:du")
        self.assertEqual(self.record["qualifications"][0]["support"], "well_supported")

    def test_no_loss_from_gap_alone(self):
        self.fixture("tug2 guz-za [...] 3(disz)-kam [us2]", axis="grade", sid="P123193")
        for action in ("hold", "omit"):
            before = deepcopy(self.record)
            with self.assertRaises(ValueError):
                quality_limits.repair(self.record, [self.bind(action)], self.raw)
            self.assertEqual(self.record, before)

    def test_changed_evidence_assessment_or_choice(self):
        self.fixture("kasz [...]")
        step = self.bind("hold")
        for plan in ([step, step], [step[:3] + [2] + step[4:]]):
            with self.assertRaises(ValueError):
                quality_limits.repair(self.record, plan, self.raw)
        self.record["reasoning"][0]["text"] = "New interpretation."
        with self.assertRaises(ValueError):
            quality_limits.repair(self.record, [step], self.raw)
        self.record["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            quality_limits.repair(self.record, [self.bind("hold")], self.raw)
        self.record["qualifications"][0].update(support="well_supported", alternatives={"options": []})
        with self.assertRaises(ValueError):
            quality_limits.repair(self.record, [self.bind("hold")], self.raw)
