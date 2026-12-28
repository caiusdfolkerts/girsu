from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import docket_parties as replay
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class DocketParties(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n@tablet\n1. {kusz}du10-gan sza3-bi su-ga\n"
                    b"2. kiszib3 a-tu\n3. u3 ba-zi\n@seal 1\n1. ur-ba-ba6\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        self.r["document"]["parts"] = [
            dict(id="tab", kind="tablet", line_ranges=[dict(start=2, end=6)]),
            dict(id="seal", kind="seal", line_ranges=[dict(start=6, end=8)])]
        header = b.anchor(3, 0, 3)
        captions = [b.anchor(n, 0, 2) for n in (4, 5)]
        people = [b.mention("person", [b.anchor(n, 1, 2)], "tab", name)
                  for n, name in [(4, "a-tu"), (5, "ba-zi")]]
        self.owner = b.mention("person", [b.anchor(7, 0, 1)], "seal", "ur-ba-ba6")
        self.r["entries"].append(dict(id="e1", kind="detail", part_id="tab",
                                      evidence=[header], participants=[]))
        self.links = self.r["entries"][0]["participants"]
        for i, person in enumerate(people):
            self.links.append(b.link(person, "unclassified", captions[:i + 1], native_label="kiszib3"))
        q = b.qualify([dict(record_id="e1", field="/kind")], "well_supported", ["meaning"],
                      "The docket identifies both named parties.", [header] + captions)
        self.plan = [dict(claim=q, entry="e1", header=[header],
                          links=[[p["id"], n] for p, n in zip(self.links, (4, 5))],
                          reason="The coordinated names share the documentary attribution.")]
        self.ix = local_index(self.r)

    def apply(self):
        pin = (digest(encode(self.r)), deepcopy(self.plan))
        with patch.object(replay, "decisions", return_value={"P999998": pin}):
            return replay.repair(self.r, self.plan, self.raw)

    def reject(self):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, prior)

    def test_native_markers_follow_both_body_occurrences(self):
        mentions = deepcopy(self.r["mentions"])
        self.apply()
        self.assertEqual(mentions, self.r["mentions"])
        links = self.r["entries"][0]["participants"]
        self.assertEqual([p["role"] for p in links], ["document_party"] * 2)
        for p, marker in zip(links, self.r["relations"], strict=True):
            self.assertEqual(marker["subject_id"], p["ref"])
            self.assertEqual(marker["scope_refs"], ["e1"])
            self.assertEqual(marker["evidence"], p["evidence"])
            self.assertNotEqual(p["ref"], self.owner)
        self.reject()

    def test_legend_is_not_a_body_party(self):
        self.links[1]["ref"] = self.owner
        self.reject()

    def test_missing_locus_or_detached_marker(self):
        self.links[1]["evidence"].pop(0)
        self.reject()

    def test_competing_participant_reading(self):
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject()

    def test_changed_role_or_order(self):
        self.links[0]["role"] = "recipient"
        self.reject()
        self.links[0]["role"] = "unclassified"
        self.plan[0]["links"].reverse()
        self.reject()

    def test_other_document_or_measured_posting(self):
        row = self.r["entries"][0]
        row["action"] = dict(type="document_requirement", state="intended")
        self.reject()
        del row["action"]
        row["measurements"] = [dict(id="amount")]
        self.reject()
