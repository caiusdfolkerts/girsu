"""A proxy must preserve the uncertainty of the particular attribution."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from enrichment.acquire.reviewed import selected
from enrichment.common import ROOT, write
from enrichment.reconcile import Cautions


class ArmepProxies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wanted = {"P458399", "P254348", "P472746", "P318768"}
        cls.armep = selected(ROOT/"evidence", "specialist_armep", wanted)
        cls.oracc = selected(ROOT/"evidence", "oracc", wanted)
        with TemporaryDirectory() as path:
            write(Path(path)/"oracc.jsonl.gz", cls.oracc.values())
            cls.checks = Cautions.from_sources(Path(path))

    def test_composite_proxy_keeps_the_disputed_seal_assignment(self):
        row = self.armep["P458399"]
        link, = row["relations"]
        key, = row["identifiers"]
        self.assertEqual((link["target"], link["seal_id"]), ("Q004423", "S005689"))
        self.assertEqual(self.checks.association(row), "candidate")
        self.assertEqual(self.checks.identifier(row, key), ("armep", "candidate", "record"))
        self.assertEqual(self.checks.relation(row, link), "candidate")
        self.assertEqual(row["status"], "asserted")
        self.assertEqual(Cautions().association(row), "asserted")
        self.assertEqual(self.checks.association(self.armep["P472746"]), "candidate")
        self.assertEqual(self.checks.identifier(dict(row, source="cdli"),
                         dict(scheme="cdli_composite", value="Q004423"))[1], "asserted")

    def test_no_extension_to_another_key_role_or_project(self):
        row = self.armep["P458399"]
        link, = row["relations"]
        for change in (dict(seal_id="S005690"), dict(seal_id=None), dict(target="Q004424"),
                       dict(kind="listed_exemplar", edition_project="etcsri")):
            self.assertEqual(self.checks.relation(row, dict(link, **change)), "asserted")
        self.assertEqual(self.checks.association(dict(row, source_id="P204236")), "asserted")
        for project in ("epsd2/royal", None):
            other = deepcopy(row)
            other["details"]["composite"]["edition_project"] = project
            self.assertEqual(self.checks.association(other), "asserted")

    def test_mixed_record_does_not_transfer_a_warning_between_roles(self):
        # This P is both the sole manuscript and the composite. Both
        # assignments stand. Simulate a warning about one at a time.
        row = self.armep["P254348"]
        manuscript, composite = row["identifiers"]
        listing, owner = row["relations"]
        self.assertEqual([self.checks.relation(row, r) for r in row["relations"]],
                         ["confirmed", "confirmed"])
        for disputed, other in ((listing, owner), (owner, listing)):
            checks = Cautions()
            checks.register(dict(source_id=row["source_id"], source="oracc",
                                 relations=[dict(disputed, project="etcsri", status="candidate")]))
            self.assertEqual(checks.relation(row, disputed), "candidate")
            self.assertEqual(checks.relation(row, other), "confirmed")
            self.assertEqual(checks.association(row), "confirmed")
            self.assertEqual(checks.identifier(row, manuscript)[1], "confirmed")
            self.assertEqual(checks.identifier(row, composite)[1],
                             "candidate" if disputed is owner else "confirmed")

    def test_disputed_exemplar_does_not_change_a_citation(self):
        link, = self.oracc["P318768"]["relations"]
        row = dict(source="specialist_armep", source_id="P318768", status="confirmed")
        listing = dict(kind="listed_exemplar", target=link["target"], edition_project="etcsri")
        self.assertEqual(self.checks.relation(row, listing), "candidate")
        self.assertEqual(self.checks.relation(row, dict(listing, edition_project=None)), "confirmed")
        ebl = dict(source="ebl", source_id="P318768", status="asserted")
        self.assertEqual(self.checks.identifier(ebl, dict(scheme="etcsri", value="Q004342")),
                         ("etcsri", "asserted", "composite"))

    def test_reviewed_listing_and_unresolved_source_keep_their_own_scope(self):
        checks = Cautions()
        checks.register(dict(source="reviewed", source_id="P114843", issues=[
            dict(kind="royal_exemplar_conflict", project="epsd2/royal", target="Q004291")]))
        row = dict(source="specialist_armep", source_id="P114843", status="asserted")
        proxy = dict(kind="listed_exemplar", target="Q004291", edition_project="epsd2/royal")
        self.assertEqual(checks.relation(row, proxy), "candidate")
        self.assertEqual(checks.relation(row, dict(proxy, edition_project="etcsri")), "asserted")
        checks.register(dict(self.oracc["P458399"], status="unresolved"))
        checks.register(self.oracc["P458399"])
        self.assertEqual(checks.association(self.armep["P458399"]), "unresolved")
