from copy import deepcopy
from unittest import TestCase
from maintenance import account_frames
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class AccountFramesTests(TestCase):
    def setUp(self):
        self.raw = (b"&P123456 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. szunigin 2(asz) gur\n2. sza3-bi-ta\n3. 1(asz) gur\n"
                    b"4. szunigin 1(asz) gur\n5. zi-ga\n")
        b = RecordBuilder("P123456", self.raw, document_type="account")
        b.coverage("complete")
        self.r = r = b.record
        keys = [b.anchor(i, 0, n) for i, n in enumerate((3, 1, 2, 3, 1), 5)]
        opening, cue, posting, recap, issue = keys
        r["entries"].extend([
            dict(id="e1", kind="total", part_id="part1", evidence=[opening]),
            dict(id="e2", kind="detail", part_id="part1", evidence=[posting],
                 measurements=[dict(id="m1")]),
            dict(id="e3", kind="total", part_id="part1", evidence=[recap],
                 membership=dict(id="ms1", state="complete", member_measurement_ids=["m1"]))])
        qid = b.qualify([dict(record_id="ms1", field="/member_measurement_ids")],
                        "well_supported", ["meaning"], "Complete outflow panel.", keys)
        self.step = dict(base="e1", close="e3", cue=cue, issue=issue, grounds=[qid],
                         scope=["e1", "e2", "e3"], text="One outflow panel.")
        self.pin()

    def pin(self):
        self.step.pop("pin", None)
        self.step["prior"] = digest(encode(self.r))
        self.step["pin"] = digest(encode(self.step))

    def reject(self):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            account_frames.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, old)

    def test_existing_membership_survives(self):
        old = deepcopy(self.r["entries"])
        account_frames.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["entries"], old)
        self.assertEqual(self.r["relations"][0]["scope_refs"], ["e1", "e2", "e3"])
        self.reject()

    def test_stale_plan(self):
        self.step["scope"].reverse()
        self.reject()

    def test_partial_membership(self):
        self.r["entries"][2]["membership"]["state"] = "partial"
        self.pin()
        self.reject()

    def test_wrong_caption(self):
        self.step["cue"] = self.step["issue"]
        self.pin()
        self.reject()

    def test_outside_posting(self):
        self.r["entries"][1]["evidence"] = self.r["entries"][0]["evidence"]
        self.pin()
        self.reject()
