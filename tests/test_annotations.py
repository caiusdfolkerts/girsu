from copy import deepcopy
import unittest
from unittest.mock import patch

from maintenance import annotations
from maintenance.storage import digest, encode


class AnnotationTests(unittest.TestCase):
    def test_operands_follow_physical_order_without_reinterpreting_the_gap(self):
        anchors = [dict(id=key, spans=[dict(line=line, token_start=start, token_end=start + 1)])
                   for key, line, start in [("a", 3, 0), ("b", 3, 1), ("c", 4, 0)]]
        terms = [dict(id=key, evidence=[key], number=value, op="add")
                 for key, value in [("b", "2"), ("a", None), ("c", None)]]
        measurement = dict(id="m", adopted=None, expression=dict(terms=terms))
        record = dict(document=dict(evidence=anchors), entries=[dict(measurements=[measurement])])
        edits = annotations.operand_order(record)
        self.assertEqual(len(edits), 1)
        path, before, after, _ = edits[0]
        self.assertEqual(path, "/entries/0/measurements/0/expression/terms")
        self.assertEqual(before, terms)
        self.assertEqual(after, [terms[1], terms[0], terms[2]])
        self.assertEqual(measurement["expression"]["terms"], after)
        self.assertIsNone(measurement["adopted"])
        self.assertFalse(annotations.operand_order(record))

    def test_operand_order_refuses_ties_intersections_and_nonadditive_terms(self):
        for case in ("tie", "overlap", "subtract", "unknown", "deleted", "known", "adopted"):
            anchors = [dict(id=key, spans=[dict(line=4, token_start=n, token_end=n + 1)])
                       for n, key in enumerate(("a", "b", "c"))]
            terms = [dict(id=key, evidence=[key], number=value, op="add")
                     for key, value in [("b", "2"), ("a", None), ("c", "5")]]
            m = dict(id="m", adopted=None, expression=dict(terms=terms))
            record = dict(document=dict(evidence=anchors), entries=[dict(measurements=[m])])
            if case == "tie":
                terms[1]["evidence"] = ["b"]
            elif case == "overlap":
                anchors[0]["spans"][0]["token_end"] = 2
            elif case in ("subtract", "unknown"):
                terms[1]["op"] = "subtract" if case == "subtract" else None
            elif case == "deleted":
                terms[0]["deleted"] = True
            elif case == "known":
                terms.reverse()
            else:
                m["adopted"] = {"components": {"gur": "2"}}
            before = deepcopy(record)
            self.assertFalse(annotations.operand_order(record), case)
            self.assertEqual(record, before)

    def test_require_the_whole_dating_line_to_be_unmarked(self):
        for month in ("gu4", "gu4#", "gu4?", "[gu4]", "gu4 x"):
            atf = f"&P123456 = Test\n1. iti {month}\n".encode()
            doc = dict(source_id="P123456", source_version=dict(bytes=len(atf), sha256=digest(atf)),
                       evidence=[dict(id="ev", spans=[dict(line=2, token_start=1, token_end=2)])],
                       dates=[dict(id="d", month_name=month.split()[0], evidence=["ev"])])
            note = dict(id="r", text=annotations._DATE_NOTE, evidence_refs=["ev"])
            q = dict(id="q", support="well_supported", reasoning_ref="r",
                     targets=[dict(record_id="d", field="/month_name")])
            r = dict(document=doc, reasoning=[note], qualifications=[q])
            original = deepcopy(r)
            changes = annotations.date_notes(r, atf)
            if month == "gu4":
                self.assertEqual(len(changes), 1)
                self.assertNotIn("damaged", note["text"])
                self.assertFalse(annotations.date_notes(r, atf))
                self.assertEqual(doc, original["document"])
            else:
                self.assertEqual(r, original)
                self.assertFalse(changes)

    def test_reading_does_not_adopt_the_amount(self):
        m = dict(id="m", adopted=None, expression=dict(terms=[dict(id="t", number="1")]))
        q = dict(id="q", reasoning_ref="r", support="well_supported",
                 targets=[dict(record_id="m", field="/adopted")])
        note = dict(id="r", text="The written component survives.")
        hold = dict(id="h", support="unresolved", null_reason="unreadable",
                    targets=deepcopy(q["targets"]))
        doc = dict(source_id="P123456", source_version={"sha256": "x"})
        r = dict(document=doc, measurements=[m], qualifications=[q, hold], reasoning=[note])
        pin = digest(encode([doc["source_version"], m, q, note]))
        with patch.object(annotations, "_screened", return_value={"P123456": {("q", "m"): pin}}):
            absent = deepcopy(r)
            absent["qualifications"].pop()
            self.assertFalse(annotations.expression_targets(absent))
            changed = deepcopy(r)
            changed["reasoning"][0]["text"] = "A different reading."
            self.assertFalse(annotations.expression_targets(changed))
            self.assertEqual(len(annotations.expression_targets(r)), 1)
            self.assertEqual(q["targets"][0]["field"], "/expression")
            self.assertEqual(hold["targets"][0]["field"], "/adopted")
            self.assertIsNone(m["adopted"])
            self.assertFalse(annotations.expression_targets(r))

    def test_shared_assessment_preserves_unscreened_and_fully_lost_amounts(self):
        doc = dict(source_id="P123456", source_version={"sha256": "x"})
        measurements = [dict(id=k, adopted=None, expression=dict(terms=[dict(id="t"+k, number=n)]))
                        for k, n in zip("abcd", ("1", "2", None, "4"))]
        q = dict(id="q", reasoning_ref="r", support="well_supported",
                 targets=[dict(record_id=m["id"], field="/adopted") for m in measurements])
        note = dict(id="r", text="The two opening coefficients survive.")
        hold = dict(id="h", support="unresolved", null_reason="unreadable",
                    targets=deepcopy(q["targets"]))
        row = dict(document=doc, measurements=measurements, qualifications=[q, hold], reasoning=[note])
        pins = {("q", m["id"]): digest(encode([doc["source_version"], m, q, note]))
                for m in measurements[:3]}
        with patch.object(annotations, "_screened", return_value={"P123456": pins}):
            self.assertEqual(len(annotations.expression_targets(row)), 2)
            self.assertEqual([x["field"] for x in q["targets"]], ["/expression"]*2 + ["/adopted"]*2)
            self.assertTrue(all(x["field"] == "/adopted" for x in hold["targets"]))
            self.assertFalse(annotations.expression_targets(row))

    def test_require_the_whole_attested_year_and_its_own_assessment(self):
        atf = b"&P123456 = Test\n1. mu king\n2. temple built\n3-4. [mu king] did\n"
        evidence = [dict(id="ev" + str(n), spans=[dict(line=n + 1, token_start=0, token_end=t)])
                    for n, t in [(1, 2), (2, 2), (3, 4)]]
        years = [dict(id="a", year_formula="mu king\ntemple built", evidence=["ev1"]),
                 dict(id="b", year_formula="3-4. [mu king] did", evidence=["ev3"])]
        doc = dict(source_id="P123456", source_version=dict(bytes=len(atf), sha256=digest(atf)),
                   evidence=evidence, dates=years)
        q = dict(id="q", targets=[dict(record_id="a", field="/year_formula")],
                 support="well_supported", reasoning_ref="r")
        note = dict(id="r", evidence_refs=["ev1", "ev2"])
        record = dict(document=doc, qualifications=[q], reasoning=[note])
        for kind in ("different year", "different reading", "incomplete"):
            other = deepcopy(record)
            if kind == "different year":
                other["qualifications"][0]["targets"][0]["record_id"] = "b"
            elif kind == "different reading":
                other["document"]["dates"][0]["year_formula"] += "?"
            else:
                other["reasoning"][0]["evidence_refs"].pop()
            self.assertEqual(len(annotations.year_evidence(other, atf)), 1)
            self.assertEqual(other["document"]["dates"][0]["evidence"], ["ev1"])
        self.assertEqual(len(annotations.year_evidence(record, atf)), 2)
        self.assertEqual(years[0]["evidence"], ["ev1", "ev2"])
        self.assertEqual(years[1]["year_formula"], "[mu king] did")
        self.assertFalse(annotations.year_evidence(record, atf))

    def test_exact_late_claim_requires_its_separate_hold(self):
        m = dict(id="m", adopted=None, expression=dict(terms=[dict(id="t", number="1")]))
        q = dict(id="q", reasoning_ref="r", support="well_supported",
                 targets=[dict(record_id="m", field="/adopted")])
        note = dict(id="r", text="A numeral survives.")
        hold = dict(id="h", support="unresolved", null_reason="unreadable",
                    targets=deepcopy(q["targets"]))
        doc = dict(source_id="P123456", source_version={"sha256": "x"})
        record = dict(document=doc, measurements=[m], qualifications=[q], reasoning=[note])
        pin = digest(encode([doc["source_version"], m, q, note]))
        plan = [["expression", "q", "m", pin]]
        with self.assertRaises(ValueError):
            annotations.repair(record, plan)
        record["qualifications"].append(hold)
        self.assertEqual(len(annotations.repair(record, plan)), 1)
        self.assertEqual(hold["targets"][0]["field"], "/adopted")
        self.assertEqual(q["targets"][0]["field"], "/expression")
        self.assertIsNone(m["adopted"])

    def test_cannot_rewrite_another_or_contested_identity_claim(self):
        rel = dict(id="a", type="local_coreference", members=["one", "two"])
        note = dict(id="r", text="Name and parent.")
        claim = dict(id="q", support="well_supported", reasoning_ref="r",
                     targets=[dict(record_id="a", field="/members")])
        record = dict(document={}, relations=[rel], qualifications=[claim], reasoning=[note])
        plan = [["identity", "q", "r", note["text"], "Named receiver and sole legend."]]
        for field, value in [("support", "ambiguous"), ("reasoning_ref", "s")]:
            altered = deepcopy(record)
            altered["qualifications"][0][field] = value
            with self.assertRaises(ValueError):
                annotations.repair(altered, plan)
        before = deepcopy(record)
        annotations.repair(record, plan)
        self.assertEqual(note["text"], plan[0][-1])
        self.assertEqual(rel, before["relations"][0])
        self.assertEqual(claim, before["qualifications"][0])
