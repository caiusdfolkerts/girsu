"""Protect held quantities and distinguish a reviewed list from a numerical sum."""

from copy import deepcopy
from unittest import TestCase

from maintenance import listed_totals
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class ListedTotalTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n"
                    b"1. 1(disz) sila3 sze ur-mes\n"
                    b"2. [x] sila3 ur-dingir-ra\n"
                    b"@reverse\n"
                    b"1. 5(disz) sila3\n"
                    b"2. iti munu4-gu7\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        refs = [b.anchor(2, 0, 4), b.anchor(3, 0, 3), b.anchor(5, 0, 2), b.anchor(6, 0, 2)]
        rows = []
        for j, (n, v) in enumerate(((2, "1"), (3, None), (5, "5")), 1):
            item = dict(id=f"i{j}", type_id="barley", native_term_id="atf:sze")
            term = dict(number=v, evidence=[b.anchor(n, 0, 1)])
            m = dict(id=f"m{j}", subject_ref=item["id"], function="amount",
                     adopted=dict(dimension="capacity", components={"sila3": v}) if v else None,
                     evidence=[refs[j - 1]], expression=dict(terms=[term]))
            self.r["entries"].append(dict(id=f"e{j}", kind="total" if j == 3 else "detail",
                                     measurements=[m], part_id="tablet", items=[item]))
            rows.append([n, 0, "atf:sze"])
        b.qualify([dict(record_id="m2", field="/adopted")], "unresolved", ["permitted_use"],
                  "The number is lost.", [refs[1]], null_reason="unreadable")
        claim = b.qualify([dict(record_id="e3", field="/kind")], "well_supported", ["meaning"],
                          "The separate reverse figure is the recap of these barley rows.", refs)
        self.step = dict(members=["m1", "m2"], target="m3", axis="capacity", refs=refs,
                         mode="named", type="barley", grounds=[claim], context=[6], rows=rows,
                         text="The continuous named list precedes its bare recap. Leave the loss open.")

    def apply(self, steps=None, raw=None, prior=None):
        p = dict(prior=prior or digest(encode(self.r)), steps=steps or [self.step])
        return listed_totals.repair(self.r, p, raw or self.raw)

    def rejected(self, **kw):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply(**kw)
        self.assertEqual(self.r, old)

    def test_complete_scope_with_held_amount(self):
        old = deepcopy(self.r)
        edit, = self.apply()
        i = local_index(self.r)
        z, q, note = map(i.get, edit["added"])
        self.assertEqual(z, i["e3"]["membership"])
        self.assertEqual(z["state"], "complete")
        self.assertEqual(z["member_measurement_ids"], ["m1", "m2"])
        self.assertIsNone(i["m2"]["adopted"])
        self.assertEqual(self.r["qualifications"][:-1], old["qualifications"])
        self.assertEqual(self.r["document"], old["document"])
        self.assertEqual(note["premise_refs"], [i[self.step["grounds"][0]]["reasoning_ref"]])
        self.assertEqual(q["support"], "well_supported")
        self.assertEqual([(t["record_id"], t["field"]) for t in q["targets"]],
                         [(z["id"], "/state"), (z["id"], "/member_measurement_ids"),
                          ("m1", "/adopted"), ("m2", "/expression"), ("m3", "/adopted")])
        self.rejected()

    def test_source_and_overlap_guards(self):
        self.rejected(prior="0" * 64)
        self.rejected(raw=self.raw.replace(b"@reverse", b"@left"))
        self.rejected(steps=[self.step, self.step])
        self.r["relations"].append(dict(id="rep", type="repeated_representation", members=["m2", "m3"]))
        self.rejected()

    def test_order_terms_and_scope(self):
        for change in (dict(mode="goats"), dict(members=["m2", "m1"]), dict(members=["m1", "m1"]),
                       dict(type="bread"), dict(rows=self.step["rows"][::-1]), dict(grounds=[]),
                       dict(context=[]), dict(refs=self.step["refs"][1:]), dict(text=" ")):
            with self.subTest(change=change):
                self.rejected(steps=[dict(self.step, **change)])

    def test_reject_competing_readings_or_material(self):
        for key, path, value in (("i1", "type_id", "bread"), ("e2", "part_id", "seal"),
                                 ("m1", "function", "rate"), ("e3", "kind", "detail"),
                                 (self.step["grounds"][0], "support", "unresolved"),
                                 ("m1", "adopted", dict(dimension="capacity", standard_ref="royal"))):
            obj = local_index(self.r)[key]
            prior = obj[path]
            obj[path] = value
            self.rejected()
            obj[path] = prior
