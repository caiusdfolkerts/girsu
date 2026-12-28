from copy import deepcopy
from unittest import TestCase

from maintenance import companion_repeats as mod
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CompanionTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999999 = Test\n1. 2(disz) gurusz 5(ban2) sze\n2. ki ba-zi-ta\n"
                    b"1. 2(disz) gurusz 5(ban2) sze\n2. ki ba-zi-ta\n")
        b = RecordBuilder("P999999", self.raw, document_type="account")
        self.r = r = b.record
        for i, part, n in [(1, "tablet", 2), (2, "envelope", 4)]:
            b.add("parts", dict(id=part, kind=part, line_ranges=[dict(start=n, end=n + 2)]))
            ev = b.anchor(n, 0, 4)
            pop = b.item("personnel", [b.anchor(n, 1, 2)])
            grain = b.item("barley", [b.anchor(n, 3, 4)])
            amt = dict(id=f"head{i}", subject_ref=pop["id"], function="amount", evidence=[ev],
                       adopted=dict(components={"count": "2"}, dimension="count", standard_ref=None))
            rate = dict(id=f"rate{i}", subject_ref=grain["id"], function="rate", evidence=[ev],
                        adopted=dict(population_ref=pop["id"],
                                     denominator=dict(components={"count": "1"}, dimension="count", standard_ref=None),
                                     numerator=dict(components={"ban2": "5"}, dimension="capacity", standard_ref=None)))
            name = b.anchor(n + 1, 1, 2)
            r["mentions"].append(dict(id=f"name{i}", part_id=part, kind="person", evidence=[name]))
            p = dict(id=f"link{i}", ref=f"name{i}", role="source", evidence=[name])
            r["entries"].append(dict(id=f"e{i}", kind="detail", evidence=[ev], part_id=part,
                                     items=[pop, grain], measurements=[amt, rate], participants=[p]))
        for rid, kind, prefix in [("base", "repeated_representation", "head"),
                                  ("context", "local_coreference", "name")]:
            ix = local_index(r)
            pair = [prefix + "1", prefix + "2"]
            refs = [ix[key]["evidence"][0] for key in pair]
            b.add("relations", dict(id=rid, type=kind, members=pair, evidence=refs))
            b.qualify([dict(record_id=rid, field="/members")], "well_supported", ["meaning"],
                      "One posting in both accounts.", refs)
        self.group = dict(claims=["q1"], pairs=[["rate1", "rate2", 2, 4, "base"]],
                          context=[], links=[], maps=[], reason="One five-ban2 allowance.")
        self.ix = local_index(r)

    def plan(self):
        return dict(groups=[self.group], pin=mod.binding(self.r, [self.group]))

    def reject(self, plan=None, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            mod.repair(self.r, self.plan() if plan is None else plan, raw or self.raw)
        self.assertEqual(self.r, old)

    def variants(self):
        self.ix["item1"]["native_term_id"] = "atf:gurusz%5D"
        self.ix["item2"]["native_term_id"] = "atf:sze-bi"
        self.group.update(context=["context"], maps=[["item1", "item3"], ["item2", "item4"]])

    def test_exact(self):
        old = deepcopy(self.r)
        changes = mod.repair(self.r, self.plan(), self.raw)
        self.assertEqual(changes[0]["members"], ["rate1", "rate2"])
        for k in ("entries", "document", "mentions"):
            self.assertEqual(self.r[k], old[k])
        for k in ("relations", "qualifications", "reasoning"):
            self.assertEqual(self.r[k][:-1], old[k])
        self.reject()

    def test_source_and_assessment(self):
        self.reject(raw=self.raw + b" ")
        plan = self.plan()
        self.group["reason"] = "Changed."
        self.reject(plan)
        self.ix["q1"]["support"] = "ambiguous"
        self.reject()

    def test_differing_basis_or_rate(self):
        self.group["pairs"][0][-1] = "context"
        self.reject()
        self.group["pairs"][0][-1] = "base"
        rate = self.ix["rate2"]["adopted"]
        rate["numerator"]["components"]["ban2"] = "6"
        self.reject()
        rate["numerator"]["components"]["ban2"] = "5"
        rate["time_basis_ref"] = "other"
        self.reject()
        del rate["time_basis_ref"]
        rate["population_ref"] = self.ix["head1"]["subject_ref"]
        self.reject()

    def test_variant_designations(self):
        self.variants()
        mod.repair(self.r, self.plan(), self.raw)
        rel = self.r["relations"][-1]
        mapping = rel["documentary_correspondence"]
        self.assertEqual(mapping["context_relation_refs"], ["context"])
        self.assertEqual(len(mapping["item_pairs"]), 2)
        self.assertEqual({t["field"] for t in self.r["qualifications"][-1]["targets"]},
                         {"/members", "/documentary_correspondence"})

    def test_missing_mapping_or_unreliable_context(self):
        self.variants()
        self.group["maps"].pop()
        self.reject()
        self.variants()
        self.ix["link2"]["role"] = "recipient"
        self.reject()
        self.ix["link2"]["role"] = "source"
        self.ix["q2"]["support"] = "ambiguous"
        self.reject()
