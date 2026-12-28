from copy import deepcopy
from unittest import TestCase

from maintenance import opening_grain
from maintenance.storage import digest, encode
from maintenance.validator import local_index


def anchor(key, line, left, end):
    return dict(id=key, spans=[dict(line=line, token_start=left, token_end=end)])


class OpeningGrainTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. 2(asz) sze gur\n2. sze amar\n"
                    b"@envelope\n1. 2(asz) sze gur\n2. sze amar\n")
        self.record = dict(document=dict(source_id="P999998", evidence=[],
                                         source_version=dict(bytes=len(self.raw), sha256=digest(self.raw))),
                           entries=[], qualifications=[], reasoning=[], relations=[])
        self.plan = []
        for n, suffix in ((2, "1"), (5, "2")):
            old = anchor("old" + suffix, n + 1, 0, 1)
            row = anchor("row" + suffix, n, 0, 3)
            term = anchor("term" + suffix, n, 0, 1)
            self.record["document"]["evidence"].extend([old, row, term])
            item = dict(id="i" + suffix, designation=[old["id"]], type_id="barley", native_term_id="atf:sze")
            amount = dict(id="m" + suffix, function="amount", subject_ref=item["id"],
                          adopted=dict(dimension="capacity", components=dict(gur="2")),
                          expression=dict(id="ex" + suffix, terms=[dict(id="t" + suffix, evidence=[term["id"]])]))
            entry = dict(id="e" + suffix, kind="detail", part_id="p" + suffix, evidence=[row["id"]],
                         measurements=[amount], items=[item])
            self.record["entries"].append(entry)
            self.plan.append(dict(item=item["id"], measure=amount["id"], entry=entry["id"], line=n, pos=1,
                                  prior=old["id"], prior_span=deepcopy(old["spans"]), clause="1. 2(asz) sze gur",
                                  binding=digest(encode(["detail", entry["part_id"], amount])),
                                  reason="The written opening grain noun precedes gur."))
        self.record["relations"].append(dict(id="rep", type="repeated_representation", members=["m1", "m2"]))

    def test_both_witnesses_keep_separate_opening_words(self):
        prior = deepcopy(self.record)
        edits = opening_grain.repair(self.record, self.plan, self.raw)
        self.assertEqual([x["prior"] for x in edits], [["old1"], ["old2"]])
        ix = local_index(self.record)
        for n, suffix in ((2, "1"), (5, "2")):
            self.assertEqual(ix["i" + suffix]["designation"], ["opening_i" + suffix])
            self.assertEqual(ix["opening_i" + suffix], anchor("opening_i" + suffix, n, 1, 2))
            self.assertEqual(ix["m" + suffix], local_index(prior)["m" + suffix])
        self.assertEqual(self.record["relations"], prior["relations"])
        with self.assertRaises(ValueError):
            opening_grain.repair(self.record, self.plan, self.raw)

    def test_reject_asymmetric_or_stale_rebinding_without_partial_update(self):
        prior = deepcopy(self.record)
        for change in (dict(line=2), dict(pos=0), dict(prior="old1"), dict(binding="stale"),
                       dict(clause="1. 3(asz) sze gur")):
            steps = [self.plan[0], dict(self.plan[1], **change)]
            with self.subTest(change=change), self.assertRaises(ValueError):
                opening_grain.repair(self.record, steps, self.raw)
            self.assertEqual(self.record, prior)
        with self.assertRaises(ValueError):
            opening_grain.repair(self.record, self.plan[:1], self.raw)
        self.assertEqual(self.record, prior)

    def test_reject_disputed_operand_and_changed_witness(self):
        self.record["qualifications"].append(dict(id="q", support="unresolved",
                                                  targets=[dict(record_id="t2", field="/number")]))
        with self.assertRaises(ValueError):
            opening_grain.repair(self.record, self.plan, self.raw)
        self.record["qualifications"].clear()
        with self.assertRaises(ValueError):
            opening_grain.repair(self.record, self.plan, self.raw.replace(b"amar", b"taku"))
