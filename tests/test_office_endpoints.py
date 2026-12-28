from copy import deepcopy
from unittest import TestCase

from maintenance import office_affiliations, unnamed_bearers
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class OfficeEndpointTests(TestCase):
    def fixture(self, role_holder=False, missing="not_written", typ="unclassified", apart=False):
        self.raw = ("&P999999 = Example\n1. sanga " + ("u3 " if apart else "") + "uru11{ki}\n").encode()
        b = self.author = RecordBuilder("P999999", self.raw)
        head = b.anchor(2, 0, 1)
        end = 3 if apart else 2
        place = b.anchor(2, end - 1, end)
        phrase = b.anchor(2, 0, end)
        self.r = r = b.record
        self.x = x = b.mention("person" if not role_holder else "unnamed_role_holder", [head], "tablet", None)
        y = b.mention("place", [place], "tablet", "uru11{ki}")
        hold = b.qualify([dict(record_id=x, field="/search_form")], "unresolved", ["meaning"],
                         "No personal name given.", [phrase], null_reason=missing)
        self.title = dict(id="title", type="title", evidence=[head], subject_id=x,
                          value=dict(code="administrator", native_term="sanga"))
        self.edge = dict(id="edge", type=typ, evidence=[phrase], subject_id=x, object_id=y)
        if typ == "unclassified":
            self.edge["native_label"] = "sanga uru11{ki}"
        r["relations"].extend([self.title, self.edge])
        self.assoc = dict(relation="edge", title="title", line=2, start=0, head="sanga", bearer=x,
                          object=y, reason="The place immediately qualifies the sanga office.")
        self.bearer = dict(mention=x, title="title", line=2, line_text="sanga uru11{ki}",
                           literal="sanga", hold=hold, reason="Only the office is written.")

    def apply(self, module, step):
        step["pin"] = module.binding(self.r, local_index(self.r), step)
        return module.repair(self.r, [step], self.raw)

    def test_title_only_kind_preserves_null_and_relations(self):
        self.fixture()
        old = deepcopy(self.r)
        self.apply(unnamed_bearers, self.bearer)
        self.assertEqual(self.r["relations"], old["relations"])
        self.assertEqual(self.r["mentions"][0], dict(old["mentions"][0], kind="unnamed_role_holder"))
        self.assertEqual(self.r["qualifications"][0], old["qualifications"][0])
        with self.assertRaises(ValueError):
            unnamed_bearers.repair(self.r, [self.bearer], self.raw)

    def test_unreadable_is_distinct_from_unwritten(self):
        self.fixture(missing="unreadable")
        with self.assertRaises(ValueError):
            self.apply(unnamed_bearers, self.bearer)

    def test_no_identity_inference(self):
        self.fixture()
        self.r["relations"].append(dict(id="identity", type="local_coreference",
                                         members=[self.x, "m2"], evidence=self.edge["evidence"]))
        with self.assertRaises(ValueError):
            self.apply(unnamed_bearers, self.bearer)

    def test_office_scope_appended_without_moving_context(self):
        for typ in ("nominal_association", "unclassified"):
            self.fixture(role_holder=True, typ=typ)
            self.r["entries"].append(dict(id="row", kind="detail", part_id="tablet",
                                           evidence=self.edge["evidence"]))
            self.edge["scope_refs"] = ["row"]
            old = deepcopy(self.edge)
            edit, = self.apply(office_affiliations, self.assoc)
            self.assertEqual(edit["prior"], old)
            old.pop("native_label", None)
            self.assertEqual(self.edge, dict(old, type="affiliation", scope_refs=["row", "title"]))
            with self.assertRaises(ValueError):
                office_affiliations.repair(self.r, [self.assoc], self.raw)

    def test_exclude_detached_or_competing_complements(self):
        self.fixture(role_holder=True, apart=True)
        with self.assertRaises(ValueError):
            self.apply(office_affiliations, self.assoc)
        self.fixture(role_holder=True)
        self.author.qualify([dict(record_id="edge", field="/type")], "well_supported", ["meaning"],
                            "Prior classification.", self.edge["evidence"])
        with self.assertRaises(ValueError):
            self.apply(office_affiliations, self.assoc)

    def test_reject_scope_conflict_and_repeated_plan(self):
        self.fixture(role_holder=True)
        self.edge["scope_refs"] = ["other_title"]
        with self.assertRaises(ValueError):
            self.apply(office_affiliations, self.assoc)
        self.fixture(role_holder=True)
        self.assoc["pin"] = office_affiliations.binding(self.r, local_index(self.r), self.assoc)
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            office_affiliations.repair(self.r, [self.assoc, self.assoc], self.raw)
        self.assertEqual(self.r, old)
