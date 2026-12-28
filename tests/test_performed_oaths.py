from copy import deepcopy
from unittest import TestCase

from maintenance import performed_oaths
from maintenance.storage import digest
from maintenance.validator import local_index


class PerformedOathTests(TestCase):
    def fixture(self, phrase="nam-erim2-bi ba-ku5", kind="other"):
        text = f"&P999998 = Example\n1. su-su-dam\n2. {phrase}\n".encode()
        evidence = [dict(id="term", spans=[dict(line=2, token_start=0, token_end=1)]),
                    dict(id="oath", spans=[dict(line=3, token_start=0, token_end=len(phrase.split()))])]
        document = dict(source_id="P999998", evidence=evidence, important_uncertainty=[],
                        source_version=dict(sha256=digest(text), bytes=len(text)))
        first = dict(id="e1", part_id="p", kind="detail",
                     action=dict(id="a1", evidence=["term"], type="return", state="owed"))
        a = dict(id="a2", type=kind, state="stated", evidence=["oath"])
        if kind == "other":
            a["native_label"] = phrase
        second = dict(id="e2", part_id="p", kind="detail", action=a)
        rel = dict(id="z", subject_id="e2", evidence=["oath"], native_label=phrase)
        record = dict(document=document, entries=[first, second], qualifications=[],
                      reasoning=[], mentions=[], relations=[rel])
        step = dict(entry="e2", line=3, phrase=phrase, reason="The source reports swearing the oath.")
        step["pin"] = performed_oaths.binding(record, local_index(record), step)
        return record, [step], text

    def test_swearing_and_unpaid_return(self):
        for phrase, kind in [("nam-erim2-bi ba-ku5", "other"), ("mu lugal-bi in-pa3", "reference")]:
            r, plan, text = self.fixture(phrase, kind)
            before = deepcopy(r)
            performed_oaths.repair(r, plan, text)
            before["entries"][1]["action"].update(type="other", native_label=phrase,
                                                   state="source_asserts_completed")
            self.assertEqual(before["entries"], r["entries"])
            self.assertEqual(before["relations"], r["relations"])
            self.assertEqual({t["record_id"] for t in r["qualifications"][-1]["targets"]}, {"a2"})
            with self.assertRaises(ValueError):
                performed_oaths.repair(r, plan, text)

    def test_nominal_prospective_or_supplied(self):
        for phrase in ("nam-erim2-am3", "nam-erim2 ku5-dam", "mu lugal-bi in-pa3-de3",
                       "[nam-erim2]-bi ba-ku5"):
            with self.assertRaisesRegex(ValueError, "intact finite"):
                performed_oaths.repair(*self.fixture(phrase))

    def test_terms_are_not_oath_performance(self):
        with self.assertRaisesRegex(ValueError, "independent conditional"):
            performed_oaths.repair(*self.fixture("mu lugal-bi in-pa3", "obligation"))

    def test_competing_or_changed_assessment(self):
        r, plan, text = self.fixture()
        r["qualifications"].append(dict(id="q", support="ambiguous",
                                        targets=[dict(record_id="e2", field="/action/state")]))
        before = deepcopy(r)
        with self.assertRaisesRegex(ValueError, "competing"):
            performed_oaths.repair(r, plan, text)
        self.assertEqual(r, before)
        r, plan, text = self.fixture()
        r["relations"][0]["scope_refs"] = ["e1"]
        with self.assertRaisesRegex(ValueError, "changed oath context"):
            performed_oaths.repair(r, plan, text)
