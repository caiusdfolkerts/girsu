from copy import deepcopy
from unittest import TestCase

from maintenance import panel_designations
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class PanelDesignationTests(TestCase):
    def fixture(self, mode="double"):
        line = {"single": "1(iku) GAN2 su3", "double": "1(iku) GAN2 bar 2(iku) GAN2 ki",
                "bread": "2(disz) sila3 ninda sza3-iri 5(disz) sila3 ninda kaskal-sze3",
                "pair": "1(iku) GAN2 2(iku) GAN2 su3"}[mode]
        self.raw = f"&P999999 = Test\n1. {line}\n".encode()
        b = self.author = RecordBuilder("P999999", self.raw, document_type="account")
        self.r = r = b.record
        ref = b.anchor(2, 0, len(line.split()))
        bread = mode == "bread"
        self.plan = []
        spots = {"single": [1], "double": [1, 4], "bread": [2, 6], "pair": [1, 3]}[mode]
        old = [b.anchor(2, spots[0], spots[0] + 1)] if mode in ("bread", "double") else None
        for seq, j in enumerate(spots):
            item = b.item("bread" if bread else "land", old)
            if mode == "double":
                status = b.anchor(2, j + 1, j + 2)
                item["attributes"] = dict(status=dict(value=b.native_unit([status]), evidence=[status]))
            term = b.term([b.anchor(2, j - (2 if bread else 1), j)], "sila3" if bread else "iku")
            m = b.quantity(item, [term], [ref], rule="native_vector",
                           dimension="capacity" if bread else "area", adopt=True)
            r["entries"].append(dict(id="e" + str(seq), kind="detail", evidence=[ref],
                                     part_id="tablet", items=[item], measurements=[m]))
            if old and seq == 0:
                first = [item["id"], m["id"]]
                continue
            step = dict(item=item["id"], measure=m["id"], line=2, at=j, wording=line)
            if old:
                step["first"] = first
            else:
                b.qualify([dict(record_id=item["id"], field="/type_id")], "well_supported",
                          ["meaning"], "The GAN2 after iku identifies land.", [ref])
            self.plan.append(step)
        self.pin()

    def pin(self):
        for step in self.plan:
            step["pin"] = panel_designations.binding(self.r, local_index(self.r), step)

    def reject(self):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            panel_designations.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r, prior)

    def test_explicit_and_doubled_heads_only(self):
        for mode in ("single", "double", "bread", "pair"):
            self.fixture(mode)
            prior = deepcopy(self.r)
            edits = panel_designations.repair(self.r, self.plan, self.raw)
            self.assertEqual(len(edits), len(self.plan))
            self.reject()
            ix = local_index(self.r)
            for step in self.plan:
                k = step["item"]
                ev = ix[k]["designation"][0]
                self.assertEqual(ix[ev]["spans"][0]["token_start"], step["at"])
                ix[k].update(local_index(prior)[k])
            self.r["document"]["evidence"] = prior["document"]["evidence"]
            self.assertEqual(self.r, prior)

    def test_skip_detached_or_shared_ownership(self):
        self.fixture("single")
        entry = self.r["entries"][0]
        entry["measurements"].append(dict(entry["measurements"][0], id="m2"))
        self.reject()
        self.fixture("double")
        self.r["entries"][1]["items"][0]["attributes"]["status"]["value"] = "atf:bar"
        self.pin()
        self.reject()

    def test_reject_stale_quantity_or_changed_source(self):
        self.fixture("bread")
        self.r["entries"][1]["measurements"][0]["adopted"]["components"]["sila3"] = "2"
        self.pin()
        self.reject()
        self.fixture()
        self.raw += b"\n"
        self.reject()

    def test_no_partial_pairs(self):
        self.fixture("pair")
        self.plan.pop()
        self.reject()
        self.fixture("pair")
        self.plan[1]["pin"] = "0" * 64
        self.reject()
