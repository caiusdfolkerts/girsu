"""Duration subject corrections on identified local provisions only."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import amendments, durations
from maintenance.storage import canonical, digest, encode


class DurationTests(TestCase):
    def setUp(self):
        self.text = b"&P000001 = Example\n1. 2(disz) id-gur2 i3 u4 2(disz)-kam\n"
        source = dict(sha256=digest(self.text), bytes=len(self.text))
        evidence = [dict(id=key, spans=[dict(line=2, token_start=start, token_end=end)])
                    for key, start, end in (("qty", 0, 1), ("oil", 2, 3), ("phrase", 3, 5),
                                            ("days", 4, 5), ("line", 0, 5))]
        self.plan = [durations.Binding("e", "period", "extra", ("amount",), ("item",),
                                       "date", ("atf:i3",), "atf:u4%202%28disz%29-kam", 2, 3)]
        self.entry = dict(
            id="e", kind="detail", participants=[dict(id="link", role="beneficiary", ref="person")],
            dates=[dict(ref="date", role="duration")],
            items=[dict(id="item", type_id="oil", native_term_id="atf:i3", designation=["oil"]),
                   dict(id="extra", type_id="service", native_term_id=self.plan[0].days,
                        designation=["phrase"])],
            measurements=[
                dict(id="amount", function="amount", subject_ref="item",
                     expression=dict(terms=[dict(evidence=["qty"])]),
                     adopted=dict(dimension=None, components={"atf:id-gur2": "2"})),
                dict(id="period", function="duration", subject_ref="extra", evidence=["line"],
                     expression=dict(terms=[dict(unit="u4", number="2", evidence=["days"])]),
                     adopted=dict(dimension="time", components={"u4": "2"}))])
        self.record = dict(
            document=dict(source_id="P000001", source_version=source, revision=3, evidence=evidence,
                          dates=[dict(id="date", kind="duration", measurement_ref="period")],
                          important_uncertainty=["q"]),
            entries=[self.entry],
            qualifications=[dict(id="q", support="unresolved", impact=["meaning"],
                                 targets=[dict(record_id="amount", field="/adopted/dimension")])])

    def test_pins(self):
        plans = durations.decisions()
        self.assertEqual(len(plans), 25)
        self.assertEqual(sum(len(rows) for _, rows in plans.values()), 64)
        self.assertEqual(sum(p.subject == p.entry
                             for _, rows in plans.values() for p in rows), 9)
        for version, _ in plans.values():
            self.assertRegex(version, r"^[0-9a-f]{64}$")

    def test_replay_preserves_native_amount_period_and_recipient(self):
        raw = encode(self.record)
        plan = {("P000001", digest(raw)): {"durations": (durations.repair, self.plan)}}
        with patch.object(amendments, "plans", return_value=plan):
            result, edits = amendments.successor(raw, self.text)
            self.assertIsNone(amendments.successor(result, self.text))
            self.entry["participants"][0]["ref"] = "someone_else"
            self.assertIsNone(amendments.successor(encode(self.record), self.text))
            self.entry["participants"][0]["ref"] = "person"
        self.assertEqual(edits["durations"], [
            dict(id="period", prior="extra", result="item", amounts=["amount"], evidence="phrase")])
        self.entry["items"].pop()
        self.entry["measurements"][1].update(subject_ref="item", evidence=["line", "phrase"])
        self.record["document"].update(revision=4, supersedes=dict(
            source_id="P000001", bytes=len(raw), sha256=digest(raw), revision=3))
        self.assertEqual(canonical(result), self.record)

    def test_adjacent_journey_posting_is_unchanged(self):
        other = dict(id="road", items=[dict(id="travel", type_id="oil")],
                     measurements=[dict(id="other", subject_ref="travel", function="amount")])
        self.record["entries"].append(deepcopy(other))
        self.entry["measurements"][1]["evidence"] = ["phrase"]
        durations.repair(self.record, self.plan)
        self.assertEqual(self.record["entries"][1], other)
        self.assertEqual(self.entry["measurements"][1]["evidence"], ["phrase"])

    def test_existing_joint_posting_is_the_subject(self):
        plan = [self.plan[0]._replace(amounts=("other", "amount"), provisions=("food", "item"),
                                      commodities=("atf:zi3", "atf:i3"), line=3)]
        for evidence in self.record["document"]["evidence"]:
            evidence["spans"][0]["line"] = 3
        self.record["document"]["evidence"].extend([
            dict(id="flour", spans=[dict(line=2, token_start=1, token_end=2)]),
            dict(id="count", spans=[dict(line=2, token_start=0, token_end=1)])])
        self.entry["items"].insert(0, dict(id="food", type_id="flour", native_term_id="atf:zi3",
                                           designation=["flour"]))
        self.entry["measurements"].insert(0, dict(id="other", subject_ref="food", function="amount",
                                                  expression=dict(terms=[dict(evidence=["count"])])))
        for kind in ("subtotal", "group", "balance"):
            self.entry["kind"] = kind
            with self.assertRaises(ValueError):
                durations.repair(self.record, plan)
        self.entry["kind"] = "detail"
        prior = deepcopy(self.entry)
        edits = durations.repair(self.record, plan)
        self.assertEqual(edits[0]["result"], "e")
        prior["items"].pop()
        prior["kind"] = "group"
        prior["measurements"][-1].update(subject_ref="e", evidence=["line", "phrase"])
        self.assertEqual(self.record["entries"], [prior])

    def test_reject_broader_or_competing_readings(self):
        for mutation in (
            lambda r: r["entries"].append(dict(id="road", dates=[dict(ref="date", role="duration")])),
            lambda r: r["entries"][0]["items"].append(dict(id="bread", type_id="bread")),
            lambda r: r.update(relations=[dict(subject_id="extra")]),
            lambda r: r["entries"][0]["items"][1].update(native_term_id="atf:guru7"),
            lambda r: r["document"]["evidence"][2]["spans"][0].update(line=3),
            lambda r: r["qualifications"][0]["targets"][0].update(record_id="period", field="/function"),
            lambda r: r["qualifications"][0]["targets"][0].update(record_id="item", field="/type_id"),
            lambda r: r["qualifications"][0]["targets"][0].update(field="/subject_ref"),
        ):
            with self.subTest(line=mutation.__code__.co_firstlineno):
                record = deepcopy(self.record)
                mutation(record)
                before = deepcopy(record)
                with self.assertRaises(ValueError):
                    durations.repair(record, self.plan)
                self.assertEqual(record, before)
