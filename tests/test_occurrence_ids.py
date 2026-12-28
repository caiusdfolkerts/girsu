"""Only typed bindings change when a formerly occupied identifier is retired."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import occurrence_ids
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class OccurrenceTests(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. entry23\n2. lu2\n"
        self.record = RecordBuilder("P999998", self.text).record
        self.record["mentions"] = [dict(id="m4", literal="entry23", search_form="m4")]
        self.record["entries"] = [dict(id="entry23", participants=[dict(id="link8", ref="m4")])]
        self.record["relations"] = [dict(id="rel7", scope_refs=["entry23"], native_label="entry23")]
        target = dict(record_id="rel7", field="/scope_refs")
        options = [dict(id="opt1", assignments=[
            dict(target=target, value=["entry23"]),
            dict(target=dict(record_id="m4", field="/search_form"), value="entry23"),
        ])]
        self.record["qualifications"] = [
            dict(id="q1", reasoning_ref="reason9", targets=[target], alternatives=dict(options=options)),
            dict(id="q11", reasoning_ref="reason4", targets=[dict(record_id="link8", field="/ref")]),
        ]
        self.record["reasoning"] = [
            dict(id="reason9", text="The written token entry23 is literal.", premise_refs=[]),
            dict(id="reason4", text="m4", premise_refs=["q1"]),
        ]
        self.record["document"]["important_uncertainty"] = ["q1", "q11"]
        self.prior = deepcopy(self.record)
        paths = {"entry23": "/entries/0", "link8": "/entries/0/participants/0", "m4": "/mentions/0",
                 "q1": "/qualifications/0", "reason9": "/reasoning/0"}
        moves = [dict(id=k, fresh=k + "_r2", pointer=p, ancestor="a" * 64 + "#" + p,
                      basis="The first occurrence was a different posting.") for k, p in paths.items()]
        self.plan = dict(prior=digest(encode(self.record)), moves=moves)

    def test_only_exact_typed_bindings_and_reversible(self):
        moves = occurrence_ids.repair(self.record, self.plan, self.text)
        self.assertEqual(self.plan["moves"], moves)
        self.assertEqual(self.record["document"]["important_uncertainty"], ["q11", "q1_r2"])
        self.assertEqual(self.record["entries"][0]["participants"], [dict(id="link8_r2", ref="m4_r2")])
        self.assertEqual(self.record["relations"][0]["scope_refs"], ["entry23_r2"])
        q, peer = self.record["qualifications"]
        self.assertEqual(peer["targets"][0]["record_id"], "link8_r2")
        self.assertEqual(q["reasoning_ref"], "reason9_r2")
        self.assertEqual(self.record["reasoning"][1]["premise_refs"], ["q1_r2"])
        scoped, name = q["alternatives"]["options"][0]["assignments"]
        self.assertEqual(scoped["value"], ["entry23_r2"])
        self.assertEqual(name["value"], "entry23")
        self.assertEqual(name["target"]["record_id"], "m4_r2")
        self.assertEqual(self.record["mentions"][0]["literal"], "entry23")
        self.assertEqual(self.record["mentions"][0]["search_form"], "m4")
        self.assertEqual(self.record["relations"][0]["native_label"], "entry23")
        self.assertEqual([r["text"] for r in self.record["reasoning"]],
                         [r["text"] for r in self.prior["reasoning"]])
        back = {m["fresh"]: m["id"] for m in moves}
        self.assertEqual(encode(occurrence_ids.rekey(self.record, back)), encode(self.prior))
        with self.assertRaisesRegex(ValueError, "pinned"):
            occurrence_ids.repair(self.record, self.plan, self.text)

    def test_unit_evidence_in_terms_vectors_and_assignments(self):
        target = dict(record_id="m1", field="/adopted/unit_evidence/atf:gur")
        term = dict(unit_evidence=["ev1"])
        vector = dict(unit_evidence={"atf:gur": ["ev1"]})
        option = dict(target=target, value=["ev1"])
        revised = occurrence_ids.rekey([term, vector, option], {"ev1": "ev1_r3"})
        self.assertEqual(revised, [dict(unit_evidence=["ev1_r3"]),
                                   dict(unit_evidence={"atf:gur": ["ev1_r3"]}),
                                   dict(target=target, value=["ev1_r3"])])

    def test_require_exact_version_source_and_reference(self):
        for place, value in (("fresh", "q11"), ("fresh", "bad"), ("ancestor", "no"),
                             ("basis", " "), ("pointer", "/entries/0")):
            plan = deepcopy(self.plan)
            plan["moves"][-1][place] = value
            with self.subTest(field=place, value=value), self.assertRaises(ValueError):
                occurrence_ids.repair(self.record, plan, self.text)
            self.assertEqual(self.record, self.prior)
        with self.assertRaises(ValueError):
            occurrence_ids.repair(self.record, self.plan, self.text + b"\n")
        self.assertEqual(self.record, self.prior)

    def test_no_repeated_keys_or_collisions(self):
        moves = self.plan["moves"]
        with self.assertRaises(ValueError):
            occurrence_ids.repair(self.record, dict(self.plan, moves=moves + moves), self.text)
        self.record["mentions"].append(dict(id="m4_r2"))
        before = encode(self.record)
        with self.assertRaisesRegex(ValueError, "fresh"):
            occurrence_ids.repair(self.record, dict(self.plan, prior=digest(before)), self.text)
        self.assertEqual(encode(self.record), before)

    def test_pin_dispatch(self):
        sid = "P999998"
        versions = {sid: (self.plan["prior"], self.plan["moves"])}
        with patch.object(occurrence_ids, "decisions_for", return_value=versions):
            self.assertEqual(occurrence_ids.decisions(), {sid: (self.plan["prior"], self.plan)})
