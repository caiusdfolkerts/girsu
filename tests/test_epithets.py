from unittest import TestCase
from unittest.mock import patch

from maintenance import epithets
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class EpithetTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = test\n@tablet\n1. szul-gi\n2. nita kal-ga\n3. lugal uri5{ki}-ma\n"
        b = RecordBuilder("P999998", self.raw, document_type="other")
        self.r = r = b.record
        name, epithet, area = b.anchor(3, 0, 1), b.anchor(4, 0, 2), b.anchor(5, 0, 2)
        r["mentions"] = [dict(id="m1", kind="person", literal="szul-gi", part_id="p1",
                              evidence=[name], search_form="szul-gi")]
        r["entries"] = [dict(id="e1", part_id="p1")]
        r["relations"] = [
            dict(id="r1", type="unclassified", subject_id="e1", native_label="nita kal-ga",
                 evidence=[epithet], value=dict(code="unclassified", native_term="nita kal-ga")),
            dict(id="r2", type="title", subject_id="m1", evidence=[area],
                 value=dict(code="unclassified", native_term="lugal uri5{ki}-ma")),
        ]
        self.plan = [dict(relation="r1", line=4, host="e1", bearer="m1", basis=[], reason="Test epithet.")]

    def apply(self):
        pins = {"P999998": (digest(encode(self.r)), self.plan)}
        with patch.object(epithets, "decisions", return_value=pins):
            return epithets.repair(self.r, self.plan, self.raw)

    def test_native_epithet_keeps_its_context(self):
        edit, = self.apply()
        ix = local_index(self.r)
        self.assertEqual(ix["r1"]["type"], "unclassified")
        self.assertEqual(ix["r1"]["subject_id"], "m1")
        self.assertEqual(ix["r1"]["scope_refs"], ["e1"])
        self.assertEqual(ix[edit["assessment"]]["support"], "well_supported")

    def test_other_part_cannot_supply_the_name(self):
        self.r["entries"][0]["part_id"] = "p2"
        with self.assertRaisesRegex(ValueError, "changed epithet"):
            self.apply()

    def test_kingship_requires_the_same_bearer(self):
        self.r["relations"][1]["subject_id"] = None
        with self.assertRaisesRegex(ValueError, "royal context"):
            self.apply()
