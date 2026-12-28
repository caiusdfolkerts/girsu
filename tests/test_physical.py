from copy import deepcopy
from unittest import TestCase

from maintenance import physical
from maintenance.storage import digest


class PhysicalCoverageTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\r\n@tablet\r\n1. 1(disz) udu\r\n@seal 1\r\n2'. dub-sar\r\n"
        self.plan = [["tablet", 5, "2'. dub-sar", "e"], ["legend", 5, "2'. dub-sar", "e"]]
        self.doc = dict(source_id="P999998", coverage=dict(status="complete", gaps=[]),
                        source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)),
                        parts=[dict(id="tablet", parent_id=None, line_ranges=[dict(start=2, end=5)]),
                               dict(id="legend", parent_id="tablet", line_ranges=[dict(start=4, end=5)])],
                        evidence=[dict(id="e", spans=[dict(line=5, token_start=0, token_end=1)])])
        self.record = dict(document=self.doc)

    def test_closing_line(self):
        before = deepcopy(self.doc["evidence"])
        self.assertIn("line 5", next(physical.errors(self.record, self.raw)))
        edits = physical.repair(self.record, self.plan, self.raw)
        self.assertEqual([x["end"] for x in edits], [6, 6])
        self.assertEqual(list(physical.errors(self.record, self.raw)), [])
        self.assertEqual(self.doc["evidence"], before)
        with self.assertRaises(ValueError):
            physical.repair(self.record, self.plan, self.raw)

    def test_misbound_end(self):
        before = deepcopy(self.record)
        for plan in (self.plan[1:], self.plan * 2, [["tablet", 4, "@seal 1", "e"]],
                     [["tablet", 5, "2'. uru", "e"]], [["tablet", 5, "2'. dub-sar", "other"]]):
            with self.assertRaises(ValueError):
                physical.repair(self.record, plan, self.raw)
            self.assertEqual(self.record, before)

    def test_partial_description(self):
        self.doc["coverage"]["status"] = "partial"
        self.assertEqual(list(physical.errors(self.record, self.raw)), [])
