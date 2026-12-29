from copy import deepcopy
from unittest import TestCase

from maintenance import implicit_rates
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ImplicitRateTests(TestCase):
    def fixture(self, basis="child", line=None):
        words = line or {
            "child": "szunigin 2(disz) 1(ban2) dumu",
            "queried_allowance": "1(disz) geme2 3(ban2)?",
            "interval": "2(ban2) u4 3(disz)-sze3",
            "supplied": "[x udu 1(disz) sila3]",
        }[basis]
        self.raw = f"&P999998 = test\n@tablet\n1. {words}\n".encode()
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        ref = editor.anchor(3, 0, len(words.split()))
        self.record = editor.record
        self.step = dict(measure="m", claim="q", option="opt", basis=basis, lines=[[3, words.split()]])
        term = dict(id="term", number=None, unit=None, op="add", evidence=[ref])
        self.measure = dict(id="m", function="rate", adopted=None, evidence=[ref],
                            expression=dict(id="expr", terms=[term], rule="unresolved"))
        self.record["entries"].append(dict(id="entry", kind="detail", items=[dict(id="pop")],
                                           measurements=[self.measure]))
        self.record["reasoning"].append(dict(id="why", evidence_refs=[ref], text="A proposed reading."))
        rate = dict(population_ref="pop", numerator=dict(dimension="capacity", components={"ban2": "1"}),
                    denominator=dict(components={"count": "1"}))
        values = [("m", "/adopted", rate)]
        if basis == "queried_allowance":
            values = [("term", "/number", "3"), ("term", "/unit", "ban2")]
        elif basis == "supplied":
            rate["numerator"]["components"] = {"sila3": "1"}
            values.insert(0, ("term", "/number", "1"))
        elif basis == "interval":
            rate["numerator"]["components"] = {"ban2": "2"}
            rate["denominator"]["components"] = {"u4": "1"}
            rate["time_basis_ref"] = "day"
            self.record["dates"] = [dict(id="day")]
        assignments = [dict(target=dict(record_id=k, field=f), value=v) for k, f, v in values]
        self.option = dict(id="opt", assignments=assignments)
        self.claim = dict(id="q", support="ambiguous", null_reason="unresolved", impact=["meaning"],
                          reasoning_ref="why", targets=[a["target"].copy() for a in assignments],
                          alternatives=dict(exhaustive=False, options=[self.option]))
        self.record["qualifications"].append(self.claim)
        self.pin()

    def pin(self):
        self.step["pin"] = implicit_rates.binding(self.record["document"], local_index(self.record), self.step)

    def apply(self):
        return implicit_rates.repair(self.record, [self.step], self.raw)

    def test_function_and_candidate_move_together(self):
        target = dict(record_id="m", field="/function")
        for basis in ("child", "interval", "supplied", "queried_allowance"):
            with self.subTest(basis=basis):
                self.fixture(basis)
                before = deepcopy(self.claim)
                self.assertEqual(self.apply(), [dict(measure="m", claim="q", option="opt")])
                self.assertIsNone(self.measure["function"])
                self.assertIsNone(self.measure["adopted"])
                self.assertEqual(self.claim["targets"].pop(), target)
                self.assertEqual(self.option["assignments"].pop(), dict(target=target, value="rate"))
                self.assertEqual(self.claim, before)
                with self.assertRaisesRegex(ValueError, "assessed function"):
                    self.apply()

    def test_protect_prior_adoption_and_choices(self):
        self.fixture()
        self.measure["adopted"] = self.option["assignments"][0]["value"]
        with self.assertRaisesRegex(ValueError, "assessed function"):
            self.apply()
        self.fixture()
        self.claim["alternatives"]["options"].append(dict(id="other", assignments=[]))
        with self.assertRaisesRegex(ValueError, "single open proposal"):
            self.apply()
        self.fixture()
        self.record["qualifications"].append(dict(id="prior", targets=[dict(record_id="m", field="/function")]))
        with self.assertRaisesRegex(ValueError, "assessed function"):
            self.apply()

    def test_check_evidence_and_reason(self):
        self.fixture("queried_allowance", "1(disz) geme2 3(ban2)?-ta")
        with self.assertRaisesRegex(ValueError, "distributive evidence"):
            self.apply()
        self.fixture("supplied", "1(disz) udu [1(disz) sila3]")
        with self.assertRaisesRegex(ValueError, "supplied clause"):
            self.apply()
        self.fixture()
        self.record["reasoning"][0]["text"] = "Now accepted."
        with self.assertRaisesRegex(ValueError, "conditional reading"):
            self.apply()
        self.fixture()
        self.option["assignments"][0]["value"]["denominator"]["components"] = {"count": "2"}
        self.pin()
        with self.assertRaisesRegex(ValueError, "changed recap"):
            self.apply()

    def test_no_period_or_proposed_operands_detached(self):
        self.fixture("interval")
        self.option["assignments"][0]["value"]["time_basis_ref"] = "missing"
        with self.assertRaisesRegex(ValueError, "missing period"):
            self.apply()
        self.fixture("queried_allowance")
        self.option["assignments"][1]["value"] = "gur"
        with self.assertRaisesRegex(ValueError, "different allowance"):
            self.apply()
