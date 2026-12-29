from copy import deepcopy
from unittest import TestCase

from maintenance import caption_contacts
from maintenance.author import RecordBuilder
from maintenance.defaults import materialize
from maintenance.selection import envelope
from maintenance.storage import digest, encode


class CaptionContactsTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = test\n@tablet\n1. 1(disz) a\n2. 1(disz) b\n3. 1(disz) c\n4. d i3-dab5\n"
        self.r = r = RecordBuilder("P999998", self.raw).record
        d = r["document"]
        d["parts"] = [dict(id="p", kind="tablet", line_ranges=[dict(start=2, end=6)])]
        d["evidence"] = [dict(id=s, spans=[dict(line=line, token_start=0, token_end=2)])
                         for line, s in enumerate("abcd", 3)]
        d["evidence"].append(dict(id="name", spans=[dict(line=6, token_start=0, token_end=1)]))
        r["mentions"] = [dict(id="m" + s, kind="person", literal=s, search_form=s,
                              part_id="p", evidence=[s if s != "d" else "name"]) for s in "abcd"]
        r["entries"] = [dict(id="e" + s, kind="detail", part_id="p", evidence=[s],
            participants=[dict(id="l" + s, role="beneficiary", ref="m" + s, evidence=[s])],
            action=dict(id="act" + s, type="allocation", state="stated", evidence=[s]),
            measurements=[dict(id="amt" + s, subject_ref="i" + s, function="amount",
                               evidence=[s], adopted=None, expression=None)]) for s in "abc"]
        self.group = dict(id="g", kind="group", part_id="p", evidence=["d"],
            participants=[dict(id="party", role="custodian", ref="md", evidence=["d"])],
            action=dict(id="hold", type="custody", state="stated", evidence=["d"]))
        r["entries"].append(self.group)
        r["relations"] = [dict(id="rel", type="unclassified", subject_id="g", evidence=["d"],
            value=dict(code="unclassified", native_term="d i3-dab5"), native_label="d i3-dab5",
            scope_refs=["eb", "ec"])]
        t = dict(record_id="rel", field="/scope_refs")
        self.opts = [dict(id=k, assignments=[dict(target=t, value=v)])
                     for k, v in [("near", ["eb", "ec"]), ("all", ["ea", "eb", "ec"])]]
        r["qualifications"] = [
            dict(id="q", support="ambiguous", targets=[t], reasoning_ref="why",
                 impact=["meaning"], alternatives=dict(exhaustive=False, options=self.opts)),
            dict(id="bearer", support="well_supported", reasoning_ref="role", impact=["meaning"],
                 targets=[dict(record_id="party", field="/role")])]
        r["reasoning"] = [dict(id="why", text="The extension to the first allowance is open.",
                               evidence_refs=list("abcd"), premise_refs=[]),
                           dict(id="role", text="One party appears before the custody verb.",
                                evidence_refs=["d"], premise_refs=[])]
        self.row = dict(relation="rel", caption="g", claim="q", link="party", role="custodian",
                        person="md", anchor="d", literal="d i3-dab5", line=6, postings=["eb", "ec"],
                        evidence=list("abcd"), premise="bearer", reason="The last two share one caption.")
        self.pin()

    def pin(self):
        self.plan = dict(rows=[self.row], pin=digest(encode([self.r, [self.row]])))

    def apply(self):
        return caption_contacts.repair(self.r, self.plan, self.raw)

    def rejected(self):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, before)

    def test_one_shared_group_with_no_new_custody_or_beneficiary(self):
        before = deepcopy(self.r)
        self.assertEqual(2, len(self.apply()))
        self.assertEqual(before["qualifications"], self.r["qualifications"][:2])
        self.assertEqual(before["relations"], self.r["relations"])
        row = materialize(envelope(encode(self.r), number=1), self.raw)
        default = row["record"]
        self.assertIsNone(default["relations"][0]["scope_refs"])
        self.assertEqual("held", row["branches"][0]["status"])
        self.assertEqual(before["entries"][0], default["entries"][0])
        self.assertEqual(before["entries"][3], default["entries"][3])
        for i in (1, 2):
            entry = default["entries"][i]
            self.assertEqual(before["entries"][i]["participants"], entry["participants"][:1])
            self.assertEqual(2, len(entry["participants"]))
            link = entry["participants"][1]
            self.assertEqual(("g", "associated_person"), (link["ref"], link["role"]))
        self.rejected()

    def test_extension_is_not_a_local_posting(self):
        self.row["postings"].insert(0, "ea")
        self.pin()
        self.rejected()

    def test_no_decision_without_named_custodian(self):
        self.r["qualifications"][1]["support"] = "ambiguous"
        self.pin()
        self.rejected()

    def test_no_alternate_endpoint(self):
        self.group["participants"][0]["ref"] = "ma"
        self.pin()
        self.rejected()

    def test_second_posting_already_linked(self):
        self.r["entries"][2]["participants"].append(
            dict(id="existing", role="associated_person", ref="g", evidence=["c", "d"]))
        self.pin()
        self.rejected()

    def test_last_posting_missing_in_one_reading(self):
        self.opts[0]["assignments"][0]["value"] = ["eb"]
        self.pin()
        self.rejected()

    def test_changed_evidence(self):
        self.row["evidence"].remove("d")
        self.pin()
        self.rejected()

    def test_unbound_decision(self):
        self.row["reason"] = "Changed."
        self.rejected()
