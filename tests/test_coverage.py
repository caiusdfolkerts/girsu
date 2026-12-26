"""Small adversarial checks for distinctions used in the gap inventory."""
import base64
from collections import Counter
import hashlib
import unittest

from maintenance import coverage


class TestCoverage(unittest.TestCase):
    def test_inventory(self):
        rows = coverage.baseline()
        self.assertEqual(len(rows), 799)
        self.assertEqual(Counter(r["baseline_state"] for r in rows.values()),
                         {None: 282, "ready": 318, "blocked": 162, "researching": 37})
        self.assertEqual(Counter(r["local_state"] for r in rows.values() if "local_version_sha256" in r),
                         {"accepted": 3, "awaiting_review": 110, "in_review": 5})
        self.assertEqual(rows["P142584"]["alias_target"], "P500235")
        self.assertEqual(rows["P274432"]["scope"], "missing_evidence")
        self.assertEqual(rows["P274432"]["local_state"], "awaiting_review")

    def test_original(self):
        raw = b"&P000001\r\n$ (not given)\r\n"
        digest = hashlib.sha256(raw).hexdigest()
        row = dict(source_id="P000001", scope="missing_evidence", evidence_lines=[2],
                   original_sha256=digest)
        witness = dict(sha256=digest, original_bytes_b64=base64.b64encode(raw))
        coverage._check_original(row, witness)
        with self.assertRaisesRegex(ValueError, "locator"):
            coverage._check_original(dict(row, evidence_lines=[0]), witness)
        with self.assertRaisesRegex(ValueError, "witness"):
            coverage._check_original(row, dict(witness, original_bytes_b64=base64.b64encode(raw.strip())))

    def test_surface_cannot_release_an_unrelated_hold(self):
        original = b"&P472746\n#atf: lang sux\n@object composite text\n@surface a\n"
        obs = dict(source_id="P472746", scope="blocked",
                   original_sha256=hashlib.sha256(original).hexdigest())
        part = dict(kind="block", line_ranges=[dict(start=3, end=5)])
        doc = dict(source_id="P472746", coverage=dict(status="complete"), parts=[part],
                   supersedes=dict(sha256=coverage.SURFACES["P472746"][1]))
        coverage.first_selection(obs, doc, original)
        for changed in (dict(parts=[dict(part, kind="tablet")]), dict(supersedes=None),
                        dict(coverage=dict(status="partial"))):
            with self.assertRaises(ValueError):
                coverage.first_selection(obs, dict(doc, **changed), original)
        with self.assertRaisesRegex(ValueError, "outside"):
            coverage.first_selection(dict(obs, source_id="P132359"),
                                     dict(doc, source_id="P132359"), original)

    def test_photo_limitation_must_remain_visible(self):
        head = b"&P235689\n#atf: lang sux\n@object cone\n@surface a\n"
        text = b"".join(f"{n}. x\n".encode() for n in range(1, 12))
        original = head + text + b"$ (only ll. 4-7 visible in photo)\n"
        obs = dict(source_id="P235689", scope="blocked",
                   original_sha256=hashlib.sha256(original).hexdigest())
        part = dict(kind="block", line_ranges=[dict(start=3, end=17)])
        span = dict(line=16, token_start=0, token_end=7)
        doc = dict(source_id="P235689", coverage=dict(status="complete"), parts=[part],
                   supersedes=None, evidence=[dict(id="note", spans=[span])])
        coverage.first_selection(obs, doc, original)
        with self.assertRaisesRegex(ValueError, "photo"):
            coverage.first_selection(obs, dict(doc, evidence=[]), original)
        shortened = original.replace(b"5. x\n", b"")
        with self.assertRaisesRegex(ValueError, "inscription"):
            coverage.first_selection(dict(obs, original_sha256=hashlib.sha256(shortened).hexdigest()),
                                     doc, shortened)

    def test_documentary_does_not_count_as_scientific(self):
        row = coverage.baseline()["P105787"]
        source = dict(current_version_hash=None, canonical_state=None)
        availability = dict(current=True, availability=dict(availability_class=row["availability_class"]))
        coverage._check_binding(row, source, None, availability, None)
        with self.assertRaisesRegex(ValueError, "unselected"):
            coverage._check_binding(row, source, {"current": False}, availability, None)
        with self.assertRaisesRegex(ValueError, "availability"):
            coverage._check_binding(row, source, None, None, None)

    def test_archival_acceptance_does_not_create_a_pointer(self):
        row = coverage.baseline()["P110939"]
        source = dict(current_version_hash=row["local_version_sha256"])
        with self.assertRaisesRegex(ValueError, "archival"):
            coverage._check_binding(row, source, {"current": True}, None, None)

    def test_prior_version_alone_is_not_the_head(self):
        row = coverage.baseline()["P111365"]
        source = dict(current_version_hash="0" * 64)
        rec = dict(current=True, version_hash=row["local_version_sha256"])
        with self.assertRaisesRegex(ValueError, "exact current"):
            coverage._check_binding(row, source, rec, None, None)
