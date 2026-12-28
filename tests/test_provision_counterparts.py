from copy import deepcopy
from unittest import TestCase

from maintenance import provision_counterparts as captions
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ProvisionCounterpartTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n@tablet\n1. 2(disz) udu 1(disz) sila3-ta\n"
                    b"2. [sze]-bi 2(disz) a-tu\n3. 2(disz) udu 1(disz) sila3-ta\n")
        b = self.builder = RecordBuilder("P999998", self.raw)
        self.r = b.record
        a, grain, c = b.anchor(3, 0, 4), b.anchor(4, 0, 3), b.anchor(5, 0, 4)
        self.caption = b.anchor(4, 0, 1)
        self.party = b.mention("person", [b.anchor(4, 2, 3)], "tablet", "a-tu")
        for key, ref, function in (("first", a, "rate"), ("result", grain, "amount"), ("later", c, "rate")):
            links = [] if key == "later" else [b.link(self.party, "associated_person", [grain])]
            amount = dict(id="m_" + key, function=function, evidence=[ref], adopted=None)
            self.r["entries"].append(dict(id=key, kind="detail", part_id="tablet", evidence=[ref],
                                          measurements=[amount], participants=links))
        self.step = dict(host="result", label="[sze]-bi", amount="m_result", scope=["first"],
                         inputs=["m_first"], line=4, lines=[3, 4], claims=[], party=self.party,
                         prior=None, reason="The supplied barley heading closes the first allowance.")

    def plan(self, *steps):
        rows = list(steps or [self.step])
        return dict(rows=rows, pin=captions.binding(self.r, rows))

    def test_scoped_restoration_preserves_unresolved_amount(self):
        before = deepcopy(self.r["entries"])
        plan = self.plan()
        edit, = captions.repair(self.r, plan, self.raw)
        ix = local_index(self.r)
        self.assertEqual(self.r["entries"], before)
        self.assertIsNone(ix["m_result"]["adopted"])
        self.assertEqual(ix[edit["id"]]["scope_refs"], ["first"])
        q = ix[edit["assessment"]]
        self.assertEqual(q["targets"], [dict(record_id=edit["id"], field="/scope_refs")])
        self.assertEqual(q["reading_marks"], [dict(condition="restored", evidence_ref=self.caption)])
        with self.assertRaises(ValueError):
            captions.repair(self.r, plan, self.raw)

    def test_reuse_native_relation(self):
        key = self.builder.entry_attribute("result", "[sze]-bi", [self.caption], "unclassified")
        with self.assertRaises(ValueError):
            captions.repair(self.r, self.plan(), self.raw)
        self.step["prior"] = key
        before = deepcopy(self.r["relations"][0])
        edit, = captions.repair(self.r, self.plan(), self.raw)
        self.assertEqual(edit["id"], key)
        self.assertEqual(self.r["relations"], [dict(before, scope_refs=["first"])])

    def test_no_different_party_line_or_basis(self):
        for extra in (dict(inputs=["m_later"]), dict(scope=["later"], inputs=["m_later"]),
                      dict(lines=[4]), dict(line=3), dict(label="sze-bi"), dict(scope=["result"]),
                      dict(amount="m_first"), dict(scope=["first", "first"])):
            step = dict(self.step, **extra)
            before = deepcopy(self.r)
            with self.assertRaises(ValueError):
                captions.repair(self.r, self.plan(step), self.raw)
            self.assertEqual(self.r, before)

    def test_plan_and_witness_bound(self):
        with self.assertRaises(ValueError):
            captions.repair(self.r, self.plan(self.step, self.step), self.raw)
        with self.assertRaises(ValueError):
            captions.repair(self.r, self.plan(), self.raw + b"\n")
        plan = self.plan()
        plan["rows"][0]["reason"] = "A different claim."
        with self.assertRaises(ValueError):
            captions.repair(self.r, plan, self.raw)

    def test_no_indirect_duplicate(self):
        self.r["relations"].append(dict(id="prior", type="unclassified", subject_id="first",
                                        scope_refs=["first", "result"]))
        with self.assertRaises(ValueError):
            captions.repair(self.r, self.plan(), self.raw)
