from copy import deepcopy
from unittest import TestCase

from maintenance import supplied
from maintenance.author import RecordBuilder


class Restorations(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. 1(disz) [ur-ki]\n2. uri{ki}-<sze3> gen-na\n"
        b = RecordBuilder("P999998", self.text)
        self.anchor = b.anchor(2, 1, 2)
        self.mention = b.mention("person", [self.anchor], "body", "ur-ki")
        self.target = dict(record_id=self.mention, field="/search_form")
        self.step = dict(targets=[[self.mention, "/search_form", "ur-ki"]],
                         marks=[[2, 1, 2, "[ur-ki]", "restored"]], refs=[self.anchor],
                         text="The personal key relies on the editorial supply.", premises=[])
        self.b = b

    def apply(self):
        return supplied.repair(self.b.record, [self.step], self.text)

    def test_exact_key_and_literal_survive(self):
        before = deepcopy(self.b.record)
        self.apply()
        self.assertEqual(self.b.record["mentions"], before["mentions"])
        self.assertEqual(self.b.record["document"], before["document"])
        q, = self.b.record["qualifications"]
        self.assertEqual(q["targets"], [self.target])
        self.assertEqual(q["reading_marks"], [dict(evidence_ref=self.anchor, condition="restored")])
        self.assertEqual(self.b.record["reasoning"][0]["evidence_refs"], [self.anchor])
        with self.assertRaisesRegex(ValueError, "assessed"):
            self.apply()

    def test_share_only_compatible_assessment(self):
        claim = self.b.qualify([dict(record_id=self.mention, field="/kind")], "well_supported",
                               ["meaning"], "Supplied person and name.", [self.anchor])
        self.step["extend"] = claim
        q, = self.b.record["qualifications"]
        q["support"] = "ambiguous"
        with self.assertRaisesRegex(ValueError, "competing"):
            self.apply()
        q["support"] = "well_supported"
        self.apply()
        self.assertEqual(len(self.b.record["qualifications"]), 1)
        self.assertEqual(q["impact"], ["meaning", "evidence_dependence"])
        self.assertEqual(q["targets"][-1], self.target)

    def test_wrong_form_mark_or_original(self):
        self.step["marks"][0][-1] = "queried"
        with self.assertRaisesRegex(ValueError, "notation"):
            self.apply()
        self.step["targets"][0][-1] = "ur"
        with self.assertRaisesRegex(ValueError, "changed"):
            self.apply()
        self.text += b"\n"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.apply()
