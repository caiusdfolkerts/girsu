"""Lossless promotion, group scope, and literal calendar readings."""

from copy import deepcopy
from unittest import TestCase

from maintenance import ordinals
from maintenance.storage import digest, encode


class OrdinalTests(TestCase):
    def setUp(self):
        self.text = (b"&P123456 = Test\n1. a-ra2 2(disz)-kam\n"
                     b"2. mu kar2-har{ki} a-ra2 3(disz)-kam-asz ba-hul\n"
                     b"3. mu si-mu-ru-um{ki} a-ra2 1(u) la2 1(disz)-kam-asz ba-hul\n")
        source = dict(bytes=len(self.text), sha256=digest(self.text))
        evidence = [dict(id=k, spans=[dict(line=n, token_start=0, token_end=stop)])
                    for k, n, stop in [("a", 2, 2), ("b", 3, 5), ("c", 4, 7)]]
        years = ["mu kar2-har{ki} a-ra2 3(disz)-kam-asz ba-hul",
                 "mu si-mu-ru-um{ki} a-ra2 1(u) la2 1(disz)-kam-asz ba-hul"]
        dates = [dict(id=k, evidence=[e], kind="calendar", year_formula=y)
                 for k, e, y in zip(("d1", "d2"), ("b", "c"), years)]
        doc = dict(source_id="P123456", source_version=source, evidence=evidence, dates=dates)
        label = "a-ra2 2(disz)-kam"
        native = dict(id="r", subject_id="e", type="unclassified", native_label=label,
                      evidence=["a"], value=dict(code="unclassified", native_term=label))
        q = dict(id="q", targets=[dict(record_id="r", field="/value")],
                 support="well_supported", reasoning_ref="note")
        y = dict(id="qy", targets=[dict(record_id="d2", field="/year_formula")],
                 support="well_supported", reasoning_ref="basis")
        notes = [dict(id="note", evidence_refs=["a"], text="The second turn."),
                 dict(id="basis", evidence_refs=["c"], text="Ninth, expressed as ten less one.")]
        self.record = dict(document=doc, entries=[dict(id="e", kind="detail", evidence=["a"])],
                           relations=[native], qualifications=[q, y], reasoning=notes)
        self.direct = dict(target="e", line=2, start=0, literal=label, value="2",
                           relation="r", promote={"q": "/value"})
        self.calendar = dict(target="d1", line=3, start=2, literal="a-ra2 3(disz)-kam-asz",
                             value="3", formula=years[0])
        self.ninth = dict(target="d2", line=4, start=2, literal="a-ra2 1(u) la2 1(disz)-kam-asz",
                          value="9", formula=years[1], basis="basis")

    def test_move_only_ordinal_and_targets(self):
        expected = deepcopy(self.record)
        edits = ordinals.repair(self.record, [self.direct], self.text)
        self.assertEqual(edits[0]["prior_relation"], expected["relations"].pop())
        expected["entries"][0]["occurrence"] = dict(value="2", evidence=["a"])
        expected["qualifications"][0]["targets"] = [dict(record_id="e", field="/occurrence/value")]
        self.assertEqual(expected, self.record)
        encode(edits)
        with self.assertRaisesRegex(ValueError, "occupied"):
            ordinals.repair(self.record, [self.direct], self.text)

    def test_leave_links_on_the_panel(self):
        self.record["entries"][0]["kind"] = "group"
        self.record["entries"].extend([dict(id=i, kind="detail") for i in ("x", "y")])
        self.record["relations"][0]["scope_refs"] = ["x", "y", "e"]
        expected = deepcopy(self.record)
        with self.assertRaisesRegex(ValueError, "additional content"):
            ordinals.repair(self.record, [self.direct], self.text)
        self.direct.pop("promote")
        self.direct["scope"] = ["x", "y", "e"]
        ordinals.repair(self.record, [self.direct], self.text)
        expected["entries"][0]["occurrence"] = dict(value="2", evidence=["a"])
        self.assertEqual(expected, self.record)

    def test_qualified_or_referenced_wrapper_cannot_disappear(self):
        for extra in [dict(support="ambiguous"), dict(alternatives=[])]:
            r = deepcopy(self.record)
            r["qualifications"][0].update(extra)
            with self.assertRaisesRegex(ValueError, "uncertain"):
                ordinals.repair(r, [self.direct], self.text)
        self.record["relations"].append(dict(id="other", scope_refs=["r"]))
        with self.assertRaisesRegex(ValueError, "additional content"):
            ordinals.repair(self.record, [self.direct], self.text)

    def test_calendar_keeps_whole_formula_and_only_annotates_date(self):
        expected = deepcopy(self.record)
        ordinals.repair(self.record, [self.calendar, self.ninth], self.text)
        doc = self.record["document"]
        self.assertEqual(self.record["entries"], expected["entries"])
        for i, d in enumerate(doc["dates"]):
            self.assertEqual(d["year_formula"], expected["document"]["dates"][i]["year_formula"])
            self.assertNotIn("year_number", d)
            self.assertEqual(d["occurrence"], dict(value=["3", "9"][i], evidence=["ordinal_" + d["id"]]))
        self.assertEqual(doc["evidence"][-1]["spans"], [dict(line=4, token_start=2, token_end=6)])
        self.assertEqual(self.record["qualifications"][-1]["targets"],
                         [dict(record_id="d2", field="/occurrence/value")])
        self.assertIn(self.ninth["literal"], self.record["reasoning"][-1]["text"])

    def test_reject_cross_binding_and_unassessed_subtraction(self):
        raw = encode(self.record)
        for invalid in [dict(self.direct, value="3"), dict(self.direct, target="d1"),
                        dict(self.calendar, line=4), dict(self.calendar, target="d2"),
                        dict(self.ninth, basis="note"), dict(self.ninth, value="1"),
                        {k: v for k, v in self.ninth.items() if k != "basis"}]:
            with self.assertRaises(ValueError):
                ordinals.repair(self.record, [invalid], self.text)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            ordinals.repair(self.record, [self.direct], self.text + b"\n")
        self.assertEqual(raw, encode(self.record))

    def test_new_review_binds_the_written_occasion_to_the_formula(self):
        self.record["document"]["dates"].pop(0)
        self.record["qualifications"].pop()
        self.record["reasoning"].pop()
        step = self.ninth.copy()
        step.pop("basis")
        step["review"] = f"The written {step['literal']} gives the ninth occasion."
        original = deepcopy(self.record)
        for invalid in [dict(step, review=""), dict(step, value="10"),
                        dict(step, review="A ninth occurrence."), dict(step, basis="basis")]:
            with self.assertRaises(ValueError):
                ordinals.repair(self.record, [invalid], self.text)
        self.assertEqual(self.record, original)
        ordinals.repair(self.record, [step], self.text)
        date, = self.record["document"]["dates"]
        self.assertEqual(date["year_formula"], step["formula"])
        self.assertEqual(date["occurrence"], dict(value="9", evidence=["ordinal_d2"]))
        self.assertEqual(self.record["reasoning"][-1]["text"], step["review"])
        self.assertEqual(self.record["reasoning"][-1]["evidence_refs"], ["ordinal_d2", "c"])
        self.assertEqual(self.record["entries"], original["entries"])
        self.assertEqual(self.record["relations"], original["relations"])

    def test_fresh_review_rejects_multiple_and_marked_formulas(self):
        step = self.ninth.copy()
        step.pop("basis")
        step["review"] = f"The written {step['literal']} gives the ninth occasion."
        with self.assertRaisesRegex(ValueError, "one intact"):
            ordinals.repair(self.record, [step], self.text)
        self.record["document"]["dates"].pop(0)
        marked = self.text.rstrip() + b"#\n"
        self.record["document"]["source_version"] = dict(bytes=len(marked), sha256=digest(marked))
        with self.assertRaisesRegex(ValueError, "one intact"):
            ordinals.repair(self.record, [step], marked)
