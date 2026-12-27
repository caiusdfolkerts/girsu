"""Verify that repairing candidate arithmetic preserves held source readings."""

from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if find_spec("jsonschema_rs"):
    from maintenance import option_rules
    from maintenance.accounts import expression_components
    from maintenance.alternatives import _project
    from maintenance.validator.common import local_index


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class OptionRules(unittest.TestCase):
    def setUp(self):
        self.term = dict(id="term", number=None, op="add", unit="barig", evidence=["ev1"])
        self.expression = dict(id="expr", rule="unresolved", terms=[self.term])
        self.measure = dict(id="amount", expression=self.expression, adopted=None)
        self.value = dict(components={"barig": "2"}, dimension="capacity", standard_ref=None)
        targets = [dict(record_id="term", field="/number"), dict(record_id="amount", field="/adopted")]
        self.option = dict(id="reading", assignments=[
            dict(target=targets[0], value="2"), dict(target=targets[1], value=self.value)])
        self.qual = dict(id="q", targets=targets, support="ambiguous", null_reason="unresolved",
                         alternatives=dict(options=[self.option], exhaustive=False), reasoning_ref="why")
        self.record = dict(document=dict(source_version={"sha256": "a" * 64}),
                           qualifications=[self.qual], reasoning=[dict(id="why", text="Proposed two.")],
                           entries=[dict(id="e", measurements=[self.measure])], relations=[])

    def step(self, option="reading", rule="native_vector"):
        data = ["q", option, "amount", rule]
        _, binding = option_rules._check(self.record, local_index(self.record), *data)
        return data + [binding]

    def test_only_the_named_branch_changes(self):
        other = dict(id="other", assignments=[dict(target=self.qual["targets"][0], value="1")])
        self.qual["alternatives"]["options"].append(other)
        old = deepcopy(self.record)
        option_rules.repair(self.record, [self.step()])
        target = dict(record_id="expr", field="/rule")
        self.assertEqual(self.qual["targets"].pop(), target)
        self.assertEqual(self.option["assignments"].pop(), dict(target=target, value="native_vector"))
        self.assertEqual(self.record, old)

    def test_a_count_is_bound_to_the_count_rule(self):
        self.term["unit"] = "count"
        self.value.update(dimension="count", components={"count": "2"})
        with self.assertRaisesRegex(ValueError, "rule"):
            self.step()
        option_rules.repair(self.record, [self.step(rule="entity_count")])
        clone, _ = _project(self.record, self.qual, self.option)
        measure = local_index(clone)["amount"]
        self.assertEqual(measure["expression"]["rule"], "entity_count")
        self.assertEqual(expression_components(measure["expression"]), self.value["components"])
        self.assertIsNone(self.measure["adopted"])
        self.assertEqual(self.expression["rule"], "unresolved")

    def test_missing_operand_or_different_vector_rejected(self):
        self.value["components"]["barig"] = "3"
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            self.step()
        self.value["components"]["barig"] = "2"
        self.expression["terms"].append(dict(id="unknown", op="add", unit=None, number=None))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.step()

    def test_bound_plan_rejects_drift_before_any_edit(self):
        step = self.step()
        self.term["evidence"] = ["ev2"]
        with self.assertRaisesRegex(ValueError, "changed qualification"):
            option_rules.repair(self.record, [step])
        step = self.step()
        with self.assertRaisesRegex(ValueError, "repeated"):
            option_rules.repair(self.record, [step, step])
        self.assertEqual(len(self.option["assignments"]), 2)
        self.assertEqual(len(self.qual["targets"]), 2)
