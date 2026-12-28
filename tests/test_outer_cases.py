from copy import deepcopy
from unittest import TestCase

from maintenance import outer_cases
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class OuterCaseTests(TestCase):
    def make(self, candidate=False):
        words = "du6# lugal-u3-ma-ta" if candidate else "ki sanga {d}nin-mar{ki}-ta"
        raw = ("&P999998 = test\n@tablet\n1. " + words + "\n").encode()
        ed = RecordBuilder("P999998", raw, document_type="account")
        record = ed.record
        record["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                             line_ranges=[dict(start=2, end=4)])]
        n = len(words.split())
        refs = [ed.anchor(3, 0, n)]
        key = "du6 lugal-u3-ma-ta" if candidate else "sanga {d}nin-mar{ki}-ta"
        m = ed.mention("place" if candidate else None, [ed.anchor(3, 0 if candidate else 1, n)],
                       "tablet", None if candidate else key)
        field = "places" if candidate else "participants"
        link = ed.link(m, "origin" if candidate else "source", refs)
        record["entries"].append(dict(id="e1", kind="detail", evidence=refs, **{field: [link]}))
        step = dict(id=m, reason="The final -ta applies to the whole phrase.",
                    line=3, words=words.split(), prior=key, form="place" if candidate else "source")
        if candidate:
            target = dict(record_id=m, field="/search_form")
            option = dict(id="option1", assignments=[dict(target=target.copy(), value=key)])
            step["claim"] = ed.qualify([target], "ambiguous", ["meaning"], "The first sign is damaged.",
                                       refs, null_reason="unresolved",
                                       alternatives=dict(exhaustive=False, options=[option]))
        else:
            ed.qualify([dict(record_id=m, field="/kind")], "ambiguous", ["meaning"],
                       "Name or office remains open.", refs, null_reason="unresolved")
        step["pin"] = outer_cases._pin(record, local_index(record), step)
        return raw, record, step

    def test_outer_ending_independent_of_kind(self):
        raw, record, step = self.make()
        prior = deepcopy(record)
        outer_cases.repair(record, [step], raw)
        m, = record["mentions"]
        self.assertEqual(m, dict(prior["mentions"][0], search_form="sanga {d}nin-mar{ki}"))
        self.assertEqual(record["entries"], prior["entries"])
        self.assertEqual(record["qualifications"][0], prior["qualifications"][0])
        with self.assertRaises(ValueError):
            outer_cases.repair(record, [step], raw)

    def test_held_option_does_not_become_a_positive_reading(self):
        raw, record, step = self.make(True)
        prior = deepcopy(record)
        outer_cases.repair(record, [step], raw)
        self.assertEqual(record["mentions"], prior["mentions"])
        q, = prior["qualifications"]
        q["alternatives"]["options"][0]["assignments"][0]["value"] = "du6 lugal-u3-ma"
        self.assertEqual(record["qualifications"], [q])

    def test_changed_source_scope_and_repeated_steps(self):
        raw, record, step = self.make()
        for plan, witness in (([step, step], raw), ([step], raw + b"\n"),
                              ([dict(step, reason="Other scope.")], raw)):
            with self.assertRaises(ValueError):
                outer_cases.repair(record, plan, witness)
        record["entries"][0]["participants"][0]["role"] = "recipient"
        with self.assertRaises(ValueError):
            outer_cases.repair(record, [step], raw)

    def test_cannot_relabel_an_unrelated_candidate(self):
        raw, record, step = self.make(True)
        q, = record["qualifications"]
        q["alternatives"]["options"][0]["assignments"][0]["value"] = "other"
        with self.assertRaises(ValueError):
            outer_cases.repair(record, [step], raw)
