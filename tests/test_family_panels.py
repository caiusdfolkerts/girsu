from copy import deepcopy
from unittest import TestCase

from maintenance import family_panels
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class FamilyPanelsTests(TestCase):
    def setUp(self):
        self.original = b"&P999998 = Example\n1. a-a\n2. ba-ba\n3. dumu-ni-me\n"
        b = RecordBuilder("P999998", self.original)
        self.record = b.record
        refs = [b.anchor(n, 0, 1) for n in (2, 3, 4)]
        entries = [b.add("entries", dict(kind="detail", part_id="tablet", evidence=[key]))
                   for key in refs[:2]]
        relation = b.add("relations", dict(type="child_of", subject_id=None, object_id=None,
                                           scope_refs=entries, evidence=refs[2:]))
        targets = [dict(record_id=relation, field=path) for path in ("/subject_id", "/object_id")]
        claim = b.qualify(targets, "unresolved", ["meaning", "permitted_use"],
                          "The family caption does not fix a parent.", refs,
                          null_reason="unresolved")
        ix = local_index(self.record)
        self.plan = dict(relation=relation, claim=claim, marker="dumu-ni-me", line=4,
                         pin=digest(encode([ix[relation], ix[claim], ix[ix[claim]["reasoning_ref"]],
                                            [ix[k] for k in entries]])))

    def test_only_scope_receives_restriction(self):
        prior = deepcopy(self.record)
        change, = family_panels.repair(self.record, [self.plan], self.original)
        self.assertEqual(self.record["relations"], prior["relations"])
        self.assertEqual(self.record["entries"], prior["entries"])
        self.assertEqual(self.record["qualifications"][:-1], prior["qualifications"])
        claim = local_index(self.record)[change["assessment"]]
        self.assertEqual(claim["targets"], [dict(record_id=self.plan["relation"], field="/scope_refs")])
        self.assertEqual(claim["impact"], ["permitted_use"])
        with self.assertRaises(ValueError):
            family_panels.repair(self.record, [self.plan], self.original)

    def test_atomic_scope_change(self):
        old = deepcopy(self.record)
        for plan in ([self.plan, self.plan], [dict(self.plan, line=3)],
                     [dict(self.plan, marker="dumu-ni")], [dict(self.plan, pin="bad")]):
            with self.assertRaises(ValueError):
                family_panels.repair(self.record, plan, self.original)
            self.assertEqual(old, self.record)
