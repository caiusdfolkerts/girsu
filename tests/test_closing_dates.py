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


class StatementTests(unittest.TestCase):
    def setUp(self):
        self.text = b"1. lot\n2. zi-ga u4 1(disz)-kam\n3. iti month\n$ blank\n"
        self.plan = [["issue", "d", [2], [2, 3], "The issue closes this dated lot."]]
        self.issue = dict(id="issue", kind="group", part_id="p", evidence=["issue_line"],
                          action=dict(id="a", state="source_asserts_completed", type="issue"))
        self.lot = dict(id="lot", kind="detail", part_id="p", measurements=[dict(id="m")],
                        dates=[dict(ref="d", role="document_date")])
        date = dict(id="d", kind="calendar", evidence=["day", "month"])
        part = dict(id="p", kind="tablet", line_ranges=[dict(start=1, end=5)])
        evidence = [dict(id=name, spans=[dict(line=line)]) for name, line in
                    (("issue_line", 2), ("day", 2), ("month", 3))]
        self.record = dict(document=dict(parts=[part], dates=[date], evidence=evidence),
                           entries=[self.issue, self.lot], qualifications=[])

    def apply(self):
        return closing_dates.statements(self.record, self.plan, self.text)

    def test_action_and_closing_day_share_a_line(self):
        self.apply()
        self.assertEqual(self.issue["dates"], [dict(id="closing_issue", ref="d",
                         role="document_date", evidence=["day", "month"])])
        self.assertEqual(self.issue["action"]["state"], "source_asserts_completed")
        with self.assertRaises(ValueError):
            self.apply()

    def test_a_place_statement_does_not_need_an_invented_action(self):
        del self.issue["action"]
        self.issue["places"] = [dict(id="origin", role="origin")]
        self.apply()
        self.assertNotIn("action", self.issue)

    def test_reject_competing_documentary_scope_or_part(self):
        self.lot["dates"].append(dict(role="document_date", ref="prior"))
        with self.assertRaises(ValueError):
            self.apply()
        self.lot["part_id"] = "other"
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_undated_posting_and_non_documentary_link(self):
        self.lot["dates"][0]["role"] = "reference_date"
        with self.assertRaises(ValueError):
            self.apply()
        self.lot.pop("dates")
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_changed_lines_and_later_posting(self):
        self.text = self.text.replace(b"$ blank", b"4. new clause")
        with self.assertRaises(ValueError):
            self.apply()
        self.plan[0][2] = [1]
        with self.assertRaisesRegex(ValueError, "evidence"):
            self.apply()

    def test_disputed_or_empty_statement_is_unchanged(self):
        self.record["qualifications"] = [dict(support="ambiguous", targets=[dict(record_id="a")])]
        with self.assertRaises(ValueError):
            self.apply()
        self.record["qualifications"] = []
        del self.issue["action"]
        with self.assertRaises(ValueError):
            self.apply()
        self.assertNotIn("dates", self.issue)
