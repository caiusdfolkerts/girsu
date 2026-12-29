import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from enrichment.acquire import ebl, ebl_dates, reviewed
from enrichment.common import write
from enrichment.objects import sections


def statement(pid, key):
    row = ebl_dates.readings()[pid, key]
    return ebl_dates.described_date(pid, key, row["fragment_sha256"])


def date(year="", month="", day=""):
    return dict(year=dict(value=year), month=dict(value=month), day=dict(value=day))


def document(key, when, reading, searches=()):
    direct = dict(id=1, source="ebl", status="confirmed", data=dict(
        object={"museum_no":key}, details={key:dict(date=when, described_date=reading)}))
    evidence = [direct]
    for i, (other, value) in enumerate(searches, 2):
        evidence.append(dict(id=i, source="ebl_search", status="asserted",
                             data=dict(object=dict(museum_no=other), details=dict(date=value))))
    ids = [dict(evidence_id=r["id"], scheme="ebl", value=r["data"]["object"]["museum_no"],
                status=r["status"], scope="record") for r in evidence]
    return sections(dict(evidence=evidence, identifiers=ids))["document"]


class FragmentDates(unittest.TestCase):
    def test_exact_ruler_keys_unresolved_zero_and_decimal_lagash_codes(self):
        for key, name in ((11.16, "Ur-Bau"), (11.17, "Gudea"), (12, "Ur-Namma"),
                          (13, "Šulgi"), (14, "Amar-Suen"), (15, "Šu-Sin"), (16, "Ibbi-Sin"),
                          (23, "Bur-Sin"), (51, "Hammurapi")):
            when = dict(date(), king=dict(orderGlobal=key))
            self.assertEqual(ebl_dates.ruler(when), name)
            self.assertEqual(document("LB.1", when, None)["date"][0]["value"], "king " + name)
        for key in (0, "13", 11.161, 99, None, False):
            when = dict(date("5"), king=dict(orderGlobal=key))
            self.assertIsNone(ebl_dates.ruler(when))
            self.assertEqual(document("LB.1", when, None)["date"][0]["value"], "year 5")

    def test_ruler_flags_and_internal_month_variant(self):
        when = dict(date("33"), king=dict(orderGlobal=13), month=dict(value="11", isIntercalary=True))
        pair = ("P100193", "LB.238")
        doc = document(pair[1], when, statement(*pair), [(pair[1], when)])
        self.assertIn("month 12 intercalary", doc["date_note"][0]["value"])
        self.assertEqual(doc["date"][0]["value"], "king Šulgi, year 33, month 11 intercalary")
        self.assertEqual(doc["date"][0]["status"], "candidate")
        when["king"]["isUncertain"] = True
        rec = document("LB.1", when, None)["date"][0]
        self.assertEqual(rec["status"], "candidate")
        self.assertIn("king Šulgi uncertain", rec["value"])
        when = dict(date("16", "11"), king=dict(orderGlobal=11.16))
        doc = document("LB.261", when, statement("P388794", "LB.261"))
        self.assertIn("Gudea 16", doc["date_note"][0]["value"])
        self.assertEqual(doc["date"][0]["status"], "candidate")
        self.assertIn("Ur-Bau", doc["date"][0]["value"])

    def test_month_comparison_and_event_scope(self):
        when = dict(date("4", "12"), king=dict(orderGlobal=14))
        compare = ebl_dates.comparison
        other = dict(dates_referenced="Amar-Suen.04.02.00")
        self.assertEqual(compare(dict(date=when), other), ("month", "Amar-Suen 4, month 12"))
        for value in (dict(when, ur3Calendar="Umma"), dict(when, month=dict(value="12", isIntercalary=True)),
                      dict(when, year=dict(value="4+")), dict(date("4", "12"))):
            self.assertIsNone(compare(dict(date=value), other))
        self.assertIsNone(compare(dict(date=when), dict(dates_referenced="Amar-Suen.04.00.00")))
        for n, label in ((15, "Šū-Suen"), (16, "Ibbi-Suen")):
            self.assertIsNone(compare(dict(date=dict(date("4"), king=dict(orderGlobal=n))),
                                      dict(dates_referenced=label+".04.02.00")))
        rec = document("LB.162", date(month="7"), statement("P388705", "LB.162"))
        self.assertEqual(rec["date"][0]["status"], "candidate")
        self.assertIn("month 4 for the journey", rec["dates_referenced"][0]["value"])

    def test_exact_receipt_and_reciprocal_number_required(self):
        pid, key = "P388892", "LB.369"
        original = ebl_dates.readings()[pid, key]
        self.assertEqual(statement(pid, key)["reading"], "Amar-Suen 7")
        for pair in ((pid, "LB.368"), ("P388891", key)):
            self.assertIsNone(ebl_dates.described_date(*pair, original["fragment_sha256"]))
        f = dict(museumNumber=key, externalNumbers=dict(cdliNumber=pid), date=date("8", "11"),
                 description="Example date statement")
        def acquire():
            return next(ebl.evidence({key:[pid]}, {pid:dict(external_resources=[])}, {key}, {},
                                     {key:dict(status=200, fragment=f)}))
        digest = hashlib.sha256(ebl.compact(f)).hexdigest()
        with patch.dict(ebl_dates.readings(), {(pid, key):dict(original, fragment_sha256=digest)}):
            row = acquire()
            self.assertEqual(row["details"][key]["date"], f["date"])
            self.assertEqual(row["issues"][0]["kind"], "ebl_date_variant")
            self.assertNotIn("Example date statement", str(row))
            f["description"] += " changed"
            self.assertNotIn("described_date", acquire()["details"][key])

    def test_internal_variant_only_qualifies_matching_search_date(self):
        key = "ISACM-A.1041"
        when = date(month="6", day="3")
        doc = document(key, when, statement("P209909", key),
                       [(key, when), (key, date(month="3", day="6")), ("ISACM-A.1042", when)])
        self.assertIn("Girsu month 3, day 6", doc["date_note"][0]["value"])
        self.assertEqual(doc["date_note"][0]["evidence"], [1])
        self.assertEqual({tuple(d["evidence"]):d["status"] for d in doc["date"]},
                         {(1, 2):"candidate", (3,):"asserted", (4,):"asserted"})

    def test_two_regnal_labels_and_uncertain_number(self):
        for pid, key, when, phrase in (
            ("P202239", "BM.18323.A", date("46"), "Shulgi 46 / Amar-Suen 3"),
            ("P134255", "LB.2433", date("3", "8", "2"), "Šulgi 44 or Ibbi-Suen 3"),
            ("P388985", "LB.467", date("44"), "Šulgi 44 (number assignment questioned)"),
            ("P388603", "LB.31", date("45"), "Šulgi 42"),
        ):
            doc = document(key, when, statement(pid, key), [(key, when)])
            self.assertIn(phrase, doc["date_note"][0]["value"])
            self.assertEqual(doc["date"][0]["status"], "candidate")
            self.assertIn("year " + when["year"]["value"], doc["date"][0]["value"])

    def test_account_end_is_distinct_from_explicit_writing_date(self):
        when = date("35", "2")
        doc = document("LB.528", when, statement("P134287", "LB.528"), [("LB.528", when)])
        self.assertNotIn("date", doc)
        end, = doc["dates_referenced"]
        self.assertEqual((end["value"], end["evidence"]), ("year 35, month 2", [1, 2]))
        self.assertIn("Šulgi 34, month 9 to Šulgi 35, month 2", doc["date_note"][0]["value"])
        doc = document("LB.2451", date("47"), statement("P210044", "LB.2451"))
        self.assertEqual(doc["date"][0]["status"], "asserted")
        self.assertIn("Šulgi 45 for the debt", doc["date_note"][0]["value"])

    def test_only_plain_corresponding_parts_are_compared(self):
        f = dict(date=date("5"), described_date=statement("P389030", "LB.516"))
        other = dict(dates_referenced="Ibbi-Suen.05.04.00")
        self.assertEqual(ebl_dates.comparison(f, other), ("ruler", "Amar-Suen 5"))
        self.assertEqual(ebl_dates.comparison(dict(date=dict(year=dict(value="5"),
                                                              king=dict(orderGlobal=14))), other),
                         ("ruler", "Amar-Suen 5"))
        self.assertIsNone(ebl_dates.comparison(dict(date=dict(year=dict(value="5"),
                                                              king=dict(orderGlobal=0))), other))
        for label in ("Ibbi-Suen.05.04.00 ?", "Ibbi-Suen.05.04.00, Amar-Suen.05.04.00",
                      "Amar-Suen.05.04.00", "Amar-Suen.00.04.00"):
            self.assertIsNone(ebl_dates.comparison(f, dict(dates_referenced=label)))
        for flag in ("isUncertain", "isBroken", "isIntercalary"):
            self.assertIsNone(ebl_dates.comparison(dict(f, date={"year":{"value":"5", flag:True}}), other))
        for field in ("accounting_period", "alternative_years"):
            self.assertIsNone(ebl_dates.comparison(f, {**other, field:"another year"}))
        self.assertIsNone(ebl_dates.comparison(dict(f, join_groups=[["member"]]), other))
        self.assertEqual(ebl_dates.comparison(dict(date=date("", "5", "9")),
                                             dict(dates_referenced="00.00.05.20")),
                         ("day", "month 5, day 9"))
        self.assertIsNone(ebl_dates.comparison(dict(date=date("", "5", "9")),
                                              dict(dates_referenced="00.00.06.20")))

    def test_independent_registration_for_search_and_later_dynasty_caution(self):
        source_id, key = "P378771", "BM.87549"
        reading = dict(date("2"), king=dict(orderGlobal=23))
        d = dict(date=reading, script=dict(period="Ur3"), query_page="ur3/15000")
        self.assertEqual(ebl_dates.different_dynasty(d), "First Dynasty of Isin")
        self.assertFalse(ebl_dates.different_dynasty(dict(d, script=dict(period="OldBabylonian"))))
        keyrow = dict(scheme="ebl", value=key, url=ebl.LANDING+key)
        search = dict(source_id=source_id, status="confirmed", details=d, identifiers=[keyrow])
        cdli = dict(source_id=source_id, status="confirmed", url="https://cdli.earth/artifacts/378771",
                    details=dict(dates_referenced="Amar-Suen.02.00.00"))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write(folder/"cdli.jsonl.gz", [cdli])
            write(folder/"ebl.jsonl.gz", [])
            write(folder/"ebl_search.jsonl.gz", [search])
            self.assertFalse(list(reviewed.ebl_date_comparisons(folder)))
            d["bm_registration_checked"] = True
            write(folder/"ebl_search.jsonl.gz", [search])
            check, = reviewed.ebl_date_comparisons(folder)
            self.assertEqual(check["details"]["king_authority"], ebl_dates.AUTHORITY)
            self.assertEqual(check["issues"][0]["kind"], "ebl_ruler_context")
            self.assertEqual(check["issues"][0]["ruler"], "Bur-Sin")
            # A different full fragment on the same P precludes the inference.
            write(folder/"ebl.jsonl.gz", [dict(search, status="candidate", details={key:d})])
            self.assertFalse(list(reviewed.ebl_date_comparisons(folder)))

    def test_external_difference_preserves_both_statements(self):
        pid, key = "P134302", "LB.107"
        f = dict(date=date("9", "9"), described_date=statement(pid, key),
                 fragment_sha256=ebl_dates.readings()[pid, key]["fragment_sha256"])
        doc = document(key, f["date"], f["described_date"])
        self.assertEqual(doc["date"][0]["status"], "asserted")
        identifier = dict(scheme="ebl", value=key, status="confirmed", url=ebl.LANDING+key)
        fragment = dict(source_id=pid, status="confirmed", details={key:f}, identifiers=[identifier])
        cdli = dict(source_id=pid, status="confirmed", url="https://cdli.earth/artifacts/134302",
                    details=dict(dates_referenced="Šulgi.36.09.00"))
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write(folder/"cdli.jsonl.gz", [cdli])
            write(folder/"ebl.jsonl.gz", [fragment])
            check, = reviewed.ebl_date_comparisons(folder)
            issue, = check["issues"]
            self.assertEqual((issue["field"], issue["reading"], issue["cdli"]),
                             ("year", "Šulgi 9", "Šulgi.36.09.00"))
            fragment["identifiers"].append(dict(identifier, value="LB.108"))
            write(folder/"ebl.jsonl.gz", [fragment])
            self.assertFalse(list(reviewed.ebl_date_comparisons(folder)))
