from copy import deepcopy
from unittest import TestCase

from maintenance import panel_roles
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class PanelRoleTests(TestCase):
    def fixture(self, office=False, group=False):
        words = "ugula ur-mes" if office else "ur-mes i3-dab5"
        self.raw = f"&P999999 = Example\n1. 1(disz) gurusz\n2. {words}\n".encode()
        b = RecordBuilder("P999999", self.raw)
        head, prior = b.anchor(3, 0, 2), b.anchor(2, 0, 2)
        pos = int(office)
        person = b.mention("person", [b.anchor(3, pos, pos + 1)], "tablet", "ur-mes")
        self.r = r = b.record
        self.link = dict(id="link", evidence=[head], ref=person, role="unclassified",
                         native_label=words)
        self.row = dict(id="row", kind="detail", evidence=[prior], part_id="tablet")
        self.panel = dict(id="panel", kind="group", evidence=[head], part_id="tablet",
                          action=dict(id="act", evidence=[head], state="stated",
                                      type="reference" if office else "custody"))
        self.caption = dict(id="caption", subject_id="panel", scope_refs=["row"],
                            native_label=words, type="unclassified", evidence=[head],
                            value=dict(native_term=words, code="unclassified"))
        if group:
            self.panel["participants"] = [self.link]
            if office:
                self.caption["scope_refs"].append("panel")
        else:
            self.row["participants"] = [self.link]
            if not office:
                self.panel["participants"] = [
                    dict(id="holder", evidence=[head], ref=person, role="custodian")]
        r["entries"].extend([self.row, self.panel])
        r["relations"].append(self.caption)
        if office:
            r["relations"].append(dict(id="title", type="title", subject_id=person,
                evidence=[b.anchor(3, 0, 1)], value=dict(native_term="ugula", code="overseer")))
        claim = b.qualify([dict(record_id="caption", field="/scope_refs")], "well_supported",
                          ["meaning"], "Local closing caption.", [head, prior])
        self.step = dict(line=3, actor=person, caption="caption", level="group" if group else "detail",
                         title="title" if office else None, links=["link"], claims=[claim],
                         reason="Role in the closing panel.")

    def apply(self):
        self.step["pin"] = panel_roles.binding(local_index(self.r), self.step)
        return panel_roles.repair(self.r, [self.step], self.raw)

    def test_existing_incidence_only(self):
        for office in (False, True):
            for group in (False, True):
                self.fixture(office, group)
                old = deepcopy(self.r)
                edit, = self.apply()
                self.assertEqual(self.r["relations"], old["relations"])
                self.assertEqual(self.panel["action"], old["entries"][1]["action"])
                self.assertEqual(self.r["qualifications"][:-1], old["qualifications"])
                self.assertEqual(self.link["role"], "supervisor" if office else "custodian")
                self.assertEqual(edit["prior"], self.caption["native_label"])
                self.assertNotIn("native_label", self.link)
                with self.assertRaises(ValueError):
                    self.apply()

    def test_reference_alone_does_not_make_a_custodian(self):
        self.fixture(group=True)
        self.panel["action"]["type"] = "reference"
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.panel["participants"][0]["role"] = "beneficiary"
        with self.assertRaises(ValueError):
            self.apply()

    def test_title_without_scope_or_with_unlinked_detail(self):
        self.fixture(office=True)
        self.caption["scope_refs"] = []
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture(office=True)
        self.r["entries"].append(dict(id="other", kind="detail", part_id="tablet",
                                      evidence=self.row["evidence"]))
        self.caption["scope_refs"].append("other")
        with self.assertRaises(ValueError):
            self.apply()

    def test_qualified_or_overlapping_panel(self):
        self.fixture()
        self.r["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.step["pin"] = panel_roles.binding(local_index(self.r), self.step)
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            panel_roles.repair(self.r, [self.step, self.step], self.raw)
        self.assertEqual(prior, self.r)
