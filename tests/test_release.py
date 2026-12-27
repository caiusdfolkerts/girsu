from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from girsu import GRAPH_DATASETS, SOURCE_DATASETS
from maintenance import consistency, inspections, links, release, storage


class CorpusTests(unittest.TestCase):
    def test_population_crosscheck(self):
        tables = {name: 2 for name in GRAPH_DATASETS | SOURCE_DATASETS}
        fixture = dict(
            tables=tables, graphs={name: 2 for name in GRAPH_DATASETS}, defaults=2,
            registry=dict(current=1, **{name: 2 for name in SOURCE_DATASETS}, catalogue_only=2),
            pointers=dict(connected=dict(records=2)), policy=dict(current=dict(records=1)),
            population=dict(current=1), reviews=dict(fresh_decisions=2),
            mechanical=dict(reports=dict(records=2, history=2)))
        release.reconcile(fixture)
        for name in tables:
            tables[name] = 3
            with self.subTest(name=name), self.assertRaises(ValueError):
                release.reconcile(fixture)
            tables[name] = 2

    def test_refuse_build_in_place(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            for path in (base, base / "stage", base.parent):
                with self.assertRaisesRegex(ValueError, "separate directory"):
                    release.rebuild(base, path)

    def test_correction_import_rejects_misbound_versions(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "versions").mkdir()
            (directory / "versions/incorrect.json").write_bytes(storage.encode(dict(
                document=dict(source_id="P1", source_version=dict(sha256="h")))))
            with self.assertRaisesRegex(ValueError, "version file"):
                release.apply_changes(Mock(), directory)

    def test_missing_and_excluded_sources(self):
        bad = dict(registered=19208, current=18740, without_current=468,
                   now_current_by_scope=dict(research=330, alias=1))
        with patch.object(release.coverage, "reconcile", return_value=bad):
            with self.assertRaisesRegex(ValueError, "excluded"):
                release.population(Path.cwd())
            bad.update(now_current_by_scope=dict(research=331, blocked=7), current=18747)
            with self.assertRaisesRegex(ValueError, "registered"):
                release.population(Path.cwd())

    def test_draw_skips_used_sources_in_order(self):
        pool = [consistency.Profile(f"P{i}", "v", "o", "fresh", "complete", i, False)
                for i in range(60)]
        original = inspections.fresh_draw(pool, set(), 41)
        chosen = inspections.fresh_draw(reversed(pool), {original[2].source})
        self.assertEqual(chosen, original[:2] + original[3:])
        with self.assertRaisesRegex(ValueError, "unseen"):
            inspections.fresh_draw(pool, {p.source for p in chosen})

    def test_original_cohort(self):
        baseline = dict(canonical=dict(state="accepted", work_kind="conversion", current_hash="v"),
                        current_decision={"decision": "ok"}, reconstruction91_origin=False)
        revised = dict(baseline, canonical=dict(state="release_selected"), current_decision=None,
                       maintenance=dict(prior_fields=baseline))
        self.assertEqual(consistency.cohort(revised), "conversion")
        baseline["canonical"]["current_hash"] = None
        self.assertEqual(consistency.cohort(revised), "added")

    def test_sample_resolution_requires_a_selected_version(self):
        graph = Mock()
        graph.source.return_value = dict(current_version_hash="a", ledger={})
        with TemporaryDirectory() as output:
            path = Path(output)
            (path / "checks.jsonl").write_text(
                '{"source_id":"P1","version_hash":"a","assessment":"unresolved",'
                '"note":"date","check":"scope","pointers":["/document"]}\n')
            follow = path / "followups.csv"
            header = "source_id,version_hash,result,resolution\n"
            for value, error in [
                ("", "unresolved sample"),
                ("P1,a,clarified,Same head", "missing resolution"),
                ("P1,b,clarified,Unselected", "outside the selected chain"),
                ("P2,a,reconsidered,Other", "unexpected"),
            ]:
                follow.write_text(header + value)
                with self.assertRaisesRegex(ValueError, error):
                    inspections.followups(path, graph)
            follow.write_text(header + "P1,a,reconsidered,The closing year applies to both.\n")
            self.assertEqual(inspections.followups(path, graph), {"reconsidered": 1})


class IndependentLinksTests(unittest.TestCase):
    def test_detached_assignment(self):
        target = dict(field="/role", record_id="x")
        actual = dict(value="source", target=target)
        option = dict(id="o", assignments=[actual])
        q = dict(id="q", alternatives=dict(exhaustive=False, options=[option]))
        record = dict(q=q, x=dict(id="x", role=None))
        address = "/q/alternatives/options/0"
        assignment = dict(**target, pointer=address + "/assignments/0", target="/x/role",
                          value="source")
        out = dict(id="o", pointer=address, assignments=[assignment])
        row = dict(version_hash="v", sets=[dict(id="q", pointer="/q", exhaustive=False, options=[out])])
        with patch.object(links, "rows", return_value=[row]):
            self.assertEqual(links.connections(None, lambda v: record), 1)
            assignment["value"] = "beneficiary"
            with self.assertRaisesRegex(ValueError, "assignment"):
                links.connections(None, lambda v: record)

    def test_wrong_documentary_target(self):
        source = dict(sha256="w")
        record = dict(document=dict(source_version=source),
                      ref=dict(source_id="other", source_version=source, id="s"))
        citation = dict(owner_id="s", source_id="other", source_version=source, pointer="/ref")
        row = dict(to_record_version="b", citation=citation, resolution="exact_original_version",
                   relationship="documentary_support_not_identity")
        row["from"] = ["a", "/ref"]
        tables = dict(cross_record_citations=[row], documentary_bridges=[],
                      unresolved_documentary_citations=[])
        with patch.object(links, "rows", side_effect=lambda root, name: tables[name]):
            self.assertEqual(links.documentary(None, lambda v: record, {"other": "b"})["exact"], 1)
            row["to_record_version"] = "a"
            with self.assertRaisesRegex(ValueError, "destination"):
                links.documentary(None, lambda v: record, {"other": "b"})
            row["to_record_version"] = None
            with self.assertRaisesRegex(ValueError, "lost unresolved"):
                links.documentary(None, lambda v: record, {})
