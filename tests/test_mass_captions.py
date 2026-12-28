from copy import deepcopy
from unittest import TestCase

from maintenance import mass_captions
from maintenance.storage import digest, encode


def anchor(key, line, left, end):
    return dict(id=key, spans=[dict(line=line, token_start=left, token_end=end)])


class MassCaptionTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 1(u) 8(disz) 1/2(disz) gin2\n2. ku3 bala-sze3\n"
        self.item = dict(id="i", designation=None, native_term_id=None, type_id="silver")
        self.amount = dict(id="m", function="amount", subject_ref="i", evidence=["row"],
                           adopted=dict(dimension="mass", components=dict(gin2="37/2")),
                           expression=dict(id="ex", terms=[dict(id="t", evidence=["term"])]))
        self.entry = dict(id="e", kind="detail", part_id="p", evidence=["row"],
                          measurements=[self.amount], items=[self.item])
        self.anchors = [anchor("row", 2, 0, 4), anchor("term", 2, 0, 3), anchor("caption", 3, 0, 2)]
        self.q = dict(id="q", support="well_supported", targets=[dict(record_id="i", field="/type_id")])
        self.rel = dict(id="rel", subject_id="e", type="unclassified", native_label="ku3 bala-sze3",
                        evidence=["caption"])
        self.record = dict(document=dict(source_id="P999998", evidence=self.anchors,
                                         source_version=dict(bytes=len(self.raw), sha256=digest(self.raw))),
                           entries=[self.entry], qualifications=[self.q], reasoning=[], relations=[self.rel])
        self.step = dict(item="i", measure="m", entry="e", line=2, clause="1. 1(u) 8(disz) 1/2(disz) gin2",
                         caption="caption", word="ku3", prior=None, binding=digest(encode(self.amount)),
                         reason="The silver word begins the next numbered line.")

    def apply(self):
        return mass_captions.repair(self.record, [self.step], self.raw)

    def test_only_own_silver_clause(self):
        prior = deepcopy(self.rel)
        self.apply()
        self.assertEqual(self.rel, prior)
        self.assertEqual(self.item["native_term_id"], "atf:ku3")
        self.assertEqual(self.anchors[-1], anchor("mass_word_i", 3, 0, 1))
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_changed_relation_and_scope(self):
        self.rel["subject_id"] = "other"
        with self.assertRaises(ValueError):
            self.apply()
        self.rel["subject_id"] = "e"
        self.q["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertIsNone(self.item["designation"])
