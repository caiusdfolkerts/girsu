"""The same marker introduces a present party or a party to another document."""

from copy import deepcopy
from unittest import TestCase

from maintenance import attribution
from maintenance.storage import digest


class AttributionTests(TestCase):
    def setUp(self):
        self.body = dict(id="tablet", kind="tablet", parent_id=None)
        self.party = dict(id="name", part_id="tablet", literal="ba-zi", search_form="ba-zi",
                          kind="person", evidence=["pn"])
        self.link = dict(id="p", role="unclassified", native_label="kiszib3", ref="name",
                         evidence=["phrase"])
        self.entry = dict(id="e", part_id="tablet", participants=[self.link],
                          action=dict(id="verb", type="reference", state="stated"))
        self.plan = dict(mention="name", line=3, clause="kiszib3 ba-zi", links=["p"],
                         entries=["e"], context="legend", witness="owner")
        evidence = [dict(id=k, spans=[dict(line=line, token_start=i, token_end=j)])
                    for k, line, i, j in [("prior", 2, 0, 1), ("phrase", 3, 0, 2),
                                          ("pn", 3, 1, 2), ("next", 4, 0, 2)]]
        self.doc = dict(source_id="P123456", parts=[self.body], evidence=evidence, dates=[])
        self.r = dict(document=self.doc, entries=[self.entry], mentions=[self.party],
                      relations=[], reasoning=[], qualifications=[])

    def apply(self, prior="ki ur-mes-ta", after="iti szu-numun"):
        text = f"&P123456 = Test\n1. {prior}\n2. kiszib3 ba-zi\n3. {after}\n".encode()
        self.doc["source_version"] = dict(bytes=len(text), sha256=digest(text))
        return attribution.repair(self.r, [self.plan], text)

    def legend(self):
        self.doc["parts"].append(dict(id="seal", kind="seal", parent_id="tablet"))
        self.r["mentions"].append(dict(self.party, id="second", part_id="seal", evidence=["next"]))
        self.r["relations"].append(dict(id="owner", type="seal_owner", subject_id="second",
                                        object_id="seal", evidence=["next"]))

    def test_owner_identity_and_qualification_remain_separate(self):
        self.legend()
        self.r["qualifications"].append(dict(id="q", support="well_supported",
                                             targets=[dict(record_id="p", field="/role")]))
        owner = deepcopy(self.r["relations"][0])
        prior = deepcopy(self.link)
        edits = self.apply(after="ba-zi dub-sar")
        self.assertEqual(edits[0]["prior"], prior)
        self.assertEqual(self.link, dict(id="p", role="document_party", ref="name",
                                          evidence=["phrase"]))
        first, marker = self.r["relations"]
        self.assertEqual(first, owner)
        self.assertEqual((marker["subject_id"], marker["scope_refs"], marker["native_label"]),
                         ("name", ["e"], "kiszib3"))
        self.assertEqual(self.r["qualifications"][0]["targets"][-1],
                         dict(record_id=marker["id"], field="/scope_refs"))
        self.assertEqual(self.entry["action"]["type"], "reference")

    def test_without_legend_require_marked_source_and_date_on_same_posting(self):
        self.plan.update(context="closing", witness=[2, 4])
        self.entry["participants"].append(dict(id="s", role="source", ref="source",
                                                evidence=["prior"]))
        self.doc["dates"].append(dict(id="d", kind="calendar", evidence=["next"]))
        self.entry["dates"] = [dict(id="date", ref="d", role="document_date")]
        with self.assertRaises(ValueError):
            self.apply(prior="ur-mes")
        with self.assertRaises(ValueError):
            self.apply(after="tum3-dam")
        self.apply()
        self.assertEqual(self.link["role"], "document_party")
        self.assertEqual(self.entry["participants"][1]["role"], "source")

    def test_named_archived_document_is_not_the_label(self):
        self.plan.update(context="basket", witness=2)
        self.apply(prior="pisan-dub-ba", after="i3-gal2 mu")
        self.assertEqual(self.link["role"], "referenced_document_party")

    def test_do_not_promote_held_referenced_or_other_document(self):
        self.legend()
        for after in ("tum3-dam ba-zi", "ib2-ra ba-zi", "kiszib3 ur-mes"):
            with self.assertRaises(ValueError):
                self.apply(after=after)
        with self.assertRaises(ValueError):
            self.apply(after="ur-mes dub-sar")
        self.entry["action"]["state"] = "referenced"
        with self.assertRaises(ValueError):
            self.apply(after="ba-zi dub-sar")
        self.entry["action"]["state"] = "stated"
        self.r["qualifications"].append(dict(id="q", support="ambiguous",
                                             targets=[dict(record_id="p", field="/role")]))
        with self.assertRaises(ValueError):
            self.apply(after="ba-zi dub-sar")
        self.assertEqual(self.link["role"], "unclassified")

    def test_named_marker_keeps_entire_native_phrase(self):
        self.legend()
        self.plan["caption"] = self.link["native_label"] = "kiszib3 ba-zi"
        self.apply(after="ba-zi dub-sar")
        self.assertEqual(self.r["relations"][-1]["native_label"], "kiszib3 ba-zi")
        self.assertEqual(self.r["relations"][-1]["value"]["native_term"], "kiszib3 ba-zi")

    def test_marked_spelling_needs_direct_assessment_and_intact_separate_legend(self):
        self.legend()
        self.party["literal"] = "ba-[zi]"
        self.plan.update(context="marked_name", clause="kiszib3 ba-[zi]")
        text = b"&P123456 = Test\n1. ki ur-mes-ta\n2. kiszib3 ba-[zi]\n3. ba-zi dub-sar\n"
        self.doc["source_version"] = dict(bytes=len(text), sha256=digest(text))
        with self.assertRaises(ValueError):
            attribution.repair(self.r, [self.plan], text)
        self.r["qualifications"].append(dict(id="q", support="well_supported",
                                             targets=[dict(record_id="name", field="/search_form")]))
        attribution.repair(self.r, [self.plan], text)
        self.assertEqual(self.party["literal"], "ba-[zi]")
        self.assertEqual(self.link["role"], "document_party")

    def test_partial_legend_requires_independent_body_and_closure(self):
        self.legend()
        self.plan["context"] = "body"
        owner = self.r["mentions"][1]
        owner["literal"] = "ba-[zi]"
        self.doc["evidence"][-1]["spans"][0].update(line=5, token_end=1)
        self.doc["evidence"].append(dict(id="close", spans=[dict(line=4, token_start=0, token_end=2)]))
        self.doc["dates"].append(dict(kind="calendar", id="d", evidence=["close"]))
        source = b"&P123456 = Test\n1. ki ur-mes-ta\n2. kiszib3 ba-zi\n3. iti szu-numun\n4. ba-[zi] dub-sar\n"
        self.doc["source_version"] = dict(bytes=len(source), sha256=digest(source))
        with self.assertRaises(ValueError):
            attribution.repair(self.r, [self.plan], source)
        self.r["qualifications"].append(dict(id="q", support="well_supported",
                                             targets=[dict(record_id="second", field="/search_form")]))
        dates = self.doc.pop("dates")
        self.doc["dates"] = []
        with self.assertRaises(ValueError):
            attribution.repair(self.r, [self.plan], source)
        self.doc["dates"] = dates
        attribution.repair(self.r, [self.plan], source)
        self.assertEqual(self.link["role"], "document_party")
        self.assertEqual(owner["literal"], "ba-[zi]")
