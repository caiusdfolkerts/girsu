from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import supplied_parties
from maintenance.author import RecordBuilder
from maintenance.storage import digest
from maintenance.validator import local_index


class SuppliedPartyTests(TestCase):
    def make(self):
        raw = (b"&P999998 = test\n@tablet\n1. sze szuku-ra engar\n"
               b"2. [2(disz)] sze szuku-ra [engar]\n")
        ed = RecordBuilder("P999998", raw, document_type="account")
        r = ed.record
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                         line_ranges=[dict(start=2, end=5)])]
        ev = ed.anchor(4, 3, 4)
        label = ed.mention("collective", [ev], "tablet", "engar")
        refs = [ed.anchor(4, 0, 4)]
        p = ed.link(label, "beneficiary", refs)
        r["entries"].append(dict(id="e1", kind="detail", part_id="tablet", evidence=refs, participants=[p]))
        ed.qualify([dict(record_id=label, field="/search_form")], "well_supported",
                   ["meaning"], "Retain the farmer label for this occurrence.", [ev])
        actor = dict(mention=label, kind="collective", literal="[engar]", line=4,
                     marks=[[3, 4, "[engar]", "restored"]], links=[["e1", p["id"], "beneficiary"]])
        step = dict(id="farmers", actors=[actor], lines=[3, 4],
                    text="The intact farmer label supports the collective in the matching ration formula.")
        step["pin"] = supplied_parties._pin(r, local_index(r), step)
        return r, step, raw

    def test_only_the_supplied_designation_supports_the_party(self):
        r, step, raw = self.make()
        before = deepcopy(r)
        event, = supplied_parties.repair(r, [step], raw)
        q = local_index(r)[event["assessment"]]
        self.assertEqual(q["targets"], [dict(record_id=k, field=f) for k, f in
                                       [("m1", "/kind"), ("link1", "/ref"), ("link1", "/role")]])
        self.assertEqual(q["reading_marks"], [dict(condition="restored", evidence_ref="ev1")])
        self.assertEqual(r["qualifications"][0], before["qualifications"][0])
        self.assertEqual(r["entries"], before["entries"])
        self.assertEqual(r["mentions"], before["mentions"])
        self.assertEqual(r["document"]["important_uncertainty"], [])
        with self.assertRaises(ValueError):
            supplied_parties.repair(r, [step], raw)

    def test_an_independent_restored_number_is_insufficient(self):
        r, step, raw = self.make()
        step["actors"][0]["marks"] = [[0, 1, "[2(disz)]", "restored"]]
        step["pin"] = supplied_parties._pin(r, local_index(r), step)
        with self.assertRaises(ValueError):
            supplied_parties.repair(r, [step], raw)

    def test_changed_roles_and_duplicate_claims_fail_before_insertion(self):
        r, step, raw = self.make()
        for plan, original in (([step, step], raw), ([step], raw + b"\n"),
                               ([step, dict(step, id="changed")], raw)):
            before = deepcopy(r)
            with self.assertRaises(ValueError):
                supplied_parties.repair(r, plan, original)
            self.assertEqual(r, before)
        r["entries"][0]["participants"][0]["role"] = "recipient"
        with self.assertRaises(ValueError):
            supplied_parties.repair(r, [step], raw)

    def test_correspondence_uses_exact_separate_witness(self):
        r, step, raw = self.make()
        peer = b"&P999997 = other\n@tablet\n1. sze szuku-ra engar\n"
        version = dict(sha256=digest(peer), bytes=len(peer), encoding="utf-8")
        step["peers"] = [["P999997", version, [[3, ["sze", "szuku-ra", "engar"]]]]]
        step["pin"] = supplied_parties._pin(r, local_index(r), step)
        with patch.object(supplied_parties, "_sources", return_value={("P999997", digest(peer)): peer}):
            changed = deepcopy(step)
            changed["peers"][0][2][0][1][-1] = "ugula"
            changed["pin"] = supplied_parties._pin(r, local_index(r), changed)
            with self.assertRaises(ValueError):
                supplied_parties.repair(r, [changed], raw)
            event, = supplied_parties.repair(r, [step], raw)
        src, = r["supporting_sources"]
        self.assertEqual(src["source_id"], "P999997")
        self.assertEqual(event["comparisons"], [src["evidence"][0]["id"]])
