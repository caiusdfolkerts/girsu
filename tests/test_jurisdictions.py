"""Office scoping is specific to the written title, even on a shared bearer."""

from copy import deepcopy
from unittest import TestCase

from maintenance import jurisdictions
from maintenance.storage import digest, encode


class JurisdictionTests(TestCase):
    def setUp(self):
        self.text = (b"&P123456 = Test\n1. al-la\n2. ensi2\n#tr.en: governor\n"
                     b"3. lagasz{ki}\n4. szagina adab{ki}\n")
        spans = [("a", 2, 0, 1), ("b", 3, 0, 1), ("c", 5, 0, 1),
                 ("d", 6, 0, 2), ("e", 6, 1, 2)]
        anchors = [dict(id=k, spans=[dict(line=line, token_start=start, token_end=end)])
                   for k, line, start, end in spans]
        doc = dict(source_id="P123456", evidence=anchors,
                   source_version=dict(bytes=len(self.text), sha256=digest(self.text)))
        mentions = [dict(id="m", literal="al-la", kind="person", evidence=["a"]),
                    dict(id="p", literal="lagasz{ki}", kind="place", evidence=["c"]),
                    dict(id="q", literal="adab{ki}", kind="place", evidence=["e"])]
        relations = [
            dict(id="t", type="title", subject_id="m", evidence=["b"],
                 value=dict(code="governor", native_term="ensi2")),
            dict(id="r", type="affiliation", subject_id="m", object_id="p", evidence=["b", "c"],
                 scope_refs=["posting"]),
            dict(id="u", type="title", subject_id="m", evidence=["d"],
                 value=dict(code="governor", native_term="szagina adab{ki}")),
            dict(id="s", type="affiliation", subject_id="m", object_id="q", evidence=["d"]),
        ]
        self.record = dict(document=doc, mentions=mentions, relations=relations,
                           qualifications=[], entries=[dict(id="posting")])
        self.plan = [
            dict(affiliation="r", title="t", bearer="m", name="al-la", place="p",
                 complement="lagasz{ki}", scope=["posting"], office="ensi2",
                 phrase="ensi2 lagasz{ki}", lines=[3, 5], start=0),
            dict(affiliation="s", title="u", bearer="m", name="al-la", place="q",
                 complement="adab{ki}", scope=[], office="szagina adab{ki}",
                 phrase="szagina adab{ki}", lines=[6, 6], start=0),
        ]

    def test_exact_offices_with_entry_scope(self):
        expected = deepcopy(self.record)
        expected["relations"][1]["scope_refs"] = ["posting", "t"]
        expected["relations"][3]["scope_refs"] = ["u"]
        edits = jurisdictions.repair(self.record, self.plan, self.text)
        self.assertEqual(self.record, expected)
        self.assertEqual([e["prior"] for e in edits], [["posting"], []])
        encode(edits)
        with self.assertRaisesRegex(ValueError, "changed or disputed"):
            jurisdictions.repair(self.record, self.plan, self.text)

    def test_wrong_title_or_place_has_no_partial_effect(self):
        for changed in [dict(title="t", office="ensi2"), dict(place="p"), dict(lines=[3, 5]),
                        dict(phrase="szagina lagasz{ki}"), dict(start=1), dict(scope=["posting"])]:
            plan = deepcopy(self.plan)
            plan[1].update(changed)
            original = deepcopy(self.record)
            with self.assertRaises(ValueError):
                jurisdictions.repair(self.record, plan, self.text)
            self.assertEqual(original, self.record)

    def test_hold_and_branches(self):
        for key, field in [("m", "/kind"), ("q", "/search_form"), ("u", "/subject_id"),
                           ("u", "/value/code"), ("s", "/object_id"), ("s", "/scope_refs")]:
            self.record["qualifications"] = [dict(support="ambiguous",
                                                  targets=[dict(record_id=key, field=field)])]
            with self.assertRaisesRegex(ValueError, "changed or disputed"):
                jurisdictions.repair(self.record, self.plan, self.text)
        self.record["qualifications"] = [dict(support="ambiguous", targets=[],
            alternatives=dict(options=[dict(assignments=[dict(target=dict(record_id="t", field="/subject_id"),
                                                               value="m")])]))]
        with self.assertRaisesRegex(ValueError, "changed or disputed"):
            jurisdictions.repair(self.record, self.plan, self.text)

    def test_unrelated_bearer_and_existing_scope(self):
        self.record["relations"][0]["subject_id"] = "other"
        with self.assertRaisesRegex(ValueError, "changed or disputed"):
            jurisdictions.repair(self.record, self.plan, self.text)
        self.record["relations"][0]["subject_id"] = "m"
        self.record["relations"][1]["scope_refs"].append("u")
        with self.assertRaisesRegex(ValueError, "changed or disputed"):
            jurisdictions.repair(self.record, self.plan, self.text)

    def test_witness_and_nonadjacent_text(self):
        text = self.text.replace(b"#tr.en: governor", b"2a. ki")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            jurisdictions.repair(self.record, self.plan, text)
        self.record["document"]["source_version"] = dict(bytes=len(text), sha256=digest(text))
        with self.assertRaisesRegex(ValueError, "intervening office text"):
            jurisdictions.repair(self.record, self.plan, text)

    def test_reviewed_pairs_and_contrasts(self):
        decisions = jurisdictions.decisions()
        _, plan = decisions["P316072"]
        self.assertEqual([(s["affiliation"], s["title"]) for s in plan], [("rel9", "rel8")])
        for sid in ("P204342", "P205831", "P202628"):
            self.assertNotIn(sid, decisions)
        self.assertEqual(len(decisions["P432286"][1]), 10)

    def test_only_the_reviewed_spelling_may_be_held(self):
        target = dict(record_id="m", field="/search_form")
        assignment = dict(target=target, value="al-la")
        self.record["qualifications"] = [dict(
            id="name", support="ambiguous", targets=[target],
            alternatives=dict(options=[dict(assignments=[assignment])]))]
        plan = [dict(self.plan[0], spelling="name")]
        jurisdictions.repair(deepcopy(self.record), plan, self.text)
        with self.assertRaises(ValueError):
            jurisdictions.repair(self.record, self.plan, self.text)
        assignment["target"] = dict(record_id="t", field="/subject_id")
        with self.assertRaises(ValueError):
            jurisdictions.repair(self.record, plan, self.text)
