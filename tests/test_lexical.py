from copy import deepcopy
from unittest import TestCase

from maintenance import lexical
from maintenance.storage import digest


class LexicalTests(TestCase):
    def setUp(self):
        self.raw = b"&P123456 = Test\n1. 2(disz) gurusz sza3-bi-ta\n"
        version = dict(sha256=digest(self.raw), bytes=len(self.raw), encoding="utf-8")
        evidence = [dict(id="ev1", spans=[dict(line=2, token_start=1, token_end=3)])]
        item = dict(id="item1", type_id="personnel", native_term_id="atf:gurusz%20sza3-bi-ta",
                    designation=["ev1"])
        entry = dict(id="entry1", items=[item], evidence=["ev1"])
        self.record = dict(document=dict(source_id="P123456", source_version=version,
                                         evidence=evidence), entries=[entry], mentions=[],
                           relations=[], qualifications=[], reasoning=[])
        self.step = dict(owner="entry1", id="item1", type="personnel",
                         prior=["ev1"], before="gurusz sza3-bi-ta", line=2,
                         spans=[dict(line=2, token_start=1, token_end=2)],
                         literal="gurusz", reason="The partitive follows the numbered class.")

    def test_select_once_and_preserve_original(self):
        original = deepcopy(self.record["document"]["evidence"][0])
        lexical.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record["document"]["evidence"][0], original)
        self.assertEqual(self.record["entries"][0]["items"][0]["native_term_id"], "atf:gurusz")
        with self.assertRaises(ValueError):
            lexical.repair(self.record, [self.step], self.raw)

    def test_requires_exact_object_and_basis(self):
        for drift in (dict(before="gurusz"), dict(type="service"), dict(line=3),
                      dict(literal="geme2"), dict(spans=[], literal=None)):
            with self.assertRaises(ValueError):
                lexical.repair(deepcopy(self.record), [dict(self.step, **drift)], self.raw)
        with self.assertRaises(ValueError):
            lexical.repair(self.record, [self.step, self.step], self.raw)
