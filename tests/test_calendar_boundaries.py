from copy import deepcopy
from unittest import TestCase

from maintenance import calendar_boundaries
from maintenance.author import RecordBuilder


class CalendarBoundaryTests(TestCase):
    def make(self, phrase="mu {d}amar-{d}suen lugal", tail="@seal 1\n1. a-tu\n", sid="P999998",
             first_line=4):
        self.raw = (f"&{sid} = test\n@tablet\n1. szu ba-ti\n" + "$ blank space\n" * (first_line - 4)
                    + f"2. {phrase}\n{tail}").encode()
        self.editor = RecordBuilder(sid, self.raw, document_type="receipt")
        self.r = self.editor.record
        self.r["document"]["coverage"] = dict(status="complete", gaps=[])
        self.parts = self.r["document"]["parts"]
        self.part("tablet", 2)
        self.plan = [self.calendar("tablet", first_line, phrase)]
        self.entry = self.r["entries"][0]
        if tail.startswith("@seal"):
            self.part("seal", first_line + 1, "tablet")
            self.plan[0].update(boundary="seal", next_line=first_line + 1)
        elif not tail:
            self.plan[0].update(boundary="end")

    def part(self, kind, start, parent=None):
        self.parts.append(dict(id=kind, kind=kind, parent_id=parent,
                               line_ranges=[dict(start=start, end=len(self.editor.lines) + 1)]))

    def calendar(self, kind, line, phrase):
        ev = self.editor.anchor(line, 0, len(phrase.split()))
        key = "date_" + kind
        self.r["document"]["dates"].append(dict(id=key, kind="calendar", year_formula=phrase,
                                                evidence=[ev]))
        link = self.editor.link(key, "document_date", [ev])
        self.r["entries"].append(dict(id="entry_" + kind, part_id=kind, kind="detail",
                                      evidence=[self.editor.anchor(line - 1, 0, 1)], dates=[link]))
        return dict(date=key, part=kind, formula=phrase, line=line)

    def apply(self):
        return calendar_boundaries.repair(self.r, self.plan, self.raw)

    def reject(self):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, before)

    def test_seal_is_a_separate_component(self):
        self.make()
        before = deepcopy(self.r)
        self.apply()
        m, = self.r["mentions"]
        title, = self.r["relations"]
        self.assertEqual((m["part_id"], m["kind"], m["literal"]), ("tablet", "person", "{d}amar-{d}suen"))
        self.assertEqual(title["subject_id"], m["id"])
        self.assertEqual(title["value"], dict(code="unclassified", native_term="lugal"))
        self.assertEqual(self.r["entries"], before["entries"])
        self.assertEqual(self.r["document"]["dates"], before["document"]["dates"])
        self.assertEqual(self.r["document"]["parts"], before["document"]["parts"])
        self.reject()

    def duplicate(self, sealed):
        phrase = "mu us2-sa ki-masz{ki} ba-hul"
        self.make(phrase, f"@envelope\n1. kiszib3 a-tu\n2. {phrase}\n" + ("@seal 1\n1. a-tu\n" if sealed else ""))
        self.part("envelope", 5, "tablet")
        self.plan[0].update(boundary="envelope", next_line=5)
        step = self.calendar("envelope", 7, phrase)
        if sealed:
            self.part("seal", 8, "envelope")
            step.update(boundary="seal", next_line=8)
        else:
            step.update(boundary="envelope_end")
        self.plan.append(step)

    def test_independent_repeat_with_or_without_nested_seal(self):
        for sealed in (False, True):
            self.duplicate(sealed)
            self.apply()
            self.assertEqual([m["part_id"] for m in self.r["mentions"]], ["tablet", "envelope"])
            self.assertEqual([r["premise_refs"] for r in self.r["reasoning"]],
                             [["date_tablet"], ["date_envelope"]])
            self.assertFalse(self.r["relations"])
            self.assertFalse(any("places" in e for e in self.r["entries"]))

    def test_repeat_requires_its_own_date_and_both_plan_steps(self):
        self.duplicate(True)
        self.plan.pop()
        self.reject()
        self.duplicate(False)
        self.r["entries"][1]["dates"][0]["role"] = "entry_date"
        self.reject()
        self.duplicate(True)
        self.parts[-1]["parent_id"] = "tablet"
        self.reject()

    def test_no_inference_from_face_marker_or_undeclared_later_lines(self):
        self.make(tail="@left\n1. ur-bi2-lum{ki} <mu>-hul\n")
        self.part("block", 5, "tablet")
        self.plan[0].update(boundary="block", next_line=5)
        self.reject()
        self.make(tail="@seal 1\n1. a-tu\n2. ka-guru7-ka\n")
        self.parts[-1]["line_ranges"][0]["end"] = 7
        self.reject()
        self.make()
        self.parts[-1]["parent_id"] = None
        self.reject()
        self.make(tail="@seal x\n1. a-tu\n")
        self.reject()

    def test_literal_determinatives_and_sign_values(self):
        for word in ("si-ma-{nu}num2{um}{ki}", "hux(RI)-hu-nu-ri{ki}"):
            self.make(f"mu {word} ba-hul", tail="")
            self.apply()
            m, = self.r["mentions"]
            self.assertEqual((m["literal"], m["search_form"], m["kind"]), (word, word, "place"))
            self.assertFalse(self.r["relations"])
        for word in ("si-ma-{nu}num2{um}", "an-sza#{ki}", "x{ki}", "an-sza{ki}?", "[an-sza{ki}]"):
            self.make(f"mu {word} ba-hul", tail="")
            self.reject()
        self.make("mu ki-masz{ki} ba-hul", tail="")
        self.reject()

    def test_existing_name_date_qualifier_or_different_link(self):
        self.make()
        self.editor.mention("person", [self.editor.anchor(4, 1, 2)], "tablet", "{d}amar-{d}suen")
        self.reject()
        self.make()
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id="date_tablet", field="/year_formula")]))
        self.reject()
        self.make()
        self.entry["part_id"] = "seal"
        self.reject()
        self.make()
        self.entry["dates"][0]["role"] = "reference_date"
        self.reject()
        self.make()
        self.entry["action"] = dict(id="action", type="reference", evidence=self.entry["dates"][0]["evidence"])
        self.reject()

    def directional(self, sid="P203452"):
        self.make("mu ki-masz{ki} ba-hul", "3. ki sza13-dub-ba-sze3\n", sid, first_line=15)
        ev = self.editor.anchor(16, 0, 2)
        m = self.editor.mention("place", [ev], "tablet", "ki sza13-dub-ba")
        self.entry["places"] = [dict(id="link4", role="destination", ref=m, evidence=[ev])]
        self.plan[0].update(boundary="role", next_line=16, link="link4")

    def test_following_clause_requires_independent_role_and_exact_source(self):
        self.directional()
        before = deepcopy(self.entry)
        self.apply()
        self.assertEqual(self.entry, before)
        self.assertEqual(self.r["reasoning"][-1]["premise_refs"], ["date_tablet", "link4"])
        self.directional("P999998")
        self.reject()
        self.directional()
        self.entry["places"][0]["role"] = "origin"
        self.reject()
        self.directional()
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id="link4", field="/role")]))
        self.reject()

    def test_changed_witness_or_boundary(self):
        self.make()
        self.raw = self.raw.replace(b"a-tu", b"a-ba")
        self.reject()
        self.make()
        self.plan[0]["next_line"] = 6
        self.reject()
