from copy import deepcopy
import unittest

from maintenance import captions
from maintenance.storage import digest


class CaptionTests(unittest.TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. 2(disz)\n2. lugal i3-dab5\n3. 1(disz)\n"
        source = dict(sha256=digest(self.text), bytes=len(self.text))
        evidence = [dict(id=key, spans=[dict(line=line, token_start=a, token_end=b)])
                    for key, line, a, b in [("before", 2, 0, 1), ("clause", 3, 0, 2),
                                            ("verb", 3, 1, 2), ("after", 4, 0, 1)]]
        doc = dict(source_id="P999998", source_version=source, evidence=evidence)
        self.link = dict(id="link", evidence=["clause"], ref="person", role="associated_person")
        self.entry = dict(id="holding", participants=[self.link], evidence=["clause"])
        entries = [dict(id="a", evidence=["before"]), self.entry, dict(id="b", evidence=["after"])]
        self.rel = dict(id="rel", evidence=["clause"], scope_refs=["a", "b"])
        self.q = dict(id="q1", support="ambiguous", impact=["meaning"], reasoning_ref="note",
                      targets=[dict(record_id="rel", field="/scope_refs")])
        note = dict(id="note", evidence_refs=["clause"], text="Which group?")
        self.record = dict(document=doc, entries=entries, relations=[self.rel], qualifications=[self.q],
                           mentions=[dict(id="person", kind="person", literal="lugal")], reasoning=[note])
        self.scope = dict(relation="rel", q="q1", line=3, members=["a", "b"], split=1,
                          refs=["before", "clause", "after"], text="Either side remains possible.")
        self.act = dict(entry="holding", link="link", clause="clause", verb="verb", line=3,
                        prior=None, refs=["clause", "verb"], text="Named taking of charge.")

    def test_competing_extents_preserve_order_and_witness(self):
        original = deepcopy(self.rel)
        captions.scopes(self.record, [self.scope], self.text)
        self.assertEqual(self.rel, original)
        options = self.q["alternatives"]
        self.assertFalse(options["exhaustive"])
        self.assertEqual([o["assignments"][0]["value"] for o in options["options"]], [["a"], ["b"]])
        self.assertIn("permitted_use", self.q["impact"])
        with self.assertRaisesRegex(ValueError, "changed caption"):
            captions.scopes(self.record, [self.scope], self.text)

    def test_unresolved_list_is_one_possible_extent(self):
        del self.scope["split"]
        self.q["support"] = "unresolved"
        captions.scopes(self.record, [self.scope], self.text)
        option, = self.q["alternatives"]["options"]
        self.assertEqual(option["assignments"], [dict(target=self.q["targets"][0], value=["a", "b"])])

    def test_evidence_and_direction_are_required(self):
        self.scope["refs"].remove("clause")
        with self.assertRaisesRegex(ValueError, "changed caption"):
            captions.scopes(self.record, [self.scope], self.text)
        self.scope["refs"].append("clause")
        self.scope["members"].reverse()
        self.rel["scope_refs"].reverse()
        with self.assertRaisesRegex(ValueError, "directional"):
            captions.scopes(self.record, [self.scope], self.text)

    def core(self, prior, extents, keep, **kw):
        for e in self.record["entries"]:
            e["part_id"] = "tablet"
        self.rel.update(type="unclassified", subject_id="holding", scope_refs=prior)
        options = [dict(id=f"o{i}", assignments=[dict(target=self.q["targets"][0], value=v)])
                   for i, v in enumerate(extents)]
        self.q["alternatives"] = dict(exhaustive=False, options=options)
        return dict(relation="rel", subject="holding", q="q1", prior=prior, line=3,
                    keep=keep, options=[o["id"] for o in options], support="ambiguous", **kw)

    def test_common_statement_without_choosing_an_extension(self):
        plan = self.core(["a", "holding"], [["b", "holding"]], ["holding"],
                         option="preceding", text="The phrase stands between two lots.")
        first = deepcopy(self.q["alternatives"]["options"][0])
        captions.cores(self.record, [plan], self.text)
        self.assertEqual(self.rel["scope_refs"], ["holding"])
        left, right = self.q["alternatives"]["options"]
        self.assertEqual(first, left)
        self.assertEqual(right["assignments"], [dict(target=self.q["targets"][0], value=["a", "holding"])])
        self.assertFalse(self.q["alternatives"]["exhaustive"])
        with self.assertRaisesRegex(ValueError, "changed caption"):
            captions.cores(self.record, [plan], self.text)

    def test_common_posting_preserved_or_only_the_caption_when_disjoint(self):
        plan = self.core(["a", "b"], [["a", "b"], ["b"]], ["b"])
        options = deepcopy(self.q["alternatives"])
        captions.cores(self.record, [plan], self.text)
        self.assertEqual(self.rel["scope_refs"], ["b"])
        self.assertEqual(options, self.q["alternatives"])
        plan = self.core(["a"], [["a"], ["b"]], ["holding"])
        captions.cores(self.record, [plan], self.text)
        self.assertEqual(self.rel["scope_refs"], ["holding"])

    def test_do_not_turn_a_union_into_a_third_candidate(self):
        plan = self.core(["a", "b"], [["a"], ["b"]], ["holding"], option="union")
        with self.assertRaisesRegex(ValueError, "composite reading"):
            captions.cores(self.record, [plan], self.text)
        del plan["option"]
        with self.assertRaisesRegex(ValueError, "losing"):
            captions.cores(self.record, [plan], self.text)

    def test_reject_cross_part_coupled_or_changed_readings(self):
        plan = self.core(["a"], [["a"], ["b"]], ["holding"])
        for attr, change in [("line", 2), ("keep", ["b"]), ("options", ["o0"]), ("support", "unresolved")]:
            with self.subTest(attr=attr), self.assertRaises(ValueError):
                captions.cores(self.record, [{**plan, attr: change}], self.text)
        self.record["entries"][-1]["part_id"] = "envelope"
        with self.assertRaisesRegex(ValueError, "cross-witness"):
            captions.cores(self.record, [plan], self.text)
        self.record["entries"][-1]["part_id"] = "tablet"
        self.q["alternatives"]["options"][0]["assignments"].append(dict(
            target=dict(record_id="link", field="/role"), value="recipient"))
        with self.assertRaisesRegex(ValueError, "coupled"):
            captions.cores(self.record, [plan], self.text)

    def test_custodian_has_an_act_without_distributing_it(self):
        before = deepcopy(self.rel)
        edit, = captions.custody(self.record, [self.act], self.text)
        self.assertEqual(self.entry["action"], dict(id=edit["action"], evidence=["verb"],
                                                   type="custody", state="source_asserts_completed"))
        self.assertEqual(self.link["role"], "custodian")
        self.assertEqual(self.rel, before)

    def test_no_extension_to_another_party_or_disputed_act(self):
        self.entry["participants"].append(dict(id="other", ref="person", role="supervisor"))
        with self.assertRaisesRegex(ValueError, "disputed participant"):
            captions.custody(self.record, [self.act], self.text)
        self.entry["participants"].pop()
        self.q["targets"].append(dict(record_id="link", field="/role"))
        with self.assertRaisesRegex(ValueError, "disputed participant"):
            captions.custody(self.record, [self.act], self.text)
        self.q["targets"].pop()
        self.record["mentions"][0]["literal"] = "wrong"
        with self.assertRaisesRegex(ValueError, "named custody"):
            captions.custody(self.record, [self.act], self.text)
