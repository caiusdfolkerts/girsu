"""A seal can name the same person twice without assigning both occurrences a party role."""

from copy import deepcopy
from unittest import TestCase

from maintenance import legend_parents
from maintenance.storage import digest


class LegendParentTests(TestCase):
    def setUp(self):
        self.text = (b"&P123456 = Test\n1. ur-{d}lamma\n2. ensi2\n3. ma-ni\n"
                     b"4. dumu ur-{d}lamma\n5. ARAD2-zu\n")
        source = dict(bytes=len(self.text), sha256=digest(self.text))
        part = dict(id="seal", kind="composite_seal_legend")
        evidence = [dict(id=k, spans=[dict(line=line, token_start=start, token_end=stop)])
                    for k, line, start, stop in [("address", 2, 0, 1), ("owner", 4, 0, 1),
                                                 ("kin", 5, 0, 2), ("name", 5, 1, 2)]]
        doc = dict(source_id="P123456", source_version=source, parts=[part], evidence=evidence)
        mentions = [dict(id=k, part_id="seal", kind="person", literal=name, evidence=[ev])
                    for k, ev, name in [("a", "address", "ur-{d}lamma"), ("b", "owner", "ma-ni"),
                                        ("c", "name", "ur-{d}lamma")]]
        self.links = [dict(id="p" + k, ref=k, role="document_party", evidence=[ev])
                      for k, ev in [("a", "address"), ("b", "owner"), ("c", "kin")]]
        self.entry = dict(id="e", part_id="seal", participants=self.links,
                          action=dict(type="reference", state="stated"))
        self.kin = dict(id="r1", type="child_of", subject_id="b", object_id="c", evidence=["kin"])
        self.owner = dict(id="r2", type="seal_owner", subject_id="b", object_id="seal")
        address = dict(id="r3", type="affiliation", subject_id="b", object_id="a")
        self.record = dict(document=doc, entries=[self.entry], mentions=mentions,
                           relations=[self.kin, self.owner, address], qualifications=[])
        self.step = ["pc", "e", "c", "b", "r1", "r2", 5, "dumu ur-{d}lamma"]

    def apply(self):
        return legend_parents.repair(self.record, [self.step], self.text)

    def test_address_owner_filiation_and_qualification_survive(self):
        self.record["qualifications"].append(dict(targets=[dict(record_id="r1", field="/type")]))
        expected = deepcopy(self.record)
        removed = expected["entries"][0]["participants"].pop()
        self.assertEqual(self.apply()[0]["prior"], removed)
        self.assertEqual(self.record, expected)

    def test_reject_other_part_changed_bearer_or_other_relationship(self):
        for obj, key, value in [(self.record["document"]["parts"][0], "kind", "tablet"),
                                (self.links[1], "role", "recipient"), (self.links[2], "ref", "a"),
                                (self.kin, "object_id", "a"), (self.owner, "subject_id", "c"),
                                (self.links[2], "evidence", ["address"])]:
            with self.subTest(key=key):
                old = obj[key]
                obj[key] = value
                with self.assertRaises(ValueError):
                    self.apply()
                obj[key] = old
        self.record["relations"].append(dict(id="r4", type="local_coreference", members=["a", "c"]))
        with self.assertRaisesRegex(ValueError, "another relationship"):
            self.apply()

    def test_protect_direct_and_aggregate_qualifications(self):
        for key, field in [("pc", "/ref"), ("pc", "/role"), ("e", "/participants")]:
            self.record["qualifications"] = [dict(targets=[dict(record_id=key, field=field)])]
            with self.assertRaisesRegex(ValueError, "qualified participant"):
                self.apply()

    def test_source_and_clausal_binding(self):
        self.step[-1] = "dumu ma-ni"
        with self.assertRaisesRegex(ValueError, "changed parent"):
            self.apply()
        self.text += b"\n"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.apply()
