from copy import deepcopy
from unittest import TestCase

from maintenance import group_status
from maintenance.validator import local_index


class CollectiveStatusTests(TestCase):
    def setUp(self):
        self.record = {
            "document": {"source_id": "P315511"},
            "mentions": [{"id": "m12", "kind": "collective", "literal": "geme2",
                          "evidence": ["ev40"], "part_id": "part1"}],
            "entries": [{"id": "entry15", "part_id": "part1", "evidence": ["ev39"],
                         "items": [{"id": "item6", "type_id": "personnel", "designation": ["ev40"]}],
                         "participants": [{"ref": "m12", "role": "associated_person"}],
                         "action": {"type": "reference"}}],
            "relations": [{"id": "rel7", "subject_id": "entry15", "type": "unclassified",
                           "evidence": ["ev41"], "native_label": "geme2 usz2"}],
            "qualifications": [{"id": "q18", "support": "well_supported", "reasoning_ref": "reason18",
                                "targets": [{"record_id": "item6", "field": "/type_id"}]}],
            "reasoning": [{"id": "reason18", "evidence_refs": ["ev39"], "text": "dead-women"}],
        }
        self.lines = [""] * 27 + ["9'. [...] geme2 usz2"]
        self.text = {"ev39": "[...] geme2 usz2", "ev40": "geme2", "ev41": "geme2 usz2"}
        self.record["document"]["evidence"] = [
            dict(id=key, spans=[dict(line=28, token_start=start, token_end=end)])
            for key, start, end in [("ev39", 0, 3), ("ev40", 1, 2), ("ev41", 1, 3)]]
        self.step = dict(line=28, offset=2, words=self.text["ev39"].split(), person="m12",
                         entry="entry15", item="item6", caption="rel7", claim="q18")

    def check(self):
        return group_status._check(self.record, self.step, local_index(self.record), self.text, self.lines)

    def test_exact_scope(self):
        self.assertEqual(self.check(), (["ev39", "ev40", "ev41"], "reason18"))

    def test_no_assumed_count_or_action(self):
        for change in ({"measurements": [{"id": "m"}]}, {"action": {"type": "issue"}}):
            with self.subTest(change=change):
                entry = self.record["entries"][0]
                before = deepcopy(entry)
                entry.update(change)
                with self.assertRaises(ValueError):
                    self.check()
                self.record["entries"][0] = before

    def test_wrong_subject_or_caption(self):
        for key, field, value in [("m12", "kind", "person"), ("rel7", "subject_id", "entry14"),
                                  ("q18", "support", "ambiguous"), ("reason18", "text", "women")]:
            with self.subTest(key=key):
                item = local_index(self.record)[key]
                old = item[field]
                item[field] = value
                with self.assertRaises(ValueError):
                    self.check()
                item[field] = old

    def test_duplicate_status(self):
        self.record["relations"].append(dict(id="existing", subject_id="m12", type="person_status"))
        with self.assertRaises(ValueError):
            self.check()

    def test_damaged_word_or_wrong_source(self):
        self.lines[-1] = "9'. [...] geme2 [usz2]"
        with self.assertRaises(ValueError):
            self.check()
        with self.assertRaises(ValueError):
            group_status.repair(self.record, [dict(self.step, prior="wrong")], b"")
