from copy import deepcopy
from unittest import TestCase

from maintenance import oil_choices
from maintenance.author import RecordBuilder


class SharedOilTests(TestCase):
    def setUp(self):
        self.text = (b"&P999998 = Example\n"
                     b"1. 5(disz) sila3 kasz 3(disz) sila3 ninda\n"
                     b"2. 4(disz) gin2 i3\n"
                     b"3. 3(disz) sila3 kasz 2(disz) sila3 ninda\n"
                     b"4. 2(disz) gin2 i3\n")
        b = RecordBuilder("P999998", self.text)
        self.record = b.record
        for n, line, amount in [(1, 3, "4"), (2, 5, "2")]:
            refs = [b.anchor(line, i, i+1) for i in range(3)]
            item = dict(id=f"item{n}", designation=refs[2:], type_id="oil", native_term_id="atf:i3")
            term = dict(id=f"term{n}", op="add", unit="atf:gin2", number=amount,
                        evidence=refs[:1], unit_evidence=refs[1:2])
            measure = dict(id=f"measure{n}", function="amount", subject_ref=item["id"],
                           adopted=dict(components={"atf:gin2": amount}, dimension=None,
                                        standard_ref=None),
                           expression=dict(id=f"expr{n}", rule="native_vector", terms=[term]))
            self.record["entries"].append(dict(id=f"e{n}", items=[item], measurements=[measure]))
            target = dict(record_id=measure["id"], field="/adopted/dimension")
            options = [dict(id=f"option{n}_{axis}", assignments=[dict(target=target, value=axis)])
                       for axis in ("mass", "capacity")]
            self.record["reasoning"].append(dict(id=f"r{n}", evidence_refs=refs,
                                                 premise_refs=[], text="One open unit interpretation."))
            self.record["qualifications"].append(dict(id=f"q{n}", targets=[target],
                reasoning_ref=f"r{n}", support="ambiguous", impact=["meaning"], null_reason="unresolved",
                alternatives=dict(options=options, exhaustive=False)))
        self.plan = [dict(first="q1", peers=["q2"], material="i3", unit="gin2",
                          dimensions=["capacity", "mass"], positions=[[3, 1, 2], [5, 1, 4]],
                          basis="The same oil denomination follows beer and bread.")]

    def apply(self):
        oil_choices.repair(self.record, self.plan, self.text)

    def test_two_distinct_coefficients_and_reversed_option_order(self):
        self.record["qualifications"][1]["alternatives"]["options"].reverse()
        before = deepcopy(self.record)
        self.apply()
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(self.record["reasoning"][:2], before["reasoning"])
        self.assertEqual(self.record["reasoning"][2]["premise_refs"], ["r1", "r2"])
        q, = self.record["qualifications"]
        self.assertFalse(q["alternatives"]["exhaustive"])
        for opt in q["alternatives"]["options"]:
            self.assertEqual([x["target"] for x in opt["assignments"]], q["targets"])
            self.assertEqual(len({x["value"] for x in opt["assignments"]}), 1)

    def test_reject_incomplete_or_reused_positions(self):
        self.plan[0]["positions"][1] = [3, 1, 2]
        with self.assertRaisesRegex(ValueError, "series"):
            self.apply()

    def test_reject_different_material(self):
        self.record["entries"][1]["items"][0]["native_term_id"] = "atf:i3-gesz"
        with self.assertRaisesRegex(ValueError, "amount or hold"):
            self.apply()

    def test_reject_single_candidate_in_two_way_series(self):
        self.record["qualifications"][1]["alternatives"]["options"].pop()
        with self.assertRaisesRegex(ValueError, "alternatives"):
            self.apply()

    def test_reject_inconsistent_evidence(self):
        self.record["reasoning"][1]["evidence_refs"] = self.record["reasoning"][0]["evidence_refs"]
        with self.assertRaisesRegex(ValueError, "evidence"):
            self.apply()

    def test_reject_branch_with_coupled_targets(self):
        q = self.record["qualifications"][1]
        q["alternatives"]["options"][0]["assignments"][0]["target"] = dict(
            record_id="measure2", field="/adopted")
        with self.assertRaisesRegex(ValueError, "coupled"):
            self.apply()

    def test_reject_premise_dependency(self):
        self.record["reasoning"][0]["premise_refs"] = ["q2"]
        with self.assertRaisesRegex(ValueError, "evidence"):
            self.apply()

    def test_reject_adopted_dimension(self):
        self.record["entries"][0]["measurements"][0]["adopted"]["dimension"] = "mass"
        with self.assertRaisesRegex(ValueError, "amount or hold"):
            self.apply()
