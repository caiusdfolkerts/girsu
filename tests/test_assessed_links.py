from copy import deepcopy
from unittest import TestCase

from maintenance import classifications, repeat_use
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class StatusTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = witness\n1. ur-mes zah3\n2. lu2-dingir-ra ba-usz2\n"
        self.builder = b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.rows = []
        for line, name, term, code in [(2, "ur-mes", "zah3", "absent"),
                                        (3, "lu2-dingir-ra", "ba-usz2", "deceased")]:
            who = b.mention("person", [b.anchor(line, 0, 1)], "p", name)
            refs = [b.anchor(line, 1, 2)]
            key = b.add("relations", dict(type="person_status", subject_id=who, evidence=refs,
                                         value=dict(code="unclassified", native_term=term)))
            self.rows.append([key, who, term, "unclassified", code, refs, line, []])
        self.plan = [self.rows, "Retain the two roster statuses without inferring an event date."]

    def apply(self):
        return classifications.status(self.record, self.plan, self.raw)

    def test_absence_is_not_flight_and_death_is_not_dated(self):
        before = deepcopy(self.record)
        edits = self.apply()
        self.assertEqual([x["result"] for x in edits], ["absent", "deceased"])
        for rel, prior in zip(self.record["relations"], before["relations"], strict=True):
            prior["value"]["code"] = rel["value"]["code"]
            self.assertEqual(rel, prior)
        self.assertEqual(self.record["document"]["dates"], [])
        self.assertEqual(self.record["mentions"], before["mentions"])
        claim, = self.record["qualifications"]
        self.assertEqual(claim["targets"], [dict(record_id=row[0], field="/value/code")
                                            for row in self.rows])
        self.assertEqual(claim["impact"], ["meaning", "evidence_dependence", "permitted_use"])

    def test_disputed_subject_preserved_as_separate_claim(self):
        row = self.rows[1]
        qid = self.builder.qualify([dict(record_id=row[0], field="/subject_id")], "unresolved",
                                   ["meaning"], "The responsible person remains uncertain.", row[5])
        row[-1] = [qid]
        before = deepcopy(self.record["qualifications"][0])
        self.apply()
        self.assertEqual(self.record["qualifications"][0], before)
        self.assertEqual(self.record["document"]["important_uncertainty"], [qid])
        self.assertEqual(self.record["qualifications"][1]["targets"][1],
                         dict(record_id=row[0], field="/value/code"))

    def test_competing_status_and_flight_rejected(self):
        self.rows.pop()
        row = self.rows[0]
        before = deepcopy(self.record)
        for n, value in [(1, "other"), (2, "ba-usz2"), (4, "fled"), (6, 3)]:
            old = row[n]
            row[n] = value
            with self.subTest(field=n), self.assertRaises(ValueError):
                self.apply()
            self.assertEqual(self.record, before)
            row[n] = old
        qid = self.builder.qualify([dict(record_id=row[0], field="/value/code")], "unresolved",
                                   ["meaning"], "The status itself is disputed.", row[5])
        row[-1] = [qid]
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record["relations"][0]["value"]["code"], "unclassified")


class CountedStockTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = witness\n1. 1(disz) ansze 1(disz)\n"
                    b"2. 2(disz) gu4-gesz sag ab2-mah2-sze3\n3. 3(disz) kir11\n"
                    b"4. 4(disz) ansze hi-a\n")
        self.builder = b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.plan = []
        for line, end, result in [(2, 3, "donkey"), (3, 4, "ox"), (4, 2, "lamb"), (5, 3, "donkey")]:
            refs = [b.anchor(line, 1, end)]
            item = b.item("unclassified", refs)
            m = dict(id=f"measure{line}", subject_ref=item["id"], function="amount",
                     adopted=dict(dimension="count", components={"count": str(line - 1)}),
                     evidence=[b.anchor(line, 0, end)])
            b.add("entries", dict(id=f"entry{line}", kind="detail", items=[item], measurements=[m]))
            self.plan.append(["item", item["id"], "unclassified", result, b.literal(refs),
                              "The initial class governs the written count."])
        self.mixed = self.plan.pop()

    def apply(self):
        return classifications.counted_stock(self.record, self.plan, self.raw)

    def test_age_and_substitution_remain_with_native_terms(self):
        expected = deepcopy(self.record)
        for entry, row in zip(expected["entries"], self.plan):
            entry["items"][0]["type_id"] = row[3]
        self.assertEqual(len(self.apply()), 3)
        self.assertEqual(self.record, expected)

    def test_mixed_class_and_incompatible_code_rejected(self):
        before = deepcopy(self.record)
        self.plan = [self.mixed]
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)
        self.plan = [["item", "item1", "unclassified", "ox", "ansze 1(disz)", "Wrong class."]]
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_count_must_be_written_and_class_undisputed(self):
        self.plan = [self.plan[0]]
        m = self.record["entries"][0]["measurements"][0]
        for field, value in [("function", "rate"), ("adopted", None), ("derivation", "derived")]:
            with self.subTest(field=field):
                old = m.get(field)
                m[field] = value
                with self.assertRaises(ValueError):
                    self.apply()
                m[field] = old
        self.builder.qualify([dict(record_id="item1", field="/type_id")], "unresolved",
                             ["meaning"], "Class still open.", m["evidence"])
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record["entries"][0]["items"][0]["type_id"], "unclassified")


class RepeatUseTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = witness\n1. 3(disz) gurusz\n2. 4(disz) gurusz\n"
        self.builder = b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.values = []
        for line in (2, 3):
            item = b.item("personnel", [b.anchor(line, 1, 2)])
            m = dict(id=f"measure{line}", subject_ref=item["id"], function="amount",
                     adopted=dict(dimension="count", components={"count": str(line + 1)}),
                     evidence=[b.anchor(line, 0, 2)])
            b.add("entries", dict(id=f"entry{line}", kind="detail", items=[item], measurements=[m]))
            self.values.append([m["id"], item["id"], m["adopted"], m["evidence"]])
        self.pair = [x[0] for x in self.values]
        self.slot = dict(record_id="repeat", field="/members")
        self.refs = [x[3][0] for x in self.values]
        self.targets = [dict(record_id=k, field="/adopted") for k in self.pair]
        b.add("relations", dict(id="repeat", type="repeated_representation", members=self.pair,
                               evidence=self.refs))
        self.qid = b.qualify([self.slot], "unresolved", ["meaning", "permitted_use"],
                             "The two counts may describe one group.", self.refs)
        self.step = dict(q=self.qid, relation="repeat", values=deepcopy(self.values), extra=[],
                         text="Do not combine the counts or select one as a corrected total.")
        self.bind()

    def bind(self):
        i = local_index(self.record)
        q = i[self.qid]
        basis = [self.record["document"]["source_id"]]
        if "relation" in self.step:
            basis.append(i["repeat"])
        self.step["assessment"] = digest(encode([*basis, q, i[q["reasoning_ref"]]]))

    def apply(self):
        return repeat_use.repair(self.record, [self.step], self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_guard_does_not_decide_correspondence_or_amount(self):
        before = deepcopy(self.record)
        edit, = self.apply()
        self.assertEqual(edit["targets"], self.targets)
        self.assertEqual(self.record["qualifications"][0], before["qualifications"][0])
        self.assertEqual(self.record["document"]["important_uncertainty"], [self.qid])
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(self.record["relations"], before["relations"])
        claim = self.record["qualifications"][1]
        self.assertEqual(claim["support"], "well_supported")
        self.assertEqual(claim["impact"], ["permitted_use"])
        self.assertEqual(claim["targets"], self.targets)
        self.rejected()

    def test_nonexhaustive_candidate_stays_open(self):
        self.record["relations"][0]["members"] = None
        q = self.record["qualifications"][0]
        q.update(support="ambiguous", alternatives=dict(exhaustive=False, options=[
            dict(assignments=[dict(target=self.slot, value=self.pair)])]))
        self.bind()
        q["alternatives"]["exhaustive"] = True
        self.bind()
        self.rejected()
        q["alternatives"]["exhaustive"] = False
        self.bind()
        before = deepcopy(q)
        self.apply()
        self.assertEqual(q, before)
        self.assertIsNone(self.record["relations"][0]["members"])

    def test_changed_basis_operand_or_evidence_rejected(self):
        q = self.record["qualifications"][0]
        q["impact"].append("evidence_dependence")
        self.rejected()
        self.bind()
        m = self.record["entries"][1]["measurements"][0]
        before = deepcopy(m)
        for change in (dict(adopted=None), dict(adopted={"components": {"count": "5"}}),
                       dict(subject_ref="item1"), dict(evidence=self.refs)):
            m.update(change)
            self.rejected()
            m.update(before)
        self.step["values"] = list(reversed(self.values))
        self.rejected()
        self.step["values"] = self.values
        self.raw += b"3. extra\n"
        self.rejected()

    def test_positive_scope_extension_keeps_basis_and_written_amounts(self):
        q = self.record["qualifications"][0]
        q.update(support="well_supported", impact=["meaning"], targets=[self.targets[0]])
        self.builder.refresh()
        self.step = dict(q=self.qid, prior_impact=["meaning"], prior_targets=[self.targets[0]],
                         add_use=True, add_targets=[self.targets[1]], values=deepcopy(self.values))
        self.bind()
        before = deepcopy(self.record)
        self.step["add_targets"] = [self.targets[0]]
        self.rejected()
        self.step["add_targets"] = [self.targets[1]]
        self.apply()
        self.assertEqual(q["impact"], ["meaning", "permitted_use"])
        self.assertEqual(q["targets"], self.targets)
        self.assertEqual(self.record["reasoning"], before["reasoning"])
        self.assertEqual(self.record["entries"], before["entries"])
        self.rejected()
