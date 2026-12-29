from copy import deepcopy
from unittest import TestCase

from maintenance import repayment_parties
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class RepaymentTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = test\n@tablet\n1. 1(disz) udu\n"
                    b"2. ur-{d}lamma-ke4\n@reverse\n1. su-su-dam\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = r = b.record
        r["document"]["parts"].append(dict(id="part1", kind="tablet", parent_id=None,
                                            line_ranges=[dict(start=2, end=7)]))
        amount, name, cue = [b.anchor(*args) for args in [(3, 0, 2), (4, 0, 1), (6, 0, 1)]]
        r["mentions"].append(dict(id="m1", part_id="part1", kind="person", literal="ur-{d}lamma-ke4",
                                  search_form="ur-{d}lamma", evidence=[name]))
        r["entries"].append(dict(id="entry1", kind="detail", part_id="part1", evidence=[amount],
            action=dict(id="action1", type="obligation", state="owed", evidence=[cue]),
            participants=[dict(id="link1", role="document_party", ref="m1", evidence=[name])]))
        self.step = dict(actor="m1", name=name, cue=cue, lines=[4, 6], entries=["entry1"], links=["link1"],
                         context=[], basis=[], phrase="", reason="The -ke4 ending identifies the party due to return the sheep.")
        self.bind()

    def bind(self):
        self.step["pin"] = repayment_parties.binding(self.r, self.step)

    def reject(self, plan=None):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            repayment_parties.repair(self.r, plan or [self.step], self.raw)
        self.assertEqual(self.r, before)

    def test_existing_link(self):
        old = deepcopy(self.r)
        events = repayment_parties.repair(self.r, [self.step], self.raw)
        ix = local_index(self.r)
        self.assertEqual(ix["link1"], dict(id="link1", role="unclassified", ref="m1",
                         native_label="su-su-dam", evidence=[self.step["name"], self.step["cue"]]))
        self.assertEqual(ix["action1"], local_index(old)["action1"])
        claim = ix[events[0]["assessment"]]
        self.assertEqual(claim["targets"], [dict(record_id="link1", field="/role"),
                                           dict(record_id="link1", field="/native_label")])
        self.assertEqual(ix[claim["reasoning_ref"]]["evidence_refs"], ix["link1"]["evidence"])
        self.bind()
        self.reject()

    def test_changed_decision_or_original(self):
        self.reject([self.step, self.step])
        self.reject([dict(self.step, reason="Unsupported alternative.")])
        self.raw = self.raw.replace(b"su-su-dam", b"su-su-dam?")
        self.reject()

    def test_scope_and_stage(self):
        self.step["links"] = []
        self.bind()
        self.reject()
        self.setUp()
        local_index(self.r)["action1"]["state"] = "source_asserts_completed"
        self.bind()
        self.reject()

    def test_competing_role(self):
        self.r["qualifications"].append(dict(id="q1", support="well_supported",
            targets=[dict(record_id="link1", field="/role")]))
        self.bind()
        self.reject()

    def test_unlicensed_agent(self):
        self.raw = self.raw.replace(b"-ke4", b"")
        self.r["document"]["source_version"]["sha256"] = repayment_parties.digest(self.raw)
        local_index(self.r)["m1"]["literal"] = "ur-{d}lamma"
        self.bind()
        self.reject()
