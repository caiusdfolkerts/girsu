"""Small real-release slice, including exact sorting and rollback on failure."""
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest

from girsu import Graph
from metrology import exact
from metrology.index import build, Index

if __package__:
    from .verify_metrology import verify
else:  # unittest discover -s tests
    from verify_metrology import verify


class Sample(Graph):
    sources = ("P100163", "P129998", "P110297", "P100862", "P102673", "P100166")

    def iter_records(self, current_only=True):
        for sid in self.sources:
            yield self.research(sid, current_only)


class QuantitativeIndex(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sample.sqlite"
        self.graph = Sample()
        build(self.graph, self.path, "conventional")

    def test_examples(self):
        with Index(self.graph, self.path) as index:
            common = dict(function="amount", kind="detail", action="receipt",
                          state="source_asserts_completed", derived=False)
            hits = list(index.search(**common, source="P100163", item="barley",
                                     dimension="capacity", unit="sila3", above=500))
            self.assertEqual(len(hits), 1)
            self.assertEqual(index.trace(hits[0]).value.number, 689)
            reordered = json.loads(json.dumps(dict(hits[0]), sort_keys=True))
            self.assertEqual(index.trace(reordered).value.number, 689)
            wool = list(index.search(**common, term="atf:siki", dimension="mass",
                                     unit="gin2", above=180))
            self.assertEqual(index.trace(wool[0]).value.to("ma-na").number, 7365)
            self.assertTrue(list(index.search(label="gur_lugal", source="P110297")))
            self.assertTrue(list(index.search(label="atf:gur%20lugal", source="P110297")))
            hit = next(index.search(native_unit="gur", source="P100163"))
            self.assertEqual(hit["mode"], "conventional")
            for name in ("unit", "standard", "action", "mode", "fingerprint"):
                with self.assertRaises(ValueError):
                    index.trace(dict(hit, **{name: "wrong"}))
            rates = list(index.search(source="P100862", function="rate", per_unit="count"))
            self.assertEqual(rates[0]["time_basis_ref"], "date2")
            self.assertTrue(any(c["residual"] == "-20" for c in index.checks()))

    def test_denominator_evidence_and_uncertain_action(self):
        self.graph.sources = ("P101954", "P114606", "P101923")
        build(self.graph, self.path, "conventional")
        with Index(self.graph, self.path) as index:
            for sid, mid in (("P101954", "measure2"), ("P114606", "measure2")):
                hit = next(index.search(source=sid, id=mid, function="rate", per_dimension="capacity"))
                self.assertIsNone(hit["number"])
                self.assertTrue(hit["reason"])
            self.assertTrue(hit["royal"])
            self.assertTrue(index.trace(hit).evidence[1].royal)
            self.assertTrue(next(index.search(source="P101923", id="measure2"))["posting_uncertain"])
            with self.assertRaises(ValueError):
                index.search(population_ref="item1")

    def test_verifier_rejects_damaged_index(self):
        self.graph.sources = ("P100166",)
        build(self.graph, self.path, "conventional")
        with Index(self.graph, self.path) as index:
            counts = verify(self.graph, index)
            self.assertGreater(min(counts[k] for k in ("reading", "term", "equation")), 0)
        for damage in ("DELETE FROM term", "DELETE FROM equation", "UPDATE reading SET item='wrong'",
                       "INSERT INTO term SELECT * FROM term LIMIT 1"):
            with self.subTest(damage=damage):
                with sqlite3.connect(self.path) as db:
                    db.execute(damage)
                db.close()
                with Index(self.graph, self.path) as index, self.assertRaises(AssertionError):
                    verify(self.graph, index)
                build(self.graph, self.path, "conventional")

    def test_snapshot_and_ownership(self):
        with Index(self.graph, self.path) as index:
            writer = sqlite3.connect(self.path, timeout=0)
            self.addCleanup(writer.close)
            with self.assertRaises(sqlite3.OperationalError), writer:
                writer.execute("UPDATE metrology SET mode='native'")
            self.assertEqual(next(index.search())["mode"], "conventional")
        with writer:
            writer.execute("PRAGMA application_id=0")
        with self.assertRaisesRegex(ValueError, "not a metrology database"):
            build(self.graph, self.path)
        self.assertEqual(writer.execute("SELECT mode FROM metrology").fetchone()[0], "conventional")

    def test_subtotals_preserve_holds_and_scope(self):
        with Index(self.graph, self.path) as index:
            hits = list(index.search(source="P100163", item="barley", function="amount"))
            held, = index.subtotals(hits)
            self.assertIsNone(held.value)
            self.assertIn("q4", held.reason)
            subtotal, = index.subtotals(hits, reviewed={"P100163": {"q4", "q6"}})
            self.assertEqual(subtotal.value.number, 1283)
            self.assertEqual(set(subtotal.selected), {r.id for r in subtotal.support})
            duplicate, = index.subtotals([hits[0], hits[0]])
            self.assertEqual(duplicate.reason, "duplicate operand")

    def test_exact_thresholds_and_stable_order(self):
        with Index(self.graph, self.path) as index:
            kw = dict(dimension="capacity", unit="sila3", function="amount", ordered=True)
            numbers = [exact(h["number"]) for h in index.search(**kw)]
            self.assertEqual(numbers, sorted(numbers))
            for n in (689, exact("19771/6")):
                smaller = n - exact("1/1000000000000000000000000")
                self.assertEqual(exact(next(index.search(**kw, above=smaller))["number"]), n)
                self.assertTrue(all(exact(h["number"]) > n for h in index.search(**kw, above=n)))
            for invalid in ({"above": 5}, {"typo": 1}, dict(kw, function="rate")):
                with self.assertRaises(ValueError):
                    index.search(**invalid)

    def test_failed_refresh_then_new_release(self):
        self.graph.sources = ("P100163", "absent")
        with self.assertRaises(KeyError):
            build(self.graph, self.path)
        with Index(self.graph, self.path) as index:
            self.assertTrue(list(index.search(source="P129998")))
        self.graph.sources = ("P100163",)
        build(self.graph, self.path)
        with Index(self.graph, self.path) as index:
            self.assertFalse(list(index.search(source="P129998")))
        self.graph.root = self.path.parent
        (self.graph.root / "MANIFEST.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "rebuild"):
            Index(self.graph, self.path)

    def test_native_snapshot(self):
        self.graph.sources = ("P100856",)
        build(self.graph, self.path, "native")
        with Index(self.graph, self.path) as index:
            row = next(index.checks("different vector"))
            self.assertEqual(row["residual"], '{"ban2": "-5", "barig": "1", "sila3": "-10"}')
            self.assertIsNone(row["unit"])
            with self.assertRaises(ValueError):
                index.search(function="amount", dimension="capacity", unit="sila3", ordered=True)
