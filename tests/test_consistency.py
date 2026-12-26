"""Small reproducibility and evidence-binding checks for the reading audit."""
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from maintenance import consistency as audit


class Consistency(unittest.TestCase):
    def test_draw(self):
        pool = [audit.Profile(f"P{i}", "v", "o", "fresh", "complete", i, i % 2 == 0)
                for i in range(1, 51)]
        draw = list(audit.sample(pool, {"P4"}, count=20, holdout=5))
        self.assertEqual(draw, list(audit.sample(reversed(pool), {"P4"}, count=20, holdout=5)))
        self.assertEqual(len({r[3] for r in draw}), 25)
        self.assertNotIn("P4", {r[3] for r in draw})
        self.assertEqual({r[6] for r in draw if r[0] == "reading"}, {p.stratum for p in pool})
        self.assertEqual([r[2] for r in draw if r[0] == "holdout"], list(range(1, 6)))

    def test_matching(self):
        body = tuple(tokens for _, tokens in audit.numbered_lines(
            "@tablet\r\n1. 1(disz) a b\r\n2'. a b c\n3. d e f\n4. g h i\n5. j k l\n6. m n o\n7. p q r\n8. s t u\n9. v w x"))
        changed = (("5(disz)", "a", "b"), *body[1:-1], ("j", "k", "x"))
        bodies = {"P1": body, "P2": body, "P3": changed}
        signatures = {"P1": {"entries": 1}, "P2": {"entries": 1}, "P3": {"entries": 2}}
        pairs = list(audit.comparisons(bodies, signatures))
        self.assertEqual(pairs[0], ("exact", "P1", "P2", 9, 9, []))
        self.assertEqual(pairs[1], ("near", "P1", "P3", 8, 10, ["entries"]))
        self.assertEqual(len(pairs), 3)

    def test_formula_role(self):
        body = {1: ("ki", "ur-ta"), 2: ("ki", "[ur]-ta"), 3: ("giri3", "a")}
        rows = list(audit.formula_screen(body, {1: {"m1"}, 3: {"m2"}},
                                         {"m1": {"source"}, "m2": {"recipient"}}))
        self.assertEqual(rows, [("source", 1, "ki ur-ta", ["source"], True),
                                ("intermediary", 3, "giri3 a", ["recipient"], False)])

    def test_closure_and_descendants(self):
        body = {1: ("szunigin", "1(disz)"), 2: ("1(disz)", "udu"),
                3: ("2(disz)", "udu"), 4: ("iti", "ezem", "ma2")}
        dates = [{"id": "d", "kind": "calendar", "evidence": [4]},
                 {"id": "r", "kind": "relative", "base_ref": "d", "evidence": [2]}]
        doc = {"coverage": {"status": "complete"}, "dates": dates}
        measure = {"expression": {"terms": [{"evidence": [1]}]}}
        entry = {"kind": "calculation", "measurements": [measure]}
        dated = {"kind": "detail", "evidence": [2], "measurements": [measure],
                 "dates": [{"ref": "r", "role": "document_date"}]}
        record = {"document": doc, "entries": [entry, dated]}
        rows = list(audit.scope_screen(record, body, set))
        self.assertEqual([r[0] for r in rows], ["written_calculation", "shared_terms", "unmatched_number_line"])
        dated["dates"][0]["role"] = "reference_date"
        self.assertEqual(list(audit.scope_screen(record, body, set))[-1],
                         ("closing_date", [2, 4], "/entries/1"))

    def test_pinned_history(self):
        graph = Mock()
        graph.resolve_record_pointer.return_value = {"target": {"dataset": "history"},
                                                     "value": {"entries": [1]}}
        graph._source_original.return_value = b"1. a\n2. b\n"
        note = {"draw": "reading", "source_id": "P1", "position": 1,
                "version_hash": "old", "original_hash": hashlib.sha256(graph._source_original.return_value).hexdigest(),
                "lines": "1-2", "pointers": ["/entries/0"], "assessment": "supported"}
        frame = {("reading", 1): note.copy()}
        with TemporaryDirectory() as root:
            directory = Path(root)
            path = directory / "check.jsonl"
            path.write_text(json.dumps(note))
            counts, missing = audit.verify_inspections(directory, frame, graph)
            self.assertEqual(counts[("reading", "supported")], 1)
            self.assertFalse(missing)
            graph.resolve_record_pointer.assert_called_once_with("old", source_id="P1", include_history=True)
            for field, corrupt in [("lines", "2-1"), ("version_hash", "changed"), ("original_hash", "wrong")]:
                path.write_text(json.dumps(dict(note, **{field: corrupt})))
                with self.assertRaises(ValueError):
                    audit.verify_inspections(directory, frame, graph)
            path.write_text(json.dumps(note) + "\n" + json.dumps(note))
            with self.assertRaises(ValueError):
                audit.verify_inspections(directory, frame, graph)

    def test_frame_uniqueness(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "sample.csv"
            with path.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["draw", "position", "source_id"])
                writer.writerows([("reading", 1, "P1"), ("holdout", 1, "P1")])
            with self.assertRaises(ValueError):
                audit.read_frame(path)
