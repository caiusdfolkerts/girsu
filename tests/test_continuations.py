from copy import deepcopy
from unittest import TestCase

from maintenance import continuations
from maintenance.storage import digest, encode
from maintenance.validator import local_index


def anchor(key, line, left, end):
    return dict(id=key, spans=[dict(line=line, token_start=left, token_end=end)])


class ContinuationTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 2(asz) gur\n2. sze szuku-ra\n"
        self.item = dict(id="i", designation=None, native_term_id=None, type_id="barley")
        self.amount = dict(id="m", function="amount", subject_ref="i",
                           adopted=dict(dimension="capacity", components=dict(gur="2")),
                           expression=dict(id="ex", terms=[dict(id="t", evidence=["term"])]))
        self.entry = dict(id="e", kind="detail", part_id="p", evidence=["row", "caption"],
                          measurements=[self.amount], items=[self.item])
        self.note = dict(id="r", text="The grain caption supports barley.", evidence_refs=["row"])
        self.q = dict(id="q", targets=[dict(record_id="i", field="/type_id")],
                      support="well_supported", reasoning_ref="r")
        self.anchors = [anchor("row", 2, 0, 2), anchor("term", 2, 0, 1), anchor("caption", 3, 0, 2)]
        self.record = dict(document=dict(source_id="P999998", evidence=self.anchors,
                                         source_version=dict(bytes=len(self.raw), sha256=digest(self.raw))),
                           entries=[self.entry], qualifications=[self.q], reasoning=[self.note],
                           relations=[])
        self.step = dict(item="i", measure="m", entry="e", line=2, clause="1. 2(asz) gur",
                         caption="2. sze szuku-ra", word="sze", pos=0, context=["e"], existing=[],
                         notes={"r": digest(encode([self.q, self.note]))},
                         subjects=digest(encode([self.amount])), item_binding=digest(encode(self.item)),
                         binding=digest(encode(["detail", "p", self.amount])),
                         reason="The grain noun heads the following allowance description.")

    def apply(self):
        return continuations.repair(self.record, [self.step], self.raw)

    def test_select_own_continuation_and_retain_amount(self):
        amount = deepcopy(self.amount)
        edits = self.apply()
        self.assertEqual(self.amount, amount)
        self.assertEqual(self.item["native_term_id"], "atf:sze")
        self.assertEqual(self.item["designation"], ["word_i"])
        self.assertEqual(self.anchors[-1], anchor("word_i", 3, 0, 1))
        self.assertEqual(self.note["evidence_refs"], ["row", "word_i"])
        self.assertEqual(edits[0]["prior"], None)
        with self.assertRaises(ValueError):
            self.apply()

    def test_reuse_existing_noun(self):
        self.anchors.append(anchor("noun", 3, 0, 1))
        self.step["existing"] = ["noun"]
        self.assertFalse(self.apply()[0]["added"])
        self.assertEqual(self.item["designation"], ["noun"])
        self.assertEqual(len(self.anchors), 4)

    def test_reject_crossing_and_stale_bindings(self):
        for changed in (dict(line=3), dict(pos=1), dict(context=[]), dict(binding="stale"),
                        dict(item_binding="stale"), dict(subjects="stale"), dict(notes={"r": "stale"})):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                continuations.repair(self.record, [dict(self.step, **changed)], self.raw)
        self.raw = self.raw.replace(b"2. sze", b"1. sze")
        self.record["document"]["source_version"].update(sha256=digest(self.raw))
        self.step["caption"] = "1. sze szuku-ra"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertIsNone(self.item["designation"])

    def test_refuse_competing_claims_and_repeated_postings(self):
        self.q["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()
        self.q["support"] = "well_supported"
        self.record["relations"].append(dict(id="rep", type="repeated_representation", members=["m", "m2"]))
        with self.assertRaises(ValueError):
            self.apply()
        self.record["relations"].clear()
        self.entry["items"].append(dict(id="other", designation=["caption"]))
        with self.assertRaises(ValueError):
            self.apply()
        self.assertIsNone(self.item["designation"])

    def test_local_silver_word_is_distinct_from_sze_unit(self):
        self.raw = b"&P999998 = Example\n1. 2(disz) sze ku3-babbar\n"
        self.record["document"]["source_version"].update(bytes=len(self.raw), sha256=digest(self.raw))
        self.anchors[:] = [anchor("row", 2, 0, 3), anchor("term", 2, 0, 1)]
        self.entry["evidence"] = ["row"]
        self.item["type_id"] = "silver"
        self.amount["adopted"] = dict(dimension="mass", components={"atf:sze": "2"})
        self.note["text"] = "This is a silver mass expression."
        self.step.update(clause="1. 2(disz) sze ku3-babbar", caption=None, word="ku3-babbar",
                         pos=2, notes={"r": digest(encode([self.q, self.note]))},
                         subjects=digest(encode([self.amount])), item_binding=digest(encode(self.item)),
                         binding=digest(encode(["detail", "p", self.amount])),
                         reason="The silver noun follows the weight in sze.")
        self.apply()
        self.assertEqual(self.item["native_term_id"], "atf:ku3-babbar")
        self.assertEqual(local_index(self.record)["word_i"], anchor("word_i", 2, 2, 3))
