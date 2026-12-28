from copy import deepcopy
from unittest import TestCase

from maintenance import rate_endings
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class RateEndingsTests(TestCase):
    def fixture(self, clause="[... GAN2 ...-ta]"):
        self.raw = f"&P999998 = test\n@tablet\n1. 2(iku) {clause}\n".encode()
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        stop = len(clause.split()) + 1
        ref = editor.anchor(3, 0, stop)
        self.step = dict(measure="m", ref=ref, marks=[[3, 1, stop, clause, "restored"]])
        self.measure = dict(id="m", evidence=[ref], function="rate", adopted=None, expression=None)
        self.record = editor.record
        self.record["entries"].append(dict(id="entry", kind="detail", measurements=[self.measure]))

    def run_step(self, **fields):
        return rate_endings.repair(self.record, [dict(self.step, **fields)], self.raw)[0]

    def test_role_can_be_supported_without_an_adopted_value(self):
        self.fixture("1(asz) 2(barig)-[ta]")
        before = deepcopy(self.measure)
        event = self.run_step()
        claim = local_index(self.record)[event["assessment"]]
        self.assertEqual(self.measure, before)
        self.assertEqual(claim["targets"], [dict(record_id="m", field="/function")])
        self.assertEqual(claim["reading_marks"][0]["condition"], "restored")
        self.assertEqual(claim["support"], "well_supported")
        with self.assertRaisesRegex(ValueError, "competing"):
            self.run_step()

    def test_disputed_rate_is_a_candidate(self):
        self.fixture()
        event = self.run_step(hold="The supplied ending allows a rate. No numerator survives.")
        self.assertIsNone(self.measure["function"])
        q = local_index(self.record)[event["assessment"]]
        self.assertFalse(q["alternatives"]["exhaustive"])
        option, = q["alternatives"]["options"]
        self.assertEqual(option["assignments"], [dict(target=q["targets"][0], value="rate")])

    def test_require_the_sign_condition_on_the_ending_itself(self):
        for clause in ("[GAN2] 2(barig)-ta", "ib2-[ta]-zi", "[2(barig)-ta?]"):
            with self.subTest(clause=clause):
                self.fixture(clause)
                with self.assertRaises(ValueError):
                    self.run_step()

    def test_cannot_demote_an_active_rate_or_a_different_function(self):
        self.fixture()
        self.measure["adopted"] = {"numerator": {}, "denominator": {}}
        with self.assertRaisesRegex(ValueError, "retained amount"):
            self.run_step(hold="Missing amount")
        self.measure.update(adopted=None, function="duration")
        with self.assertRaisesRegex(ValueError, "changed rate"):
            self.run_step()
