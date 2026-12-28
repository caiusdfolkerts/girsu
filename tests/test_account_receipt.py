from copy import deepcopy
from unittest import TestCase

from maintenance import account_receipt
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class AccountReceiptTests(TestCase):
    def setUp(self):
        rows = [
            "2(u) ad7 udu", "ma2 du8-<szi>-a ma2 gesz gub-ba", "ma2 udu 2(u) ma2 {d}na-ru2-a",
            "2(u) geszbun2 diri lu2 ma2-la2-de3-ne", "1(u) geszbun2 diri er2-su-a {d}na-ru2-a",
            "@reverse", "szunigin 1(gesz2) 2(u) ad7 udu", "ki ur-{d}ig-alim-ta", "ur-{d}nin-mug",
            "szu ba-ti", "$ blank space", "mu en-unu6-gal {d}inanna ba-a-hun"]
        head = "&P113305 = test\n#atf: lang sux\n@tablet\n@obverse\n"
        self.raw = (head + "".join((f"{i}. " if i not in (6, 11) else "") + row + "\n"
                                     for i, row in enumerate(rows, 1))).encode()
        b = RecordBuilder("P113305", self.raw)
        self.r = r = b.record
        b.coverage("complete")
        for i, k in enumerate([2, 3, 4, 14, 18, None, 23, 5, 6, 7, None, 24]):
            if k is None:
                continue
            b.add("evidence", dict(id=f"ev{k}", spans=[dict(line=i + 5, token_start=0,
                                                           token_end=len(rows[i].split()))]))
        b.add("evidence", dict(id="ev11", spans=[dict(line=7, token_start=2, token_end=3)]))
        for i, number in enumerate(["20", None, "20", "10", "80"], 1):
            m = dict(id=f"measure{i}", function="amount",
                     adopted=None if number is None else dict(components={"count": number}))
            if i == 2:
                term = dict(id="term2", number="20", op="add", unit=None, evidence=["ev11"])
                m["expression"] = dict(id="expr2", rule="unresolved", terms=[term])
            e = dict(id=f"entry{i}", kind="total" if i == 5 else "detail", part_id="tablet",
                     measurements=[m], dates=[dict(ref="date1", role="document_date", evidence=["ev24"])],
                     action=dict(id=f"action{i}", type="reference"))
            r["entries"].append(e)
        e["membership"] = dict(id="membership1", target_measurement_ref="measure5", state="unresolved",
                               member_measurement_ids=None)
        r["entries"][0].update(action=dict(id="action1", type="receipt", state="source_asserts_completed",
                                          evidence=["ev7"]), evidence=["ev2", "ev3", "ev4", "ev5", "ev6", "ev7"],
                               participants=[dict(id="link1", role="source", ref="m1"),
                                             dict(id="link2", role="recipient", ref="m2")])
        for i, phrase in [(4, "No additional lot."), (5, "Receipt of the carcass/provision account.")]:
            r["qualifications"].append(dict(id=f"q{i}", targets=[dict(record_id="d1", field="/coverage")],
                                            support="well_supported", reasoning_ref=f"reason{i}", impact=["meaning"]))
            r["reasoning"].append(dict(id=f"reason{i}", text=phrase))
        self.plan = [account_receipt._plan(r, self.raw)]

    def reject(self, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            account_receipt.repair(self.r, self.plan, raw or self.raw)
        self.assertEqual(self.r, old)

    def test_one_unmeasured_receipt(self):
        old = deepcopy(self.r)
        edit, = account_receipt.repair(self.r, self.plan, self.raw)
        self.reject()
        ix = local_index(self.r)
        new = ix[edit["id"]]
        self.assertEqual(new["action"], old["entries"][0]["action"])
        self.assertEqual(new["participants"], old["entries"][0]["participants"])
        self.assertNotIn("measurements", new)
        self.assertNotIn("action", ix["entry1"])
        self.assertNotIn("participants", ix["entry1"])
        self.assertEqual([x["ref"] for x in new["dates"]], ["date1"])
        self.assertEqual(ix[edit["relation"]]["scope_refs"], [x["id"] for x in old["entries"]])
        self.assertEqual(old["entries"][1:], self.r["entries"][1:5])
        self.assertEqual(old["entries"][0]["measurements"], ix["entry1"]["measurements"])
        fields = {t["record_id"] for t in ix[edit["assessment"]]["targets"]
                  if t["field"] == "/adopted/components"}
        self.assertEqual(fields, {"measure1", "measure3", "measure4", "measure5"})
        note = ix[ix[edit["assessment"]]["reasoning_ref"]]["text"]
        self.assertIn("The twenty on L7 has no secure subject or distribution.", note)

    def test_explicit_boat_coefficient(self):
        ix = local_index(self.r)
        ix["term2"]["number"] = "30"
        with self.assertRaisesRegex(ValueError, "boat-line coefficient"):
            account_receipt._plan(self.r, self.raw)
        ix["term2"]["number"] = "20"
        ix["ev11"]["spans"][0]["line"] = 5
        ix["ev11"]["spans"][0].update(token_start=0, token_end=1)
        with self.assertRaisesRegex(ValueError, "boat-line coefficient"):
            account_receipt._plan(self.r, self.raw)

    def test_changed_source_or_plan(self):
        self.reject(self.raw.replace(b"2(u)", b"3(u)"))
        self.plan[0]["scope"].pop()
        self.reject()

    def test_membership_or_predicate(self):
        ix = local_index(self.r)
        ix["membership1"]["state"] = "partial"
        self.reject()
        ix["membership1"]["state"] = "unresolved"
        ix["action1"]["state"] = "intended"
        self.reject()

    def test_changed_recipient_or_reading(self):
        ix = local_index(self.r)
        ix["link2"]["ref"] = "m3"
        self.reject()
        ix["link2"]["ref"] = "m2"
        ix["reason5"]["text"] = "A receipt only for the first twenty."
        self.reject()
