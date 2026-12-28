from copy import deepcopy
from unittest import TestCase

from maintenance import joint_allocations
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class JointAllocationTests(TestCase):
    def fixture(self):
        self.raw = b"&P999999 = Example\n1. 2(disz) udu\n2. ur-mes u3 ur-a\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        lot, names = b.anchor(2, 0, 2), b.anchor(3, 0, 3)
        first = b.mention("person", [b.anchor(3, 0, 1)], "tablet", "ur-mes")
        second = b.mention("person", [b.anchor(3, 2, 3)], "tablet", "ur-a")
        ps = [b.link(m, "beneficiary", [names]) for m in (first, second)]
        item = b.item("sheep", [b.anchor(2, 1, 2)])
        amount = b.quantity(item, [b.term([b.anchor(2, 0, 1)], None)], [lot],
                            rule="entity_count", dimension="count", adopt=True)
        self.row = dict(id="entry", kind="detail", evidence=[lot, names], part_id="tablet",
                        items=[item], measurements=[amount], participants=ps)
        b.record["entries"].append(self.row)
        self.text = "The two beneficiaries share the single written flock."
        claim = b.qualify([dict(record_id=amount["id"], field="/adopted")],
                          "well_supported", ["permitted_use"], self.text, [lot, names])
        self.r = b.record
        self.step = dict(entry="entry", role="beneficiary", links=[p["id"] for p in ps],
                         claims=[claim], assessment=self.text, conjunction=[3, 1],
                         amounts=[amount["id"]])
        self.pin()

    def pin(self):
        self.step["pin"] = joint_allocations.binding(
            self.r["document"], local_index(self.r), self.step)

    def apply(self):
        return joint_allocations.repair(self.r, [self.step], self.raw)

    def test_only_the_shared_basis(self):
        self.fixture()
        old = deepcopy(self.r)
        edit, = self.apply()
        self.assertEqual(self.row.pop("allocation_basis"), "joint")
        claim = self.r["qualifications"].pop()
        self.assertEqual(claim["id"], edit["qualification"])
        self.assertEqual(claim["targets"], [dict(record_id="entry", field="/allocation_basis")])
        self.assertEqual(claim["reasoning_ref"], self.r["qualifications"][0]["reasoning_ref"])
        self.assertEqual(self.r, old)

    def test_no_overwrites_or_partial_edits(self):
        for basis in (None, "per_member", "joint"):
            self.fixture()
            self.row["allocation_basis"] = basis
            with self.assertRaises(ValueError):
                self.apply()
        self.fixture()
        with self.assertRaises(ValueError):
            joint_allocations.repair(self.r, [self.step, self.step], self.raw)
        self.assertNotIn("allocation_basis", self.row)

    def test_pair_and_link_positions(self):
        self.fixture()
        self.row["participants"][1]["role"] = "source"
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.step["conjunction"] = [3, 0]
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.row["measurements"][0]["function"] = "rate"
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()

    def test_support_is_required(self):
        self.fixture()
        self.r["reasoning"][0]["text"] = "Individual shares only."
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.r["reasoning"][0]["evidence_refs"].pop(0)
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.raw = self.raw.replace(b"u3 ", b"u2 ")
        with self.assertRaises(ValueError):
            self.apply()
