"""The ki source clause controls the title occurrence independently of spelling."""
from hashlib import sha256
from unittest import TestCase

from maintenance import farmer_sources


class FarmerSources(TestCase):
    def setUp(self):
        self.raw = b"&P100000 = test\n1. ur-mes engar\n2. ki ab#-ba#-[x-x] engar-[ta]\n"
        version = dict(sha256=sha256(self.raw).hexdigest(), bytes=len(self.raw))

        def anchor(k, n, a, b):
            return dict(id=k, spans=[dict(line=n, token_start=a, token_end=b)])

        ev = [anchor("clause", 3, 0, 3), anchor("name", 3, 1, 2), anchor("support", 2, 0, 2)]
        m = dict(id="m", part_id="part", evidence=["name"], literal="ab#-ba#-[x-x]",
                 search_form=None, kind="person")
        self.link = dict(id="l", ref="m", role="source", evidence=["clause"])
        entry = dict(id="e", part_id="part", participants=[self.link])
        self.r = dict(document=dict(source_id="P100000", source_version=version, evidence=ev),
                      mentions=[m], entries=[entry], relations=[], qualifications=[], reasoning=[])
        self.step = dict(mention="m", evidence="clause", name_evidence="name", key=None, line=3,
                         clause="ki ab#-ba#-[x-x] engar-[ta]", entry="e", link="l",
                         reason="Retain the office alone.", support={"support": "ur-mes engar"})

    def apply(self):
        farmer_sources.repair(self.r, [self.step], self.raw)

    def test_select_only_the_intact_office(self):
        self.apply()
        title, = self.r["relations"]
        self.assertEqual(title["value"], dict(code="farmer", native_term="engar"))
        self.assertIsNone(self.r["mentions"][0]["search_form"])
        self.assertEqual(self.r["document"]["evidence"][-1]["spans"][0]["character_end"], 5)
        self.assertEqual(self.link["role"], "source")

    def test_no_other_role_or_held_bearer(self):
        self.link["role"] = "intermediary"
        with self.assertRaises(ValueError):
            self.apply()
        self.link["role"] = "source"
        self.r["relations"].append(dict(id="t", type="title", subject_id=None, evidence=["clause"]))
        with self.assertRaises(ValueError):
            self.apply()
