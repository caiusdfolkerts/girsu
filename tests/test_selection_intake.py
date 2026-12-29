"""The review intake preserves the chosen history, including its attribution."""
from unittest import TestCase

from maintenance import review


class SelectionIntakeTests(TestCase):
    def setUp(self):
        self.sid = "P999999"
        self.old = dict(kind="encoding", version_hash="a", edits={"links": ["link1"]})
        self.choice = dict(kind="research", version_hash="b", predecessor="a",
                           author="writer", reason="Keep both occurrences.")
        self.steps = [self.old, self.choice]
        self.required = {self.sid: review.selection_pin(self.sid, self.steps)}

    def source(self, steps):
        return dict(source_id=self.sid, current_version_hash=steps[-1]["version_hash"],
                    ledger=dict(maintenance=dict(steps=steps)))

    def test_exact_choice_remains_required_after_later_changes(self):
        later = dict(kind="research", version_hash="d", predecessor="b")
        for steps in (self.steps, [*self.steps, later]):
            review.check_selections(self.required, [self.source(steps)])
        for steps in ([self.old], [self.choice], self.steps[::-1],
                      [dict(self.old, edits={}), self.choice],
                      [self.old, dict(self.choice, author="other")],
                      [self.old, dict(self.choice, reason="Other reason.")],
                      [self.old, dict(self.choice, version_hash="c"), later]):
            with self.assertRaisesRegex(ValueError, "changed selection"):
                review.check_selections(self.required, [self.source(steps)])

    def test_other_sources_and_detached_ledgers_cannot_supply_a_selection(self):
        row = self.source(self.steps)
        other = dict(row, source_id="P999998")
        review.check_selections(self.required, [other, row])
        for rows in ([], [other], [dict(row, current_version_hash="a")], [dict(row, ledger={})]):
            with self.assertRaisesRegex(ValueError, "selection"):
                review.check_selections(self.required, rows)
