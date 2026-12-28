from copy import deepcopy
from unittest import TestCase

from maintenance import partitive_balances as balances, partitive_scopes as scopes
from maintenance.author import RecordBuilder


class PartitiveLinksTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. 3(asz) sze gur\n2. sza3-bi-ta\n"
                    b"3. 1(asz) gur\n4. la2-ia3 1(asz) gur\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        a, marker, item, end = [b.anchor(i, 0, n) for i, n in [(2, 3), (3, 1), (4, 2), (5, 3)]]
        for k, kind, anchor in (("a", "total", a), ("b", "detail", item), ("c", "balance", end)):
            self.r["entries"].append(dict(id=k, kind=kind, part_id="side",
                evidence=[anchor, marker] if k == "b" else [anchor],
                items=[dict(id=k + "item", type_id="barley")],
                measurements=[dict(id=k + "val", evidence=[anchor], function="amount",
                    subject_ref=k + "item", adopted=None if k == "c" else dict(dimension="capacity"),
                    expression=dict(terms=[dict(evidence=[anchor])]))]))
        self.r["reasoning"].append(dict(id="reason", text="Written comparison.", evidence_refs=[a, marker, end]))
        self.r["qualifications"].append(dict(id="basis", reasoning_ref="reason", support="well_supported"))
        self.r["relations"].append(dict(id="old", type="unclassified", native_label="sza3-bi-ta",
            evidence=[marker], subject_id="a", scope_refs=["a", "b", "c"]))
        self.scope = dict(subject="a", relation="new", scope=["a", "b"], refs=[a, marker, item],
            cue=marker, label="sza3-bi-ta", existing=False, shared=True,
            text="The opening introduces this detail.", premises=["basis"])
        self.balance = dict(base="a", balance="c", link="old", refs=[a, marker, item, end],
            grounds=["basis"], cue=3, marker="la2-ia3", lines=[2, 5], material="barley",
            text="The written balance remains held.")

    def replay(self, mod, p):
        p["binding"] = mod.binding(self.r, p)
        return mod.repair(self.r, [p], self.raw)

    def test_held_balance_preserved(self):
        entries = deepcopy(self.r["entries"])
        self.replay(balances, self.balance)
        self.assertEqual(self.r["entries"], entries)
        self.assertEqual(self.r["relations"][-1]["object_id"], "a")
        self.assertEqual(self.r["qualifications"][-1]["targets"][-1]["field"], "/expression")
        with self.assertRaises(ValueError):
            self.replay(balances, self.balance)

    def test_caption_without_balance_endpoint(self):
        self.r["relations"][0]["scope_refs"].pop()
        with self.assertRaises(ValueError):
            self.replay(balances, self.balance)

    def test_wrong_marker(self):
        self.balance["marker"] = "diri"
        with self.assertRaises(ValueError):
            self.replay(balances, self.balance)

    def test_dangling_partitive_only(self):
        self.r["relations"].clear()
        old = deepcopy(self.r["entries"])
        self.replay(scopes, self.scope)
        self.assertEqual(self.r["entries"], old)
        self.assertEqual(self.r["relations"][0]["scope_refs"], ["a", "b"])
        with self.assertRaises(ValueError):
            self.replay(scopes, self.scope)

    def test_no_extension_to_untagged_row(self):
        self.r["relations"].clear()
        self.scope["scope"].append("c")
        self.scope["refs"].append(self.balance["refs"][-1])
        with self.assertRaises(ValueError):
            self.replay(scopes, self.scope)

    def test_no_extension_to_other_surface(self):
        self.r["entries"][2]["part_id"] = "other"
        with self.assertRaises(ValueError):
            self.replay(balances, self.balance)
