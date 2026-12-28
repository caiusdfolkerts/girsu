import unittest
from copy import deepcopy

from maintenance import party_keys
from maintenance.author import RecordBuilder


class PartyKeyTests(unittest.TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = witness\n1. lu2-gi-na dumu ur5-bi-sze3-ra\n"
                    b"2. ba-na-gi-in\n3. ur5-bi-sze3\n")
        self.record = RecordBuilder("P999998", self.raw).record
        d = self.record["document"]
        d["parts"].append(dict(id="p", kind="tablet", line_ranges=[dict(start=1, end=5)]))
        for name, line, start in (("actor", 2, 0), ("parent", 2, 2), ("verb", 3, 0),
                                  ("second", 4, 0)):
            d["evidence"].append(dict(id=name, spans=[dict(line=line, token_start=start,
                                                             token_end=start + 1)]))
        self.record["mentions"] = [
            dict(id=key, kind="person", literal=name, search_form=name, part_id="p", evidence=[anchor])
            for key, name, anchor in (("m1", "lu2-gi-na", "actor"),
                                      ("m2", "ur5-bi-sze3-ra", "parent"),
                                      ("m3", "ur5-bi-sze3", "second"))]
        self.record["relations"] = [dict(id="r", type="child_of", subject_id="m1", object_id="m2",
                                         evidence=["actor", "parent"])]
        self.plan = [["m2", "ur5-bi-sze3-ra", "ur5-bi-sze3", "ur5-bi-sze3-ra", "parent",
                      {"2": "lu2-gi-na dumu ur5-bi-sze3-ra", "3": "ba-na-gi-in"},
                      ["parent", "verb"], None, "The dative ending governs the whole dumu clause."]]

    def apply(self):
        return party_keys.repair(self.record, self.plan, self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_outer_ending_only(self):
        expected = deepcopy(self.record)
        change, = self.apply()
        self.assertEqual(change["new"], "ur5-bi-sze3")
        expected["mentions"][1]["search_form"] = "ur5-bi-sze3"
        self.assertEqual(self.record["mentions"], expected["mentions"])
        self.assertEqual(self.record["relations"], expected["relations"])
        claim, = self.record["qualifications"]
        self.assertEqual(claim["targets"], [dict(record_id="m2", field="/search_form")])
        self.assertEqual(self.record["reasoning"][0]["evidence_refs"], ["parent", "verb"])
        self.rejected()

    def test_prior_assessment_preserved(self):
        claim = dict(id="q1", support="well_supported", reasoning_ref="why",
                     targets=[dict(record_id="m2", field="/search_form")])
        reason = dict(id="why", text="The written parent is visible.", evidence_refs=["actor", "parent"],
                      premise_refs=[])
        self.record["qualifications"].append(claim)
        self.record["reasoning"].append(reason)
        self.plan[0][7] = "q1"
        self.apply()
        self.assertEqual(self.record["qualifications"], [claim])
        self.assertEqual(reason["evidence_refs"], ["actor", "parent", "verb"])
        self.assertTrue(reason["text"].startswith("The written parent is visible."))

    def test_no_override_of_disputed_claim(self):
        claim = dict(id="q1", support="ambiguous", reasoning_ref="why",
                     targets=[dict(record_id="m2", field="/search_form")])
        self.record["qualifications"].append(claim)
        self.record["reasoning"].append(dict(id="why", evidence_refs=["parent"], text="Uncertain."))
        self.plan[0][7] = "q1"
        self.rejected()
        claim.update(support="well_supported", alternatives={"options": []})
        self.rejected()

    def test_changed_clause_or_evidence(self):
        self.plan[0][5]["3"] = "ba-na-gi-ne2"
        self.rejected()
        self.plan[0][5]["3"] = "ba-na-gi-in"
        self.plan[0][6] = ["parent", "second"]
        self.rejected()
        self.plan[0][6] = ["parent", "verb"]
        self.raw += b"4. extra\n"
        self.rejected()

    def test_no_partial_edits_or_truncated_lexical_final(self):
        self.plan.append(deepcopy(self.plan[0]))
        self.rejected()
        self.plan[1][0] = "m3"
        self.rejected()
        self.plan.pop()
        self.plan[0][2] = "ur5-bi"
        self.rejected()
