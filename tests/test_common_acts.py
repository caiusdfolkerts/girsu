from copy import deepcopy
from unittest import TestCase

from maintenance import common_acts
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class CommonActsTests(TestCase):
    def setUp(self):
        self.original = b"&P999998 = Example\n1. 1(disz) udu\n2. 2(disz) udu\n3. a-a i3-dab5\n"
        b = RecordBuilder("P999998", self.original)
        self.record = b.record
        refs = [b.anchor(n, 0, 2) for n in (2, 3, 4)]
        entries = [b.add("entries", dict(kind="detail", part_id="tablet", evidence=[ref],
                     action=b.action("custody", "source_asserts_completed", refs[2:]))) for ref in refs[:2]]
        ix = local_index(self.record)
        pairs = [(ix[k], ix[k]["action"]) for k in entries]
        claim = b.qualify([dict(record_id=a["id"], field="/type") for e, a in pairs],
                          "well_supported", ["meaning", "permitted_use"],
                          "One clause records taking charge of both postings.", refs)
        ix = local_index(self.record)
        self.plan = dict(claim=claim, actions=[a["id"] for e, a in pairs], line=4,
                         words=["a-a", "i3-dab5"], pin=digest(encode(
                         [ix[claim], ix[ix[claim]["reasoning_ref"]], pairs])))

    def test_one_predicate(self):
        prior = deepcopy(self.record)
        change, = common_acts.repair(self.record, [self.plan], self.original)
        self.assertEqual(self.record["entries"], prior["entries"])
        self.assertEqual(self.record["qualifications"][:-1], prior["qualifications"])
        claim = local_index(self.record)[change["assessment"]]
        self.assertEqual(claim["targets"], [dict(record_id=k, field="/state") for k in self.plan["actions"]])
        self.assertEqual(claim["impact"], ["permitted_use"])
        with self.assertRaises(ValueError):
            common_acts.repair(self.record, [self.plan], self.original)

    def test_atomic_rejection(self):
        prior = deepcopy(self.record)
        for plan in ([self.plan, self.plan], [dict(self.plan, line=3)],
                     [dict(self.plan, actions=self.plan["actions"][:1])], [dict(self.plan, pin="bad")]):
            with self.assertRaises(ValueError):
                common_acts.repair(self.record, plan, self.original)
            self.assertEqual(self.record, prior)
