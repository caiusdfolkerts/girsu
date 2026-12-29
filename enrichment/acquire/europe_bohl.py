"""Reconcile three Weidner entries and a dated Leiden catalogue photograph."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, p_number, read, sha, write

OBSERVED = "2026-12-26"
WEIDNER = "https://archive.org/download/alterundbedeutun00weiduoft/alterundbedeutun00weiduoft.pdf"
OLZ = ("https://archive.org/download/orientalistische-literaturzeitung_1912-09_15_9/"
       "orientalistische-literaturzeitung_1912-09_15_9.pdf")
PUBLISHER = "https://www.degruyterbrill.com/document/doi/10.1524/olzg.1912.15.16.196/html"
HISTORY = ("https://www.academia.edu/23429748/Clay_Tags_with_Achaemenid_Seal_Impressions_in_the_"
           "Collection_of_the_Dutch_Institute_of_the_Near_East_NINO_and_Elsewhere")
NINO = "https://www.nino-leiden.nl/collections/de-liagre-bohl-collection"
LEIDEN = ("https://melcominternational.eu/wp-content/uploads/2024/09/"
          "Middle-Eastern-Library-in-Leiden_Keuken_Keizers.pdf")
FILES = {
    "olz1912issue9.pdf": "5bf9e3a9e26d7be8bc37ca3988798a1fe146af4dc89f713ddc61a19666420d8a",
    "weidner1914.pdf": "84fa4ab12acf6cd638502b61828f166b34bdff16786a5c39896d3e42f7868c7f",
    "melcom.pdf": "19d4747b890112a0d7b351d586853998d694aacbd166679c8b5ae828e644a48a",
}


class Plate(NamedTuple):
    museum_no: str
    printed_no: str
    printed_page: int
    role: str
    cdli_ref: str
    bdtns: str
    faces_with_seal_label: tuple[str, ...]


# The 1914 scan shows a zero in P 310. Retain the capital O found in
# CDLI's exact_reference field rather than normalizing all O/0 pairs.
PLATES = {
    100193: Plate("LB 0238", "P 351", 79, "primary", "79 P351", "003781", ("obverse",)),
    134289: Plate("LB 0260", "P 310", 78, "history", "78 P 31O", "014494", ("obverse", "reverse")),
}


def weidner_row(pid, entry):
    number, page = entry.printed_no, entry.printed_page
    url = f"{WEIDNER}#page={page + 12}"
    locator = f"p. {page}, {number}"
    author = "Ernst F. Weidner"
    rights = "Gerstein Library, University of Toronto scan. Internet Archive metadata states NOT_IN_COPYRIGHT."
    issues = [dict(kind="external_reference_review", detail=(
        "BDTNS 014494 has P100193 and P134289 links. Its LB 260, TLB 3 148 and p. 78 P 310 "
        "identify P134289. P100193 cites the distinct p. 79 P 351 and carries LB 238."))]
    if pid == 134289:
        issues.append(dict(kind="bibliography_review", detail=(
            "The historical CDLI reference ends in 31O with a letter. The printed caption is P 310.")))
    return dict(
        source_id=p_number(pid), source="europe_weidner", status="confirmed", url=url,
        basis="Exact article, page and caption with separate LB and BDTNS concordances",
        identifiers=[dict(scheme="peiser", value=number, url=url)],
        object=dict(acquisition="Formerly in the collection of Felix Ernst Peiser"),
        details=dict(
            retrieved=OBSERVED, cdli_reference=entry.cdli_ref, cdli_inventory=entry.museum_no,
            bdtns=entry.bdtns, printed_identifier=number,
            holding_reference="p. 78 n. 1 continued on p. 79",
            holding_url=WEIDNER + "#page=90",
            collection_history=dict(url=HISTORY, locator="ARTA 2004.001, pp. 2–4",
                                    title="Clay Tags with Achaemenid Seal Impressions in the Collection "
                                          "of the Dutch Institute of the Near East (NINO) and Elsewhere",
                                    scope="Peiser collection", detail=(
                                        "Böhl acquired the collection from Toni Peiser in stages in "
                                        "1922/23 and 1925. No specific transfer year is assigned here.")),
            seal_labels_in_drawing=list(entry.faces_with_seal_label),
            scan_record="https://archive.org/details/alterundbedeutun00weiduoft",
            sha256=FILES["weidner1914.pdf"],
        ),
        publications=[dict(key="cdli:7573", type="edition", authors=author, year="1914",
                           title="Neue Schaltjahre aus der Zeit der Dynastie von Ur",
                           designation="ABAA (KAO 4)", reference=locator, url=url)],
        resources=[dict(kind="hand_copy", face=face, url=url, credit=author, rights=rights,
                        locator=f"{locator}, {label}")
                   for face, label in (("obverse", "Vorderseite"), ("reverse", "Rückseite"))],
        issues=issues,
    )


def peiser_unlocated(row):
    refs = [p for p in row["publications"] if p["publication_type"] == "primary"]
    if (row["id"] != 124366 or row["museum_no"] != "LB — ?" or row["designation"] != "OLZ 15, 392 P284"
            or {c["collection_id"] for c in row["collections"]} != {322}
            or len(refs) != 1 or refs[0]["publication_id"] != 31748 or refs[0]["entity_id"] != 124366
            or refs[0]["publication"]["id"] != 31748 or refs[0]["publication"]["year"] != "1912"
            or refs[0]["publication"]["designation"] != row["designation"]):
        raise ValueError("Check Peiser P 284")
    author = "Ernst Weidner"
    url = OLZ + "#page=4"
    base = dict(url=url, credit=author, rights="1912 historical edition, Internet Archive scan. Link only.")
    return dict(
        source_id="P124366", source="europe_weidner", status="confirmed", url=url,
        basis="Exact Peiser collection, item, journal volume, column and year",
        identifiers=[dict(scheme="peiser", value="P. 284", url=url)],
        object=dict(acquisition="In the collection of Felix Ernst Peiser in 1912"),
        details=dict(
            retrieved=OBSERVED, holding_reference="col. 392", printed_identifier="P. 284",
            sha256=FILES["olz1912issue9.pdf"], historical_date_attribution="Dungi 54, month 11",
            date_reference="col. 393, discussion following the translation",
            scan_record="https://archive.org/details/orientalistische-literaturzeitung_1912-09_15_9",
            publisher_metadata=PUBLISHER,
        ),
        publications=[dict(key="cdli:31748", title="Zur altbabylonischen Jahresbenennung", authors=author,
                           designation="OLZ 15, no. 9", year="1912", doi="10.1524/olzg.1912.15.16.196",
                           reference="cols. 392–393, P. 284", type="edition", url=url)],
        resources=[dict(base, kind="hand_copy", face="obverse", locator="col. 392, Vs."),
                   dict(base, kind="hand_copy", face="reverse", locator="col. 392, Rs."),
                   dict(base, kind="transliteration", locator="col. 392, P. 284"),
                   dict(base, kind="translation", language="de", url=OLZ + "#page=5",
                        locator="col. 393, opening paragraph")],
        issues=[
            dict(kind="custody_review", detail="The present location and any LB number are unconfirmed."),
            dict(kind="bibliography_review", url=PUBLISHER, detail=(
                "The publisher gives pp. 196–197 and groups the article with issues 1–6. "
                "The scan prints no. 9 and columns 392–393.")),
            dict(kind="historical_date_review", detail=(
                "The historical dating uses Dungi 54, month 11. CDLI gives Šulgi 45, month 10. "
                "The historical chronological convention is retained separately.")),
        ],
    )


def leiden_row():
    url = LEIDEN + "#page=11"
    locator = "slide 11, LB 3511"
    return dict(
        source_id="P368705", source="europe_melcom", status="confirmed", url=url,
        basis="LB 3511 on an illustrated Leiden University slide and in the NINO highlights list",
        object=dict(museum_no="LB 3511", dimensions="15,6 × 12,8 cm", material="pottery"),
        details=dict(
            retrieved=OBSERVED, locator=locator, sha256=FILES["melcom.pdf"],
            reported_location="Rijksmuseum van Oudheden, Leiden", location_source_date="2024-05",
            subject="Agricultural organization", nino_source=NINO, nino_material="clay",
        ),
        publications=[dict(key="melcom:2024:leiden", type="catalogue", url=url,
                           title="Middle Eastern Library, NINO Library, Leiden University Libraries",
                           authors="Mariëtte Keuken and Anita Keizers", year="2024", reference=locator)],
        resources=[dict(kind="photo", url=url, locator=locator, credit="Rijksmuseum van Oudheden, Leiden",
                        rights="RMO photograph in a Leiden University presentation. Link only.")],
        issues=[dict(kind="custody_review", url=NINO, detail=(
            "Slide 11 lists RMO for this item and mentions a March 2024 collection move. NINO gives "
            "a general February 2024 transfer of clay tablets to Leiden University Libraries. "
            "The current location of this individual piece requires confirmation."))],
    )


def check_plate(row, entry):
    resources = [x["external_resource_key"] for x in row["external_resources"]
                 if x["external_resource_id"] == 1 and x["external_resource"]["abbrev"] == "BDTNS"
                 and x["artifact_id"] == row["id"]]
    refs = [(x["publication_type"], x.get("exact_reference")) for x in row["publications"]
            if x["publication_id"] == 7573 and x["publication"]["id"] == 7573 and x["entity_id"] == row["id"]]
    if refs != [(entry.role, entry.cdli_ref)] or resources != [entry.bdtns]:
        raise ValueError(f"Check references for {entry.museum_no}")
    if row["id"] == 134289 and not any(
        ref["publication_id"] == 110387 and ref.get("exact_reference") == "148"
        and ref["publication_type"] == "primary" for ref in row["publications"]
    ):
        raise ValueError("Check LB 260 and TLB 3 148")


def build(records):
    targets = {entry.museum_no: pid for pid, entry in PLATES.items()}
    targets["LB 3511"] = 368705
    plates, slides = [], []
    for row in records:
        if row["id"] == 124366:
            plates.append(peiser_unlocated(row))
            continue
        if row.get("museum_no") not in targets:
            continue
        pid = row["id"]
        if (targets[row["museum_no"]] != pid
                or {x["collection_id"] for x in row["collections"]} != {690}):
            raise ValueError("Check Böhl inventory and collection")
        if pid in PLATES:
            entry = PLATES[pid]
            check_plate(row, entry)
            plates.append(weidner_row(pid, entry))
        else:
            slides.append(leiden_row())
    plates.sort(key=lambda r: r["source_id"])
    if [r["source_id"] for r in plates] != sorted(map(p_number, (*PLATES, 124366))) or len(slides) != 1:
        raise ValueError("Missing or repeated Böhl inventory")
    return plates, slides


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path, help="Optional directory containing the three PDF sources")
    args = parser.parse_args()
    if args.verify_cache:
        for name, digest in FILES.items():
            if sha(args.verify_cache / name) != digest:
                raise ValueError(f"Check {name}")
    plates, slides = build(read(args.cdli))
    print(write(args.output_dir / "europe_weidner.jsonl.gz", plates), "Weidner entries")
    print(write(args.output_dir / "europe_melcom.jsonl.gz", slides), "MELCom entry")


if __name__ == "__main__":
    main()
