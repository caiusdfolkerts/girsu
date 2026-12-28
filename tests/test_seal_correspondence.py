from copy import deepcopy
from unittest import TestCase

from maintenance import seal_correspondence as seals
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class SealCorrespondenceTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = test\n@tablet\n1. kiszib3 a-tu dumu ba-zi\n"
                    b"@seal 1\n1. a-tu\n2. dub-sar\n3. dumu ba-zi\n")
        editor = self.editor = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = editor.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=4)]),
                                  dict(id="seal", kind="seal", parent_id=None,
                                       line_ranges=[dict(start=4, end=8)])]
        ev = [editor.anchor(n, start, end) for n, start, end in [(3, 0, 4), (5, 0, 1), (7, 0, 2)]]
        a = editor.mention("person", [editor.anchor(3, 1, 2)], "tablet", "a-tu")
        b = editor.mention("person", [ev[1]], "seal", "a-tu")
        p = editor.mention("person", [editor.anchor(3, 3, 4)], "tablet", "ba-zi")
        q = editor.mention("person", [editor.anchor(7, 1, 2)], "seal", "ba-zi")
        r["entries"].append(dict(id="entry", part_id="tablet", kind="detail", evidence=ev[:1],
                                 participants=[editor.link(a, "document_party", ev[:1])]))
        r["relations"] = [
            dict(id="owner", type="seal_owner", subject_id=b, object_id="seal", evidence=ev[1:]),
            dict(id="one", type="child_of", subject_id=a, object_id=p, evidence=ev[:1]),
            dict(id="two", type="child_of", subject_id=b, object_id=q, evidence=ev[1:]),
            dict(id="child", type="local_coreference", members=[a, b], evidence=ev[:2]),
            dict(id="parent", type="local_coreference", members=[p, q], evidence=ev),
        ]
        self.plan = [self.step()]

    def step(self):
        return seals._match(self.record, local_index(self.record), self.editor.lines)[0]

    def apply(self):
        return seals.repair(self.record, self.plan, self.raw)

    def test_only_qualify_the_two_existing_relations(self):
        old = deepcopy(self.record)
        self.apply()
        for key in ("entries", "mentions", "relations"):
            self.assertEqual(self.record[key], old[key])
        self.assertEqual(self.record["qualifications"][0]["targets"], [
            dict(record_id=k, field="/members") for k in ("child", "parent")])
        with self.assertRaises(ValueError):
            self.apply()

    def test_no_new_identity_from_matching_names(self):
        self.record["relations"].pop(3)
        with self.assertRaises(ValueError):
            self.apply()

    def test_no_alternate_owner_or_composite_legend(self):
        self.record["document"]["parts"][1]["kind"] = "composite_seal_legend"
        with self.assertRaises(ValueError):
            self.apply()
        self.record["document"]["parts"][1]["kind"] = "seal"
        self.record["relations"].append(dict(self.record["relations"][0], id="other"))
        with self.assertRaises(ValueError):
            self.apply()

    def test_competing_role_or_parent(self):
        link = self.record["entries"][0]["participants"][0]
        link["role"] = "referenced_document_party"
        with self.assertRaises(ValueError):
            self.apply()
        link["role"] = "document_party"
        self.record["mentions"][-1]["search_form"] = "lu2"
        with self.assertRaises(ValueError):
            self.apply()

    def test_held_owner_and_changed_plan(self):
        self.plan[0]["assess"] = ["child"]
        with self.assertRaises(ValueError):
            self.apply()
        self.plan = [self.step()]
        self.record["qualifications"].append(dict(
            id="q1", support="ambiguous", targets=[dict(record_id="owner", field="/subject_id")]))
        with self.assertRaises(ValueError):
            self.apply()

    def test_reuse_requires_the_exact_prior_reason_and_both_pairs(self):
        key = self.editor.qualify([dict(record_id="child", field="/members")],
                                  "well_supported", ["meaning"],
                                  "Both occurrences name A-tu and give Ba-zi as parent.",
                                  self.record["relations"][-1]["evidence"])
        ix = local_index(self.record)
        q = ix[key]
        reason = ix[q["reasoning_ref"]]
        self.plan = [dict(self.step(), reuse=[key, digest(encode([q, reason]))])]
        reason["text"] += " Changed."
        with self.assertRaises(ValueError):
            self.apply()
        reason["text"] = reason["text"].removesuffix(" Changed.")
        self.apply()
        self.assertEqual(len(self.record["qualifications"]), 1)
        self.assertEqual(q["targets"][-1], dict(record_id="parent", field="/members"))
