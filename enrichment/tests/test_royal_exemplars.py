"""Reproduce the two disputed listings and one variant from local capsules."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from enrichment.acquire.reviewed import royal_exemplars, selected
from enrichment.common import ROOT, write
from enrichment.reconcile import Cautions


class TestRoyalExemplars(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wanted = {"P110824", "P458624", "P114843", "P455505", "P207514", "P478011",
                  "P141866", "P458846", "P110868", "P128584", "P131122", "P455790"}
        cls.samples = {s: selected(ROOT/"evidence", s, wanted) for s in ("cdli", "girsu", "oracc")}

    def replay(self, change=None):
        rows = deepcopy(self.samples)
        if change:
            name, pid, edit = change
            edit(rows[name][pid])
        with TemporaryDirectory() as path:
            for name, group in rows.items():
                write(Path(path)/(name + ".jsonl.gz"), group.values())
            return {r["source_id"]:r for r in royal_exemplars(Path(path))}

    def test_only_the_two_disputed_witnesses_and_their_own_q_resources(self):
        reviews = self.replay()
        self.assertEqual(set(reviews), {"P110824", "P114843", "P207514"})
        issues = reviews["P207514"]["issues"]
        self.assertEqual([i["kind"] for i in issues], ["royal_legend_variant"])
        for reading in ("di?-[ku₅]", "ša₃-tam", "ensi₂", "Q004341", "Q004342"):
            self.assertIn(reading, issues[0]["detail"])
        checks = Cautions()
        for row in reviews.values():
            checks.register(row)
        expected = {("P110824", "epsd2/royal", "Q001799"), ("P114843", "epsd2/royal", "Q004291")}
        for field in ("relations", "resources"):
            affected = set()
            for pid, row in self.samples["oracc"].items():
                for item in row.get(field, ()):
                    status = checks.relation(row, item) if field == "relations" else checks.resource(row, item)
                    if status == "candidate":
                        affected.add((pid, item["project"], item["target"]))
                    else:
                        self.assertEqual(status, "asserted")
            self.assertEqual(affected, expected)
        for row in self.samples["cdli"].values():
            for item in row.get("relations", ()):
                self.assertEqual(checks.relation(row, item), item["status"])
        # A second listing in this same project would be an independent claim.
        row = self.samples["oracc"]["P114843"]
        relation, = row["relations"]
        for field in ({"target":"Q004292"}, {"project":"etcsri"}, {"kind":"composite_id"}):
            self.assertEqual(checks.relation(row, {**relation, **field}), "asserted")

    def test_changed_evidence_requires_a_fresh_review(self):
        pid = "P114843"
        for change in (
                ("girsu", pid, lambda r:r["details"].update(registered_sha256="changed")),
                ("girsu", "P455505", lambda r:r["details"]["atf"].update(numbered_sha256="changed")),
                ("cdli", pid, lambda r:r["relations"][0].update(link_id=7)),
                ("cdli", pid, lambda r:r["relations"].append(dict(r["relations"][0], target="P458846"))),
                ("cdli", "P455505", lambda r:r.update(relations=[])),
                ("oracc", pid, lambda r:r["relations"][0].update(catalogue_timestamp="new")),
                ("oracc", pid, lambda r:r.update(resources=[])),
                ("oracc", "P110824", lambda r:r["relations"][1].update(seal_id="S000001")),
                ("oracc", "P207514", lambda r:r["relations"][1].update(target="Q004341"))):
            with self.subTest(change=change):
                rows = self.replay(change)
                self.assertEqual(len(rows), 2)
                self.assertNotIn(pid if change[1] == "P455505" else change[1], rows)
