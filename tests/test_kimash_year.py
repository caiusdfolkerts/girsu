from copy import deepcopy
from unittest import TestCase

from maintenance import kimash_year
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class KimashYearTests(TestCase):
    def setUp(self):
        self.year = "mu us2-sa ki-masz{ki} mu us2-sa-a-bi"
        self.text = ("&P999998 = Example\n1. " + self.year + "\n").encode()
        b = RecordBuilder("P999998", self.text)
        self.r = b.record
        ref = b.anchor(2, 0, 5)
        key = b.add("dates", dict(kind="calendar", year_formula=self.year[3:], evidence=[ref]))
        q = b.qualify([dict(record_id=key, field="/year_formula")], "well_supported",
                      ["permitted_use"], "Preserve the complete two-part year wording.", [ref])
        ix = local_index(self.r)
        self.plan = [dict(date=key, claim=q, anchor=ref, line=2,
                          pin=digest(encode([ix[key], ix[q], ix[ix[q]["reasoning_ref"]]])))]

    def test_only_first_mu_restored(self):
        before = deepcopy(self.r)
        kimash_year.repair(self.r, self.plan, self.text)
        before["document"]["dates"][0]["year_formula"] = self.year
        self.assertEqual(self.r, before)
        with self.assertRaises(ValueError):
            kimash_year.repair(self.r, self.plan, self.text)

    def test_refuse_changed_clause_and_disputed_year(self):
        changed = self.text.replace(b"1. mu ", b"1. mu? ")
        r = deepcopy(self.r)
        r["document"]["source_version"] = dict(sha256=digest(changed), bytes=len(changed))
        with self.assertRaisesRegex(ValueError, "clause"):
            kimash_year.repair(r, self.plan, changed)
        self.r["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaisesRegex(ValueError, "assessment"):
            kimash_year.repair(self.r, self.plan, self.text)
