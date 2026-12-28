from copy import deepcopy
from unittest import TestCase

from maintenance import citations
from maintenance.storage import digest


class CitationTests(TestCase):
    def setUp(self):
        self.raw = b"&P123456 = Test\n#atf: lang sux\n@tablet\n@obverse\n1. 1(asz) sze\n2. szu ba-ti\n"
        witness = dict(bytes=len(self.raw), sha256=digest(self.raw))
        anchors = [dict(id=key, spans=[dict(line=n, token_start=0, token_end=end)])
                   for key, n, end in (("a", 5, 2), ("b", 6, 2), ("c", 6, 1))]
        doc = dict(source_id="P123456", source_version=witness, evidence=anchors)
        self.action = dict(id="verb", type="receipt", evidence=["b"])
        self.claim = dict(id="q", reasoning_ref="why", support="well_supported",
                          targets=[dict(record_id="verb", field="/type")])
        self.prefix = "Inherited source-local interpretation retained: "
        self.reason = dict(id="why", text=self.prefix + "Barley received.",
                           evidence_refs=["a"], premise_refs=[])
        self.r = dict(document=doc, qualifications=[self.claim], reasoning=[self.reason],
                      entries=[dict(id="entry", action=self.action)])
        self.step = dict(reason="why", claim="q", prior=["a"], actions=[["verb", "receipt", ["b"]]],
                         add=[["b", [6], "szu ba-ti"]])

    def apply(self):
        return citations.repair(self.r, [self.step], self.raw)

    def test_heading_alone_is_not_an_explanation(self):
        self.assertFalse(list(citations.errors(self.r)))
        for text in (" ", self.prefix, "Source-local inherited interpretation:"):
            self.reason["text"] = text
            self.assertEqual(list(citations.errors(self.r)), ["empty reasoning why"])

    def test_only_extend_the_summary(self):
        expected = deepcopy(self.r)
        expected["reasoning"][0]["evidence_refs"].append("b")
        self.assertEqual(self.apply(), [dict(id="why", added=["b"])])
        self.assertEqual(self.r, expected)
        with self.assertRaises(ValueError):
            self.apply()

    def test_existing_full_line_includes_narrow_predicate(self):
        self.action["evidence"] = ["a", "b", "c"]
        self.step["actions"][0][-1] = ["a", "b", "c"]
        self.reason["text"] = "Source-local inherited interpretation: Receipt."
        self.apply()
        self.assertEqual(self.reason["evidence_refs"], ["a", "b"])

    def test_only_empty_heading_can_receive_text(self):
        self.step["text"] = "The szu ba-ti clause records receipt of the barley."
        with self.assertRaises(ValueError):
            self.apply()
        self.reason["text"] = self.prefix
        self.assertEqual(self.apply()[0]["prior"], self.prefix)
        self.assertEqual(self.reason["text"], self.step["text"])

    def test_reject_other_context_and_changed_bindings(self):
        for obj, change in (
                (self.claim, dict(support="ambiguous")),
                (self.reason, dict(text="A separate assessment of the purpose.")),
                (self.reason, dict(premise_refs=["entry"])),
                (self.action, dict(type="issue")),
                (self.step, dict(add=[["b", [5], "szu ba-ti"]])),
                (self.step, dict(add=[["b", [6], "zi-ga"]])),
                (self.step, dict(add=[]))):
            before = obj.copy()
            obj.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.apply()
            obj.update(before)
        self.raw += b"\n"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.apply()

    def test_comparison_adds_only_the_reviewed_evidence(self):
        self.claim["targets"] = [dict(record_id="m", field="/search_form")]
        step = dict(reason="why", claim="q", before=self.reason["text"], prior=["a"],
                    refs=["a", "b"], text="The other spelling occurs in the receipt.",
                    literals={"b": "szu ba-ti"})
        for change in (dict(literals={"b": "other"}), dict(prior=["c"]), dict(refs=["a", "b", "b"]),
                       dict(text=" "), dict(claim="other"), dict(before="other")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                citations.matches(deepcopy(self.r), [dict(step, **change)], self.raw)
        claims = deepcopy(self.r["qualifications"])
        citations.matches(self.r, [step], self.raw)
        self.assertEqual(self.reason["evidence_refs"], ["a", "b"])
        self.assertEqual(self.r["qualifications"], claims)

    def test_correct_template_keeps_earlier_evidence(self):
        old = self.reason["text"]
        text = "The receipt predicate on the second line is intact."
        for refs in (["b"], ["a", "missing"], ["a", "a"]):
            with self.assertRaises(ValueError):
                citations.context(self.r, [["why", old, text, ["a"], refs]], self.raw)
        step = ["why", old, text, ["a"], ["a", "b"]]
        citations.context(self.r, [step], self.raw)
        self.assertEqual(self.reason["text"], text)
        self.assertEqual(self.reason["evidence_refs"], ["a", "b"])
        with self.assertRaises(ValueError):
            citations.context(self.r, [step], self.raw)
