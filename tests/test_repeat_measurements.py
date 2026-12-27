"""The existing documentary decision determines the numerical pair."""

from copy import deepcopy
import unittest

from maintenance import correspondence
from maintenance.validator.common import local_index


def fixture():
    parts, entries, evidence = [], [], []
    for side, kind, line in (("a", "tablet", 5), ("b", "envelope", 10)):
        parts.append(dict(id=side, kind=kind, line_ranges=[dict(start=line, end=line + 1)]))
        evidence.append(dict(id="ev" + side, spans=[dict(line=line, token_start=0, token_end=1)]))
        item = dict(id="item" + side, type_id="barley", native_term_id="atf:sze")
        amount = dict(id="measure" + side, subject_ref=item["id"], function="amount",
                      adopted=dict(dimension="capacity", components=dict(gur="1"), standard_ref=None),
                      evidence=["ev" + side])
        entries.append(dict(id="entry" + side, part_id=side, items=[item], measurements=[amount]))
    relation = dict(id="rel", type="repeated_representation", members=["entrya", "entryb"],
                    evidence=["eva", "evb"])
    q = dict(id="q", targets=[dict(record_id="rel", field="/members")],
             impact=["meaning", "permitted_use"], support="well_supported", reasoning_ref="note")
    return dict(document=dict(source_id="fixture", parts=parts, evidence=evidence),
                entries=entries, relations=[relation], qualifications=[q],
                reasoning=[dict(id="note", evidence_refs=["eva", "evb"])])


class RepeatMeasurementsTests(unittest.TestCase):
    def setUp(self):
        self.record = fixture()
        self.index = local_index(self.record)
        self.plan = [("measurea", "measureb", "rel", "q")]

    def test_pins_are_unique(self):
        pins = correspondence.decisions()
        self.assertEqual(len(pins), 69)
        self.assertEqual(sum(len(plan) for _, plan in pins.values()), 112)
        for version, plan in pins.values():
            self.assertEqual(len(bytes.fromhex(version)), 32)
            endpoints = [mid for pair in plan for mid in pair[:2]]
            self.assertEqual(len(endpoints), len(set(endpoints)))

    def test_entry_pair_keeps_both_witnesses_and_authority(self):
        prior = deepcopy(self.record)
        changes = correspondence.repair(self.record, self.plan)
        new, = changes
        self.assertEqual(new["members"], ["measurea", "measureb"])
        self.assertEqual(new["authority"], "rel")
        self.assertEqual(new["qualification"], "q")
        self.assertEqual(self.record["document"], prior["document"])
        self.assertEqual(self.record["entries"], prior["entries"])
        self.assertEqual(self.record["relations"][:-1], prior["relations"])
        self.assertEqual(self.record["relations"][-1]["evidence"], ["eva", "evb"])
        self.assertEqual(self.index["q"]["targets"][-1], dict(record_id=new["id"], field="/members"))
        with self.assertRaises(ValueError):
            correspondence.repair(self.record, self.plan)

    def test_direct_assessment_requires_both_endpoints(self):
        self.record["relations"].clear()
        self.index["q"]["targets"] = [dict(record_id="measure" + s, field="/adopted") for s in "ab"]
        result = correspondence.repair(self.record, [("measurea", "measureb", "q", "q")])
        self.assertEqual(result[0]["authority"], "q")

    def test_equal_amounts_in_reversed_named_postings(self):
        record = self.record
        record["relations"].clear()
        record["mentions"] = []
        targets = self.index["q"]["targets"] = []
        for side, entry in zip("abc", (record["entries"][0], record["entries"][1],
                                       deepcopy(record["entries"][1]))):
            if side == "c":
                entry.update(id="entryc")
                entry["measurements"][0].update(id="measurec", subject_ref="itemc")
                entry["items"][0].update(id="itemc")
                record["entries"].append(entry)
            targets.append(dict(record_id="measure" + side, field="/adopted"))
            entry["participants"] = [dict(id="link" + side, ref="m" + side,
                                          role="beneficiary", evidence=entry["measurements"][0]["evidence"])]
            record["mentions"].append(dict(id="m" + side, evidence=entry["participants"][0]["evidence"]))
        for authority in ("q", "linka,linkb", "linkc,linka"):
            with self.assertRaises(ValueError):
                correspondence.repair(record, [("measurea", "measurec", authority, "q")])
        result = correspondence.repair(record, [("measurea", "measurec", "linka,linkc", "q")])
        self.assertEqual(result[0]["members"], ["measurea", "measurec"])

    def test_disputed_operand_and_reversed_parts_rejected(self):
        self.record["qualifications"].append(dict(id="hold", support="ambiguous",
                                                  targets=[dict(record_id="measurea", field="/adopted")]))
        with self.assertRaises(ValueError):
            correspondence.repair(self.record, self.plan)
        self.record["qualifications"].pop()
        with self.assertRaises(ValueError):
            correspondence.repair(self.record, [("measureb", "measurea", "rel", "q")])

    def test_missing_or_unresolved_authority_cannot_create_a_pair(self):
        for mutate in (
            lambda i: i["rel"].update(members=["entrya"]),
            lambda i: i["q"].update(support="ambiguous"),
            lambda i: i["q"].update(impact=["meaning"]),
            lambda i: i["q"].update(targets=[dict(record_id="measurea", field="/adopted")]),
            lambda i: i["measureb"].update(adopted=None),
            lambda i: i["measureb"]["adopted"].update(components=dict(gur="2")),
            lambda i: i["measureb"]["adopted"].update(standard_ref="gur_lugal"),
            lambda i: i["itemb"].update(type_id="flour"),
            lambda i: i["measureb"].update(evidence=["eva"]),
            lambda i: i["entryb"].update(part_id="a"),
            lambda i: i["entryb"]["measurements"].append(dict(i["measureb"], id="other")),
        ):
            with self.subTest(mutation=mutate.__code__.co_firstlineno):
                record = fixture()
                mutate(local_index(record))
                snapshot = deepcopy(record)
                with self.assertRaises(ValueError):
                    correspondence.repair(record, self.plan)
                self.assertEqual(record, snapshot)

    def test_conflict_after_valid_pair_aborts_entire_plan(self):
        snapshot = deepcopy(self.record)
        with self.assertRaises(ValueError):
            correspondence.repair(self.record, self.plan + self.plan)
        self.assertEqual(self.record, snapshot)


if __name__ == "__main__":
    unittest.main()
