from copy import deepcopy
from unittest import TestCase

from maintenance import reused_occurrences
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ReusedOccurrenceTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n@tablet\n@obverse\n1. a\n2. b\n"
                    b"3. gu4 apin ba-gara2-ka ba-an-si\n4. c\n5. d\n@reverse\n"
                    b"1. ugula ur-{d}ga2-tum3-du10 sanga ba-gara2\n")
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        clause = b.anchor(6, 0, 4)
        caption = b.anchor(10, 0, 4)
        anchor = b.anchor(10, 3, 4)
        institution = b.mention("institution", [anchor], "p", "ba-gara2")
        purpose = b.add("purposes", dict(category="production", native_term="apin",
                                         evidence=[clause], entity_refs=[institution]))
        link = b.link(institution, "beneficiary", [clause, caption])
        entry = b.add("entries", dict(part_id="p", participants=[link],
                                      purposes=[b.link(purpose, "purpose", [clause])]))
        title = b.add("relations", dict(type="unclassified", native_label="sanga ba-gara2",
                                         evidence=[caption]))
        self.step = dict(kind="institution", place=institution, stem="ba-gara2", anchor=anchor,
                         clause=clause, caption=caption, purpose=purpose, link=link["id"],
                         entry=entry, title=title)

    def test_plough_clause(self):
        reused_occurrences.repair(self.record, [self.step], self.raw)
        index = local_index(self.record)
        mid = index[self.step["link"]]["ref"]
        self.assertNotEqual(mid, self.step["place"])
        self.assertEqual(index[self.step["purpose"]]["entity_refs"], [mid])
        self.assertEqual(index[index[mid]["evidence"][0]]["spans"][0]["line"], 6)
        self.assertEqual(self.record["relations"][-1]["members"], [mid, self.step["place"]])
        with self.assertRaises(ValueError):
            reused_occurrences.repair(self.record, [self.step], self.raw)

    def test_reject_changed_scope(self):
        for change in (dict(clause=self.step["caption"]), dict(anchor=self.step["clause"])):
            with self.assertRaises(ValueError):
                reused_occurrences.repair(deepcopy(self.record), [dict(self.step, **change)], self.raw)
        self.record["qualifications"].append(dict(id="q", support="ambiguous",
            targets=[dict(record_id=self.step["purpose"], field="/entity_refs")]))
        with self.assertRaises(ValueError):
            reused_occurrences.repair(self.record, [self.step], self.raw)
