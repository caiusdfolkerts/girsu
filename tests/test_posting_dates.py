from copy import deepcopy
from unittest import TestCase

from maintenance import attachments, posting_dates
from maintenance.author import RecordBuilder
from maintenance.validator import local_index, publication


class PostingDateTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 1(disz) udu\n2. zi-ga\n3. iti sze-sag11-ku5\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        item = b.anchor(2, 0, 2)
        caption = b.anchor(3, 0, 1)
        close = b.anchor(4, 0, 2)
        part = b.add("parts", dict(kind="tablet", line_ranges=[dict(start=2, end=5)]))
        date = b.add("dates", dict(kind="calendar", month_name="sze-sag11-ku5", evidence=[close]))
        self.entry = b.add("entries", dict(kind="detail", part_id=part, evidence=[item]), "entry")
        host = b.add("entries", dict(kind="group", part_id=part, evidence=[caption],
                                    dates=[b.link(date, "document_date", [close])]), "entry")
        b.add("relations", dict(type="unclassified", native_label="zi-ga", evidence=[caption, close],
                                subject_id=host, scope_refs=[self.entry]), "rel")
        self.x = local_index(self.r)
        step, = posting_dates.scopes(self.r, self.raw)
        self.plan = [dict(step, basis="The closing month and zi-ga apply to the scope of this caption.")]

    def test_scoped_date_preserves_a_separate_event_date(self):
        event = dict(id="earlier", ref="date1", role="entry_date", evidence=["ev1"])
        self.x[self.entry]["dates"] = [event]
        change, = posting_dates.repair(self.r, self.plan, self.raw)
        entry_date, documentary = self.x[self.entry]["dates"]
        self.assertEqual(entry_date, event)
        self.assertEqual(documentary, dict(id=change["link"], role="document_date",
                                           ref=self.plan[0]["ref"], evidence=["ev3"]))
        self.assertEqual(self.r["qualifications"][-1]["targets"],
                         [dict(record_id=change["link"], field="/role")])
        self.assertFalse(list(posting_dates.scopes(self.r, self.raw)))

    def test_reject_held_scope_and_explicit_empty_date_list(self):
        for key, path in (("rel1", "/scope_refs"), (self.entry, "/dates"), ("link1", "/role")):
            r = deepcopy(self.r)
            r["qualifications"].append(dict(id="q1", support="unresolved",
                                            targets=[dict(record_id=key, field=path)]))
            with self.assertRaisesRegex(ValueError, "contested documentary scope"):
                posting_dates.repair(r, self.plan, self.raw)
        self.x[self.entry]["dates"] = []
        self.assertFalse(list(posting_dates.scopes(self.r, self.raw)))

    def test_explicit_scope_cannot_widen_or_cross_parts(self):
        for entries in (["entry2"], [self.entry, "entry2"], [self.entry, self.entry], []):
            with self.assertRaisesRegex(ValueError, "contested documentary scope"):
                posting_dates.repair(self.r, [dict(self.plan[0], entries=entries)], self.raw)
        self.x[self.entry]["part_id"] = "part2"
        self.assertFalse(list(posting_dates.scopes(self.r, self.raw)))

    def test_no_transfer_from_an_unrelated_caption(self):
        self.x["rel1"]["evidence"] = ["ev2"]
        self.assertFalse(list(posting_dates.scopes(self.r, self.raw)))


class DuplicateRelationTests(TestCase):
    def setUp(self):
        b = RecordBuilder("P999998", b"&P999998 = Example\n1. zi-ga\n")
        ev = b.anchor(2, 0, 1)
        part = b.add("parts", dict(kind="tablet", parent_id=None, line_ranges=[dict(start=2, end=3)]))
        entry = b.add("entries", dict(kind="group", part_id=part, evidence=[ev]), "entry")
        for key in ("first", "copy"):
            b.add("relations", dict(id=key, type="unclassified", native_label="zi-ga", evidence=[ev],
                                    subject_id=entry, value=dict(code="unclassified", native_term="zi-ga")))
        self.b = b
        self.r = b.record
        self.first, self.duplicate = self.r["relations"]

    def test_publication_detects_exact_unused_copy(self):
        issue = "copy: duplicate native assertion of first"
        self.assertIn(issue, list(publication.errors(self.r, self.b.original)))
        change, = attachments.remove_redundant_relations(self.r, [["copy", "first"]], self.b.original)
        self.assertEqual(change, dict(id="copy", retained="first"))
        self.assertEqual(self.r["relations"], [self.first])
        self.assertNotIn(issue, list(publication.errors(self.r, self.b.original)))

    def test_distinct_anchors_or_scopes_survive(self):
        for diff in (dict(evidence=["ev2"]), dict(scope_refs=["entry1"]), dict(subject_id="entry2")):
            self.r["relations"][1] = dict(self.first, id="copy", **diff)
            self.assertFalse(list(attachments.redundant_relations(self.r)))

    def test_inactive_branch_prevents_removal(self):
        self.r["qualifications"].append(dict(
            targets=[dict(record_id="first", field="/value")],
            alternatives=dict(options=[dict(assignments=[dict(value="copy")])])))
        self.assertFalse(list(attachments.redundant_relations(self.r)))
        with self.assertRaisesRegex(ValueError, "independently used"):
            attachments.remove_redundant_relations(self.r, [["copy", "first"]], self.b.original)
