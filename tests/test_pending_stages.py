from copy import deepcopy
from unittest import TestCase

from maintenance import pending_stages
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class PendingStagesTest(TestCase):
    def fixture(self, document=False):
        words = "kiszib3 ur-dun tum3-dam" if document else "su-su-dam"
        self.raw = f"&P999999 = Example\n1. 1(asz) sze gur\n2. {words}\n".encode()
        b = RecordBuilder("P999999", self.raw)
        head = b.anchor(3, 0, len(words.split()))
        mark = b.anchor(3, 2, 3) if document else head
        self.r = r = b.record
        typ = "document_requirement" if document else "obligation"
        self.entry = dict(id="posting", part_id="tablet", kind="detail", evidence=[head],
                          action=dict(id="act", type=typ, state="stated", evidence=[mark]))
        if not document:
            self.entry["measurements"] = [dict(id="amount", function="amount",
                                               evidence=[b.anchor(2, 0, 3)])]
        r["entries"].append(self.entry)
        phrase = "document still to be brought" if document else "returnable grain account"
        q = b.qualify([dict(record_id="act", field="/type")], "well_supported", ["meaning"],
                      phrase, [head])
        self.step = dict(entry="posting", family="document" if document else "return",
                         basis=q, line=3, words=words, marker=mark, phrase=phrase, reason=phrase)

    def apply(self, extra=None):
        self.step["pin"] = pending_stages.binding(self.r["document"], local_index(self.r), self.step)
        return pending_stages.repair(self.r, [self.step, *extra] if extra else [self.step], self.raw)

    def test_return_due(self):
        self.fixture()
        prior = deepcopy(self.entry)
        edit, = self.apply()
        prior["action"]["state"] = "owed"
        self.assertEqual(self.entry, prior)
        q = local_index(self.r)[edit["assessment"]]
        self.assertEqual(q["targets"], [dict(record_id="act", field="/state")])
        self.assertEqual(len(self.r["entries"]), 1)
        with self.assertRaises(ValueError):
            self.apply()

    def test_document(self):
        self.fixture(document=True)
        self.apply()
        self.assertEqual(self.entry["action"]["state"], "intended")
        self.assertEqual(self.entry["action"]["type"], "document_requirement")
        self.assertNotIn("measurements", self.entry)

    def test_competing_or_wrong_stage(self):
        self.fixture()
        self.entry["action"]["state"] = "source_asserts_completed"
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.r["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.r["entries"].append(dict(id="other", action=dict(id="act2", state="owed",
                type="return", evidence=self.entry["action"]["evidence"])))
        with self.assertRaises(ValueError):
            self.apply()

    def test_invalid_second_step_is_atomic(self):
        self.fixture()
        amount = self.entry["measurements"][0]["evidence"]
        self.r["entries"].append(dict(id="other", evidence=amount,
                action=dict(id="act2", type="return", state="stated", evidence=amount)))
        second = dict(self.step, entry="other", line=2, words="1(asz) sze gur")
        second["pin"] = pending_stages.binding(self.r["document"], local_index(self.r), second)
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply([second])
        self.assertEqual(self.r, before)
