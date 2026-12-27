from copy import deepcopy
import unittest

from maintenance import classifications
from maintenance.storage import digest


class ClassificationTests(unittest.TestCase):
    def setUp(self):
        self.text = b"&P000001 = Test\n1. ugula\n2. zi-ga\n3. kaskal-sze3\n"
        self.role = dict(id="p", role="associated_person", ref="m")
        self.action = dict(id="a", type="issue", state="source_asserts_completed", evidence=["e3"])
        self.purpose = dict(id="t", category="other", native_term="kaskal-sze3", evidence=["e4"])
        self.entry = dict(id="detail", participants=[self.role], action=self.action,
                          purposes=[dict(id="link", ref="t")])
        self.title = dict(id="r", subject_id="m", type="title",
                          value=dict(code="overseer", native_term="ugula"))
        self.q = dict(id="q1", support="well_supported", targets=[dict(record_id="r", field="/value")])
        self.record = dict(
            document=dict(source_id="P000001", purposes=[self.purpose],
                          source_version=dict(sha256=digest(self.text), bytes=len(self.text)),
                          evidence=[dict(id=f"e{i}", spans=[dict(line=i, token_start=0, token_end=1)])
                                    for i in [2, 3, 4]]),
            entries=[self.entry], mentions=[dict(id="m")], relations=[self.title],
            qualifications=[self.q])
        self.changes = [
            ["state", "a", "source_asserts_completed", "stated", "balance", "Outlay before deficit."],
            ["role", "p", "associated_person", "supervisor", "implicit_q1", "Extend the inferred office."],
            ["purpose", "t", "other", "travel_provision", "travel", "The journey package."]]

    def apply(self):
        return classifications.repair(self.record, self.changes, self.text)

    def test_scoped_updates_and_inference_target(self):
        expected = deepcopy(self.record)
        self.assertEqual(len(self.apply()), 3)
        expected["entries"][0]["participants"][0]["role"] = "supervisor"
        expected["entries"][0]["action"]["state"] = "stated"
        expected["qualifications"][0]["targets"].append(dict(record_id="p", field="/role"))
        expected["document"]["purposes"][0]["category"] = "travel_provision"
        self.assertEqual(self.record, expected)

    def test_conflicting_scope_or_branch_rejected(self):
        for key, field in [("detail", "action"), ("detail", "participants"), ("p", "ref"),
                           ("p", "role"), ("t", "category"), ("a", "state")]:
            for support in ("ambiguous", "well_supported"):
                with self.subTest(key=key, field=field, support=support):
                    record = deepcopy(self.record)
                    q = dict(id="q2", support=support, targets=[dict(record_id=key, field="/" + field)])
                    if support == "well_supported":
                        q["alternatives"] = dict(options=[])
                    record["qualifications"].append(q)
                    with self.assertRaises(ValueError):
                        classifications.repair(record, self.changes, self.text)

    def test_office_of_another_person(self):
        self.title["subject_id"] = "someone_else"
        with self.assertRaisesRegex(ValueError, "bearer"):
            self.apply()

    def test_second_party_is_not_silently_removed(self):
        self.entry["participants"].append(dict(id="p2", role="document_party", ref="m"))
        with self.assertRaisesRegex(ValueError, "competing"):
            self.apply()

    def test_unrelated_evidence(self):
        self.action["evidence"] = ["e4"]
        with self.assertRaisesRegex(ValueError, "expenditure"):
            self.apply()

    def test_an_unlinked_purpose(self):
        self.entry.pop("purposes")
        with self.assertRaisesRegex(ValueError, "linked"):
            self.apply()
