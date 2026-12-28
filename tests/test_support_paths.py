from copy import deepcopy
from unittest import TestCase

from maintenance import support_paths
from maintenance.author import RecordBuilder


class SupportPathsTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. sze\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        a = b.anchor(2, 0, 1)
        other = b"&P999999 = Comparison\n1. sze\n"
        source = RecordBuilder("P999999", other).record["document"]
        ref = b.supporting_anchor("P999999", source["source_version"],
            [dict(line=2, token_start=0, token_end=1)], original=other)
        self.r["reasoning"].append(dict(id="why", text="P999999 has the same spelling.",
                                         evidence_refs=[a]))
        self.r["qualifications"].append(dict(id="q", reasoning_ref="why", support="unresolved"))
        self.p = dict(reason="why", claim="q", source="P999999", refs=[ref],
                      witness=self.r["supporting_sources"][0]["id"])
        self.p["binding"] = support_paths.binding(self.r, self.p)

    def test_only_the_existing_citation(self):
        before = deepcopy(self.r)
        support_paths.repair(self.r, [self.p], self.raw)
        with self.assertRaises(ValueError):
            support_paths.repair(self.r, [self.p], self.raw)
        self.assertEqual(self.r["reasoning"][0].pop("supporting_evidence_refs"), self.p["refs"])
        self.assertEqual(self.r, before)

    def test_local_anchor_cannot_substitute(self):
        self.p["refs"] = self.r["reasoning"][0]["evidence_refs"]
        self.p["binding"] = support_paths.binding(self.r, self.p)
        with self.assertRaises(ValueError):
            support_paths.repair(self.r, [self.p], self.raw)

    def test_changed_version_and_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            support_paths.repair(self.r, [self.p, self.p], self.raw)
        self.r["supporting_sources"][0]["source_version"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            support_paths.repair(self.r, [self.p], self.raw)
