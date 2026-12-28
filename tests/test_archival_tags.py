from copy import deepcopy
from unittest import TestCase

from maintenance import archival_tags as mod
from maintenance.author import RecordBuilder


class ArchivalTagsTests(TestCase):
    def make(self, legal=False, tag="@object tag"):
        genre = "legal_record" if legal else None
        words = ["pisan-dub-ba", "di til-la i3-gal2", "di-ku5-bi-me"] if legal else [
            "pisan-dub-ba", "dub gid2-da", "i3-gal2"]
        self.raw = ("&P999999 = test\n#atf: lang sux\n" + tag + "\n@obverse\n" +
                    "".join(f"{n - 4}. {word}\n" for n, word in enumerate(words, 5))).encode()
        builder = RecordBuilder("P999999", self.raw, document_type=genre)
        builder.coverage("complete")
        self.r = builder.record
        refs = [builder.anchor(n, 0, len(word.split())) for n, word in enumerate(words, 5)]
        self.target = dict(record_id="d1", field="/document_type")
        self.step = dict(document="d1", prior=genre, result="other", text="Archival basket label.",
                         anchors=[[key, n, word] for n, (key, word) in enumerate(zip(refs, words), 5)])
        if legal:
            self.r["entries"].append(dict(id="e1", kind="detail"))
            phrase = "This archival tag describes completed judgments."
            claim = builder.qualify([dict(record_id="e1", field="/kind")], "well_supported",
                                    ["meaning"], phrase, refs)
            self.step.update(basis=claim, phrase=phrase)
        else:
            claim = builder.qualify([self.target], "unresolved", ["meaning"], "Inherited hold.",
                                    refs[:1], null_reason="unresolved")
            self.step.update(claim=claim, reason=self.r["reasoning"][0]["id"],
                             previous_text="Inherited hold.")
        self.bind()

    def bind(self):
        self.step["pin"] = mod.binding(self.r, self.step)

    def reject(self, raw=None):
        expected = deepcopy(self.r)
        with self.assertRaises(ValueError):
            mod.repair(self.r, [self.step], raw or self.raw)
        self.assertEqual(expected, self.r)

    def test_existing_hold_becomes_supported(self):
        self.make()
        event, = mod.repair(self.r, [self.step], self.raw)
        self.assertEqual(event["assessment"], self.step["claim"])
        self.assertEqual(self.r["document"]["document_type"], "other")
        self.assertEqual(self.r["qualifications"][0]["support"], "well_supported")
        self.assertNotIn("null_reason", self.r["qualifications"][0])
        self.reject()

    def test_judgments_are_archived_subjects(self):
        self.make(legal=True)
        old = deepcopy(self.r)
        event, = mod.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["entries"], old["entries"])
        self.assertEqual(self.r["qualifications"][0], old["qualifications"][0])
        self.assertEqual(self.r["reasoning"][0], old["reasoning"][0])
        self.assertEqual(self.r["qualifications"][1]["targets"], [self.target])
        self.assertEqual(event["prior"], "legal_record")
        self.assertEqual(self.r["document"]["document_type"], "other")

    def test_requires_tag_and_presence(self):
        self.make(tag="@tablet")
        self.reject()
        self.make()
        self.step["anchors"].pop()
        self.bind()
        self.reject()

    def test_requires_supported_judgment_context(self):
        self.make(legal=True)
        self.r["qualifications"][0]["support"] = "unresolved"
        self.bind()
        self.reject()
        self.make(legal=True)
        self.step["anchors"].pop()
        self.bind()
        self.reject()

    def test_stale_witness_or_plan(self):
        self.make()
        self.reject(self.raw + b" ")
        self.step["text"] = "Another interpretation."
        self.reject()

    def test_inventory_and_partial_are_excluded(self):
        self.make()
        self.r["document"]["document_type"] = self.step["prior"] = "inventory"
        self.bind()
        self.reject()
        self.make()
        self.r["document"]["coverage"]["status"] = "partial"
        self.bind()
        self.reject()
