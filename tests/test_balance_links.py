"""Reviewed account comparisons must not alter numbers or invent missing bases."""

from copy import deepcopy
from unittest import TestCase

from maintenance import balance_links
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class BalanceLinksTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n"
                    b"1. 3(disz) mu-kux(DU)\n"
                    b"2. diri x [...]\n"
                    b"3. ur-mes\n")
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.refs = [b.anchor(2, 0, 2), b.anchor(3, 0, 3), b.anchor(4, 0, 1)]
        rows = []
        for n, value in enumerate(("3", None), 1):
            item = dict(id=f"i{n}", type_id="goat", native_term_id=None)
            term = b.anchor(n + 1, n - 1, n)
            m = dict(id=f"m{n}", function="amount", subject_ref=item["id"],
                     evidence=[self.refs[n - 1]], expression=dict(terms=[dict(number=value, evidence=[term])]),
                     adopted=dict(dimension="count", components={"count": value}) if value else None)
            entry = dict(id=f"e{n}", kind="balance" if n == 2 else "detail",
                         measurements=[m], part_id="tablet", items=[item])
            self.record["entries"].append(entry)
            rows.append([entry["id"], m["id"], n + 1, None, "goat"])
        self.record["relations"].append(dict(id="name", type="unclassified", subject_id="holder",
                                             scope_refs=["e1", "e2"], evidence=[self.refs[2]]))
        b.qualify([dict(record_id="m2", field="/adopted")], "unresolved", ["permitted_use"],
                  "The amount is lost.", [self.refs[1]], null_reason="unreadable")
        self.claim = b.qualify([dict(record_id="e2", field="/kind")], "well_supported", ["meaning"],
                               "The name closes this pair.", self.refs)
        self.pair = dict(balance="e2", base="e1", rows=rows, axis="count", context=[4],
                         refs=self.refs, marker=["diri", 3], mode="goats", closure="name",
                         grounds=[self.claim], text="The difference belongs to the intake. Keep its count open.")

    def apply(self, pairs=None, prior=None, raw=None):
        pins = dict(prior=prior or digest(encode(self.record)), pairs=pairs or [self.pair])
        return balance_links.repair(self.record, pins, raw or self.raw)

    def rejected(self, **kw):
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply(**kw)
        self.assertEqual(self.record, old)

    def test_explicit_pair_separate_from_quantity(self):
        prior = deepcopy(self.record)
        edit, = self.apply()
        self.assertEqual(edit["base"], "e1")
        self.assertEqual(edit["id"], "e2")
        self.assertEqual(self.record["entries"], prior["entries"])
        self.assertEqual(self.record["qualifications"][:-1], prior["qualifications"])
        z, q, note = map(local_index(self.record).get, edit["added"])
        self.assertEqual((z["type"], z["subject_id"], z["object_id"]), ("balance_of", "e2", "e1"))
        self.assertEqual(note["premise_refs"], [local_index(self.record)[self.claim]["reasoning_ref"]])
        self.assertEqual(q["support"], "well_supported")
        self.assertIn("permitted_use", q["impact"])
        self.assertEqual([(t["record_id"], t["field"]) for t in q["targets"]],
                         [(z["id"], "/subject_id"), (z["id"], "/object_id"),
                          ("m1", "/adopted"), ("m2", "/expression")])
        self.rejected()

    def test_prior_source_or_competing_balance(self):
        self.rejected(prior="0" * 64)
        self.rejected(raw=self.raw.replace(b"diri", b"udu"))
        self.rejected(pairs=[self.pair, self.pair])
        self.record["relations"].append(dict(type="balance_of", subject_id="e2", object_id=None,
                                             id="unclear", evidence=[self.refs[1]]))
        self.rejected()

    def test_incomplete_or_wrong_comparison(self):
        for change in (dict(base="e2"), dict(balance="e1"), dict(mode="intake"),
                       dict(context=[5]), dict(axis="mass"), dict(marker=["la2-ia3", 3]),
                       dict(text=" "), dict(refs=self.refs[:2]), dict(grounds=[]),
                       dict(rows=self.pair["rows"][::-1]), dict(carry=True)):
            with self.subTest(change=change):
                self.rejected(pairs=[dict(self.pair, **change)])

    def test_wrong_scope_basis_or_ambiguous_premise(self):
        index = local_index(self.record)
        for key, path, value in (("name", "scope_refs", ["e1"]), ("e1", "part_id", "envelope"),
                                 ("e2", "kind", "total"), ("m1", "function", "rate"),
                                 ("i1", "type_id", "lamb"), (self.claim, "support", "ambiguous"),
                                 (self.claim, "targets", [dict(record_id="e1", field="/kind")])):
            with self.subTest(key=key, path=path):
                prior = index[key][path]
                index[key][path] = value
                self.rejected()
                index[key][path] = prior
