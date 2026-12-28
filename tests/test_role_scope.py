from copy import deepcopy
from unittest import TestCase

from maintenance import role_scope
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class RoleScopeTests(TestCase):
    def setUp(self):
        self.original = b"&P999998 = Example\n1. 1(disz) udu\n2. 2(disz) udu\n3. giri3 a-a\n"
        b = RecordBuilder("P999998", self.original)
        self.record = b.record
        refs = [b.anchor(n, 0, 2) for n in (2, 3, 4)]
        actor = b.mention("person", [b.anchor(4, 1, 2)], "tablet", "a-a")
        links = [b.link(actor, "intermediary", refs[2:]) for _ in range(2)]
        entries = [b.add("entries", dict(kind="detail", part_id="tablet", evidence=[key],
                                         participants=[link])) for key, link in zip(refs, links)]
        claim = b.qualify([dict(record_id=link["id"], field="/ref") for link in links],
                          "well_supported", ["meaning"], "The one intermediary closes both rows.", refs)
        ix = local_index(self.record)
        self.plan = dict(actor=actor, claim=claim, role="intermediary", line=4, words=["giri3", "a-a"],
                         links=[link["id"] for link in links],
                         pin=digest(encode([ix[actor], ix[claim], ix[ix[claim]["reasoning_ref"]],
                                            [(ix[e], link) for e, link in zip(entries, links)]])))

    def test_role_query_targets(self):
        before = deepcopy(self.record)
        change, = role_scope.repair(self.record, [self.plan], self.original)
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(self.record["qualifications"][:-1], before["qualifications"])
        claim = local_index(self.record)[change["assessment"]]
        self.assertEqual(claim["targets"], [dict(record_id=k, field="/role") for k in self.plan["links"]])
        self.assertEqual(claim["impact"], ["permitted_use"])
        with self.assertRaises(ValueError):
            role_scope.repair(self.record, [self.plan], self.original)

    def test_atomic_rejection(self):
        before = deepcopy(self.record)
        for plan in ([self.plan, self.plan], [dict(self.plan, words=["ugula", "a-a"])],
                     [dict(self.plan, links=self.plan["links"][:1])], [dict(self.plan, pin="bad")]):
            with self.assertRaises(ValueError):
                role_scope.repair(self.record, plan, self.original)
            self.assertEqual(self.record, before)
