from copy import deepcopy
from unittest import TestCase

from maintenance import account_parties, custody_bearers, field_parties
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CaptionPartyTests(TestCase):
    def fixture(self, label, name_at, action="reference"):
        self.raw = f"&P999999 = Example\n1. 1(disz) gurusz\n2. {label}\n".encode()
        b = self.author = RecordBuilder("P999999", self.raw)
        words = label.split()
        prior = b.anchor(2, 0, 2)
        head = b.anchor(3, 0, len(words))
        name = b.anchor(3, name_at, name_at + 1)
        person = b.mention("person", [name], "tablet", words[name_at])
        self.r = r = b.record
        r["document"]["document_type"] = "account"
        self.p = link = dict(id="party", role="unclassified", ref=person, evidence=[head],
                             native_label="i3-dab5" if action == "custody" else label)
        self.group = dict(id="grp", kind="group", part_id="tablet", evidence=[head],
                          participants=[link], action=dict(id="act", type=action,
                                                         state="stated", evidence=[head]))
        r["entries"].extend([dict(id="row", kind="detail", part_id="tablet", evidence=[prior]),
                             self.group])
        self.c = dict(id="caption", type="unclassified", native_label=label, evidence=[head],
                      subject_id="grp", scope_refs=["row"],
                      value=dict(code="unclassified", native_term=label))
        r["relations"].append(self.c)
        self.step = dict(person=person, line=3, caption="caption", link="party",
                         reason="The name identifies the party to the caption.")

    def account(self, label="nig2-ka9-ak ur-mes"):
        self.fixture(label, 1)
        self.step.update(caption=3, links=["party"], start=1, joint=False, label=label)

    def field(self, support="well_supported"):
        self.fixture("GAN2-gu4 ur-mes", 1)
        self.step["scope"] = self.author.qualify([dict(record_id="caption", field="/scope_refs")],
                                                support, ["meaning"], "Local association.",
                                                self.c["evidence"])

    def custody(self):
        self.fixture("ur-mes i3-dab5", 0, "custody")
        self.r["entries"].append(dict(id="earlier", kind="detail", part_id="tablet",
                                      evidence=self.r["entries"][0]["evidence"]))
        target = dict(record_id="caption", field="/scope_refs")
        options = [dict(id="narrow", assignments=[dict(target=target, value=["row"])]),
                   dict(id="wide", assignments=[dict(target=target, value=["earlier", "row"])])]
        self.step["claim"] = self.author.qualify([target], "ambiguous", ["meaning"],
            "The custodian is named. The earlier posting may lie outside the group.",
            self.c["evidence"], alternatives=dict(exhaustive=False, options=options))

    def apply(self, module):
        ix = local_index(self.r)
        if module is custody_bearers:
            self.step["pin"] = module.binding(ix, self.step)
        else:
            self.step["pin"] = module.binding(self.r, ix, self.step)
        return module.repair(self.r, [self.step], self.raw)

    def test_account_party_has_no_new_action(self):
        self.account()
        prior = deepcopy(self.group["action"])
        self.apply(account_parties)
        self.assertEqual(self.p["role"], "document_party")
        self.assertEqual(self.group["action"], prior)
        self.assertNotIn("native_label", self.p)
        with self.assertRaises(ValueError):
            account_parties.repair(self.r, [self.step], self.raw)

    def test_distinguish_from_account_or_incomplete_marker(self):
        for label in ("nig2-ka9-ak ur-mes-ta", "nig2-ka9 ur-mes"):
            self.account(label)
            with self.assertRaises(ValueError):
                self.apply(account_parties)

    def test_field_keeps_native_relation_and_no_distribution(self):
        self.field()
        old = deepcopy(self.c)
        self.apply(field_parties)
        self.assertEqual(self.p["role"], "associated_person")
        self.assertEqual(self.c, old)
        self.assertNotIn("participants", self.r["entries"][0])

    def test_field_scope_and_duplicate_rejection(self):
        self.field("ambiguous")
        with self.assertRaises(ValueError):
            self.apply(field_parties)
        self.field()
        self.step["pin"] = field_parties.binding(self.r, local_index(self.r), self.step)
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            field_parties.repair(self.r, [self.step, self.step], self.raw)
        self.assertEqual(self.r, old)

    def test_custodian_does_not_decide_scope(self):
        self.custody()
        old = deepcopy(self.r)
        self.apply(custody_bearers)
        self.assertEqual(self.p["role"], "custodian")
        self.assertEqual(self.r["qualifications"][0], old["qualifications"][0])
        self.assertEqual(self.r["relations"], old["relations"])

    def test_custody_cannot_override_role_alternatives_or_reference(self):
        self.custody()
        option = self.r["qualifications"][0]["alternatives"]["options"][0]
        option["assignments"][0]["target"] = dict(record_id="party", field="/role")
        with self.assertRaises(ValueError):
            self.apply(custody_bearers)
        self.custody()
        self.group["action"]["type"] = "reference"
        with self.assertRaises(ValueError):
            self.apply(custody_bearers)
