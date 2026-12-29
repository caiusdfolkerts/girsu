"""Returned audit entries cannot mutate the cached decision used for replay."""
from unittest import TestCase
from unittest.mock import patch

from maintenance import amendments, occurrence_ids, selection
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class IsolatedReplayTests(TestCase):
    def test_returned_moves_do_not_rewrite_the_plan(self):
        sid = "P999999"
        original = b"&P999999 = Test\n@tablet\n1. lu2-iri-mu\n2. ur-saga\n"

        def version(line, prior=None):
            b = RecordBuilder(sid, original, edition="Example", document_type="receipt")
            part = b.add("parts", dict(kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=5)]))
            b.mention("person", [b.anchor(line, 0, 1)], part, "lu2-iri-mu" if line == 3 else "ur-saga")
            b.coverage("complete")
            if prior:
                b.record["document"].update(revision=2, supersedes=dict(
                    source_id=sid, revision=1, bytes=len(prior), sha256=digest(prior)))
            return encode(b.build(predecessor=prior))

        first = version(3)
        prior = version(4, first)
        plan = dict(prior=digest(prior), moves=[dict(
            id="m1", fresh="m1_r2", pointer="/mentions/0",
            ancestor=digest(first) + "#/mentions/0", basis="Separate names on lines 3 and 4.")])
        plans = {(sid, digest(prior)): {"occurrence_ids": (occurrence_ids.repair, plan)}}
        source = dict(source_id=sid, current_version_hash=digest(prior),
                      ledger=dict(canonical=dict(original_hash=digest(original))))
        with patch.object(amendments, "plans", return_value=plans):
            raw, edits = amendments.successor(prior, original)
            versions = {digest(r): selection.envelope(r) for r in (first, prior, raw)}
            step = selection.revision(versions[digest(raw)], amendments.__name__,
                                      "Retire reused ID.", kind="encoding", edits=edits)
            args = (source, [step], versions, original, {}, {})
            self.assertEqual(selection.check_steps(*args), digest(raw))
            step["edits"]["occurrence_ids"][0]["basis"] = "Different explanation."
            with self.assertRaisesRegex(ValueError, "does not reproduce"):
                selection.check_steps(*args)
