from copy import deepcopy
from unittest import TestCase

from maintenance import bearers
from maintenance.storage import digest
from maintenance.validator import local_index


class BearerTests(TestCase):
    def setUp(self):
        self.raw = b"&P123456 = Test\n1. a\n2. dumu b\n3. sagi c\n"
        evidence = [dict(id=key, spans=[dict(line=line, token_start=0, token_end=1)])
                    for key, line in zip(["ea", "eb", "et"], [2, 3, 4])]
        doc = dict(id="d", source_id="P123456", evidence=evidence,
                   source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)))
        people = [dict(id=name, evidence=["e" + name]) for name in ("a", "b")]
        links = [dict(id="f", type="child_of", subject_id="a", object_id="b", evidence=["eb"]),
                 dict(id="t", type="title", subject_id="b", evidence=["et"],
                      value=dict(code="cupbearer", native_term="sagi")),
                 dict(id="r", type="affiliation", subject_id="b", object_id="c",
                      scope_refs=["t"], evidence=["et"])]
        self.record = dict(document=doc, mentions=people, relations=links, qualifications=[], reasoning=[])
        self.step = dict(title="t", filiation="f", child="a", parent="b", prior="b", joined=["r"],
                         decision="hold", basis="The closing office could qualify either person.",
                         lines=[[2, "1. a"], [3, "2. dumu b"], [4, "3. sagi c"]], assessments=[])
        self.plan = dict(titles=[self.step], reasons=[], labels=[])

    def apply(self):
        edit, = bearers.repair(self.record, self.plan, self.raw)
        index = local_index(self.record)
        return index, index[edit["assessments"][0]]

    def test_title_and_complement_have_one_open_choice(self):
        i, q = self.apply()
        self.assertIsNone(i["t"]["subject_id"])
        self.assertIsNone(i["r"]["subject_id"])
        self.assertEqual(i["r"]["scope_refs"], ["t"])
        self.assertEqual(i["t"]["value"]["code"], "cupbearer")
        self.assertEqual(q["null_reason"], "unresolved")
        self.assertFalse(q["alternatives"]["exhaustive"])
        for side, option in zip("ab", q["alternatives"]["options"], strict=True):
            self.assertEqual(option["assignments"], [
                dict(target=dict(record_id=k, field="/subject_id"), value=side) for k in ("t", "r")])

    def test_separate_the_reading_without_losing_its_grade(self):
        reading = dict(record_id="t", field="/value")
        self.record["qualifications"].append(dict(
            id="q", targets=[reading, dict(record_id="t", field="/subject_id")],
            reasoning_ref="why", impact=["evidence_dependence"], support="well_supported"))
        self.record["reasoning"].append(dict(id="why", text="Prior reading", evidence_refs=["et"]))
        self.step["assessments"] = ["q"]
        self.plan["reasons"] = [["why", "Prior reading", "The literal sagi supports cupbearer."]]
        index, q = self.apply()
        self.assertNotEqual(q["id"], "q")
        self.assertEqual(index["q"]["targets"], [reading])
        self.assertEqual(index["q"]["support"], "well_supported")
        self.assertEqual(index["why"]["text"], self.plan["reasons"][0][2])

    def test_adopt_a_supported_subject_on_both_links(self):
        self.step.update(decision="correct", basis="The same title independently accompanies a.")
        i, q = self.apply()
        self.assertEqual([i[k]["subject_id"] for k in ("t", "r")], ["a", "a"])
        self.assertEqual(q["support"], "well_supported")
        self.assertNotIn("alternatives", q)

    def test_filiation_and_text_must_match(self):
        for change in (dict(parent="a"), dict(prior="a"), dict(decision="majority"),
                       dict(lines=self.step["lines"][1:]), dict(lines=[[4, "3. sanga c"]]),
                       dict(basis=""), dict(assessments=["absent"])):
            plan = deepcopy(self.plan)
            plan["titles"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                bearers.repair(deepcopy(self.record), plan, self.raw)
        self.record["relations"][-1]["subject_id"] = "a"
        with self.assertRaises(ValueError):
            self.apply()
