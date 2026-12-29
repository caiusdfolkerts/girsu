from copy import deepcopy
from unittest import TestCase

from maintenance import witness_pair
from maintenance.author import RecordBuilder


class WitnessPairTests(TestCase):
    def setUp(self):
        self.raw = (b"&P110927 = fixture\n#atf: lang sux\n@tablet\n@obverse\n"
                    + b"$ blank space\n" * 14
                    + b"1. 1(disz) nin-du10-ga\n2. sag-{d}nanna-tuku\n3. kal-la-mu\n4. lu2-inim-ma-bi-me\n")
        b = RecordBuilder("P110927", self.raw, document_type="legal_record")
        self.r = r = b.record
        label = "lu2-inim-ma-bi-me"
        for line, k, stop in ((19, "a", 2), (20, "n1", 1), (21, "n2", 1), (22, "v", 1)):
            b.add("evidence", dict(id=k, spans=[dict(line=line, token_start=0, token_end=stop)]))
        b.add("mentions", dict(id="m13", kind="person", literal="nin-du10-ga"))
        for i, word in enumerate(("sag-{d}nanna-tuku", "kal-la-mu"), 1):
            b.add("mentions", dict(id=f"m{i}", kind="person", literal=word, search_form=word,
                                    evidence=[f"n{i}"], part_id="part1"))
            b.add("relations", dict(id=f"rel{i}", type="unclassified", native_label=label,
                  subject_id=f"m{i}", scope_refs=["e1"], evidence=["v"],
                  value=dict(code="unclassified", native_term=label)))
        b.add("entries", dict(id="e1", kind="detail", part_id="part1",
              action=dict(id="act", type="other", native_label=label, state="stated", evidence=["v"]),
              participants=[dict(id="p0", ref="m13", role="document_party", evidence=["a"]),
                            dict(id="p1", ref="m1", role="document_party", evidence=["n1"]),
                            dict(id="p2", ref="m2", role="document_party", evidence=["n2"])]))
        self.step = dict(line=22, entry="e1", actors=["m1", "m2"], links=["p1", "p2"],
                         relations=["rel1", "rel2"], evidence=["a", "n1", "n2", "v"],
                         reason="Two names precede the witness caption.")
        self.step["pin"] = witness_pair._pin(r, self.step)

    def reject(self):
        self.step["pin"] = witness_pair._pin(self.r, self.step)
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            witness_pair.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, before)

    def test_pair_only(self):
        expected = deepcopy(self.r["entries"])
        for p in expected[0]["participants"][1:]:
            p["role"] = "witness"
            p["evidence"].append("v")
        changes = witness_pair.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["entries"], expected)
        self.assertEqual([c["id"] for c in changes], ["p1", "p2"])
        self.assertEqual(self.r["reasoning"][-1]["premise_refs"], ["rel1", "rel2"])
        self.reject()

    def test_counted_party_excluded(self):
        self.r["relations"][0]["subject_id"] = "m13"
        self.reject()

    def test_missing_scope(self):
        self.r["relations"][1]["scope_refs"] = ["e2"]
        self.reject()

    def test_disputed_relation(self):
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id="rel1", field="/subject_id")]))
        self.reject()

    def test_different_predicate(self):
        self.r["entries"][0]["action"]["native_label"] = "lu2-inim-ma bi2-gur"
        self.reject()

    def test_changed_source(self):
        self.raw = self.raw.replace(b"lu2-inim-ma-bi-me", b"[lu2-inim-ma-bi-me]")
        self.reject()
