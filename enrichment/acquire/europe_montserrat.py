"""Molina 1996 catalogue, transliteration locators and Waetzoldt's seal list."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write

OBSERVED = "2026-12-26"
URL = ("https://www.academia.edu/10125289/Tablillas_Administrativas_Neosumerias_del_Museo_de_"
       "Montserrat_Transliteraciones_e_%C3%8Dndices_Aula_Orientalis_Supplementa_11_Editorial_"
       "AUSA_Barcelona_1996_483_pp_con_un_Ap%C3%A9ndice_de_H_Waetzoldt_Katalog_der_"
       "Siegelabrollungen_auf_den_neusumerischen_Texten_aus_Montserrat_ISBN_84_88810_31_8")
PUB = dict(key="cdli:1652739", designation="AuOr. Suppl. 11", authors="Manuel Molina",
           title="Tablillas administrativas neosumerias de la Abadía de Montserrat (Barcelona). "
                 "Transliteraciones e índices", isbn="84-88810-31-8", year="1996", url=URL)


class Entry(NamedTuple):
    museum_no: int
    number: int
    catalogue_page: int
    edition_page: int
    tablet: tuple[int, int, int] | None
    envelope: tuple[int, int, int] | None = None


# Cross-checked by both number and MM inventory, using the catalogue and
# the headings of the individual editions. A heading can be followed by
# further pages. Dimensions are omitted where OCR confuses S with 5 or 8.
ITEMS = {
    101553: Entry(578, 258, 23, 314, (25, 28, 18)),
    101585: Entry(596, 290, 24, 329, (41, 49, 26)),
    119749: Entry(231, 388, 27, 370, None),
    119750: Entry(353, 389, 27, 371, (34, 35, 17)),
    119752: Entry(404, 391, 27, 372, (43, 27, 16)),
    119754: Entry(431, 393, 27, 373, None),
    119755: Entry(439, 394, 27, 373, (50, 42, 20)),
    119763: Entry(515, 402, 27, 375, (52, 37, 19)),
    119898: Entry(738, 537, 31, 408, (40, 34, 17)),
    119964: Entry(827, 603, 32, 423, (50, 43, 23)),
    119968: Entry(844, 607, 32, 424, (52, 67, 21)),
    119969: Entry(848, 608, 32, 425, (36, 31, 14), (48, 44, 27)),
    119986: Entry(915, 625, 33, 429, (40, 38, 19)),
    119987: Entry(917, 626, 33, 429, (61, 47, 17)),
    119993: Entry(924, 632, 33, 431, (30, 43, 21)),
    120003: Entry(939, 642, 33, 433, (37, 33, 14)),
    120029: Entry(991, 668, 34, 438, (31, 28, 14), (47, 41, 29)),
    120031: Entry(993, 670, 34, 439, None),
    120042: Entry(1005, 681, 34, 441, None),
    120093: Entry(1122, 732, 35, 451, (40, 40, 14)),
    120103: Entry(1139, 742, 36, 453, (50, 48, 30)),
    120112: Entry(1155, 751, 36, 455, (34, 36, 11)),
    120113: Entry(1156, 752, 36, 456, (65, 34, 26)),
}
SEALS = {
    608: "unnumbered list of illegible legends following seal 224, text 608",
    668: "seal 160, text 668",
    732: "seal 179, text 732",
}


def check(row, item):
    pairs = {(p["publication_id"], p.get("exact_reference")) for p in row["publications"]
             if p["publication"]["id"] == p["publication_id"] and p["entity_id"] == row["id"]}
    if (row["museum_no"] != f"MM {item.museum_no:04}"
            or {c["collection_id"] for c in row["collections"]} != {677}
            or not {(27024, str(item.number)), (1652739, str(item.number))} <= pairs):
        raise ValueError(f"Check MM crosswalk for {p_number(row['id'])}")


def size(values):
    return " × ".join(map(str, values)) + " mm"


def evidence(pid, item):
    n = item.number
    entry = f"no. {n} (MM {item.museum_no})"
    catalogue = f"Catálogo, p. {item.catalogue_page}, {entry}"
    edition = f"Transliteraciones, p. {item.edition_page}, {entry}"
    obj = dict(museum_no=f"MM {item.museum_no}", collection="Museu de l’Orient Bíblic de Montserrat")
    details = dict(retrieved=OBSERVED, source_form="Author copy, indexed OCR",
                   text_number=n, catalogue_locator=catalogue, first_edition_page=item.edition_page,
                   chronological_group="Lagaš, p. 66 (includes uncertain attributions)")
    publications = [dict(PUB, type="edition", reference=f"{catalogue}. {edition}")]
    # Avoid turning the broader chronological grouping into an assertion
    # for entries with uncertain or illegible qualifiers.
    if n in (537, 625, 732):
        obj["provenience"] = "Lagaš (?)"
    elif n not in (626, 642, 751, 752):
        obj["provenience"] = "Lagaš"
    if item.tablet:
        obj["dimensions"] = size(item.tablet)
        details["dimension_basis"] = "Printed order, p. 17 n. 1. Sizes can refer to preserved fragments."
    else:
        details["dimension_gap"] = "Unclear digit in indexed catalogue"
    if item.envelope:
        note = 13 if n == 608 else 16
        obj.update(artifact_type="tablet and envelope",
                   dimensions=f"Tablet {size(item.tablet)}, envelope {size(item.envelope)}")
        details.update(tablet_mm=list(item.tablet), envelope_mm=list(item.envelope),
                       component_locator=f"p. {item.catalogue_page} n. {note}")
    if n in SEALS:
        obj["seal"] = "seal impression"
        details["seal_locator"] = f"H. Waetzoldt, Siegelliste, {SEALS[n]}"
        publications.append(dict(PUB, type="seal_catalogue", reference=details["seal_locator"],
                                 section_author="Hartmut Waetzoldt"))
        if n == 608:
            details["seal_condition"] = "Legend illegible, line count undetermined"
        elif n == 668:
            details["legend_measurement"] = dict(height_mm=9, width_mm=16.2,
                                                 order_reference="Siegelliste, pp. 463–464")
    if n == 742:
        details["locator_note"] = "The running text on p. 453 preserves 1139. The catalogue supplies no. 742."
    return compact(dict(
        source_id=p_number(pid), source="europe_montserrat", status="confirmed", url=URL,
        basis="Montserrat MM inventory with matching MVN 18 and AuOr. Suppl. 11 references",
        object=obj, publications=publications, details=details,
        resources=[dict(kind="transliteration", locator=edition, url=URL, credit="Manuel Molina",
                        rights="Author copy. Link only. © 1996 Manuel Molina and Editorial AUSA.")],
    ))


def build(records):
    rows = []
    for row in records:
        pid = row["id"]
        if pid in ITEMS:
            check(row, ITEMS[pid])
            rows.append(evidence(pid, ITEMS[pid]))
    rows.sort(key=lambda r: r["source_id"])
    if [r["source_id"] for r in rows] != sorted(map(p_number, ITEMS)):
        raise ValueError("Missing or repeated Montserrat entry")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    print(write(args.output_dir / "europe_montserrat.jsonl.gz", build(read(args.cdli))), "europe_montserrat")


if __name__ == "__main__":
    main()
