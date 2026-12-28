from copy import deepcopy
from unittest import TestCase

from maintenance import restored_materials as supply
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class RestoredMaterialTests(TestCase):
    def setUp(self):
        self.raw = (b"&P205557 = fixture\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 1(disz) szeg9#-[bar sze-bi 1(disz) sila3?]\n"
                    b"2. [x gu4 5(disz) sila3-ta]\n"
                    b"3. 1(u) 3(disz) nig2-ar3#-[ra sze-bi x x]\n"
                    b"4. szunigin 1(asz) sze gur\n")
        b = RecordBuilder("P205557", self.raw)
        self.r = r = b.record
        self.plan = []
        for j, (n, origin, start, end) in enumerate([(5, 5, 1, 5), (6, 7, 2, 6)], 1):
            ref = b.anchor(origin, start + 1, start + 2)
            ev = b.anchor(n, 0, end if n == origin else 4)
            key, mid, ek = f"item{j}", f"measure{j}", f"entry{j}"
            item = dict(id=key, type_id="barley", native_term_id="atf:sze-bi", designation=[ref])
            term = dict(id=f"term{j}", number=None, op="add", unit=None, evidence=[ev])
            rate = dict(id=mid, subject_ref=key, function="rate", adopted=None, evidence=[ev],
                        expression=dict(id=f"expr{j}", rule="native_vector", terms=[term]))
            r["entries"].append(dict(id=ek, items=[item], measurements=[rate], evidence=[ev]))
            self.plan.append(dict(panel=f"panel{j}", rows=[[ek, mid, key, n, "rate", False, ref]],
                                  heads=[[ref, origin, start, start + 1, end]], context=[8],
                                  peers=[], reason="The feed recap supports a supplied barley designation."))
        self.ix = local_index(r)
        self.pin()

    def pin(self):
        pin = supply.binding(self.r, self.plan)
        for step in self.plan:
            step["pin"] = pin

    def reject(self, raw=None):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            supply.repair(self.r, self.plan, raw or self.raw)
        self.assertEqual(self.r, before)

    def test_bracket_starting_inside_earlier_word(self):
        entries = deepcopy(self.r["entries"])
        supply.repair(self.r, self.plan, self.raw)
        self.assertEqual(entries, self.r["entries"])
        first, carried = self.r["qualifications"]
        self.assertEqual(first["targets"], [dict(record_id="item1", field="/type_id")])
        self.assertEqual(carried["targets"], [dict(record_id="item2", field="/type_id"),
                                              dict(record_id="measure2", field="/subject_ref")])
        ix = local_index(self.r)
        for q, n, start, end in [(first, 5, 1, 5), (carried, 7, 2, 6)]:
            mark, = q["reading_marks"]
            self.assertEqual(mark["condition"], "restored")
            self.assertEqual(ix[mark["evidence_ref"]]["spans"],
                             [dict(line=n, token_start=start, token_end=end)])
        self.reject()

    def test_wrong_bracket_on_second_row_rejects_both(self):
        self.plan[1]["heads"][0][2] = 3
        self.pin()
        self.reject()

    def test_changed_material_or_posting(self):
        self.ix["item1"]["type_id"] = "flour"
        self.pin()
        self.reject()
        self.ix["item1"]["type_id"] = "barley"
        self.plan[1]["rows"][0][3] = 7
        self.pin()
        self.reject()

    def test_already_assessed_subject(self):
        self.r["qualifications"].append(dict(id="prior",
            targets=[dict(record_id="measure2", field="/subject_ref")]))
        self.pin()
        self.reject()

    def test_stale_witness_or_truncated_plan(self):
        self.reject(self.raw + b" ")
        self.plan.pop()
        self.reject()

    def test_distinct_goods_within_one_supply(self):
        raw = (b"&P106956 = fixture\n#atf: lang sux\n@tablet\n@obverse\n"
               b"1. 2(disz) sila3 kasz 2(disz) sila3 ninda\n"
               b"2. [2(disz) sila3 kasz 2(disz) sila3 ninda]\n")
        b = RecordBuilder("P106956", raw)
        entry = dict(id="entry", items=[], measurements=[], evidence=[b.anchor(6, 0, 6)])
        b.record["entries"].append(entry)
        step = dict(panel="food", rows=[], heads=[], context=[5], peers=[],
                    reason="The earlier beer and bread pair supports the supplied food names.")
        for n, material, native in [(2, "beer", "atf:kasz"), (5, "bread", "atf:ninda%5D")]:
            ref = b.anchor(6, n, n + 1)
            key, mid = f"item{n}", f"measure{n}"
            entry["items"].append(dict(id=key, type_id=material, native_term_id=native, designation=[ref]))
            term = dict(id=f"term{n}", op="add", unit="sila3", number="2", evidence=[b.anchor(6, n - 2, n)])
            entry["measurements"].append(dict(id=mid, subject_ref=key, function="amount", adopted=None,
                expression=dict(id=f"expr{n}", rule="native_vector", terms=[term]), evidence=entry["evidence"]))
            step["rows"].append(["entry", mid, key, 6, "amount", False, ref])
            step["heads"].append([ref, 6, 0, n, 6])
        step["pin"] = supply.binding(b.record, [step])
        supply.repair(b.record, [step], raw)
        q, = b.record["qualifications"]
        self.assertEqual(len(q["reading_marks"]), 1)
        self.assertEqual([k["record_id"] for k in q["targets"]], ["item2", "item5"])
