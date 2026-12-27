"""A personnel rate is not another receipt of the grain it accounts for."""

from copy import deepcopy
from unittest import TestCase

from maintenance import receipt_scopes
from maintenance.storage import digest, encode


class ReceiptScopeTests(TestCase):
    def setUp(self):
        self.text = (b"&P123456 = Test\n1. 2(disz) gurusz 1(barig)-ta\n"
                     b"2. sze-bi 2(barig) gur\n3. szu ba-ti\n4. szu ba-ti\n")
        source = dict(bytes=len(self.text), sha256=digest(self.text))
        evidence = [dict(id=k, spans=[dict(line=n, token_start=0, token_end=stop)])
                    for k, n, stop in [("count", 2, 3), ("grain", 3, 3), ("verb", 4, 2), ("next", 5, 2)]]
        doc = dict(source_id="P123456", source_version=source, evidence=evidence)
        self.worker = dict(id="w", part_id="part", kind="detail", evidence=["count"],
                           items=[dict(id="i", type_id="personnel")],
                           measurements=[dict(id="m", function="amount"), dict(id="rate", function="rate")])
        self.grain = dict(id="g", part_id="part", kind="total", evidence=["grain"],
                          items=[dict(id="b", type_id="barley")],
                          measurements=[dict(id="amount", function="amount")])
        for e, prefix in [(self.worker, "w"), (self.grain, "g")]:
            e["action"] = dict(id=prefix + "a", type="receipt", state="source_asserts_completed",
                               evidence=["verb"])
            e["participants"] = [dict(id=prefix + "p", role="recipient", ref="person", evidence=["verb"])]
        self.worker["participants"].append(dict(id="local", role="supervisor", ref="other",
                                                 evidence=["count"]))
        self.record = dict(document=doc, entries=[self.worker, self.grain],
                           relations=[], reasoning=[], qualifications=[])
        self.panel = dict(grain="g", workers=["w"], action="ga", caption="grain",
                          words=["szu ba-ti"], line=4, clause="sze-bi 2(barig) gur",
                          roles={"wa": "ga", "wp": "gp"}, targets={}, evidence=["grain", "count", "verb"],
                          reason="The grain amount follows the two workers and their rate.")

    def apply(self):
        return receipt_scopes.repair(self.record, [self.panel], self.text)

    def test_explicit_scope_without_touching_grain_rate_or_supervisor(self):
        entries = deepcopy(self.record["entries"])
        entries[0].pop("action")
        entries[0]["participants"].pop(0)
        changes = self.apply()
        self.assertEqual(self.record["entries"], entries)
        link, = self.record["relations"]
        self.assertEqual(link["subject_id"], "g")
        self.assertEqual(link["scope_refs"], ["w"])
        self.assertEqual(link["native_label"], "sze-bi")
        self.assertEqual(self.record["document"]["evidence"][-1]["spans"],
                         [dict(line=3, token_start=0, token_end=1)])
        self.assertEqual(changes[0]["scope"], link["id"])
        encode(changes)

    def test_reuse_native_link_and_retain_shared_qualification(self):
        link = dict(id="rel", type="unclassified", native_label="sze-bi", subject_id="g",
                    scope_refs=["w"], evidence=["grain"])
        self.record["relations"].append(link)
        self.panel["scope"] = "rel"
        self.worker["participants"].pop()
        self.record["qualifications"].append(dict(
            id="q", targets=[dict(record_id=k, field="/ref") for k in ("wp", "gp")],
            support="well_supported", reasoning_ref="note"))
        self.panel["targets"] = {"q": [["wp", "/ref"]]}
        self.apply()
        self.assertNotIn("participants", self.worker)
        self.assertEqual(self.record["relations"], [link])
        q, = self.record["qualifications"]
        self.assertEqual(q["targets"], [dict(record_id="gp", field="/ref")])

    def test_identical_words_in_another_clause_are_distinct(self):
        self.worker["action"]["evidence"] = ["next"]
        with self.assertRaisesRegex(ValueError, "not identical"):
            self.apply()
        self.worker["action"]["evidence"] = ["verb"]
        self.worker["part_id"] = "envelope"
        with self.assertRaisesRegex(ValueError, "not identical"):
            self.apply()

    def test_participant_or_action_reference_outside_target_is_protected(self):
        for key in ("wp", "wa"):
            self.record["relations"] = [dict(id="x", object_id=key)]
            with self.assertRaisesRegex(ValueError, "additional reference"):
                self.apply()
        for change in [dict(evidence=["next"]), dict(ref="different"), dict(role="source")]:
            self.record["relations"] = []
            self.worker["participants"][0] = dict(self.grain["participants"][0], id="wp")
            self.worker["participants"][0].update(change)
            with self.assertRaisesRegex(ValueError, "distinct role"):
                self.apply()

    def test_reject_held_unmatched_or_parent_scope(self):
        for key, field, support in [("wa", "/type", "well_supported"), ("wp", "/ref", "unresolved"),
                                    ("ga", "/state", "ambiguous"), ("w", "/action", "well_supported"),
                                    ("w", "/participants", "well_supported")]:
            self.record["qualifications"] = [dict(id="q", support=support,
                                                   targets=[dict(record_id=key, field=field)])]
            with self.assertRaisesRegex(ValueError, "qualification"):
                self.apply()
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            receipt_scopes.repair(self.record, [self.panel], self.text + b"\n")
