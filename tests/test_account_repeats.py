from copy import deepcopy
from unittest import TestCase

from maintenance import account_repeats
from maintenance.storage import digest
from maintenance.validator import local_index


class RepetitionTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 3(disz) udu\n2. szunigin 3(disz) udu\n"
        part = dict(id="tablet", line_ranges=[dict(start=2, end=4)])
        doc = dict(id="doc", source_id="P999998", parts=[part], evidence=[],
                   source_version=dict(sha256=digest(self.raw), bytes=len(self.raw)))
        entries = []
        for n in (1, 2):
            ref = f"ev{n}"
            doc["evidence"].append(dict(id=ref, spans=[dict(line=1 + n, token_start=n - 1, token_end=n)]))
            item = dict(id=f"item{n}", type_id="sheep", native_term_id="atf:udu")
            amount = dict(id=f"m{n}", evidence=[ref], function="amount", subject_ref=item["id"],
                          adopted=dict(dimension="count", components={"count": "3"}, standard_ref=None))
            entries.append(dict(id=f"e{n}", part_id="tablet", items=[item], measurements=[amount]))
        link = dict(id="repeat", type="repeated_representation", members=["e1", "e2"], evidence=["ev1", "ev2"])
        claim = dict(id="q1", support="well_supported", impact=["permitted_use"], reasoning_ref="note",
                     targets=[dict(record_id="repeat", field="/members")])
        self.record = dict(document=doc, entries=entries, relations=[link],
                           qualifications=[claim], reasoning=[dict(id="note")])
        self.step = dict(relation="repeat", pairs=[["m1", "m2"]], claim="q1")

    def errors(self):
        return list(account_repeats.errors(self.record))

    def apply(self, **kw):
        return account_repeats.repair(self.record, [dict(self.step, **kw)], self.raw)

    def test_numeric_scope(self):
        self.assertIn("no numerical scope", self.errors()[0])
        self.apply()
        self.assertEqual(self.errors(), [])
        rel = self.record["relations"][-1]
        self.assertEqual(rel["members"], ["m1", "m2"])
        self.assertEqual(rel["evidence"], ["ev1", "ev2"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_qualified_nonadditivity_does_not_infer_equivalence(self):
        self.apply(pairs=[], restrict=["m1", "m2"])
        self.assertEqual(len(self.record["relations"]), 1)
        self.assertEqual(self.errors(), [])
        self.record["qualifications"][0]["impact"] = ["meaning"]
        self.assertEqual(len(self.errors()), 1)

    def test_numbers_alone_cannot_require_a_group(self):
        self.record["relations"] = []
        self.assertEqual(self.errors(), [])

    def test_one_member_control(self):
        self.record["entries"][1]["membership"] = dict(
            target_measurement_ref="m2", member_measurement_ids=["m1"])
        self.assertEqual(self.errors(), [])

    def test_dependencies(self):
        clean = self.record
        for change in (
            lambda i: i["m2"]["adopted"].update(components={"count": "4"}),
            lambda i: i["item1"].update(type_id="goat"),
            lambda i: i["q1"].update(support="ambiguous"),
            lambda i: i["q1"].update(impact=["meaning"]),
            lambda i: i["tablet"]["line_ranges"][0].update(end=3),
            lambda i: i["e2"]["measurements"].append(dict(i["m2"], id="m3")),
            lambda i: i["repeat"]["members"].reverse(),
        ):
            with self.subTest(line=change.__code__.co_firstlineno):
                self.record = deepcopy(clean)
                change(local_index(self.record))
                before = deepcopy(self.record)
                with self.assertRaises(ValueError):
                    self.apply()
                self.assertEqual(self.record, before)
