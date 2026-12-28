import unittest

from maintenance import closing_dates


class ClosingDateTests(unittest.TestCase):
    def setUp(self):
        self.date = dict(id="d", kind="calendar", evidence=["month", "year"])
        self.scope = dict(id="posting", part_id="tablet",
                          dates=[dict(ref="d", role="document_date", evidence=["month"])])
        self.entry = dict(id="journey", part_id="tablet", evidence=["clause"],
                          action=dict(id="move", state="intended"))
        evidence = [dict(id=key, spans=[dict(line=k)]) for k, key in
                    enumerate(("clause", "month", "year"), 1)]
        self.record = dict(document=dict(dates=[self.date], evidence=evidence),
                           entries=[self.scope, self.entry], qualifications=[])

    def apply(self):
        return closing_dates.repair(self.record, [["journey", "d", "Common closing lines."]])

    def test_documentary_context_preserves_full_date_and_action(self):
        self.apply()
        self.assertEqual(self.entry["dates"], [
            dict(id="closing_journey", role="document_date", ref="d", evidence=["month", "year"])])
        self.assertEqual(self.entry["action"], dict(id="move", state="intended"))
        self.assertEqual(self.scope["dates"][0]["evidence"], ["month"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_no_transfer_from_another_panel_or_witness(self):
        self.scope["part_id"] = "envelope"
        with self.assertRaises(ValueError):
            self.apply()
        self.scope["part_id"] = "tablet"
        self.record["document"]["evidence"][0]["spans"].append(dict(line=2))
        with self.assertRaises(ValueError):
            self.apply()

    def test_no_existing_or_non_documentary_date(self):
        self.entry["dates"] = [dict(role="due_date", ref="d")]
        with self.assertRaises(ValueError):
            self.apply()
        del self.entry["dates"]
        self.scope["dates"][0]["role"] = "due_date"
        with self.assertRaises(ValueError):
            self.apply()

    def test_protect_qualifications_and_quantity_postings(self):
        for key in ["move", "journey", "d"]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.record["qualifications"] = [dict(support="ambiguous", targets=[dict(record_id=key)])]
                self.apply()
        self.record["qualifications"] = []
        self.entry["measurements"] = [dict(id="amount")]
        with self.assertRaises(ValueError):
            self.apply()

    def test_assessed_measured_posting_needs_its_own_documentary_scope(self):
        self.entry.update(kind="detail", measurements=[dict(id="measure")])
        with self.assertRaises(ValueError):
            self.apply()
        plan = [["journey", "d", "The dated statement also covers this posting."]]
        self.scope["part_id"] = "envelope"
        with self.assertRaisesRegex(ValueError, "same witness"):
            closing_dates.measurements(self.record, plan, None)
        self.scope["part_id"] = "tablet"
        closing_dates.measurements(self.record, plan, None)
        self.assertEqual(self.entry["dates"][0]["role"], "document_date")
        self.assertEqual(self.entry["measurements"], [dict(id="measure")])
