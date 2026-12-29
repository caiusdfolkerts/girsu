from copy import deepcopy
from unittest import TestCase

from maintenance import elided_gur
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ElidedGurTests(TestCase):
    def fixture(self, clause="1(u) a2 [hun-ga2]", other="1(gesz2) gur a2 hun-ga2"):
        self.raw = f"&P999998 = test\n@tablet\n1. {clause}\n2. {other}\n".encode()
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        num = editor.anchor(3, 0, 1)
        ref = editor.anchor(3, 0, len(clause.split()))
        parallel = editor.anchor(4, 0, len(other.split()))
        self.record = editor.record
        term = dict(id="term", number="10", unit="gur", op="add", evidence=[num])
        self.measure = dict(id="m", function="amount", evidence=[ref],
                            expression=dict(id="expr", terms=[term], rule="native_vector"),
                            adopted=dict(components={"gur": "10"}, dimension="capacity", standard_ref=None))
        self.record["entries"].append(dict(id="entry", kind="detail", measurements=[self.measure]))
        self.step = dict(measure="m", term="term", anchors=[[ref, 3, clause], [parallel, 4, other]],
                         marks=[[3, 2, 3, "[hun-ga2]", "restored"]], text="Gur follows the parallel wage.")
        self.step["pin"] = elided_gur.binding(self.record["document"], local_index(self.record), self.step)

    def apply(self):
        return elided_gur.repair(self.record, [self.step], self.raw)

    def test_scopes_and_mark(self):
        self.fixture()
        before = deepcopy(self.measure)
        event, = self.apply()
        self.assertEqual(self.measure, before)
        index = local_index(self.record)
        claim = index[event["claim"]]
        self.assertEqual(claim["targets"], [dict(record_id="term", field="/unit"),
                                            dict(record_id="m", field="/adopted/components/gur")])
        self.assertEqual(claim["impact"], ["evidence_dependence"])
        mark, = claim["reading_marks"]
        self.assertEqual(mark["condition"], "restored")
        self.assertEqual(index[mark["evidence_ref"]]["spans"], [dict(line=3, token_start=2, token_end=3)])
        with self.assertRaisesRegex(ValueError, "already assessed"):
            self.apply()

    def test_no_unit_import_or_context_drift(self):
        self.fixture(other="1(gesz2) a2 hun-ga2")
        with self.assertRaisesRegex(ValueError, "local gur basis"):
            self.apply()
        self.fixture(clause="1(u) a2 [hun-ga2] gur")
        with self.assertRaisesRegex(ValueError, "local gur basis"):
            self.apply()
        self.fixture()
        self.measure["adopted"] = None
        with self.assertRaisesRegex(ValueError, "native quantity"):
            self.apply()
        self.fixture()
        self.step["anchors"][1][1] = 3
        with self.assertRaisesRegex(ValueError, "changed context"):
            self.apply()
        self.fixture()
        self.step["text"] = "Assign a new designation."
        with self.assertRaisesRegex(ValueError, "local gur basis"):
            self.apply()
