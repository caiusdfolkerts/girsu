"""Edition extent belongs to a witness. A historical event keeps its epoch."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from enrichment import Catalogue
from enrichment.acquire.concordance import epsd_links
from enrichment.acquire.reviewed import seal_only_editions
from enrichment.acquire.seal_sections import compare_target, observation
from enrichment.common import ROOT, read, write
from enrichment.reconcile import Cautions
from enrichment.relationships import relationships


class TestEditionScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wanted = {"P381162", "P128375", "P123154", "P128382", "P455254", "P114429", "P135584",
                  "P298510", "P480961", "P456437", "P480967", "P458104", "P480963", "P205950",
                  "P203235", "P203482", "P457812", "P206107", "P205896"}
        cls.samples = {}
        for name in ("girsu", "seal_sections", "edition_audit", "cdli", "specialist_seals", "bdtns", "oracc"):
            cls.samples[name] = [row for row in read(ROOT/"evidence"/(name+".jsonl.gz"))
                                 if row["source_id"] in wanted]

    def replay(self, change=None):
        rows = deepcopy(self.samples)
        if change:
            dataset, pid, fn = change
            fn(next(r for r in rows[dataset] if r["source_id"] == pid))
        with TemporaryDirectory() as tmp:
            for name, items in rows.items():
                write(Path(tmp)/(name+".jsonl.gz"), items)
            return {r["source_id"]:r for r in seal_only_editions(Path(tmp))}

    def test_scopes_and_counterexamples(self):
        rows = self.replay()
        project = "epsd2/admin/ur3"
        for p in ("P381162", "P205950", "P203235", "P203482", "P205896", "P480963"):
            self.assertEqual(rows[p]["details"]["seal_only"], [project])
            self.assertNotIn("relations", rows[p])
        for p in ("P123154", "P128375", "P128382"):
            self.assertEqual(set(rows[p]["details"]["seal_only"]), {project, "girsu", "cdli"})
        for p in ("P455254", "P457812", "P206107"):
            self.assertNotIn(p, rows)
        for p, phrase in (("P114429", "no envelope heading"), ("P135584", "8 and 11"),
                          ("P298510", "fragmentary")):
            self.assertNotIn("seal_only", rows[p]["details"])
            self.assertIn(phrase, rows[p]["details"]["edition_coverage"]["note"])
        for p, target in (("P480961", "P456437"), ("P480967", "P458104")):
            issue, = rows[p]["issues"]
            self.assertEqual((issue["kind"], issue["value"], issue["seal"]),
                             ("oracc_seal_legend_conflict", project, target))
            self.assertNotIn("relations", rows[p])

    def test_unchanged_counts_do_not_validate_changed_sources(self):
        for name, p, field in (("edition_audit", "P381162", "member_sha256"),
                               ("bdtns", "P381162", "sha256"), ("bdtns", "P381162", "linked_p_ids"),
                               ("edition_audit", "P114429", "member_sha256"),
                               ("girsu", "P114429", "registered_sha256")):
            rows = self.replay((name, p, lambda r:r["details"].update({field:"other"})))
            self.assertNotIn(p, rows)
        rows = self.replay(("cdli", "P123154",
                            lambda r:r["details"]["inscription"]["profile"].update(sha256="new")))
        self.assertNotIn("cdli", rows["P123154"]["details"]["seal_only"])
        for key in ("cdl_lines", "cdl_words"):
            rows = self.replay(("edition_audit", "P128375", lambda r:r["details"].update({key:99})))
            self.assertEqual(set(rows["P128375"]["details"]["seal_only"]), {"girsu", "cdli"})
        rows = self.replay(("girsu", "P128375", lambda r:r["details"]["atf"].update(numbered_lines=8)))
        self.assertEqual(rows["P128375"]["details"]["seal_only"], ["epsd2/admin/ur3"])

    def test_qualifying_a_conflict_requires_both_event_sides(self):
        for name, pid, fn in (
                ("cdli", "P480967", lambda r:r.update(relations=[])),
                ("cdli", "P458104", lambda r:r.update(relations=[])),
                ("girsu", "P458104", lambda r:r["details"]["atf"].update(numbered_sha256="changed"))):
            result = self.replay((name, pid, fn))["P480967"]
            self.assertNotIn("issues", result)
            self.assertEqual(result["details"]["seal_only"], ["epsd2/admin/ur3"])

    def test_only_the_edition_and_its_direct_link_inherit_scope(self):
        reviewed = self.replay()
        checks = Cautions()
        for r in reviewed.values():
            checks.register(r)
        for pid in ("P381162", "P480961", "P480967", "P480963"):
            oracc = next(r for r in self.samples["oracc"] if r["source_id"] == pid)
            bdtns = next(r for r in self.samples["bdtns"] if r["source_id"] == pid and r["status"] == "confirmed")
            issues = list(epsd_links(bdtns, oracc, checks))
            checks.register(dict(source="concordance", source_id=pid, issues=issues))
            for r in (oracc, bdtns):
                direct = [i for i in r["resources"] if i.get("project") == "epsd2/admin/ur3"
                          or i["url"].endswith("/epsd2/" + pid)]
                self.assertEqual(len(direct), 1)
                status, scope = checks.resource_claim(r, direct[0])
                self.assertEqual(scope, "seal legend only")
                self.assertEqual(status == "candidate", pid in ("P480961", "P480967"))
            for i in bdtns["resources"]:
                if "bdtns.cesga.es" in i["url"]:
                    self.assertNotEqual(checks.resource_claim(bdtns, i)[1], "seal legend only")
            for i in oracc["identifiers"]:
                if i["scheme"] == "oracc":
                    self.assertEqual(checks.identifier(oracc, i)[2] == "seal legend only",
                                     i["value"] == "epsd2/admin/ur3/" + pid)


class TestHistoricalEvent(unittest.TestCase):
    def test_old_reciprocal_does_not_confirm_a_current_impression(self):
        link = dict(target="P457471", status="confirmed", link_id=666040, reciprocal=True)
        for snapshot, source_status, expected in (("base", "asserted", "asserted"),
                                                   ("base", "candidate", "candidate"),
                                                   ("update", "confirmed", "confirmed")):
            row = dict(status=source_status, details=dict(snapshot=snapshot))
            event = observation(row, link, set())
            result = compare_target(event, None, [], set())
            self.assertEqual(result["status"], expected)
            self.assertEqual(result.get("scope") == "historical", snapshot == "base")
        self.assertEqual(observation(row, link, {666040})["status"], "candidate")
        self.assertEqual(link["status"], "confirmed")

    def test_sql_and_catalogue_keep_the_enclosing_scope(self):
        a, b = "P203235", "P458429"
        items = [dict(kind="impression_of", target=b, symbol="S000001", link_id=n, **extra)
                 for n, extra in enumerate(({}, {"scope":"historical"}, {"target_snapshot":"base"},
                                           {"scope":"historical catalogue entries"}))]
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"db.sqlite3"
            db = sqlite3.connect(path)
            db.executescript((ROOT/"schema.sql").read_text())
            db.executemany("INSERT INTO tablet(source_id,partition,atf_state) VALUES (?,'test','no_atf')",
                           [(a,), (b,)])
            db.execute("INSERT INTO evidence VALUES (1,?,'cdli_media','cdli_media','asserted','record',?)",
                       (a, json.dumps(dict(relations=items))))
            db.executemany("INSERT INTO relation VALUES (1,?,'impression_of',?,'candidate')",
                           [(i, b) for i in range(len(items))])
            db.commit()
            db.close()
            with Catalogue(path) as cat:
                for p in (a, b, "S000001"):
                    rows = cat.related(p)
                    self.assertEqual([r["scope"] for r in rows], ["record"] + ["historical"] * 3)
                    self.assertEqual({r["source_scope"] for r in rows}, {"record"})
                    self.assertEqual({r["status"] for r in rows}, {"candidate"})
                for p in (a,b):
                    edges = relationships(dict(source_id=p, relations=cat.related(p)))
                    old = [e for e in edges if e["scope"] == "historical"]
                    self.assertEqual({e["link_id"] for e in old}, {1,2,3})
                    self.assertEqual({e["observations"][0]["scope"] for e in old}, {"record"})
