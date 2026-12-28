from copy import deepcopy
from unittest import TestCase

from maintenance import purpose_scope
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class PurposeScopeTests(TestCase):
    def setUp(self):
        self.original = b"&P999998 = Example\n1. a-a\n2. su-su-dam\n"
        b = RecordBuilder("P999998", self.original)
        self.record = b.record
        refs = [b.anchor(n, 0, 1) for n in (2, 3)]
        actor = b.mention("person", refs[:1], "tablet", "a-a")
        purpose = b.add("purposes", dict(category="debt_or_obligation", native_term="su-su-dam",
                                        entity_refs=[actor], evidence=refs))
        claim = b.qualify([dict(record_id=purpose, field="/category")], "well_supported",
                          ["meaning"], "The named party has a prospective obligation.", refs)
        ix = local_index(self.record)
        self.plan = dict(purpose=purpose, claim=claim, lines=[2, 3], words=[["a-a"], ["su-su-dam"]],
                         pin=digest(encode([ix[purpose], ix[claim], ix[ix[claim]["reasoning_ref"]], [ix[actor]]])))

    def test_purpose_restriction(self):
        prior = deepcopy(self.record)
        change, = purpose_scope.repair(self.record, [self.plan], self.original)
        self.assertEqual(self.record["document"], prior["document"])
        self.assertEqual(self.record["mentions"], prior["mentions"])
        self.assertEqual(self.record["qualifications"][:-1], prior["qualifications"])
        claim = local_index(self.record)[change["assessment"]]
        self.assertEqual(claim["targets"], [dict(record_id=self.plan["purpose"], field="/entity_refs")])
        self.assertEqual(claim["impact"], ["permitted_use"])
        with self.assertRaises(ValueError):
            purpose_scope.repair(self.record, [self.plan], self.original)

    def test_stale_or_repeated_decision(self):
        before = deepcopy(self.record)
        for plan in ([self.plan, self.plan], [dict(self.plan, words=[["a-a"], ["szu", "ba-ti"]])],
                     [dict(self.plan, lines=[3])], [dict(self.plan, pin="bad")]):
            with self.assertRaises(ValueError):
                purpose_scope.repair(self.record, plan, self.original)
            self.assertEqual(before, self.record)
