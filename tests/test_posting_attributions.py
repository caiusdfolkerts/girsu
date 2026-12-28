from copy import deepcopy
from unittest import TestCase

from maintenance import posting_attributions
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class PostingAttributionTests(TestCase):
    def setUp(self):
        self.text = (b"&P999998 = Example\n@tablet\n1. 5(disz) gin2 ku3-babbar\n2. masz a-sza3-ga\n"
                     b"3. e2-kiszib3-ba-ta\n4. zi-zi-dam\n5. kiszib3 na-ni\n@reverse\n$ blank\n")
        b = RecordBuilder("P999998", self.text)
        self.r = b.record
        part = b.add("parts", dict(kind="tablet"))
        label = b.mention("person", [b.anchor(7, 1, 2)], part, "na-ni")
        p = dict(id="l", role="unclassified", native_label="kiszib3", ref=label, evidence=[b.anchor(7, 0, 2)])
        action = b.action("obligation", "owed", [b.anchor(6, 0, 1)])
        key = b.add("entries", dict(part_id=part, participants=[p], action=action))
        ix = local_index(self.r)
        self.plan = [dict(entry=key, link="l", line=7, pin=digest(encode([ix[key], ix[label], [], []])))]

    def test_marker_and_scope_without_new_act(self):
        before = deepcopy(self.r["entries"])
        posting_attributions.repair(self.r, self.plan, self.text)
        p, = before[0]["participants"]
        del p["native_label"]
        p["role"] = "document_party"
        self.assertEqual(before, self.r["entries"])
        marker, = self.r["relations"]
        self.assertEqual(marker["scope_refs"], [before[0]["id"]])
        self.assertEqual(marker["subject_id"], p["ref"])
        with self.assertRaises(ValueError):
            posting_attributions.repair(self.r, self.plan, self.text)

    def test_refuse_different_document_requirement_or_changed_scope(self):
        text = self.text.replace(b"zi-zi-dam", b"de6-dam")
        r = deepcopy(self.r)
        r["document"]["source_version"] = dict(sha256=digest(text), bytes=len(text))
        with self.assertRaisesRegex(ValueError, "withdrawal"):
            posting_attributions.repair(r, self.plan, text)
        self.r["entries"][0]["action"]["state"] = "source_asserts_completed"
        with self.assertRaisesRegex(ValueError, "assessment"):
            posting_attributions.repair(self.r, self.plan, self.text)
