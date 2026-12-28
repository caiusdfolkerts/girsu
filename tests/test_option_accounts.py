"""Tests for conditional arithmetic and scope."""

from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if find_spec("jsonschema_rs"):
    from maintenance.validator.common import local_index
    from girsu import Graph
    from maintenance.option_accounts import decisions, errors, repair


def source(sid):
    return Graph().evidence_record(sid)


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class OptionAccounts(unittest.TestCase):
    def test_bad_cache(self):
        record = source("P132255")
        self.assertEqual(list(errors(record)), [])
        local_index(record)["candidate2"]["assignments"][0]["value"]["components"]["gur"] = "8"
        self.assertTrue(any("differs from recipe" in e for e in errors(record)))

    def test_missing_joint_operand(self):
        record = source("P102514")
        self.assertEqual(list(errors(record)), [])
        option = local_index(record)["option1"]
        option["assignments"] = [a for a in option["assignments"]
                                 if a["target"]["record_id"] == "measure78"]
        self.assertTrue(any("lacks inputs" in e for e in errors(record)))

    def test_sibling_option_is_not_an_input(self):
        record = source("P102514")
        option = local_index(record)["option1"]
        # The same two assignments exist, but no option supplies both.
        sibling = dict(id="other_option", assignments=[option["assignments"].pop(0)])
        local_index(record)["q88"]["alternatives"]["options"].append(sibling)
        issues = list(errors(record))
        self.assertEqual(len(issues), 1)
        self.assertIn("q88/option1: measure78", issues[0])

    def test_conditional_recipe_cycle_and_open_output(self):
        record = source("P132255")
        index = local_index(record)
        target = dict(record_id="calc1", field="/input_measurement_ids")
        index["q4"]["targets"].append(target)
        index["candidate2"]["assignments"] = [
            dict(target=target, value=["measure1", "measure3"])]
        self.assertTrue(any("numerical_cycle" in e for e in errors(record)))
        # A proposed calculation without a proposed result may stay held.
        index["candidate2"]["assignments"][0]["value"] = ["measure1", "measure2"]
        self.assertEqual(list(errors(record)), [])
        self.assertIsNone(index["measure3"]["adopted"])

    def test_held_result_does_not_authorize_repeated_addend(self):
        record = source("P132255")
        index = local_index(record)
        targets = [dict(record_id="calc1", field=field)
                   for field in ("/operation", "/input_measurement_ids")]
        index["q4"]["targets"].extend(targets)
        option = index["candidate2"]
        option["assignments"] = [dict(target=targets[0], value="add"),
                                 dict(target=targets[1], value=["measure1", "measure1"])]
        self.assertIsNone(index["measure3"]["adopted"])
        self.assertTrue(any("duplicate additive operand" in issue for issue in errors(record)))

    def test_conditional_operand_checks_existing_membership(self):
        record = source("P102224")
        index = local_index(record)
        target = dict(record_id="measure2", field="/function")
        index["q34"]["targets"].append(target)
        index["option34"]["assignments"] = [dict(target=target, value="rate")]
        self.assertTrue(any("membership_rate_member membership7: measure2" in issue
                            for issue in errors(record)))
        self.assertEqual(index["measure2"]["function"], "amount")

    def test_independent_dimensions(self):
        # One physical interpretation cannot choose another option on the
        # other operand. Neither option proposes an evaluated quotient.
        self.assertEqual(list(errors(source("P108856"))), [])

    def test_conditional_members(self):
        for sid in ("P102224", "P108517", "P145797"):
            with self.subTest(sid=sid):
                record = source(sid)
                index = local_index(record)
                _, steps = decisions()[sid]
                step, = steps
                option = index[step["option"]]
                a, = (a for a in option["assignments"]
                      if a["target"]["field"] == "/member_measurement_ids")
                membership = index[a["target"]["record_id"]]
                self.assertIsNone(membership["member_measurement_ids"])
                # Test the original ordering even after the correction ships.
                self.assertCountEqual(a["value"], step["members"])
                a["value"] = step["members"].copy()
                self.assertTrue(any("member_order" in e for e in errors(record)))
                repair(record, steps, None)
                saved = deepcopy(record)
                self.assertEqual(list(errors(record)), [])
                self.assertEqual(record, saved)
                a["value"] = [membership["target_measurement_ref"]]
                self.assertTrue(any("membership_cycle" in e for e in errors(record)))

    def test_invalid_operands(self):
        record = source("P102224")
        assignments = local_index(record)["option1"]["assignments"]
        fields = {a["target"]["field"]: a for a in assignments}
        fields["/member_measurement_ids"]["value"] = ["measure45"]
        self.assertTrue(any("cannot be a partial amount operand" in e for e in errors(record)))
        fields["/state"]["value"] = "complete"
        fields["/member_measurement_ids"]["value"] = ["measure44"]
        self.assertTrue(any("membership_dimension" in e for e in errors(record)))


if __name__ == "__main__":
    unittest.main()
