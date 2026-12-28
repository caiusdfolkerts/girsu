"""Marked account functions and surrounding, unmarked postings."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import recaps
from maintenance.storage import digest, encode


class RecapTests(TestCase):
    def setUp(self):
        self.text = b"&P123456 = Test\n1. szunigin 4(disz) geme2 1(barig)-ta\n"
        source = dict(bytes=len(self.text), sha256=digest(self.text))
        ev = dict(id="ev", spans=[dict(line=2, token_start=1, token_end=2)])
        term = dict(id="t", number="4", evidence=["ev"])
        self.amount = dict(id="a", function="amount", evidence=["ev"], adopted=None,
                           expression=dict(terms=[term]))
        self.entry = dict(id="e", kind="detail", measurements=[self.amount])
        doc = dict(source_id="P123456", source_version=source, evidence=[ev])
        self.record = dict(document=doc, entries=[self.entry])
        self.raw = encode(self.record)
        self.plan = {"P123456": (digest(self.raw), {"e": (2, "subtotal", "Class recap.")})}

    def test_limit_to_the_leading_amount(self):
        self.assertIn("szunigin", next(recaps.errors(self.record, self.text)))
        self.amount["function"] = "rate"
        self.assertFalse(list(recaps.errors(self.record, self.text)))
        self.amount["function"] = "amount"
        for marker in (b"[szunigin]", b"szunigin#", b"u4 szunigin"):
            text = self.text.replace(b"szunigin", marker)
            self.assertFalse(list(recaps.errors(self.record, text)))
        self.record["document"]["evidence"][0]["spans"][0].update(token_start=3, token_end=4)
        self.assertFalse(list(recaps.errors(self.record, self.text)))

    def test_summary_variants_and_worker_days(self):
        for marker in (b"szunigin", b"szunigin2", b"szu-nigin", b"szu-nigin2"):
            text = self.text.replace(b"szunigin", marker)
            for function in ("relative_work", "amount"):
                self.amount["function"] = function
                self.assertIn("detail", next(recaps.errors(self.record, text)))
            self.entry["kind"] = "subtotal"
            self.assertFalse(list(recaps.errors(self.record, text)))
            self.entry["kind"] = "detail"

    def test_no_invented_operands_or_results(self):
        original = deepcopy(self.record)
        with patch.object(recaps, "decisions", return_value=self.plan):
            self.assertFalse(recaps.repair(self.record, b"other", self.text))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                recaps.repair(self.record, self.raw, self.text + b"\n")
            changes = recaps.repair(self.record, self.raw, self.text)
            self.assertEqual(changes[0]["path"], "/entries/0/kind")
            original["entries"][0]["kind"] = "subtotal"
            self.assertEqual(self.record, original)
            self.assertFalse(list(recaps.errors(self.record, self.text)))
            self.assertFalse(recaps.repair(self.record, encode(self.record), self.text))

    def test_wrong_entry_binding(self):
        with patch.object(recaps, "decisions", return_value=self.plan):
            self.entry["id"] = "other"
            with self.assertRaisesRegex(ValueError, "missing summary"):
                recaps.repair(self.record, self.raw, self.text)

    def test_scoped_recap_requires_its_own_amount_and_exact_marker(self):
        plan = [["e", 2, "szunigin", "a", "subtotal", "This class precedes the final total."]]
        for field, value in (("adopted", None), ("function", "rate"), ("id", "other")):
            self.amount.update(adopted={"components": {"count": "4"}}, function="amount", id="a")
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "quantified summary"):
                self.amount[field] = value
                recaps.reclassify(self.record, plan, self.text)
        self.amount["id"] = "a"
        with self.assertRaisesRegex(ValueError, "recap reading"):
            recaps.reclassify(self.record, [["e", 2, "szunigin2", *plan[0][3:]]], self.text)
        before = deepcopy(self.record)
        before["entries"][0]["kind"] = "subtotal"
        recaps.reclassify(self.record, plan, self.text)
        self.assertEqual(self.record, before)


class AssessedPanels(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. 2(disz) udu\n2. 4(disz) udu\n3. szunigin 5(disz) udu\n"
        source = dict(bytes=len(self.text), sha256=digest(self.text))
        doc = dict(source_id="P999998", source_version=source, evidence=[])
        self.record = dict(document=doc, entries=[], qualifications=[], reasoning=[])
        for i, count in enumerate([2, 4, 5], 1):
            anchor = f"a{i}"
            first = int(i == 3)
            doc["evidence"].append(dict(id=anchor, spans=[
                dict(line=i + 1, token_start=first, token_end=first + 1)]))
            value = dict(dimension="count", components=dict(count=str(count)))
            term = dict(number=str(count), evidence=[anchor])
            measure = dict(id=f"m{i}", adopted=value, function="amount", evidence=[anchor],
                           expression=dict(terms=[term]))
            self.record["entries"].append(dict(id=f"e{i}", kind="total" if i == 3 else "detail",
                                               part_id="tablet", measurements=[measure]))
        self.step = dict(target="m3", members=["m1", "m2"], refs=[], premises=[],
                         text="The sole sheep recap follows the two detail entries.")

    def apply(self):
        return recaps.bind_members(self.record, [self.step], self.text)

    def test_single_member_accepted_only_for_assessed_summary(self):
        self.step["members"] = []
        with self.assertRaisesRegex(ValueError, "members"):
            self.apply()
        self.step["members"] = ["m1"]
        host = self.record["entries"][-1]
        host["kind"] = "detail"
        with self.assertRaisesRegex(ValueError, "members"):
            recaps.surveys(self.record, [self.step], self.text)
        host["kind"] = "subtotal"
        self.apply()
        self.assertEqual(host["membership"]["member_measurement_ids"], ["m1"])

    def test_record_a_scope_without_forcing_closure(self):
        before = deepcopy(self.record["entries"])
        edit, = self.apply()
        host = self.record["entries"][-1]
        self.assertEqual(host["membership"]["member_measurement_ids"], ["m1", "m2"])
        self.assertEqual(host["membership"]["id"], edit["membership"])
        q, = self.record["qualifications"]
        self.assertIn("permitted_use", q["impact"])
        self.assertEqual({t["field"] for t in q["targets"]}, {"/state", "/member_measurement_ids"})
        with self.assertRaisesRegex(ValueError, "assigned"):
            self.apply()
        del host["membership"]
        self.assertEqual(self.record["entries"], before)

    def test_exclude_rates_different_axes_and_reordered_members(self):
        m = self.record["entries"][0]["measurements"][0]
        m["function"] = "rate"
        with self.assertRaisesRegex(ValueError, "axes"):
            self.apply()
        m["function"] = "amount"
        m["adopted"]["standard_ref"] = "other"
        with self.assertRaisesRegex(ValueError, "axes"):
            self.apply()
        del m["adopted"]["standard_ref"]
        self.step["members"].reverse()
        with self.assertRaisesRegex(ValueError, "order"):
            self.apply()

    def test_nested_or_cross_part_duplicate(self):
        for members in (["m1", "m1"], ["m1", "m3"]):
            self.step["members"] = members
            with self.assertRaisesRegex(ValueError, "members"):
                self.apply()
        self.step["members"] = ["m1", "m2"]
        self.record["entries"][0]["part_id"] = "envelope"
        with self.assertRaisesRegex(ValueError, "cross-part"):
            self.apply()

    def test_partial_amount_cannot_use_rate_as_known_operand(self):
        members = ["m1", "m2"]
        self.record["entries"][-1]["membership"] = dict(id="panel", target_measurement_ref="m3",
                                                        state="partial", member_measurement_ids=members)
        self.assertFalse(list(recaps.errors(self.record, self.text)))
        self.record["entries"][0]["measurements"][0]["function"] = "rate"
        self.assertIn("rate m1", next(recaps.errors(self.record, self.text)))
        members.remove("m1")
        self.assertFalse(list(recaps.errors(self.record, self.text)))

    def survey(self, end=b"su3", caption=b"sze-bi"):
        text = (b"&P999998 = Example\n1. a-sza3 2(disz) iku\n2. 4(disz) iku\n@column 2\n"
                b"1. 5(disz) iku " + end + b"\n2. " + caption + b" 1(asz) gur\n")
        doc = self.record["document"]
        doc["source_version"] = dict(bytes=len(text), sha256=digest(text))
        for i, line in enumerate((2, 3, 5)):
            first = int(i == 0)
            doc["evidence"][i]["spans"] = [dict(line=line, token_start=first, token_end=first + 1)]
            entry = self.record["entries"][i]
            entry["kind"] = "detail"
            amount, = entry["measurements"]
            amount["adopted"] = dict(dimension="area", components=dict(iku=amount["expression"]["terms"][0]["number"]))
        self.step.update(line=2, target="m1", members=["m2", "m3"], kind="subtotal",
                         text="The two parcels follow the field heading across the column break.")
        return text

    def test_survey_boundaries_preserve_a_nonclosing_heading(self):
        raw = self.survey()
        before = deepcopy(self.record["entries"])
        edit, = recaps.surveys(self.record, [self.step], raw)
        head, *details = self.record["entries"]
        self.assertEqual(edit["prior"], "detail")
        self.assertEqual(head["kind"], "subtotal")
        self.assertEqual(head["membership"]["member_measurement_ids"], ["m2", "m3"])
        self.assertEqual(head["measurements"], before[0]["measurements"])
        self.assertEqual(details, before[1:])

    def test_survey_needs_contiguous_parcels_end_and_grain(self):
        for end, grain, error in [(b"", b"sze-bi", "parcel"), (b"su3", b"udu", "grain")]:
            with self.assertRaisesRegex(ValueError, error):
                recaps.surveys(self.record, [self.step], self.survey(end, grain))
        raw = self.survey()
        self.step["members"].reverse()
        with self.assertRaisesRegex(ValueError, "parcel"):
            recaps.surveys(self.record, [self.step], raw)
