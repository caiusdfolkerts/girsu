from copy import deepcopy
from unittest import TestCase

from maintenance import reciprocal_roles
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class ReciprocalRolesTests(TestCase):
    def make(self, rows, sid="P999998"):
        self.raw = ("&" + sid + " = Example\n" + "\n".join(rows) + "\n").encode()
        self.b = RecordBuilder(sid, self.raw)
        self.r = self.b.record
        self.entry = dict(id="entry1", kind="detail", part_id="part1")
        self.r["entries"].append(self.entry)

    def pin(self, **step):
        step["source"] = self.r["document"]["source_id"]
        step["binding"] = digest(encode([self.r["document"]["source_version"], self.r["entries"],
            self.r["relations"], self.r["qualifications"], self.r["reasoning"], step]))
        return [step]

    def reject(self, plan):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            reciprocal_roles.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, prior)

    def stage(self, joined=False):
        rows = ["1. ki a-tu-ta", "2. ur-mes", "3. szu ba-ti"]
        if joined:
            rows[-1] += " su-su-dam"
        else:
            rows.append("4. su-su-dam")
        self.make([*rows, "5. iti GAN2-masz"])
        cue = self.b.anchor(4, 2, 3) if joined else self.b.anchor(5, 0, 1)
        verb = self.b.anchor(4, 0, 3 if joined else 2)
        month = self.b.anchor(5 if joined else 6, 0, 2)
        key = self.b.add("dates", dict(kind="calendar", month_name="GAN2-masz", evidence=[month]))
        self.entry.update(action=self.b.action("receipt", "source_asserts_completed", [verb]),
            participants=[self.b.link("m1", "source", [self.b.anchor(2, 0, 2)]),
                          self.b.link("m2", "recipient", [self.b.anchor(3, 0, 1)])],
            dates=[self.b.link(key, "document_date", [month])], measurements=[dict(function="amount")])
        self.r["relations"].append(dict(id="rel1", type="unclassified", subject_id="entry1",
            native_label="su-su-dam", value=dict(code="unclassified", native_term="su-su-dam"),
            evidence=[cue]))
        return dict(mode="repayment", line=4 if joined else 5, entry="entry1", cue=cue,
                    verb=verb, markers=["rel1"])

    def test_return_is_separate_from_receipt(self):
        for joined in (True, False):
            plan = self.pin(**self.stage(joined))
            before = deepcopy(self.entry)
            reciprocal_roles.repair(self.r, plan, self.raw)
            receipt, owed = self.r["entries"]
            self.assertEqual(receipt, before)
            self.assertEqual((owed["action"]["type"], owed["action"]["state"]), ("return", "owed"))
            self.assertNotIn("measurements", owed)
            self.assertEqual(self.r["relations"][0]["scope_refs"], ["entry1", owed["id"]])
            self.reject(plan)

    def test_no_extra_obligation_or_replacement_verb(self):
        step = self.stage()
        self.r["relations"][0]["scope_refs"] = ["entry1"]
        self.reject(self.pin(**step))
        step = self.stage()
        self.reject(self.pin(**dict(step, cue=step["verb"])))
        self.entry["action"]["state"] = "intended"
        self.reject(self.pin(**step))

    def represented(self):
        self.make(["1. mu a-tu-sze3", "2. ur-mes", "3. szu ba-ti"])
        cue = self.b.anchor(2, 0, 2)
        name = self.b.anchor(3, 0, 1)
        verb = self.b.anchor(4, 0, 2)
        self.entry.update(action=self.b.action("receipt", "source_asserts_completed", [verb]),
            participants=[dict(id="link1", ref="m1", role="beneficiary", evidence=[cue]),
                          dict(id="link2", ref="m2", role="recipient", evidence=[name, verb])])
        self.r["relations"].append(dict(id="rel1", type="on_behalf_of",
            subject_id="m2", object_id="m1", scope_refs=["entry1"], evidence=[cue, name, verb]))
        return dict(mode="proxy", clauses=[["rel1", "m1", cue, ["link1"]]])

    def test_keep_only_binary_assertion_for_representation(self):
        plan = self.pin(**self.represented())
        old = deepcopy(self.r["relations"])
        reciprocal_roles.repair(self.r, plan, self.raw)
        self.assertEqual(self.r["relations"], old)
        self.assertEqual([p["role"] for p in self.r["entries"][0]["participants"]], ["recipient"])

    def test_independent_benefit_or_disputed_reference(self):
        step = self.represented()
        self.entry["participants"][0]["evidence"].append(self.b.anchor(3, 0, 1))
        self.reject(self.pin(**step))
        step = self.represented()
        self.r["qualifications"].append(dict(id="q1", targets=[dict(record_id="link1", field="/role")]))
        self.reject(self.pin(**step))

    def test_same_spelling_does_not_remove_other_identity_links(self):
        self.make(["1. ki ur-{d}nansze-ta", "2. ur-{d}nansze", "3. u3# ur-{d}ig-alim",
                   "4. szu ba-ti"], "P374237")
        for key, n, size in (("ev4", 2, 2), ("ev5", 3, 1), ("ev12", 4, 2), ("ev13", 5, 2)):
            self.b.anchor(n, 0, size)
            self.r["document"]["evidence"][-1]["id"] = key
        self.r["mentions"] = [dict(id="m1", search_form="ur-{d}nansze"),
                              dict(id="m2", search_form="ur-{d}nansze")]
        self.r["relations"] = [dict(id="rel1", type="local_coreference",
                                    evidence=["ev4", "ev5"], members=["m1", "m2"])]
        self.r["qualifications"] = [dict(id="q4", support="well_supported", reasoning_ref="reason4",
                                         targets=[dict(record_id="rel1", field="/members")])]
        self.r["reasoning"] = [dict(id="reason4", evidence_refs=["ev4", "ev5"],
                                    text="Exact repeated Ur-Nanshe in source and recipient slots")]
        self.entry.update(action=self.b.action("receipt", "source_asserts_completed", ["ev13"]),
            participants=[dict(id="link1", ref="m1", role="source"),
                          dict(id="link2", ref="m2", role="recipient"),
                          dict(id="link3", ref="m3", role="recipient")])
        plan = self.pin(mode="coref")
        old = deepcopy(self.entry)
        self.r["relations"].append(dict(id="rel2", type="local_coreference", members=["m1", "m3"]))
        self.reject(self.pin(mode="coref"))
        self.r["relations"].pop()
        reciprocal_roles.repair(self.r, plan, self.raw)
        self.assertEqual(self.r["entries"][0], old)
        self.assertIsNone(self.r["relations"][0]["members"])
        q = self.r["qualifications"][0]
        self.assertEqual(q["support"], "ambiguous")
        self.assertFalse(q["alternatives"]["exhaustive"])
        self.assertEqual(q["alternatives"]["options"][0]["assignments"], [
            dict(target=dict(record_id="rel1", field="/members"), value=["m1", "m2"])])
        self.assertEqual(self.r["document"]["important_uncertainty"], ["q4"])
