from copy import deepcopy
from unittest import TestCase

from maintenance import silver_words
from maintenance.storage import digest
from maintenance.validator import local_index


def anchor(key, line, left, end):
    return dict(id=key, spans=[dict(line=line, token_start=left, token_end=end)])


class SilverWordsTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 1(disz) gin2 ku3-babbar\n2. 4(disz) sze ku3\n"
        self.item = dict(id="i", designation=["head"], native_term_id="atf:ku3-babbar", type_id="silver")
        self.amount = dict(id="m", function="amount", subject_ref="i",
                           adopted=dict(dimension="mass", components={"atf:sze": "4"}),
                           expression=dict(id="ex", rule="native_vector",
                                           terms=[dict(id="t", evidence=["term"])]))
        self.entry = dict(id="e", kind="detail", part_id="p", evidence=["row"],
                          measurements=[self.amount], items=[self.item])
        self.anchors = [anchor("row", 3, 0, 3), anchor("term", 3, 0, 1), anchor("head", 2, 2, 3)]
        self.amount["evidence"] = ["row"]
        self.record = dict(document=dict(source_id="P999998", evidence=self.anchors,
                                         source_version=dict(bytes=len(self.raw), sha256=digest(self.raw))),
                           entries=[self.entry], qualifications=[], reasoning=[], relations=[])
        self.step = dict(item="i", measure="m", entry="e", line=3, clause="2. 4(disz) sze ku3",
                         caption="row", pos=2, prior=["head"], prior_spans=deepcopy(self.anchors[-1]["spans"]),
                         assessments=[], signature=silver_words._signature(self.amount),
                         reason="The last word is the local silver designation.")

    def apply(self):
        return silver_words.repair(self.record, [self.step], self.raw)

    def test_select_local_noun_and_retain_weight(self):
        amount = deepcopy(self.amount)
        edits = self.apply()
        self.assertEqual(self.amount, amount)
        self.assertEqual(self.item["native_term_id"], "atf:ku3")
        self.assertEqual(self.item["designation"], ["silver_word_i"])
        self.assertEqual(local_index(self.record)["silver_word_i"], anchor("silver_word_i", 3, 2, 3))
        self.assertEqual(edits[0]["prior"], ["head"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_stale_or_occupied_selection(self):
        for changed in (dict(pos=1), dict(signature="stale"), dict(prior_spans=[]), dict(caption="head")):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                silver_words.repair(self.record, [dict(self.step, **changed)], self.raw)
        self.entry["items"].append(dict(id="other", designation=["row"]))
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.item["designation"], ["head"])

    def test_reject_disputed_or_repeated_amount(self):
        self.record["relations"].append(dict(id="rep", type="repeated_representation", members=["m", "m2"]))
        with self.assertRaises(ValueError):
            self.apply()
        self.record["relations"].clear()
        self.record["qualifications"].append(dict(id="q", support="ambiguous",
                                                  targets=[dict(record_id="m", field="/adopted")]))
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.item["designation"], ["head"])
