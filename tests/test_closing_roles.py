from copy import deepcopy
from unittest import TestCase

from maintenance import closing_roles
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ClosingRoleTests(TestCase):
    def setUp(self):
        self.raw = (b"&P116147 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. zi3 sig15\n2. ma2-a si-ga\n3. szu ba-ti\n"
                    b"4. iti mu-szu-du7\n5. mu {d}amar-{d}suen lugal ur-bi2-i3-lum{ki} mu-hul\n")
        b = RecordBuilder("P116147", self.raw, document_type="receipt")
        self.r = r = b.record
        b.add("parts", dict(id="tablet", kind="tablet", parent_id=None,
                            line_ranges=[dict(start=3, end=10)]))
        for n, length in ((5, 2), (6, 2), (8, 2), (9, 5)):
            b.add("evidence", dict(id=f"ev{n}", spans=[dict(line=n, token_start=0, token_end=length)]))
        closing = ["ev8", "ev9"]
        r["document"]["dates"].append(dict(id="date1", kind="calendar", evidence=closing,
                                           month_name="mu-szu-du7",
                                           year_formula="mu {d}amar-{d}suen lugal ur-bi2-i3-lum{ki} mu-hul"))
        for n, role, action in [(1, "document_date", "receipt"), (5, "reference_date", "other")]:
            anchor = ["ev5" if n == 1 else "ev6"]
            r["entries"].append(dict(
                id=f"entry{n}", part_id="tablet", kind="group", evidence=anchor,
                action=dict(id=f"action{n}", type=action, state="source_asserts_completed", evidence=anchor),
                dates=[dict(id=f"link{n}", role=role, ref="date1", evidence=closing)]))
        r["relations"].append(dict(id="rel4", subject_id="entry5", evidence=["ev6"],
                                   scope_refs=["entry1", "entry5"], native_label="ma2-a si-ga"))
        self.index = local_index(r)
        self.plan = closing_roles._plan(r, self.raw)

    def reject(self, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            closing_roles.repair(self.r, self.plan, raw or self.raw)
        self.assertEqual(self.r, old)

    def test_only_documentary_role_changes(self):
        expected = deepcopy(self.r)
        local_index(expected)["link5"]["role"] = "document_date"
        closing_roles.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r, expected)
        self.reject()

    def test_changed_source_or_plan(self):
        self.reject(self.raw.replace(b"ma2-a si-ga", b"ma2-a gar-ra"))
        self.plan[0]["clause"][0][0] = 7
        self.reject()

    def test_disputed_role_or_scope(self):
        for key, field in [("link5", "/role"), ("rel4", "/scope_refs"), ("entry5", "/dates")]:
            self.r["qualifications"][:] = [dict(id="q1", support="ambiguous",
                                                targets=[dict(record_id=key, field=field)])]
            self.reject()

    def test_other_calendar(self):
        self.r["document"]["dates"].append(dict(id="date2", kind="calendar", evidence=["ev6"]))
        self.reject()

    def test_changed_scope_or_peer(self):
        self.index["link1"]["role"] = "reference_date"
        self.reject()
        self.index["link1"]["role"] = "document_date"
        self.index["rel4"]["scope_refs"] = ["entry5"]
        self.reject()

    def test_changed_action_or_incomplete_date(self):
        self.index["action5"]["state"] = "intended"
        self.reject()
        self.index["action5"]["state"] = "source_asserts_completed"
        self.index["link5"]["evidence"] = ["ev9"]
        self.reject()
