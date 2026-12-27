import csv
from io import StringIO
import unittest

from maintenance import comparisons as c


class CueComparisonTests(unittest.TestCase):
    def test_counted_names_and_documentary_roles_are_independent(self):
        body = "&P000001 = Example\n1. 1(disz) lu2-kal-la dumu ur-mes\n2. 1(disz) ku3-babbar\n"
        link = self.record["entries"][0]["participants"][0]
        link["role"] = "document_party"
        first = c.observations(body, self.record)
        self.assertEqual(first, {(2, 1, "counted_party"): 1, (2, 1, "counted_person"): 1,
                                 (3, 1, "counted_party"): 0, (3, 1, "counted_person"): 0})
        link["role"] = "associated_person"
        first[2, 1, "counted_party"] = 0
        self.assertEqual(c.observations(body, self.record), first)

    def test_receipt_rate_comparison_counts_documents_independent_of_entry_count(self):
        body = "1. [sze]-bi\n2. sze-bi\n"
        receipt = dict(type="receipt", state="source_asserts_completed", evidence=[])
        grain = dict(kind="total", action=receipt, items=[dict(type_id="barley")])
        labor = dict(kind="detail", items=[dict(type_id="personnel")],
                     measurements=[dict(function="rate")], action=receipt)
        self.record["entries"] = [labor, grain, grain]
        self.assertEqual(c.observations(body, self.record), {
            (1, 0, "grain_receipt_with_rate"): 1, (1, 0, "receipt_on_rate"): 1})
        del labor["action"]
        self.assertEqual(c.observations(body, self.record), {
            (1, 0, "grain_receipt_with_rate"): 1, (1, 0, "receipt_on_rate"): 0})
        grain["kind"] = "calculation"
        self.assertFalse(any(c.observations(body, self.record).values()))

    def setUp(self):
        self.text = ("&P000001 = Example\r\n"
                     "1. ki lu2-ta\r\n2. zi-ga\r\n3. iti szu-numun\r\n"
                     "4. a-ra2 2(disz)-kam\r\n5. 3(disz) gin2 i3\r\n6. ki lu2?-ta\r\n")
        anchors = [dict(id=str(n), spans=[dict(line=n, token_start=t, token_end=t + 1)])
                   for n, t in [(2, 1), (3, 0), (4, 1), (5, 0), (6, 0)]]
        mention = dict(id="m", kind="person", search_form="lu2-ta", evidence=["2"])
        date = dict(kind="calendar", month_name="szu-numun", evidence=["4"])
        occurrence = dict(type="unclassified", native_label="a-ra2 2(disz)-kam", evidence=["5"])
        material = dict(function="amount", adopted=dict(dimension=None),
                        expression=dict(terms=[dict(evidence=["6"])]))
        action = dict(type="issue", state="source_asserts_completed", evidence=["3", "3"])
        self.record = dict(
            document=dict(evidence=anchors, dates=[date], purposes=[]), mentions=[mention],
            relations=[occurrence], entries=[
                dict(kind="detail", participants=[dict(role="source", ref="m")], action=action,
                     measurements=[material]), dict(kind="detail", action=action.copy())])

    def test_exact_cues_and_distinct_representations(self):
        signals = c.observations(self.text, self.record)
        self.assertEqual(signals, {
            (2, 1, "source"): 1, (2, 1, "source_suffix"): 1, (3, 0, "shared_issue"): 1,
            (3, 0, "issue_link"): 1, (4, 0, "month"): 1, (5, 0, "occasion"): 0,
            (5, 0, "occasion_link"): 1, (6, 0, "oil_gin2"): 0})
        second = self.record["entries"][1]
        second["action"]["state"] = "stated"
        second["occurrence"] = dict(evidence=["5"], value="2")
        self.record["relations"] = []
        changed = c.observations(self.text, self.record)
        self.assertEqual(signals.keys(), changed.keys())
        self.assertEqual(changed[3, 0, "shared_issue"], 0)
        self.assertEqual(changed[3, 0, "issue_link"], 1)
        self.assertEqual(changed[5, 0, "occasion"], 1)
        self.assertEqual(changed[5, 0, "occasion_link"], 1)

    def test_raw_leads_are_not_classification_rules(self):
        self.record["document"]["dates"][0] = dict(kind="duration", evidence=["4"])
        self.record["entries"][0]["participants"][0]["role"] = "associated_person"
        self.record["mentions"][0]["search_form"] = None
        rows = c.observations(self.text, self.record)
        self.assertEqual(rows[2, 1, "source"], 0)
        self.assertEqual(rows[2, 1, "source_suffix"], 0)
        self.assertEqual(rows[4, 0, "month"], 0)

    def test_same_opportunities_even_when_no_fields_survive(self):
        group = ("account", "fresh", "2026-10-25", None, None)
        with self.assertRaisesRegex(ValueError, "opportunities"):
            c.analyze([("a", b"", group, {(1, 0, "month"): 1}, {})])

    def test_pairing_and_document_weights(self):
        population = []
        for i in range(10):
            route = "fresh" if i < 5 else "conversion"
            label = ("account", route, "2026-10-25", None, None)
            old = {(n, 0, "month"): int(i == 0) for n in range(26 if i == 0 else 1)}
            population.append((str(i), b"", label, old, dict.fromkeys(old, 0)))
        population.append(("a", b"", None, {}, {(1, 0, "month"): 1}))
        population.append(("b", b"1. iti szu-numun", None, {}, None))
        stream = StringIO()
        out = c.analyze(population, csv.writer(stream))
        self.assertEqual(out, c.analyze(reversed(population)))
        self.assertEqual(out["sources"], dict(paired=10, added=1, unselected=1))
        self.assertEqual(out["matched_gaps_pp"]["month"]["route"], [20.0, 0.0])
        self.assertEqual(out["matched_gaps_pp"]["month"]["reviewer"], [None, None])
        self.assertEqual(out["signals"]["month"]["lost"], 26)
        self.assertEqual(out["signals"]["month"]["changed_documents"], 1)
        self.assertIn("b,unselected,1,0,month,,", stream.getvalue())
        # Remove one document. The remaining difference no longer meets the threshold.
        small = c.analyze(population[1:])
        self.assertEqual(small["matched_gaps_pp"]["month"]["route"], [None, None])
