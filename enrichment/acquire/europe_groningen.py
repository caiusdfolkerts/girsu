"""Identify the Groningen tablets from Veldhuis's publications.

The historical institution, GIS inventory and LB catalogue are different
assertions. A second CDLI row with the same LB number does not inherit them.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write

OBSERVED = "2026-12-26"
AUTHOR = "Niek Veldhuis"
GRONINGEN = "https://lcm2.web.rug.nl/wp-content/uploads/2018/04/Cuneiform-tablets-Groningen.pdf"
NABU = "https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-1994-3.pdf"
GUABBA = "https://www.academia.edu/509393/A_Multiple_Month_Account_from_the_Guabba_Rest_House"
RIGHTS = "Edition and illustrations remain with the rights holders. Link only."
CREDIT = "Gert van Oortmerssen, University of Groningen"
HASH = "1b72aa43087fa261c3060aae5be18394b8e38667186c277f01c6c770a15c8142"


class Entry(NamedTuple):
    pid: int
    inventory: str
    primary: int
    reference: str
    article_pages: str
    copy_page: int | None
    text_page: int | None
    photos: tuple[str, ...] = ()


# Exact pages on which the item heading, copy and transcription begin.
# GIS 9 and 12 are references to earlier publications rather than new copies.
TABLETS = {
    3: Entry(141929, "LB 0277", 48919, "p. 54, no. 3", "54–55", 54, 55, ("reverse", "right edge")),
    6: Entry(141932, "LB 0275", 48919, "p. 57, no. 6", "56–57", 57, 57, ("reverse", "bottom edge")),
    9: Entry(141935, "LB 0563", 48925, "101-102", "59", None, None),
    12: Entry(135693, "LB 5179", 42566, "120", "60–61", None, None),
    14: Entry(141939, "LB 5181", 48919, "p. 62, no. 14", "61–63", 62, 61, ("obverse", "reverse detail")),
    16: Entry(141941, "LB 0531", 48919, "p. 65, no. 16", "64–65", 65, 64),
}


def page(n):
    return f"{GRONINGEN}#page={n - 52}"


def resource(kind, printed_page, number, face=None):
    photo = kind == "photo"
    scope = "envelope" if photo and number in (3, 6) else "tablet"
    return compact(dict(
        kind=kind, url=page(printed_page), locator=f"p. {printed_page}, GIS {number}", scope=scope,
        face=face, rights=RIGHTS, credit=CREDIT if photo else AUTHOR,
    ))


def record(number, entry):
    first = int(entry.article_pages.split("–")[0])
    heading = page(first)
    pages = ("pp. " if "–" in entry.article_pages else "p. ") + entry.article_pages
    pubs = [dict(key="cdli:48919", title="Cuneiform Tablets at the Groningen Institute for Semitics",
                 designation="ZA 93", authors=AUTHOR, year="2003", doi="10.1515/zava.93.1.53",
                 reference=f"{pages}, GIS {number}", url=heading,
                 type="edition" if entry.copy_page else "catalogue", sha256=HASH)]
    identifiers = [dict(scheme="groningen_gis", value=str(number), url=heading)]
    obj = dict(collection="University of Groningen, as reported in 2003",
               acquisition="Acquired on the antiquities market by F. M. Th. de Liagre Böhl",
               artifact_type="tablet with envelope" if number in (3, 6) else "tablet",
               provenience="Girsu, based on internal evidence")
    details = dict(retrieved=OBSERVED, historical_collection_year=2003, cdli_inventory=entry.inventory,
                   introductory_source=page(53), conservation_credit=CREDIT,
                   conservation="Veldhuis reports cleaning and desalination of the Groningen tablets "
                                "following a 1997 conservation decision.",
                   field_basis={"acquisition": "collection statement excluding GIS 21",
                                "conservation": "treatment of all tablets in the collection"})
    issues = [dict(kind="historical_custody", detail=(
        "The 2003 study records a Groningen holding with a Böhl catalogue association. "
        "Current physical custody requires separate confirmation."))]
    resources = []
    if entry.copy_page:
        resources.append(resource("hand_copy", entry.copy_page, number))
        resources.append(resource("transliteration", entry.text_page, number))
        resources.extend(resource("photo", entry.copy_page, number, face) for face in entry.photos)
    if number in (3, 6, 9, 16):
        obj["museum_no"] = f"LB {int(entry.inventory[3:])}"
    if number == 3:
        obj["preservation"] = "One damaged sign in tablet line 5 survives on the envelope"
        details["damage_reference"] = page(55)
    if number == 6:
        details["seal_comparison"] = "Veldhuis identifies the same seal in Fischer, BaM 28, p. 178, no. 38."
    if number == 9:
        # Veldhuis's 2001 edition, not the differently numbered GIS 15.
        obj["dimensions"] = "16.5 × 12.4 × 4 cm"
        details.update(columns=10, measurements_source=GUABBA, measurements_locator="p. 103, §5.2")
        pubs.append(dict(key="cdli:48925", title="A Multiple Month Account from the Gu’abba Rest House",
                         year="2001", authors=AUTHOR, designation="ZA 91", doi="10.1515/zava.2001.91.1.85",
                         reference="pp. 85, 101–103, GIS 9", type="edition", url=GUABBA))
        resources.extend([
            dict(kind="hand_copy", url=GUABBA, locator="p. 101, fig. 1", face="obverse",
                 rights=RIGHTS, credit=AUTHOR),
            dict(kind="transliteration", url=GUABBA, locator="p. 103, §5.2", rights=RIGHTS, credit=AUTHOR),
        ])
    if number == 12:
        identifiers.append(dict(scheme="vat", value="2267", url=heading))
        details.update(previous_inventory="VAT 2267", previous_institution="Vorderasiatisches Museum, Berlin",
                       berlin_acquisition="May 1896", berlin_exchange="24 June 1920",
                       berlin_transfer="Exchanged with Dr. Lederer for Cappadocian tablets",
                       berlin_locator="pp. 60–61 and p. 60 n. 5", later_report=page(61),
                       preservation_source=NABU + "#page=11", preservation_year=1994)
        obj["preservation"] = "Reported in excellent condition in 1994, with an erasure at reverse line 9"
        pubs.append(dict(key="nabu:1994:64", title="A Tablet Recovered and a Missing Barrel of Beer (TU 120)",
                         year="1994", authors=AUTHOR, designation="NABU 1994/3", type="collation",
                         reference="pp. 55–56, no. 64", url=NABU + "#page=11",
                         sha256="03f3d20c622a002c6ca3ade89d7d2d8ca2b0f6c18cf822dcfc5e0d6c5b211b96"))
    if number == 14:
        details["seal_impressions"] = "All over the tablet"
        details["seal_comparison"] = "Veldhuis proposes a probable match to the seal on AAS 191."
    if number in (12, 14):
        alternate = "P543774" if number == 12 else "P543401"
        issues.append(dict(kind="shared_inventory_review", detail=(
            f"{alternate} also carries {entry.inventory}. The assignment rests on the explicit publication "
            "reference for this P number. No merge or transfer to the second record is made.")))
    return compact(dict(
        source="europe_groningen", source_id=p_number(entry.pid), url=heading, status="confirmed",
        basis="Veldhuis identifies GIS 12 as VAT 2267, TUT 120 and P135693 in n. 5" if number == 12
              else "Exact CDLI primary article locator and printed GIS entry",
        object=obj, issues=issues, details=details, identifiers=identifiers,
        publications=pubs, resources=resources,
    ))


def build(records):
    targets = {entry.pid: (number, entry) for number, entry in TABLETS.items()}
    result = []
    for row in records:
        if row["id"] not in targets:
            continue
        number, entry = targets[row["id"]]
        refs = [p for p in row["publications"] if p["publication_id"] == entry.primary]
        if (row["museum_no"] != entry.inventory or {c["collection_id"] for c in row["collections"]} != {690}
                or len(refs) != 1 or refs[0]["publication"]["id"] != entry.primary
                or refs[0]["publication_type"] != "primary" or refs[0].get("exact_reference") != entry.reference
                or refs[0]["entity_id"] != entry.pid):
            raise ValueError(f"Check GIS {number} concordance")
        result.append(record(number, entry))
    if len(result) != len(targets) or len({r["source_id"] for r in result}) != len(targets):
        raise ValueError("Check Groningen targets")
    return sorted(result, key=lambda row: row["source_id"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/europe_groningen.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli))), "Groningen records")


if __name__ == "__main__":
    main()
