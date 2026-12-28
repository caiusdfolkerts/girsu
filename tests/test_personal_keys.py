from copy import deepcopy
from unittest import TestCase

from maintenance import personal_keys
from maintenance.author import RecordBuilder
from maintenance.validator import line_tokens, local_index


class PersonalKeysTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = witness\n"
                    b"1. 1(disz) ur-mes\n"
                    b"2. 1(disz) a-tu\n"
                    b"3. dumu# nin-ku3-zu-[me]\n"
                    b"4. ki sanga {d}nin-mar{ki}-ta\n")
        b = RecordBuilder("P999998", self.raw)
        b.add("parts", dict(id="tablet", kind="tablet"))
        self.record = b.record
        self.children = [
            b.mention("person", [b.anchor(line, 1, 2)], "tablet", name)
            for line, name in [(2, "ur-mes"), (3, "a-tu")]]
        parent_anchor = b.anchor(4, 1, 2)
        parent = b.mention("person", [parent_anchor], "tablet", "nin-ku3-zu-me")
        clause = b.anchor(4, 0, 2)
        links = []
        for child in self.children:
            rel = b.add("relations", dict(type="child_of", subject_id=child,
                                           object_id=parent, evidence=[clause]))
            links.append([rel, "child_of/object_id", child])
        office_anchor = b.anchor(5, 1, 3)
        office = b.mention("unnamed_role_holder", [office_anchor], "tablet", "sanga {d}nin-mar{ki}-ta")
        participant = b.link(office, "source", [b.anchor(5, 0, 3)])
        entry = b.add("entries", dict(kind="detail", part_id="tablet", participants=[participant]))
        self.index = local_index(self.record)
        self.plan = [
            dict(mention=parent, kind="person", old="nin-ku3-zu-me", new="nin-ku3-zu",
                 literal="nin-ku3-zu-[me]", anchor=parent_anchor, line=4, lines=[[4, line_tokens(b.lines[3])]],
                 links=links, children=self.children.copy(), peers=[], claims=[], clause="plural",
                 basis="The dumu caption closes the two linked rows."),
            dict(mention=office, kind="unnamed_role_holder", old="sanga {d}nin-mar{ki}-ta",
                 new="sanga {d}nin-mar{ki}", literal="sanga {d}nin-mar{ki}-ta",
                 anchor=office_anchor, line=5, lines=[[5, line_tokens(b.lines[4])]],
                 links=[[participant["id"], "source", entry]], children=[], peers=[], claims=[],
                 clause="source", basis="The source phrase follows the entire complement.")]
        self.participant = self.index[participant["id"]]

    def apply(self):
        return personal_keys.repair(self.record, self.plan, self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_literal_and_links_survive(self):
        before = deepcopy(self.record)
        self.assertEqual(len(self.apply()), 2)
        for step in self.plan:
            mention = self.index[step["mention"]]
            self.assertEqual(mention["search_form"], step["new"])
            self.assertEqual(mention["literal"], step["literal"])
        self.assertEqual(self.record["relations"], before["relations"])
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(self.record["document"], before["document"])
        self.assertEqual(len(self.record["qualifications"]), 2)
        self.rejected()

    def test_changed_source_fails_before_first_edit(self):
        self.participant["role"] = "recipient"
        self.rejected()
        self.participant["role"] = "source"
        self.plan[1]["new"] = "sanga"
        self.rejected()

    def test_missing_plural_group(self):
        self.record["relations"].pop()
        self.plan[0]["links"].pop()
        self.plan[0]["children"].pop()
        self.rejected()

    def test_changed_context(self):
        self.plan[0]["lines"][0][1] = ["dumu", "nin-ku3-zu-[me]"]
        self.rejected()

    def test_live_alternative(self):
        q = dict(id="q1", support="ambiguous", targets=[
            dict(record_id=self.plan[0]["mention"], field="/search_form")])
        self.record["qualifications"].append(q)
        self.plan[0]["claims"] = ["q1"]
        self.rejected()
        q["support"] = "well_supported"
        q["alternatives"] = [dict(id="other")]
        self.rejected()

    def test_changed_kind(self):
        self.index[self.plan[1]["mention"]]["kind"] = "institution"
        self.rejected()
