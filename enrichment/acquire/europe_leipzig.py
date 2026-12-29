"""Reconcile twelve Leipzig SIL inventories with LAOS 1 catalogue entries."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write

PREVIEW = ("https://api.pageplace.de/preview/DT0400.9783447395984_A62997308/"
           "preview-9783447395984_A62997308.pdf")
PUBLISHER = ("https://www.harrassowitz-verlag.de/Die_Keilschrifttexte_des_Altorientalischen_"
             "Instituts_der_Universit%C3%A4t_Leipzig/title_2088.ahtml")
MUNSTER = "https://www.uni-muenster.de/Altoriental/forschung/laufend/EditionBearbeitung.html"
SHA256 = "7aa1471b76734e20cc99768ee3ed2f9c6be324443e06f0a9613a8b0cff3f6e43"


class Inventory(NamedTuple):
    sil: int
    number: int
    page: int
    edition: str
    plate: str


# Streck and Tardi, catalogue pp. 3–5. The PDF preview ends on printed
# p. 9, so the plate and edition pages are print references only.
ITEMS = {
    481047: Inventory(2, 3, 3, "12–13", "III"),
    481048: Inventory(3, 4, 3, "13", "III"),
    481050: Inventory(48, 7, 3, "15", "V"),
    481056: Inventory(67, 13, 4, "18", "VIII"),
    481057: Inventory(68, 14, 4, "19", "VIII"),
    481058: Inventory(69, 15, 4, "19", "VIII"),
    481059: Inventory(71, 16, 4, "19–20", "IX"),
    481060: Inventory(72, 17, 4, "20–21", "X"),
    481066: Inventory(86, 23, 4, "24", "XIII"),
    481070: Inventory(97, 27, 4, "26–27", "XV"),
    481078: Inventory(115, 35, 5, "30", "XVIII"),
    481079: Inventory(306, 36, 5, "30–31", "XIX"),
}


def catalogue(pid, entry):
    inventory = f"SIL {entry.sil}"
    url = PREVIEW + f"#page={entry.page + 9}"
    ref = f"no. {entry.number}, {inventory}"
    edition = ("pp. " if "–" in entry.edition else "p. ") + entry.edition
    details = dict(retrieved="2026-12-26", catalogue_page=entry.page, printed_edition_pages=entry.edition,
                   plate=entry.plate, publication_number=entry.number, catalogue_type="Ur-III Wirtschaftsurkunde",
                   series_name="Semitistisches Institut Leipzig", author_bibliography_url=MUNSTER,
                   locator_scope="Print references. The public preview ends on p. 9.",
                   collection_history_url=PREVIEW + "#page=10")
    issues = []
    if 1 <= entry.sil <= 6:
        details.update(field_basis={"inventory_assignment": "inventory_range"}, inventory_range="SIL 1–6",
                       inventory_assignment=dict(year=1957, assigned_by="H.-S. Schuster",
                                                 reference="p. 2 and n. 9, continued on p. 3",
                                                 url=PREVIEW + "#page=11"))
    if entry.sil == 306:
        details["early_mention"] = "Prewar inventory example, p. 1. The numbering history is uncertain."
        issues.extend([
            dict(kind="bibliography_review", detail=(
                "The introduction, p. 1, associates SIL 306 with no. 37. The catalogue on p. 5 "
                "identifies no. 36 with SIL 306 and no. 37 with SIL 99. CDLI agrees with the catalogue.")),
            dict(kind="inventory_review", detail=(
                "A note accompanying the restoration report includes SIL 306 among entries marked "
                "without number. The authors leave open whether the number was new or restored "
                "after firing (pp. 2–3 n. 9).")),
        ])
    return compact(dict(
        source_id=p_number(pid), source="europe_leipzig", status="confirmed", url=url,
        basis="Exact SIL number and primary edition number in the printed Leipzig inventory",
        object=dict(museum_no=inventory, collection="Altorientalisches Institut, Universität Leipzig",
                    artifact_type="clay tablet"),
        publications=[
            dict(key="laos:1:streck-tardi", isbn="9783447065788", year="2011", type="inventory",
                 designation="LAOS 1, pp. 1–7", authors="Michael P. Streck and Carsten Tardi",
                 title="Die Tontafelsammlung des Altorientalischen Institutes der Universität Leipzig",
                 reference=f"Katalog, p. {entry.page}, {ref}", url=url),
            dict(key="cdli:207178", year="2011", type="edition", authors="Hans Neumann", title="Ur III-Texte",
                 designation="LAOS 1, pp. 9–34", reference=f"{ref}, {edition}, pl. {entry.plate}",
                 url=PUBLISHER),
        ], details=details, issues=issues,
    ))


def build(records):
    rows = []
    for row in records:
        pid = row["id"]
        if pid not in ITEMS:
            continue
        entry = ITEMS[pid]
        if (row["museum_no"] != f"SIL {entry.sil:03}"
                or {c["collection_id"] for c in row["collections"]} != {1042}
                or [(p["publication_id"], p.get("exact_reference")) for p in row["publications"]
                    if p["publication_type"] == "primary" and p["entity_id"] == pid]
                != [(207178, str(entry.number))]):
            raise ValueError(f"Check LAOS 1 reference of {p_number(pid)}")
        rows.append(catalogue(pid, entry))
    rows.sort(key=lambda r: r["source_id"])
    if [r["source_id"] for r in rows] != sorted(map(p_number, ITEMS)):
        raise ValueError("Missing or repeated Leipzig evidence")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache and hashlib.sha256((args.verify_cache / "laos1.pdf").read_bytes()).hexdigest() != SHA256:
        raise ValueError("Check LAOS 1 preview")
    print(write(args.output_dir / "europe_leipzig.jsonl.gz", build(read(args.cdli))), "europe_leipzig")


if __name__ == "__main__":
    main()
