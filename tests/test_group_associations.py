from copy import deepcopy
from unittest import TestCase

from maintenance import group_associations
from maintenance.author import RecordBuilder
from maintenance.defaults import materialize
from maintenance.selection import envelope
from maintenance.storage import digest, encode


class GroupAssociationsTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = test\n@tablet\n1. 1(disz) a\n2. 1(disz) b\n"
                    b"3. nibru{ki}-ta gen-na\n")
        self.r = r = RecordBuilder("P999998", self.raw).record
        d = r["document"]
        d["parts"] = [dict(id="p", kind="tablet", line_ranges=[dict(start=2, end=5)])]
        d["evidence"] = [dict(id=k, spans=[dict(line=line, token_start=start, token_end=2)])
                         for k, line, start in (("a", 3, 1), ("b", 4, 1), ("amount", 4, 0), ("trip", 5, 0))]
        r["mentions"] = [dict(id="m" + s, kind="person", literal=s, search_form=s,
                              part_id="p", evidence=[s]) for s in ("a", "b")]
        entry = dict(id="e", kind="detail", part_id="p", evidence=["amount"],
                     participants=[dict(id="l", role="beneficiary", ref="mb", evidence=["amount"])],
                     measurements=[dict(id="qty", subject_ref="item", function="amount",
                                        evidence=["amount"], adopted=None, expression=None)])
        self.group = dict(id="g", kind="group", part_id="p", evidence=["trip"], group_members=["mb"],
                          action=dict(id="go", type="other", state="stated", evidence=["trip"]))
        r["entries"] = [entry, self.group]
        t = dict(record_id="g", field="/group_members")
        self.options = [dict(id=name, assignments=[dict(target=t, value=members)])
                        for name, members in (("one", ["mb"]), ("two", ["ma", "mb"]))]
        r["qualifications"] = [dict(id="q", support="ambiguous", targets=[t], reasoning_ref="why",
                                     impact=["meaning"], alternatives=dict(exhaustive=False,
                                                                            options=self.options))]
        r["reasoning"] = [dict(id="why", text="The reach of the final trip is open.",
                               evidence_refs=["a", "b", "trip"], premise_refs=[])]
        self.row = dict(group="g", claim="q", kind="journey", members=["mb"],
                        links=[dict(person="mb", refs=["b", "trip"])],
                        evidence={"b": [4, "b"], "trip": [5, "nibru{ki}-ta gen-na"]},
                        reason="The immediately preceding name belongs with this clause.")
        self.pin()

    def pin(self):
        self.plan = dict(rows=[self.row], pin=digest(encode([self.r, [self.row]])))

    def apply(self):
        return group_associations.repair(self.r, self.plan, self.raw)

    def rejected(self):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, before)

    def test_retains_held_extent(self):
        before = deepcopy(self.r["qualifications"])
        result = self.apply()
        self.assertEqual(len(result), 1)
        self.assertEqual(before, self.r["qualifications"][:1])
        self.assertEqual(["mb"], self.group["group_members"])
        row = materialize(envelope(encode(self.r), number=1), self.raw)
        default = row["record"]["entries"][1]
        self.assertIsNone(default["group_members"])
        self.assertEqual("held", row["branches"][0]["status"])
        self.assertEqual([("mb", "associated_person")],
                         [(a["ref"], a["role"]) for a in default["participants"]])
        self.rejected()

    def test_incompatible_option(self):
        self.options[1]["assignments"][0]["value"] = ["ma"]
        self.pin()
        self.rejected()

    def test_no_independent_posting(self):
        self.r["entries"][0]["participants"][0]["ref"] = "ma"
        self.pin()
        self.rejected()

    def test_extension_is_not_a_local_party(self):
        self.row["links"][0]["person"] = "ma"
        self.pin()
        self.rejected()

    def test_already_attached(self):
        self.group["participants"] = [dict(id="existing", role="associated_person",
                                           ref="mb", evidence=["b", "trip"])]
        self.pin()
        self.rejected()

    def test_wrong_clause(self):
        self.row["evidence"]["trip"][1] = "nibru{ki}-sze3 gen-na"
        self.pin()
        self.rejected()

    def test_unbound_decision(self):
        self.row["reason"] = "A different claim."
        self.rejected()
