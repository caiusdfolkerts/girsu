"""Checks for crossed editions and composite inventory strings."""
from copy import deepcopy
import unittest

from enrichment.acquire.inventory_review import aggt_associations, combined_marks, observations
from enrichment.common import ROOT, normalize
from enrichment.reconcile import Cautions


class InventoryAssociations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = observations(ROOT / "evidence",
            {"P114942", "P115258", "P114992", "P214731", "P204667", "P524996", "P315592", "P321095"},
            ("girsu", "cdli", "history", "bdtns", "bm", "bm_components", "british",
             "specialist_aggt", "ebl", "ebl_supplement", "ebl_references", "oracc"))
        cls.checks = Cautions()
        cls.reviews = {r["source_id"]:r for r in (*aggt_associations(cls.data), *combined_marks(cls.data))}
        for row in cls.reviews.values():
            cls.checks.register(row)

    def test_last_component_of_istanbul_910(self):
        data = observations(ROOT / "evidence", {"P110780"}, ("cdli", "bdtns"))
        row, = combined_marks(data)
        checks = Cautions()
        checks.register(row)
        values = {s for p,s in checks.bad_inventory if p == "P110780"}
        self.assertIn(normalize("Ist L 00910 + Ist L 23903 + Ist L 28665"), values)
        self.assertIn("ist l 28665", values)
        self.assertNotIn("ist l 23903", values)
        self.assertNotIn("ist l 28865", values)
        data["P110780","bdtns"][0]["status"] = "candidate"
        self.assertFalse(list(combined_marks(data)))

    def test_fragment_and_locator_without_rejecting_primary_edition(self):
        self.assertEqual(set(self.reviews), {"P114942", "P115258", "P204667", "P315592"})
        for pid, fragment, number in (("P114942", "L.7662.A", "479"), ("P115258", "L.8013", "185")):
            self.assertIn((pid, "ebl", fragment), self.checks.disputed)
            for provider in ("ebl", "ebl_references"):
                self.assertEqual(self.checks.association(self.data[pid, provider][0]), "candidate")
            row, = self.data[pid, "cdli"]
            for pub in row["publications"]:
                expected = "candidate" if pub.get("key") == "cdli:154541" else "asserted"
                self.assertEqual(self.checks.locator(row, pub, "asserted"), expected)
            self.assertEqual(self.checks.label_status(pid, "AGGT, " + number, "confirmed"), "candidate")
        # A conflicting inventory with matching text, and the unlettered neighbour.
        self.assertEqual(self.checks.label_status("P114992", "AGGT 239", "asserted"), "asserted")
        self.assertNotIn(("P214731", normalize("L 7662")), self.checks.bad_inventory)

    def test_combined_forms_without_individual_parts(self):
        for pid, mark, reg in (("P204667", "BM 029668+A", "1898,1115.54+a"),
                               ("P315592", "BM 012544+A", "1895,1214.156+a")):
            row, = self.data[pid, "bdtns"]
            self.assertEqual(self.checks.association(row), "confirmed")
            # Builder applies this exact term filter to all fields, including
            # registrations and designations. '+' survives normalization.
            for value in (mark, reg):
                self.assertIn((pid, normalize(value)), self.checks.bad_inventory)
                self.assertNotIn((pid, normalize(value[:-2])), self.checks.bad_inventory)
                self.assertNotIn((pid, normalize(value[:-2] + ".a")), self.checks.bad_inventory)
            oracc, = self.data[pid, "oracc"]
            self.assertEqual(self.checks.inventory(oracc, "museum_no", mark), "candidate")
        self.assertIn("Šulgi.47.10.00", self.reviews["P315592"]["details"]["disputed_case_date"])
        self.assertNotIn("disputed_case_date", self.reviews["P204667"]["details"])

    def test_changed_anchors_stop_the_review(self):
        data = deepcopy(self.data)
        data["P114942", "girsu"][0]["details"]["atf"].clear()
        data["P115258", "ebl"][0]["details"]["L.8013"].clear()
        other, = aggt_associations(data)
        self.assertEqual(other["source_id"], "P115258")
        self.assertNotIn("identifiers", other["details"]["qualifications"])
        data["P204667", "bm"] = [r for r in data["P204667", "bm"] if not r.get("relations")]
        data["P315592", "british"] = []
        self.assertEqual(list(combined_marks(data)), [])
