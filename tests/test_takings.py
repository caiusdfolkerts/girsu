from copy import deepcopy
from unittest import TestCase

from maintenance import takings
from maintenance.author import RecordBuilder


class TakingTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999999 = Example\n1. 2(disz) udu\n2. 1(disz) masz2\n"
                    b"3. ki a-ta\n4. ba i3-dab5\n")
        b = RecordBuilder("P999999", self.raw, document_type="receipt")
        self.record = b.record
        source = b.mention("person", [b.anchor(4, 1, 2)], "tablet", "a")
        actor = b.mention("person", [b.anchor(5, 0, 1)], "tablet", "ba")
        origin, verb = b.anchor(4, 0, 2), b.anchor(5, 1, 2)
        for n, material in [(2, "sheep"), (3, "goat")]:
            item = b.item(material, [b.anchor(n, 1, 2)])
            quantity = dict(id=f"measure{n}", evidence=[b.anchor(n, 0, 2)])
            self.record["entries"].append(dict(
                id=f"entry{n}", kind="detail", part_id="tablet", items=[item],
                measurements=[quantity],
                action=dict(id=f"action{n}", type="receipt", state="source_asserts_completed",
                            evidence=[verb]),
                participants=[dict(id=f"source{n}", role="source", ref=source, evidence=[origin]),
                              dict(id=f"recipient{n}", role="recipient", ref=actor, evidence=[verb])]))
        self.step = dict(line=5, actor=actor, clause="ba i3-dab5", entries=["entry2", "entry3"],
                         actions=["action2", "action3"], participants=["recipient2", "recipient3"],
                         sources=[["source2"], ["source3"]], text="The two lots share one named taking.")

    def apply(self):
        return takings.repair(self.record, [self.step], self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_only_named_taking_and_each_existing_link_change(self):
        before = deepcopy(self.record)
        edits = self.apply()
        self.assertEqual(edits, [dict(id=f"action{n}", participant=f"recipient{n}",
                                      assessment="q_taking_5") for n in (2, 3)])
        for old, entry in zip(before["entries"], self.record["entries"], strict=True):
            old["action"]["type"] = "custody"
            old["participants"][1]["role"] = "custodian"
            self.assertEqual(old, entry)
        self.assertEqual(self.record["document"], before["document"])
        self.assertEqual(self.record["mentions"], before["mentions"])
        q, = self.record["qualifications"]
        self.assertEqual(q["targets"], [
            dict(record_id=f"{prefix}{n}", field=field) for n in (2, 3)
            for prefix, field in (("action", "/type"), ("recipient", "/role"))])
        reason, = self.record["reasoning"]
        refs = set(reason["evidence_refs"])
        self.assertTrue(set(self.record["mentions"][1]["evidence"]) <= refs)
        for e in self.record["entries"]:
            self.assertTrue(set(e["action"]["evidence"] + e["participants"][0]["evidence"]
                                + e["measurements"][0]["evidence"]) <= refs)
        self.rejected()

    def test_reject_incomplete_or_substituted_scope(self):
        self.step["entries"].pop()
        self.rejected()
        self.step["entries"].append("entry3")
        self.step["participants"].reverse()
        self.rejected()

    def test_late_competing_role_is_atomic(self):
        self.record["entries"][1]["participants"][1]["role"] = "beneficiary"
        self.rejected()

    def test_reject_state_or_evidence_change(self):
        a = self.record["entries"][1]["action"]
        a["state"] = "stated"
        self.rejected()
        a["state"] = "source_asserts_completed"
        a["evidence"] = self.record["entries"][1]["measurements"][0]["evidence"]
        self.rejected()

    def test_reject_competing_reading(self):
        target = dict(record_id="recipient3", field="/role")
        self.record["qualifications"] = [dict(id="q1", targets=[target], support="unresolved")]
        self.rejected()
        self.record["qualifications"] = [dict(id="q1", targets=[], alternatives=dict(
            options=[dict(assignments=[dict(target=target)])]))]
        self.rejected()

    def test_reject_changed_witness_or_receipt_predicate(self):
        self.raw = self.raw.replace(b"i3-dab5", b"szu ba-ti")
        self.rejected()
        from maintenance.storage import digest
        self.record["document"]["source_version"].update(bytes=len(self.raw), sha256=digest(self.raw))
        self.rejected()

    def test_reject_unrelated_commodity_or_missing_source(self):
        item = self.record["entries"][0]["items"][0]
        item.update(type_id="barley", designation=self.record["mentions"][0]["evidence"])
        self.rejected()
        item["type_id"] = "sheep"
        self.record["entries"][1]["participants"][0]["role"] = "associated_person"
        self.rejected()
