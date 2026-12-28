"""Regression cases for selected-chain-only occurrence checks."""
from unittest import TestCase

from maintenance import occurrence_ids, selection
from maintenance.storage import digest, encode


class HistoryTests(TestCase):
    def setUp(self):
        self.versions = {}
        self.first = self.put(["link7"])
        self.gap = self.put(["link1"], self.first)
        self.head = self.put(["link1", "link7"], self.gap)
        self.side = self.put(["link7", "link7_r3"], self.first)
        self.move = dict(id="link7", fresh="link7_r3", ancestor=self.first + "#/links/0")

    def put(self, ids, prior=None):
        sid = "P999999"
        doc = dict(id="d1", source_id=sid, supersedes={"sha256": prior} if prior else None)
        raw = encode(dict(document=doc, links=[dict(id=k) for k in ids]))
        key = digest(raw)
        self.versions[key] = dict(source_id=sid, record_json=raw.decode())
        return key

    def test_require_the_selected_chain_even_for_a_dormant_id(self):
        occurrence_ids.check_history(self.head, self.versions, [self.move])
        for version in (self.side, self.head):
            with self.assertRaisesRegex(ValueError, "outside"):
                occurrence_ids.check_history(self.head, self.versions,
                                             [dict(self.move, ancestor=version + "#/links/0")])
        with self.assertRaisesRegex(ValueError, "wrong historical"):
            occurrence_ids.check_history(self.head, self.versions,
                                         [dict(self.move, ancestor=self.first + "#/document")])

    def test_deny_earlier_replacement_names_and_gaps(self):
        later = self.put(["link7"], self.side)
        with self.assertRaisesRegex(ValueError, "occupied"):
            occurrence_ids.check_history(later, self.versions, [self.move])
        self.versions.pop(self.first)
        with self.assertRaisesRegex(ValueError, "missing"):
            occurrence_ids.check_history(self.head, self.versions, [self.move])

    def test_new_heads_cannot_consume_abandoned_names(self):
        old = self.versions[self.gap]
        # An alternative draft already uses link7_r3. It is not on this path.
        fresh = self.put(["link1", "link7_r3"], self.gap)
        self.assertIsNone(occurrence_ids.check_additions(old, self.versions[fresh], self.versions))
        with self.assertRaisesRegex(ValueError, "retired ID"):
            occurrence_ids.check_additions(old, self.versions[self.head], self.versions)
        # A continuing occurrence in the selected head retains its ID.
        newer = self.put(["link7"], self.head)
        self.assertIsNone(occurrence_ids.check_additions(self.versions[self.head],
                                                      self.versions[newer], self.versions))
        self.versions.pop(self.first)
        self.assertEqual(occurrence_ids.check_additions(old, self.versions[fresh], self.versions),
                         self.first)

    def test_replay_rejects_reuse_even_with_an_independent_decision(self):
        def row(version):
            item = self.versions[version]
            return dict(item, version_hash=version, original_hash=digest(b"text"))

        known = {version: row(version) for version in self.versions}
        base = dict(source_id="P999999", current_version_hash=self.gap,
                    ledger={"canonical": {"original_hash": digest(b"text")}})

        def replay(version):
            step = selection.revision(known[version], "author", "Independent revision")
            votes = {version: [dict(reviewer="reader", verdict="sound")]}
            return selection.check_steps(base, [step], known, b"text", votes, {})

        with self.assertRaisesRegex(ValueError, "retired ID"):
            replay(self.head)
        new = self.put(["link1", "link7_r3"], self.gap)
        known[new] = row(new)
        self.assertEqual(replay(new), new)
