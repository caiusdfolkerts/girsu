from copy import deepcopy
from unittest import TestCase

from maintenance import scope_companions as scopes
from maintenance.author import RecordBuilder


class ScopeCompanionsTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n"
                    b"1. 2(disz) udu\n2. la2-ia3 mu example\n"
                    b"3. 1(disz) udu\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        a, heading, c = b.anchor(2, 0, 2), b.anchor(3, 0, 3), b.anchor(4, 0, 2)
        self.r["document"]["dates"].append(dict(id="year", kind="calendar",
            year_formula="example", evidence=[heading]))
        self.r["entries"].extend([
            dict(id="stock", kind="total", evidence=[a],
                 dates=[dict(id="date_link", ref="year", role="entry_date", evidence=[heading])]),
            dict(id="other", kind="detail", evidence=[c])])
        self.step = dict(kind="heading", relation="heading", subject="stock",
                         scope=["stock"], date="year", role="entry_date", line=3,
                         stop=1, label="la2-ia3", refs=[a, heading], text="First group only.")
        self.step["binding"] = scopes.binding(self.r, self.step)

    def test_caption_survives_year_edit(self):
        self.r["document"]["dates"][0]["year_formula"] = "mu example"
        old = deepcopy(self.r)
        edit, = scopes.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["entries"], old["entries"])
        self.assertEqual(self.r["document"]["dates"], old["document"]["dates"])
        rel = self.r["relations"][-1]
        self.assertEqual((rel["native_label"], rel["scope_refs"]), ("la2-ia3", ["stock"]))
        self.assertEqual(self.r["qualifications"][-1]["targets"],
                         [dict(record_id=edit["id"], field="/scope_refs")])

    def test_later_group_not_included(self):
        self.step["scope"].append("other")
        self.reject()

    def test_heading_cannot_absorb_year(self):
        self.step.update(label="la2-ia3 mu", stop=2)
        self.reject()

    def test_edited_group_cannot_reuse_plan(self):
        self.r["entries"][0]["kind"] = "balance"
        with self.assertRaises(ValueError):
            scopes.repair(self.r, [self.step], self.raw)

    def reject(self):
        old = deepcopy(self.r)
        self.step["binding"] = scopes.binding(self.r, self.step)
        with self.assertRaises(ValueError):
            scopes.repair(self.r, [self.step], self.raw)
        self.assertEqual(old, self.r)
