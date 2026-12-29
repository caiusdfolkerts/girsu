from copy import deepcopy
from unittest import TestCase

from maintenance import supporting_dates
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class SupportingDateTests(TestCase):
    def setUp(self):
        lines = ["&P132933 = test", "#atf: lang sux", "@tablet", "@obverse",
                 "1. 2(disz) sila3 kasz", "2. 2(disz) gin2 i3", "3. bu3#?-ka ki ba-da-ri2-sze3"]
        lines.extend(["$ blank space"] * 27)
        lines.extend(["@left", "1. u4 2(u) 3(disz)-kam", "# comment", "2. iti ezem-{d}ba-ba6"])
        self.original = ("\n".join(lines) + "\n").encode()
        b = RecordBuilder("P132933", self.original, document_type="expenditure")
        b.coverage("complete")
        b.add("parts", dict(id="tablet", kind="tablet", parent_id=None,
                            line_ranges=[dict(start=3, end=39)]))
        for n in (5, 6, 7, 36, 38):
            b.add("evidence", dict(id=f"ev{n}", spans=[
                dict(line=n, token_start=0, token_end=2 if n == 38 else 3)]))
        self.record = r = b.record
        r["document"]["dates"].append(dict(id="date1", kind="calendar", evidence=["ev36", "ev38"],
                                             day=23, month_name="ezem-{d}ba-ba6"))
        r["entries"].extend([
            dict(id="entry1", kind="detail", part_id="tablet", evidence=["ev5", "ev6", "ev7"],
                 measurements=[dict(id="amount")],
                 participants=[dict(id="benefit", ref="m1", role="beneficiary")],
                 dates=[dict(id="closing", ref="date1", role="document_date", evidence=["ev36", "ev38"])]),
            dict(id="e1", kind="detail", part_id="tablet", evidence=["ev7"],
                 participants=[dict(id="party1", ref="m1", role="associated_person"),
                               dict(id="party2", ref="m2", role="associated_person")])])
        r["relations"].append(dict(id="relation1", type="unclassified", native_label="ki ba-da-ri2-sze3",
                                   subject_id="m1", object_id="m2", evidence=["ev7"]))
        r["qualifications"].append(dict(id="q3", support="well_supported", targets=[
            dict(record_id="relation1", field="/native_label")]))
        self.x = local_index(r)
        self.plan = supporting_dates._plan(r, self.original)

    def reject(self, original=None):
        prior = deepcopy(self.record)
        with self.assertRaises(ValueError):
            supporting_dates.repair(self.record, self.plan, original or self.original)
        self.assertEqual(self.record, prior)

    def test_only_documentary_scope(self):
        prior = deepcopy(self.x["e1"])
        change, = supporting_dates.repair(self.record, self.plan, self.original)
        self.assertEqual(self.x["e1"], dict(prior, dates=[dict(
            id=change["link"], role="document_date", ref="date1", evidence=["ev36", "ev38"])]))
        self.reject()

    def test_prior_time_link(self):
        self.x["e1"]["dates"] = [dict(id="local", ref="date1", role="reference_date", evidence=["ev36"])]
        self.reject()

    def test_new_governing_scope(self):
        self.x["relation1"]["scope_refs"] = ["entry1", "e1"]
        self.reject()

    def test_wrong_beneficiary(self):
        self.x["benefit"]["ref"] = "m2"
        self.reject()

    def test_changed_mission(self):
        self.reject(self.original.replace(b"ba-da-ri2", b"al-la-mu"))

    def test_disputed_relation(self):
        self.x["q3"]["support"] = "ambiguous"
        self.reject()

    def test_changed_calendar_or_role(self):
        self.x["date1"]["kind"] = "duration"
        self.reject()
        self.x["date1"]["kind"] = "calendar"
        self.x["closing"]["role"] = "entry_date"
        self.reject()

    def test_other_part(self):
        self.x["e1"]["part_id"] = "other"
        self.reject()

    def test_changed_rationale(self):
        self.plan[0]["reason"] = "The journey occurred on the closing date."
        self.reject()
