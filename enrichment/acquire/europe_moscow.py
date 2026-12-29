"""Specific Pushkin inventory ranges in CTPSM I, p. xiii, table 1.

Retain the paper's acquisition dates and exceptions and the exact CDLI
component tokens. Neither the dealer nor a specific excavation is inferred.
"""
from __future__ import annotations

import argparse
from collections import Counter
import re
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write

OBSERVED = "2026-12-26"
MUSEUM = "Pushkin State Museum of Fine Arts, Moscow"
BOOK = ("https://cuneiform.pushkinmuseum.art/science/publications/"
        "perlov_saveliev_cuneiform_texts/index.php?lang=en")
EXCERPT = ("https://www.academia.edu/12077083/Administrative_Texts_from_Tello_from_the_Ur_III_Period_"
           "by_B_Perlov_Yu_Saveliev_Cuneiform_Texts_in_the_Collection_of_the_Pushkin_State_Museum_"
           "of_Fine_Arts_Volume_I_Moscow_2014")
ANNOUNCEMENT = "https://www.sbl-site.org/assets/pdfs/AGADE/AGADE_Archive_2015_Feb22-Feb28.pdf#page=131"
RESEARCH = "https://cuneiform.pushkinmuseum.art/science/index.php?lang=ru"
CREDIT = "Boris Perlov and Yuriy Saveliev"
RIGHTS = "© 2014 Pushkin State Museum of Fine Arts, Paleograph-Press and the authors. Link only."
TOKEN = r"GMII (?:1\.2\.b\.)?([0-9]+)"


class Acquisition(NamedTuple):
    collector: str
    year: int
    count: int
    intervals: tuple[tuple[int, int], ...]


# Only the three rows touching the in-scope corpus. Do not bridge gaps.
LIKHACHEV = Acquisition("N. Likhachev", 1924, 1320, (
    (1, 30), (32, 123), (125, 153), (155, 158), (162, 162), (163, 163), (165, 165),
    (169, 179), (181, 216), (218, 722), (724, 1211), (1213, 1334)))
GOLENISHCHEV = Acquisition("V. Golenishchev", 1911, 337, (
    (1335, 1375), (1377, 1377), (1379, 1437), (1439, 1449), (1451, 1451),
    (1453, 1467), (1469, 1469), (1470, 1470), (1472, 1577), (1581, 1645),
    (1650, 1664), (1671, 1678), (1680, 1691), (1695, 1695)))
ERNSTADT = Acquisition("P. Ernstadt", 1931, 3, ((1692, 1694),))
ORIGINS = (LIKHACHEV, GOLENISHCHEV, ERNSTADT)
# The openly readable sample from the text section includes these eight
# headings. The last two columns are the CTPSM number and printed size.
SAMPLE = {
    # CDLI id -> (inventory number, CTPSM no., size)
    499291: (1366, 16, "4.2 × 3.7 cm"),
    499292: (1465, 17, "3.7 × 3.3 cm"),
    499293: (1429, 18, "7.1 × 4.6 cm"),
    499294: (1441, 19, "7.7 × 4.6 cm"),
    499295: (974, 20, "4.0 × 3.65 cm"),
    499296: (1432, 21, "7.6 × 4.8 cm"),
    499297: (1481, 22, "3.5 × 3.0 cm"),
    499298: (1371, 23, "5.2 × 4.3 cm"),
}


def lookup():
    result = {}
    for entry in ORIGINS:
        if sum(b - a + 1 for a, b in entry.intervals) != entry.count:
            raise ValueError(f"Check the table total for {entry.collector}")
        for lo, hi in entry.intervals:
            for n in range(lo, hi + 1):
                if n in result or hi < lo:
                    raise ValueError(f"Review the table interval containing {n}")
                result[n] = (entry, (lo, hi))
    return result


def members(label):
    if re.fullmatch(TOKEN + r"(?: [+&] " + TOKEN + r")*", label):
        for item in re.split(r" [+&] ", label):
            yield item, int(re.fullmatch(TOKEN, item)[1])


def edition_numbers(row):
    """Check all volume references, keeping the combined 65 & 66 reference together."""
    if row["id"] == 200609 and row["museum_no"] == "GMII 1.2.b.0038":
        return ()
    refs = [p for p in row["publications"] if p["publication_id"] == 220595]
    if (len(refs) != 1 or refs[0]["publication"]["id"] != 220595
            or refs[0]["publication_type"] != "primary" or refs[0]["entity_id"] != row["id"]):
        raise ValueError(f"Check Pushkin publication for {row['id']}")
    nums = tuple(map(int, refs[0]["exact_reference"].split(" & ")))
    if row["designation"] != "CTPSM 1, " + " & ".join(f"{n:03}" for n in nums):
        raise ValueError(f"Check CTPSM numbers of {row['id']}")
    return nums


def acquisition_row(row, token, number, entry, interval, editions):
    lo, hi = interval
    span = f"{lo}–{hi}" if lo != hi else str(lo)
    component = token != row["museum_no"]
    issues = []
    obj = dict(collection=MUSEUM, museum_no=token,
               acquisition=f"From the collection of {entry.collector} in {entry.year} (CTPSM I, table 1)")
    if entry == GOLENISHCHEV:
        issues.append(dict(kind="acquisition_date_review", detail=(
            "Table 1 and p. xi date the transfer to 1911. The preface mentions 1912.")))
    if editions and entry != LIKHACHEV:
        issues.append(dict(kind="collector_review", url=ANNOUNCEMENT, detail=(
            "The launch notice attributes the entire text volume to Likhachev. "
            f"The inventory-specific table attributes this number to {entry.collector}.")))
    section = None
    if editions:
        if max(editions) <= 105:
            section = "Grain (nos. 1–105)"
        elif min(editions) >= 106:
            section = "Foods (nos. 106–251)"
    basis = "inventory_range" if lo != hi else "listed_inventory"
    details = compact(dict(
        retrieved=OBSERVED, source_credit=CREDIT, rights=RIGHTS,
        basis=basis, field_basis={"acquisition": basis}, inventory_range=span,
        source_number=str(number), series="ГМИИ 1 2б-", series_reference="p. xiv n. 9",
        scope="component" if component else "inventory", applies_to=token,
        former_collection=entry.collector, transfer_year=entry.year, range_row_count=entry.count,
        earlier_origin="unknown" if entry == ERNSTADT else None,
        volume_reference=row["designation"] if editions else None, catalogue_section=section,
        publication_page=BOOK,
    ))
    pub = dict(key="cdli:220595", designation="CTPSM 1", year="2014", type="inventory",
               title="Administrative Texts from Tello from the Ur III Period",
               authors=CREDIT, editor="Natalia Koslova", isbn="978-5-89189-009-1",
               reference=f"p. xiii, table 1, inv. {span}", url=EXCERPT)
    return compact(dict(
        source="europe_ctpsm", source_id=p_number(row["id"]), url=EXCERPT, status="asserted",
        basis=basis, object=obj, publications=[pub], issues=issues, details=details,
    ))


def sample_row(row, number, editions):
    inv, n, size = SAMPLE[row["id"]]
    if inv != number or (n,) != editions:
        raise ValueError(f"Check CTPSM text no. {n}")
    section = "Texts 16–19, p. 23" if n <= 19 else "Texts 20–23"
    locator = f"{section}, no. {n}"
    obj = compact(dict(
        collection=MUSEUM, museum_no=row["museum_no"], dimensions=size,
        artifact_type="tablet in envelope" if n in (16, 23) else None,
    ))
    issues = []
    if n == 20 and str(row.get("width")) in {"37.0", "37"}:
        issues.append(dict(kind="dimensions_review", detail=(
            "The printed width is 3.65 cm. CDLI gives 37 mm, a half-millimetre difference.")))
    return compact(dict(
        source="europe_ctpsm_texts", source_id=p_number(row["id"]), url=EXCERPT, status="confirmed",
        basis="Exact primary edition and numbered text heading in the published sample",
        object=obj, details=dict(retrieved=OBSERVED, locator=locator), issues=issues,
        resources=[dict(kind="transliteration", url=EXCERPT, locator=locator, credit=CREDIT,
                        rights=RIGHTS, scope="printed sample")],
        publications=[dict(key="cdli:220595", designation="CTPSM 1", year="2014", type="edition",
                           authors=CREDIT, reference=locator, url=EXCERPT)],
    ))


def nikolsky(row):
    """Keep provenance by published collection separate from range coverage."""
    refs = [p for p in row["publications"] if p["publication_type"] == "primary"]
    if (row["id"] != 121941 or row["museum_no"] != "GMII —" or row["designation"] != "Nik 2, 258"
            or len(refs) != 1 or refs[0]["publication_id"] != 29228 or refs[0]["entity_id"] != 121941
            or refs[0]["publication"]["id"] != 29228 or refs[0]["publication"]["year"] != "1915"
            or refs[0].get("exact_reference") != "258"
            or "iz sobranija N.P. Lichaceva" not in refs[0]["publication"]["title"]):
        raise ValueError("Check Nikolsky collection attribution")
    return dict(
        source_id="P121941", source="europe_nik", url=RESEARCH, status="asserted",
        basis="published_collection",
        object=dict(acquisition="Formerly in the collection of N. P. Likhachev"),
        details=dict(
            retrieved=OBSERVED, former_collection="N. P. Likhachev", scope="published_collection",
            field_basis={"acquisition": "published_collection"},
            locator="First paragraph, Nikolsky 1915", edition_reference="Nik 2, 258",
            limit="The museum identifies the collection published in 1915. An inventory number "
                  "and a transfer year for this tablet remain unknown.",
        ),
        publications=[dict(key="cdli:29228", type="edition", authors="M. V. Nikolsky",
                           designation="Nik 2", year="1915", reference="258",
                           title=refs[0]["publication"]["title"])],
    )


def build(records):
    inventory = lookup()
    numbers, editions = set(), []
    rows, sample, previous_collection = [], [], []
    for row in records:
        if not any(c["collection_id"] == 284 for c in row.get("collections", ())):
            continue
        if row["id"] == 121941 and row["museum_no"] == "GMII —":
            previous_collection.append(nikolsky(row))
            continue
        nums = edition_numbers(row)
        editions.extend(nums)
        items = list(members(row["museum_no"]))
        if not items:
            raise ValueError(f"Unrecognized Pushkin number {row['museum_no']}")
        for token, n in items:
            if n in numbers or n not in inventory:
                raise ValueError(f"Missing or ambiguous Pushkin number {token}")
            numbers.add(n)
            entry, interval = inventory[n]
            rows.append(acquisition_row(row, token, n, entry, interval, nums))
            if row["id"] in SAMPLE:
                sample.append(sample_row(row, n, nums))
    if (sorted(editions) != list(range(1, 252)) or len(sample) != len(SAMPLE) or len(previous_collection) != 1
            or len({r["source_id"] for r in rows}) != 251
            or Counter(r["details"]["former_collection"] for r in rows) != {
                LIKHACHEV.collector: 186, GOLENISHCHEV.collector: 68, ERNSTADT.collector: 1}):
        raise ValueError("Check Moscow concordance")
    return [sorted(items, key=lambda x: (x["source_id"], x["object"].get("museum_no", "")))
            for items in (rows, sample, previous_collection)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    inventory, sample, previous_collection = build(read(args.cdli))
    print(write(args.output_dir / "europe_ctpsm.jsonl.gz", inventory), "Pushkin acquisition records")
    print(write(args.output_dir / "europe_ctpsm_texts.jsonl.gz", sample), "Pushkin edition descriptions")
    print(write(args.output_dir / "europe_nik.jsonl.gz", previous_collection), "historical collector")


if __name__ == "__main__":
    main()
