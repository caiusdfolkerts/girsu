"""Replacements and reciprocally numbered records preserve their separate identities."""
from copy import deepcopy
from unittest import TestCase

from enrichment.acquire import attributions
from enrichment.common import ROOT
from enrichment.reconcile import Cautions


class PairTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = attributions.witnesses(ROOT / "evidence")

    def test_only_the_two_displaced_bdtns_fields_are_identified(self):
        rows = list(attributions.messengers(self.data))
        checks = Cautions()
        self.assertEqual(len(rows), 2)
        expected = {"P295828": ("072990", "P295838", "0000 - 08 - 27", "40×27×15"),
                    "P295838": ("072979", "P295828", "0000 - 07 - 00", "50×28×18")}
        for r in rows:
            checks.register(r)
            pid = r["source_id"]
            issue, = r["issues"]
            self.assertEqual((issue["kind"], issue["source"]), ("crossed_messenger_metadata", "bdtns"))
            self.assertEqual(tuple(issue[k] for k in ("bdtns", "other", "date", "dimensions")), expected[pid])
            self.assertNotIn("qualifications", r["details"])
            b = attributions.bdtns(self.data, pid, issue["bdtns"])
            self.assertEqual(checks.association(b), "asserted")
            self.assertEqual(checks.identifier(b, b["identifiers"][0])[1], "asserted")
            self.assertEqual(checks.locator(b, b["publications"][0], "asserted"), "asserted")

    def test_both_sides_must_still_agree(self):
        for name in ("girsu", "yale", "yale_publications", "relations_ast_bdtns", "date",
                     "dimensions", "sha256", "reference", "linked_p_ids"):
            with self.subTest(name=name):
                data = deepcopy(self.data)
                b = attributions.bdtns(data, "P295838", "072979")
                if name in ("date", "sha256", "linked_p_ids"):
                    b["details"][name] = "changed"
                elif name == "dimensions":
                    b["object"][name] = "40×27×15"
                elif name == "reference":
                    b["publications"][0][name] = "no. 532"
                else:
                    data["P295838",name] = []
                rows = list(attributions.messengers(data))
                self.assertEqual([r["issues"][0]["kind"] for r in rows], ["review_evidence_changed"] * 2)

    def test_itt_replacement_is_specific_to_the_older_citations(self):
        checks = Cautions()
        note, = attributions.parrot(self.data)
        checks.register(note)
        for pid, status in (("P110631", "candidate"), ("P110661", "confirmed")):
            row, = self.data[pid,"yale_parrot_history"]
            self.assertEqual(checks.association(row), status)
            self.assertEqual([checks.locator(row, p, "confirmed") for p in row["publications"]], [status] * 3)
        b = attributions.bdtns(self.data, "P110631", "001887")
        self.assertEqual(checks.association(b), "confirmed")
        modern = next(p for p in b["publications"] if p["designation"] == "TCTI 1 00761")
        self.assertEqual(checks.locator(b, modern, "confirmed"), "confirmed")

    def test_guard_against_a_revised_concordance_or_an_added_citation(self):
        for pid, name in (("P110631", "bdtns_remarks"), ("P110661", "istanbul_reviews"),
                          ("P110631", "yale_parrot_history"), ("P110661", "girsu")):
            with self.subTest(name=name):
                data = deepcopy(self.data)
                if name == "yale_parrot_history":
                    data[pid,name][0]["publications"].append(dict(key="other"))
                else:
                    data[pid,name] = []
                row, = attributions.parrot(data)
                self.assertEqual(row["issues"][0]["kind"], "review_evidence_changed")
                self.assertNotIn("qualifications", row["details"])
