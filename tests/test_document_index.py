from copy import deepcopy
from unittest import TestCase

from maintenance import document_index as mod
from maintenance.author import RecordBuilder


class DocumentIndexTests(TestCase):
    def make(self, words, genre):
        self.raw = ("&P999998 = test\n#atf: lang sux\n@tablet\n@obverse\n" +
                    "".join(f"{n - 4}. {word}\n" for n, word in enumerate(words, 5))).encode()
        builder = RecordBuilder("P999998", self.raw)
        builder.coverage("complete")
        builder.add("parts", dict(id="part1", kind="tablet", parent_id=None,
                                  line_ranges=[dict(start=3, end=4 + len(words))]))
        self.r = builder.record
        self.refs = [builder.anchor(n, 0, len(word.split())) for n, word in enumerate(words, 5)]
        self.target = dict(record_id="d1", field="/document_type")
        claim = builder.qualify([self.target], "unresolved", ["meaning"], "Inherited hold.",
                                self.refs[:1], null_reason="unresolved")
        self.step = dict(document="d1", claim=claim, reason=self.r["reasoning"][0]["id"],
                         result=genre, prior="Inherited hold.", text="Reviewed whole document.",
                         anchors=[[key, n, word] for n, (key, word) in enumerate(zip(self.refs, words), 5)])

    def bind(self):
        self.step["pin"] = mod.binding(self.r, self.step)

    def receipt(self):
        self.make(["1(asz) sze gur", "ki ur-{d}utu-ta", "lu2-{d}nansze", "szu ba-ti", "iti munu4-gu7"],
                  "receipt")
        self.r["mentions"].extend([dict(id="m1", kind="person"), dict(id="m2", kind="person")])
        self.r["entries"].append(dict(id="e1", kind="detail", items=[dict(id="i1")],
                                      measurements=[dict(id="amount", evidence=self.refs[:1])],
                                      participants=[dict(role="source", ref="m1", evidence=self.refs[1:2]),
                                                    dict(role="recipient", ref="m2", evidence=self.refs[2:3])],
                                      action=dict(type="receipt", state="source_asserts_completed",
                                                  evidence=self.refs[3:4])))
        self.bind()

    def reject(self, raw=None):
        expected = deepcopy(self.r)
        with self.assertRaises(ValueError):
            mod.repair(self.r, [self.step], raw or self.raw)
        self.assertEqual(self.r, expected)

    def test_receipt_reuses_only_the_genre_assessment(self):
        self.receipt()
        before = deepcopy(self.r)
        mod.repair(self.r, [self.step], self.raw)
        before["document"]["document_type"] = "receipt"
        claim = before["qualifications"][0]
        claim["support"] = "well_supported"
        del claim["null_reason"]
        before["reasoning"][0].update(text=self.step["text"], evidence_refs=self.refs)
        self.assertEqual(before, self.r)
        self.reject()

    def test_wrong_bytes_predecessor_and_plan(self):
        self.receipt()
        self.reject(self.raw + b" ")
        self.step["text"] = "Different interpretation."
        self.reject()
        self.receipt()
        self.r["entries"][0]["items"][0]["type_id"] = "oil"
        self.reject()

    def test_missing_party_or_extra_posting(self):
        self.receipt()
        self.r["entries"][0]["participants"].pop()
        self.bind()
        self.reject()
        self.receipt()
        self.r["entries"].append(dict(id="e2", kind="total"))
        self.bind()
        self.reject()

    def test_partial_or_competing_hold(self):
        self.receipt()
        self.r["document"]["coverage"]["status"] = "partial"
        self.bind()
        self.reject()
        self.receipt()
        self.r["qualifications"][0]["targets"].append(dict(record_id="e1", field="/action"))
        self.bind()
        self.reject()

    def test_incomplete_or_wrong_anchors(self):
        self.receipt()
        self.step["anchors"].pop()
        self.bind()
        self.reject()
        self.receipt()
        self.step["anchors"][2][1] = 8
        self.bind()
        self.reject()

    def test_letter_needs_address_and_command(self):
        self.make(["lu2-{d}nin-szubur-ra", "u3-na-a-du11", "sze {d}szul-gi-i3-li2",
                   "3(asz) sze gur-a-bi", "szu ha-ab-bar-re"], "letter")
        self.r["entries"].append(dict(id="e1", action=dict(state="intended", evidence=self.refs[-1:]),
                                      participants=[dict(role="document_party", evidence=self.refs[:2])]))
        self.bind()
        before = deepcopy(self.r)
        mod.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["document"]["document_type"], "letter")
        self.r = before
        self.r["entries"][0]["action"]["state"] = "source_asserts_completed"
        self.bind()
        self.reject()

    def test_account_with_embedded_receipt(self):
        self.make(["1(asz) sze gur", "szu ba-ti", "zi-ga", "nig2-ka9-ak"], "account")
        self.r["entries"].extend([dict(id="e1", action=dict(type="receipt")), dict(id="e2", kind="total")])
        self.bind()
        mod.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["document"]["document_type"], "account")
        self.assertEqual(self.r["entries"][0]["action"], {"type": "receipt"})

    def test_personnel_list_needs_counted_people_and_recap(self):
        self.make(["1(disz) a", "1(disz) b", "1(disz) c", "1(disz) d", "szunigin 4(disz) gurusz",
                   "szunigin 1(disz) gurusz muhaldim", "e2 kikken2-a gub-ba"], "personnel_list")
        self.r["entries"].extend([dict(id="e1"), dict(id="e2")])
        self.bind()
        before = deepcopy(self.r)
        mod.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["document"]["document_type"], "personnel_list")
        self.r = before
        self.step["anchors"].pop()
        self.bind()
        self.reject()
