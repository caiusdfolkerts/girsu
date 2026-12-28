from copy import deepcopy
from unittest import TestCase

from maintenance import panel_parties, profile_parties
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class PanelTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 1(disz) ma-na siki\n2. ad-da na-gada\n3. ad-da na-gada\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        self.steps = []
        for n in (2, 3):
            ev = b.anchor(n + 1, 0, 2)
            who = b.mention("person", [b.anchor(n + 1, 0, 1)], "tablet", "ad-da")
            detail = dict(id=f"d{n}", part_id="tablet", evidence=[b.anchor(2, 0, 3)], kind="detail",
                          participants=[dict(id=f"p{n}", ref=who, evidence=[ev], role="unclassified",
                                             native_label="ad-da na-gada")])
            group = dict(id=f"g{n}", part_id="tablet", evidence=[ev], kind="group",
                         action=dict(id=f"a{n}", type="reference"),
                         participants=[dict(id=f"h{n}", ref=who, evidence=[ev], role="associated_person")])
            self.r["entries"].extend([detail, group])
            cap = dict(id=f"c{n}", subject_id=group["id"], scope_refs=[detail["id"]],
                       type="unclassified", native_label="ad-da na-gada", evidence=[ev])
            self.r["relations"].append(cap)
            q = b.qualify([dict(record_id=cap["id"], field="/scope_refs")], "well_supported",
                          ["meaning"], "Local caption.", [ev])
            self.steps.append(dict(caption=cap["id"], actor=f"h{n}", person=who, scope=q, label=cap["native_label"],
                                   role="associated_person", links=[f"p{n}"], reason="Local account party."))
        self.pin()

    def pin(self):
        i = local_index(self.r)
        for z in self.steps:
            z["pin"] = digest(encode([i[z[k]] for k in ("caption", "actor", "person", "scope")]
                                     + [[i[k] for k in z["links"]]]))

    def test_existing_party_only(self):
        edits = panel_parties.repair(self.r, self.steps, self.raw)
        ix = local_index(self.r)
        for change in edits:
            link = ix[change["links"][0]]
            self.assertEqual(link["role"], "associated_person")
            self.assertNotIn("native_label", link)
            self.assertEqual(ix[change["assessment"]]["targets"], [dict(record_id=link["id"], field="/role")])

    def test_same_name_in_other_panel(self):
        self.steps[-1]["person"] = self.steps[0]["person"]
        self.pin()
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            panel_parties.repair(self.r, self.steps, self.raw)
        self.assertEqual(prior, self.r)

    def test_unsupported_custody(self):
        self.steps[-1]["role"] = "custodian"
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            panel_parties.repair(self.r, self.steps, self.raw)
        self.assertEqual(prior, self.r)


class ProfileTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. 1(asz) 2(ban2) 2(disz) ad-da\n2. sze-bi 2(ban2)\n"
                    b"3. siki-bi 2(disz) ma-na\n4. sze-ba siki ba\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        row, name = b.anchor(2, 0, 4), b.anchor(2, 3, 4)
        refs = [b.anchor(3, 0, 2), b.anchor(4, 0, 3), b.anchor(5, 0, 3)]
        who = b.mention("person", [name], "tablet", "ad-da")
        purpose = dict(id="purpose", category="subsistence", evidence=refs[-1:], entity_refs=[who],
                       native_term="sze-ba siki ba")
        self.r["document"]["purposes"].append(purpose)
        p = dict(id="p", role="unclassified", ref=who, native_label=b.literal([row]), evidence=[row])
        items = [dict(id="person", type_id="personnel", designation=[name]), dict(id="grain", type_id="barley"),
                 dict(id="wool", native_term_id="atf:siki-bi")]
        size = dict(components={"count": "1"}, dimension="count", standard_ref=None)
        measures = [dict(id="n", function="amount", subject_ref="person", adopted=size)]
        for k in ("grain", "wool"):
            measures.append(dict(id=k + "rate", function="rate", subject_ref=k,
                                 adopted=dict(population_ref="person", denominator=size)))
        self.r["entries"].append(dict(id="e", kind="group", part_id="tablet", participants=[p],
                                      action=dict(id="a", type="reference"), items=items, measurements=measures,
                                      purposes=[dict(id="u", ref="purpose", evidence=[row, refs[-1]])]))
        q = b.qualify([dict(record_id=k, field="/type_id") for k in ("grain", "wool")], "well_supported",
                      ["meaning"], "Paired commodities.", refs)
        rates = {k: b.qualify([dict(record_id=k + "rate", field="/adopted")], "well_supported",
                              ["meaning"], "Individual rate.", refs) for k in ("grain", "wool")}
        i = local_index(self.r)
        binding = [i[q], i[i[q]["reasoning_ref"]], [p, i[who], purpose, items, *[m["adopted"] for m in measures]]]
        self.steps = [dict(claim=q, **rates, links=["p"], reason="Individual allowances.", pin=digest(encode(binding)))]

    def test_single_person_basis(self):
        profile_parties.repair(self.r, self.steps, self.raw)
        self.assertEqual(local_index(self.r)["p"]["role"], "beneficiary")
        self.assertEqual(local_index(self.r)["a"]["type"], "reference")

    def test_different_person_or_different_basis(self):
        for k, attr, value in (("purpose", "entity_refs", []), ("woolrate", "function", "amount")):
            trial = deepcopy(self.r)
            local_index(trial)[k][attr] = value
            prior = deepcopy(trial)
            with self.assertRaises(ValueError):
                profile_parties.repair(trial, self.steps, self.raw)
            self.assertEqual(prior, trial)
