import unittest
from pathlib import Path

from maintenance import interventions as checks


class InterventionTests(unittest.TestCase):
    def setUp(self):
        self.pool = {
            str(i): dict(source_id=str(i), changes=i // 3 + 1, total=2 * i + 1,
                         cohort="early" if i < 8 else "late")
            for i in range(12)
        }

    def test_reproducible_across_input_orders_without_reusing_sources(self):
        draws = list(checks.draw({"a": self.pool, "b": self.pool}))
        reverse = dict(reversed(self.pool.items()))
        self.assertEqual(draws, list(checks.draw({"b": reverse, "a": reverse})))
        self.assertEqual(len({r["source_id"] for r in draws}), 8)
        self.assertEqual(draws[1]["changes"], 1)
        self.assertGreaterEqual(draws[2]["changes"], 3)
        self.assertEqual({r["cohort"] for r in draws[:4]}, {"early", "late"})

    def test_shortfall_and_unchanged_pointers(self):
        with self.assertRaises(ValueError):
            list(checks.draw({"few": {"a": self.pool["1"]}}))
        path = "/entries/0/kind"
        note = dict(source_id="s", before=path, after=path, default=path)
        old = dict(entries=[dict(kind="detail")])
        new = dict(entries=[dict(kind="balance")])
        with self.assertRaises(ValueError):
            checks._check_paths(note, old, old, new)
        checks._check_paths(note, old, new, new)

    def test_changed_pointer_on_the_same_record_is_not_the_reviewed_claim(self):
        path = Path(checks.__file__).with_name("evidence") / "interventions.jsonl"
        raw = path.read_bytes()
        notes = checks._assessments(raw)
        self.assertEqual(len(notes), 84)
        note = next(n for n in notes if n["source_id"] == "P111593")
        altered = raw.replace(('"default":"' + note["default"] + '"').encode(),
                              b'"default":"/document/edition"')
        with self.assertRaisesRegex(ValueError, "changed correction"):
            checks._assessments(altered)

    def test_edited_field_controls_classification_family(self):
        step = dict(edits=dict(classifications=[dict(field="role"), dict(field="kind"),
                                                dict(field="role")], cattle=[1]))
        self.assertEqual(checks.edits(step), {"role": 2, "kind": 1, "cattle": 1})
