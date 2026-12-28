from copy import deepcopy
from unittest import TestCase

from maintenance import worker_scopes
from maintenance.storage import digest


class WorkerScopeTests(TestCase):
    def setUp(self):
        self.raw = (b"&P123456 = Test\n1. 1(gesz2) gurusz nu-banda3 igi-zu-bar-ra\n"
                    b"2. la2-ia3 9(disz) nu-banda3 igi-zu-bar-ra\n")
        version = dict(sha256=digest(self.raw), bytes=len(self.raw), encoding="utf-8")
        evidence = [dict(id="ev"+str(i), spans=[dict(line=i, token_start=0, token_end=4)])
                    for i in [2, 3]]
        mentions, entries = [], []
        for n, kind in [(2, "detail"), (3, "balance")]:
            ev, m, item = ["ev"+str(n)], "m"+str(n), "item"+str(n)
            mentions.append(dict(id=m, kind="person", literal="igi-zu-bar-ra", evidence=ev))
            entries.append(dict(id="e"+str(n), kind=kind, part_id="part", evidence=ev,
                                participants=[dict(id="link"+str(n), role="supervisor", ref=m)],
                                items=[dict(id=item, type_id="personnel")],
                                measurements=[dict(id="amt"+str(n), evidence=ev,
                                                   function="amount", subject_ref=item)]))
        same = dict(id="same", type="local_coreference", members=["m2", "m3"],
                    evidence=["ev2", "ev3"])
        rel = dict(id="deficit", type="unclassified", subject_id="e3", evidence=["ev3"],
                   native_label="la2-ia3")
        basis = dict(id="basis", support="well_supported",
                     targets=[dict(record_id="same", field="/members")])
        self.record = dict(document=dict(source_id="P123456", source_version=version,
                                         evidence=evidence), entries=entries, mentions=mentions,
                           relations=[same, rel], qualifications=[basis], reasoning=[])
        self.step = dict(relation="deficit", opening="e2", balance="e3", same="same",
                         lines=[2, 3], basis="basis", name="igi-zu-bar-ra",
                         text="The two worker counts name the same supervisor.")

    def test_scoped_once(self):
        before = deepcopy(self.record["entries"])
        worker_scopes.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record["entries"], before)
        self.assertEqual(self.record["relations"][1]["scope_refs"], ["e2"])
        self.assertEqual(self.record["reasoning"][0]["premise_refs"], ["basis"])
        with self.assertRaises(ValueError):
            worker_scopes.repair(self.record, [self.step], self.raw)

    def test_require_link_and_cohort(self):
        for slot, update in [("relations", dict(members=["m2", "m2"])),
                             ("qualifications", dict(support="ambiguous")),
                             ("entries", dict(kind="subtotal"))]:
            record = deepcopy(self.record)
            record[slot][0].update(update)
            with self.assertRaises(ValueError):
                worker_scopes.repair(record, [self.step], self.raw)
            self.assertNotIn("scope_refs", record["relations"][1])
        with self.assertRaises(ValueError):
            worker_scopes.repair(self.record, [self.step, self.step], self.raw)
