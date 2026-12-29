"""Reconcile the registered replay with the independent evidence directory."""
from pathlib import Path
from unittest import TestCase

from maintenance import amendments
from maintenance.storage import canonical


class AmendmentInventoryTests(TestCase):
    def test_all_amendment_bindings_registered(self):
        directory = Path(amendments.__file__).with_name("evidence")
        # These are other evidence tables, not dispatched correction steps.
        separate = {"coverage", "designations", "interventions", "marker_dependencies", "retired_ids"}
        expected = {}
        for file in directory.glob("*.jsonl"):
            if file.stem in separate:
                continue
            keys = set()
            with file.open("rb") as stream:
                for raw in stream:
                    row = canonical(raw)
                    key = ((row["source_id"], row["version_hash"]) if isinstance(row, dict)
                           else (row[0], row[1]))
                    self.assertNotIn(key, keys, file.name)
                    keys.add(key)
            self.assertTrue(keys, file.name)
            expected[file.stem] = keys
        for name in ("correspondence", "durations"):
            # These earlier tables have one line per operation on a version.
            with (directory / (name + ".tsv")).open(encoding="utf-8") as stream:
                expected[name] = {tuple(line.split("\t", 2)[:2]) for line in stream}
        observed = {}
        for key, actions in amendments.plans().items():
            for kind in actions:
                observed.setdefault(kind, set()).add(key)
        self.assertEqual(expected.keys(), observed.keys())
        for name, keys in expected.items():
            self.assertEqual(keys, observed[name], name)
