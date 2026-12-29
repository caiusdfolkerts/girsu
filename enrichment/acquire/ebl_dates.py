"""Reviewed factual date statements in individual Fragmentarium descriptions."""
import csv
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re


# MesopotamianDate.fromJson resolves an exact orderGlobal via findKingByOrderGlobal.
# Keep eBL's own name forms, including its non-integral Lagash keys.
REVISION = "6498b2a8df7c8465b3ca79ea9148db1258f4ecaa"
AUTHORITY = ("https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/"
             + REVISION + "/src/chronology/domain/Kings.json")
SHA256 = "38c14eea7e2bbc55a50bc588ab87ec3f8f5de5b90a6fe99be519a892b2fd3a07"
KINGS = {
    11.16: "Ur-Bau", 11.17: "Gudea", 12: "Ur-Namma", 13: "Šulgi",
    14: "Amar-Suen", 15: "Šu-Sin", 16: "Ibbi-Sin", 23: "Bur-Sin", 51: "Hammurapi",
}
LATER_DYNASTIES = {23: "First Dynasty of Isin", 51: "First Dynasty of Babylon (Hammurapi Dynasty)"}
CDLI_NAMES = {"Šu-Sin": "Šū-Suen", "Ibbi-Sin": "Ibbi-Suen"}


def verify_kings(path):
    """Recheck the small factual extract against the pinned eBL list."""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Check the revision of eBL Kings.json")
    rows = json.loads(data)
    for code, name in KINGS.items():
        matches = [r for r in rows if r["orderGlobal"] == code]
        dynasty = LATER_DYNASTIES.get(code, "Second Dynasty of Lagash" if code < 12 else "Third Dynasty of Ur")
        if len(matches) != 1 or (matches[0]["name"], matches[0]["dynastyName"]) != (name, dynasty):
            raise ValueError(f"Check eBL king {code}")


def ruler(date):
    key = date.get("king", {}).get("orderGlobal")
    if isinstance(key, (float, int)) and not isinstance(key, bool):
        return KINGS.get(key)


def different_dynasty(fragment):
    """The search script period and ruler table can describe distinct periods."""
    script = fragment.get("script", {})
    key = fragment.get("date", {}).get("king", {}).get("orderGlobal")
    if script.get("period") == "Ur3" and not script.get("uncertain"):
        return LATER_DYNASTIES.get(key)


@lru_cache(maxsize=1)
def readings():
    cases = {}
    with Path(__file__).with_suffix(".tsv").open(encoding="utf-8") as stream:
        for item in csv.DictReader(stream, delimiter="\t"):
            pair = item["source_id"], item["key"]
            if (pair in cases or not re.fullmatch(r"[a-f0-9]{64}", item["fragment_sha256"])
                    or item["role"] not in ("year", "writing", "account", "event", "qualified", "alternatives",
                                            "multiple", "variant")
                    or bool(item["structured"]) != (item["role"] == "variant") or not item["reading"]):
                raise ValueError(f"Check eBL date review for {pair}")
            cases[pair] = item
    return cases


def described_date(pid, key, digest):
    """The receipt covers both the prose and the structured date, including its flags."""
    case = readings().get((pid, key))
    if case and case["fragment_sha256"] == digest:
        return {k: case[k] for k in ("role", "reading", "structured") if case[k]}


def comparison(fragment, cdli):
    """Only compare literal labels. A year number alone cannot identify its reign."""
    date = fragment.get("date", {})
    note = fragment.get("described_date", {})
    if (cdli.get("accounting_period") or cdli.get("alternative_years") or fragment.get("join_groups")
            or fragment.get("dates_in_text") or date.get("isAssyrianDate") or date.get("isSeleucidEra")
            or any(date.get(field, {}).get(flag) for field in ("king", "year", "month", "day")
                   for flag in ("isUncertain", "isBroken", "isIntercalary"))):
        return
    other = re.fullmatch(r"(Ur-Namma|Šulgi|Amar-Suen|Šū-Suen|Ibbi-Suen|00)\.(\d{2})\.(\d{2})\.(\d{2})",
                         cdli.get("dates_referenced", ""))
    if not other:
        return
    year, month, day = (date.get(field, {}).get("value", "") for field in ("year", "month", "day"))
    # A difference in month alone can still leave an explicit agreed year.
    month_variant = note.get("structured", "").startswith("month ")
    if note and note["role"] != "year" and not month_variant:
        return
    name = ruler(date)
    if name and date["king"]["orderGlobal"] not in (12, 13, 14, 15, 16):
        return
    if not name and note:
        named = re.fullmatch(r"(Šulgi|Amar-Suen|Šu-Suen|Ibbi-Suen) (\d+)", note["reading"].partition(",")[0])
        if not named or named[2] != year:
            return
        name = named[1].replace("Šu-Suen", "Šu-Sin")
    if name:
        if not year.isdigit() or not int(year) or other[1] == "00" or other[2] == "00":
            return
        text = f"{name} {year}"
        if CDLI_NAMES.get(name, name) != other[1]:
            return "ruler", text
        if int(year) != int(other[2]):
            return "year", text
        if month_variant or date.get("ur3Calendar") not in (None, "Girsu"):
            return
        if (month.isdigit() and 1 <= int(month) <= 12 and 1 <= int(other[3]) <= 12
                and int(month) != int(other[3])):
            return "month", f"{text}, month {month}"
    elif note or year or other[1] != "00" or other[2] != "00":
        return
    if (month.isdigit() and 1 <= int(month) <= 13 and int(month) == int(other[3])
            and day.isdigit() and 1 <= int(day) <= 30 and 1 <= int(other[4]) <= 30
            and int(day) != int(other[4])):
        return "day", f"month {month}, day {day}"


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Check ruler codes against eBL Kings.json")
    parser.add_argument("path", type=Path)
    verify_kings(parser.parse_args().path)
    print(f"{len(KINGS)} ruler codes verified at {REVISION}")
