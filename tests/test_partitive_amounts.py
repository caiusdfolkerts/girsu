"""Numerical restrictions on a stated account division."""
from copy import deepcopy
from unittest import TestCase

from maintenance import partitive_amounts
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class PartitiveAmountTests(TestCase):
    def setUp(self):
        self.fixture()

    def fixture(self, marker="sza3-bi-ta", value="1"):
        self.raw = (f"&P999998 = Example\n1. 2(barig) sze\n2. {marker}\n"
                    f"3. {value}(barig) sze\n").encode()
        b = RecordBuilder("P999998", self.raw, document_type="account")
        self.r = b.record
        refs = [b.anchor(2, 0, 2), b.anchor(3, 0, 1), b.anchor(4, 0, 2)]
        for n in (2, 4):
            ref = refs[n - 2]
            spec = dict(type_id="barley", designation=[b.anchor(n, 1, 2)],
                        terms=[b.term([b.anchor(n, 0, 1)], "barig")], evidence=[ref],
                        rule="native_vector", dimension="capacity", adopt=True)
            b.quantity_panel("part1", "detail", [ref], [spec])
        rid = b.entry_attribute("entry2", marker, [refs[1]], code="unclassified")
        q = b.qualify([dict(record_id="entry2", field="/kind")], "well_supported",
                      ["meaning"], "The following posting draws on the opening quantity.", refs)
        self.step = dict(line=3, cue=refs[1], token=marker, relations=[rid], paired=False,
                         basis=["measure1"], following=["measure2"], grounds=[q], refs=refs,
                         scope={rid: ["entry1"]}, text="Do not add the part to the opening stock.")

    def plan(self):
        rows = [self.step]
        return dict(rows=rows, pin=digest(encode([self.r, rows])))

    def reject(self, plan=None, source=None):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            partitive_amounts.repair(self.r, plan or self.plan(), source or self.raw)
        self.assertEqual(self.r, before)

    def test_scoped_posting_without_equality_or_recipe(self):
        for value in ("1", "2", "3"):
            self.fixture(value=value)
            before = deepcopy(self.r)
            change, = partitive_amounts.repair(self.r, self.plan(), self.raw)
            self.assertEqual(self.r["entries"], before["entries"])
            self.assertEqual(self.r["relations"], [dict(before["relations"][0], scope_refs=["entry1"])])
            q = local_index(self.r)[change["assessment"]]
            self.assertIn("permitted_use", q["impact"])
            self.assertEqual(q["targets"], [dict(record_id=change["id"], field="/scope_refs"),
                                            dict(record_id="measure1", field="/adopted"),
                                            dict(record_id="measure2", field="/adopted")])
            self.reject()

    def test_existing_link_kept_and_marked_evidence_retained(self):
        self.fixture(marker="sza3-bi-ta#")
        self.r["relations"][0]["scope_refs"] = ["entry1"]
        self.step["scope"] = {}
        original = deepcopy(self.r)
        change, = partitive_amounts.repair(self.r, self.plan(), self.raw)
        self.assertEqual(self.r["relations"], original["relations"])
        q = local_index(self.r)[change["assessment"]]
        self.assertEqual(q["impact"], ["permitted_use"])
        self.assertEqual([a["record_id"] for a in q["targets"]], ["measure1", "measure2"])
        self.assertIn(self.step["cue"], self.r["reasoning"][-1]["evidence_refs"])

    def test_existing_entry_or_value_restriction(self):
        for prefix, field in (("entry", "/measurements"), ("measure", "/adopted")):
            self.fixture()
            self.r["qualifications"][0].update(
                impact=["permitted_use"],
                targets=[dict(record_id=prefix + str(n), field=field) for n in (1, 2)])
            self.reject()

    def test_equal_amounts_without_partition(self):
        self.fixture(marker="zi-ga", value="2")
        self.reject()

    def test_disputed_reading_or_held_value(self):
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject()
        self.fixture()
        local_index(self.r)["measure1"]["adopted"] = None
        self.reject()

    def test_changed_evidence_basis_or_interpretation(self):
        self.reject(source=self.raw + b" ")
        plan = self.plan()
        self.step["text"] = "Changed."
        self.reject(plan)
        self.step["refs"].pop()
        self.reject()

    def test_scope_and_order(self):
        self.step["basis"], self.step["following"] = self.step["following"], self.step["basis"]
        self.reject()
        self.fixture()
        self.r["relations"][0]["scope_refs"] = ["entry2"]
        self.reject()
        self.fixture()
        self.step["scope"]["rel1"] = ["entry2"]
        self.reject()

    def test_different_functions_or_materials(self):
        local_index(self.r)["measure2"]["function"] = "rate"
        self.reject()
        self.fixture()
        local_index(self.r)["item2"]["type_id"] = "flour"
        self.reject()

    def paired_fixture(self):
        self.raw = (b"&P999998 = Example\n1. 2(barig) sze\n2. szunigin 2(barig) sze\n"
                    b"3. sza3-bi-ta\n4. 1(barig) sze\n5. szunigin 3(barig) sze\n")
        b = RecordBuilder("P999998", self.raw, document_type="account")
        self.r = b.record
        refs = []
        grounds = []
        for n in (2, 3, 5, 6):
            pos = int(n in (3, 6))
            ref = b.anchor(n, 0, pos + 2)
            refs.append(ref)
            spec = dict(type_id="barley", designation=[b.anchor(n, pos + 1, pos + 2)],
                        terms=[b.term([b.anchor(n, pos, pos + 1)], "barig")], evidence=[ref],
                        rule="native_vector", dimension="capacity", adopt=True)
            b.quantity_panel("part1", "total" if pos else "detail", [ref], [spec])
            if pos:
                entry = self.r["entries"][-1]
                target = entry["measurements"][0]["id"]
                member = self.r["entries"][-2]["measurements"][0]["id"]
                gid = f"g{n}"
                entry["membership"] = dict(id=gid, state="complete", member_measurement_ids=[member],
                                           target_measurement_ref=target)
                grounds.append(b.qualify([dict(record_id=gid, field="/state"),
                                          dict(record_id=target, field="/adopted"),
                                          dict(record_id=member, field="/adopted")],
                                         "well_supported", ["permitted_use"],
                                         "The total covers the preceding posting.", refs[-2:]))
        cue = b.anchor(4, 0, 1)
        rid = b.entry_attribute("entry2", "sza3-bi-ta", [cue], code="unclassified")
        self.r["relations"][-1]["scope_refs"] = ["entry3"]
        self.step = dict(line=4, cue=cue, token="sza3-bi-ta", relations=[rid], paired=True,
                         basis=["measure1", "measure2"], following=["measure3", "measure4"],
                         grounds=grounds, refs=refs + [cue], scope={},
                         text="Do not combine the two lists as independent supply.")

    def test_paired_lists_keep_even_discrepant_recaps(self):
        self.paired_fixture()
        before = deepcopy(self.r)
        change, = partitive_amounts.repair(self.r, self.plan(), self.raw)
        self.assertEqual(self.r["entries"], before["entries"])
        self.assertEqual(self.r["relations"], before["relations"])
        self.assertEqual(self.r["qualifications"][:-1], before["qualifications"])
        self.assertEqual(change["measurements"], ["measure1", "measure2", "measure3", "measure4"])

    def test_partial_list_or_wrong_transition_rejected(self):
        self.paired_fixture()
        local_index(self.r)["g6"]["state"] = "partial"
        self.reject()
        self.paired_fixture()
        self.r["relations"][0]["scope_refs"] = ["entry4"]
        self.reject()
