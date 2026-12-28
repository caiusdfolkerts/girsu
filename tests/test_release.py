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
            registry=dict(current=1, **{name: 2 for name in SOURCE_DATASETS}, catalogue_only=2,
                          current_objects=dict(alternative_sets=2, supporting_sources=1),
                          archival_objects=dict(alternative_sets=1)),
            pointers=dict(connected=dict(records=2), documentary=dict(exact=0, unresolved=1)),
            policy=dict(current=dict(records=1), decisions=dict(typed_selected=1, typed_held=2)),
            population=dict(current=1, without_current=1, now_current_by_scope={}),
            comparisons=dict(sources=dict(paired=1, added=0, unselected=1)),
            reviews=dict(fresh_decisions=2),
            mechanical=dict(reports=dict(records=2, history=2)))
        release.reconcile(fixture)
        for name in fixture["comparisons"]["sources"]:
            fixture["comparisons"]["sources"][name] += 1
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "comparison"):
                release.reconcile(fixture)
            fixture["comparisons"]["sources"][name] -= 1
        for name in tables:
            tables[name] = 3
            with self.subTest(name=name), self.assertRaises(ValueError):
                release.reconcile(fixture)
            tables[name] = 2
        for key in ("alternative_sets", "supporting_sources"):
            fixture["registry"]["current_objects"][key] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                release.reconcile(fixture)
            fixture["registry"]["current_objects"][key] -= 1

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

    def test_check_published_successor_after_import(self):
        store = Mock(records={"P1": "reviewed draft"})
        store.amend.side_effect = lambda: store.records.update(P1="successor")
        store.witness.return_value = b"witness"
        with patch.object(release, "apply_changes", return_value={"P1"}), \
                patch.object(release.selection, "check_publication", side_effect=ValueError("invalid")) as check:
            with self.assertRaisesRegex(ValueError, "invalid"):
                release.prepare(store, Path("changes"))
        check.assert_called_once_with("successor", b"witness")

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

    def test_round_exclusions_and_witnesses_are_replayed(self):
        pool = [consistency.Profile(f"P{i}", f"v{i}", f"o{i}", "fresh", "complete", i, False)
                for i in range(180)]
        ordered = inspections.fresh_draw(pool, set(), len(pool))
        initial = {("reading", 1): dict(source_id=ordered[0].source)}
        expected = ["draw,position,source_id,version_hash,original_hash"]
        skips = ["source_id,basis,round"]
        for i in range(4):
            start = 2 + i * 41
            skips.append(f"{ordered[start].source},targeted,{i+1}")
            for item in ordered[start+1:start+41]:
                expected.append(f"holdout,{len(expected)},{item.source},{item.version},{item.original}")
        with TemporaryDirectory() as output:
            path = Path(output)
            (path / "excluded.csv").write_text(f"source_id\n{ordered[1].source}\n")
            holdout = path / "holdout.csv"
            prior = path / "prior_readings.csv"
            holdout.write_text("\n".join(expected))
            prior.write_text("\n".join([skips[0], *reversed(skips[1:])]))
            self.assertEqual(len(inspections.final_frame(path, pool, initial)), 161)
            for extra, message in [(skips[1], "repeated"), ("missing,review,2", "unknown"),
                                   (f"{ordered[3].source},named,3", "previously inspected"),
                                   ("P1,review,5", "invalid"), ("P1,other,2", "invalid")]:
                prior.write_text("\n".join(skips + [extra]))
                with self.assertRaisesRegex(ValueError, message):
                    inspections.final_frame(path, pool, initial)
            prior.write_text("\n".join(skips))
            holdout.write_text("\n".join(expected[:-1]))
            with self.assertRaisesRegex(ValueError, "incomplete"):
                inspections.final_frame(path, pool, initial)
            expected[42] += "wrong"
            holdout.write_text("\n".join(expected))
            with self.assertRaisesRegex(ValueError, "holdout 42"):
                inspections.final_frame(path, pool, initial)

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
    def test_held_scope_and_separate_positive_fields(self):
        record = dict(document=dict(source_id="P1"), entry=dict(kind="detail", other=None))
        paths = {"e": "/entry"}
        fields = [dict(record_id="e", field="/" + name) for name in ("kind", "other")]
        choice = dict(assignments=[dict(target=fields[1], value="candidate")])
        q = dict(id="q1", targets=fields, alternatives=dict(options=[choice]))
        targets = ["/entry/kind", "/entry/other"]
        self.assertEqual(list(links.unassigned_holds(record, paths, q, targets)),
                         [["P1", "q1", "e", "/kind"]])
        with self.assertRaisesRegex(ValueError, "scope differs"):
            list(links.unassigned_holds(record, paths, q, targets[1:]))
        choice["assignments"].append(dict(target=fields[0], value="balance"))
        self.assertEqual(list(links.unassigned_holds(record, paths, q, targets)), [])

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
