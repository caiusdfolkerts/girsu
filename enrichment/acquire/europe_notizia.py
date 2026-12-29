"""Reconcile the item headings and earlier editions cited in Notizia, SEL 34–36.

The record number and the issue pagination are separate. Check the former
against the full museum concordance, retaining both versions of the latter.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write

OBSERVED = "2026-12-26"
ARTICLE = ("https://www.academia.edu/44490683/I_prestiti_%C5%A1e_ur5_ra_di_periodo_neo_sumerico_da_"
           "%C4%9Cirsu_Laga%C5%A1_Gli_anni_%C5%A0ulgi_12_39_e_nuove_fonti_documentarie")
AUTHOR = "Palmiro Notizia"
RIGHTS = "Link to author's copy. Text and illustrations remain with the rights holders."
PUBLICATION = dict(key="cdli:53560", url=ARTICLE, authors=AUTHOR, year="2017–2019",
                   title="I prestiti še ur5-ra di periodo neo-sumerico da Ĝirsu-Lagaš. "
                         "Gli anni Šulgi 12-39 e nuove fonti documentarie",
                   designation="SEL 34–36, pp. 269–285")


class Entry(NamedTuple):
    pid: int
    cdli_page: int
    pages: str
    inventory: str
    registration: str | None
    date: str
    measure: str


# Factual concordance from pp. 276–282, §§4.1–4.2. The header of no. 2
# assigns the first dimensions to the envelope, the table to the assembly.
EDITIONS = {
    1: Entry(388794, 263, "277", "LB 261", None, "Š 12/XI/-", "49×43×31"),
    2: Entry(202317, 263, "277–278", "BM 20994A", "1895-10-17-1034A", "Š 48/-/-", "49*×33*×18*"),
    3: Entry(202613, 264, "278", "BM 21296", "1895-11-12-55", "Š 48/-/-", "40×31×18"),
    4: Entry(320170, 265, "279", "BM 22950", "1897-05-11-96", "Š 48/-/-", "34×30×13"),
    5: Entry(202272, 265, "279", "BM 20858A", "1895-10-17-898A", "Š 48/VII/-", "58×49×34"),
    6: Entry(203991, 266, "280", "BM 21033", "1895-10-18-23", "Š 48/XIdiri/-", "33×30×15"),
    7: Entry(381311, 266, "280–281", "BM 85421A", "1899-04-15-228A", "AS 1/IX/-", "47×42×25"),
    8: Entry(381418, 267, "281", "BM 85647", "1899-04-15-454", "AS 1/IX/-", "38×34×18"),
    9: Entry(320122, 267, "281–282", "BM 22900", "1897-05-11-46", "AS 1/X/-", "49×40×30"),
    10: Entry(204225, 268, "282", "BM 25960", "1898-02-16-1014", "AS 1/X/-", "35×36×15"),
    11: Entry(204295, 268, "282", "BM 28345", "1898-10-10-352", "AS 1/XI/-", "30×29×13"),
}


class Citation(NamedTuple):
    publication_id: int
    reference: str | None
    printed: str
    locator: str | None = None
    role: str = "primary"


# Table 1 also has LB 261 (edition 1 above) and PDT 2 910* (no concordance
# in these inputs). The heading after 10 in the first ASJ entry on p. 271
# is a note call. Page 285 shows the item number 10 on its own.
TABLE = {
    101913: Citation(9458, "p. 7 10", "ASJ 2: 7 10", "pp. 271–272"),
    200586: Citation(52934, "167, AO 07872", "ZA 90: 167 AO 7872*", "pp. 271–272"),
    107060: Citation(14388, "181", "MTBM 181", "p. 272"),
    340597: Citation(123683, "1944", "BPOA 2 1944"),
    101960: Citation(9458, "p. 19 55", "ASJ 2: 19 55*", "p. 272, incl. n. 5"),
    499286: Citation(220595, "12", "CTPSM 1 12"),
    499285: Citation(220595, "10", "CTPSM 1 10", "p. 272"),
    380580: Citation(110505, "1715", "PPAC 5 1715", "p. 272"),
    203036: Citation(111214, "83", "Nisaba 10 83", "p. 273"),
    380132: Citation(110505, "1529", "PPAC 5 1529", "p. 274"),
    114636: Citation(21834, "181", "MVN 6 181", "p. 275"),
    114524: Citation(21834, "16", "MVN 6 16", "p. 273"),
    115387: Citation(22257, "587", "MVN 7 587", "p. 273"),
    115119: Citation(22257, "234", "MVN 7 234", "p. 273"),
    115166: Citation(22257, "289", "MVN 7 289", "p. 276"),
    203159: Citation(110505, "576", "PPAC 5 576", "p. 275"),
    114868: Citation(21834, "475", "MVN 6 475*", "p. 276"),
    115214: Citation(22257, "345", "MVN 7 345", "p. 276"),
    202673: Citation(111214, "94 & 95", "Nisaba 10 94-95", "p. 273"),
    131399: Citation(38258, "290", "SAT 1 290", "p. 275"),
    116060: Citation(23330, "46", "MVN 11 46", "p. 274"),
}

# Additional named items in the discussion and notes. References alone do
# not assign these items to the class of loan documents.
OTHER = {
    108392: Citation(15873, "pl. 02-03, BM 017743", "CT 1: 2 94-10-15 3", "p. 272, n. 4"),
    136195: Citation(43123, "063", "UDT 63", "p. 272, n. 4"),
    202674: Citation(110425, "163", "BPOA 1 163", "p. 273"),
    101972: Citation(9458, "p. 23 67", "ASJ 2: 23 67", "p. 273 and p. 274, n. 9"),
    101971: Citation(9458, "p. 23 66", "ASJ 2: 23 66", "p. 273"),
    108785: Citation(16206, "53", "CTNMC 53", "p. 273, n. 6"),
    114521: Citation(62024, "7011", "ITT 4 7011", "p. 273, n. 6", "history"),
    202689: Citation(1747109, "BM 24897", "QNAR 1 BM 24897", "p. 274"),
    102680: Citation(10211, "p. 139 123", "ASJ 19: 139 123", "p. 274, nn. 8, 11"),
    112405: Citation(19771, None, "Jubileum LB 280", "p. 274, n. 9"),
    112885: Citation(167287, "p. 85 126", "Orient 16: 85 126", "p. 274, n. 10", "history"),
    202677: Citation(110505, "659", "PPAC 5 659", "p. 274, n. 10"),
    127255: Citation(34040, "566", "Princeton 1 566", "p. 274, n. 10"),
    110274: Citation(17696, "1", "HSS 4 1", "p. 274, n. 11"),
    321142: Citation(111214, "87", "Nisaba 10 87", "p. 275, n. 14"),
    116507: Citation(23579, "245", "MVN 12 245", "p. 275, n. 14"),
    116558: Citation(23579, "296", "MVN 12 296", "p. 275, n. 14"),
}


def check_publication(row, publication_id, reference, role="primary"):
    refs = [p for p in row["publications"] if p["publication_id"] == publication_id]
    if (len(refs) != 1 or refs[0]["publication"]["id"] != publication_id
            or refs[0]["entity_id"] != row["id"] or refs[0]["publication_type"] != role
            or (refs[0].get("exact_reference") or "").strip() != (reference or "")):
        raise ValueError(f"Check citation on {p_number(row['id'])}")


def check_edition(row, number, entry):
    cdli_ref = f"{entry.cdli_page} no. {number:02d}"
    check_publication(row, 53560, cdli_ref)
    if row["id"] != entry.pid or row["designation"].strip() != f"SEL 34-36, {cdli_ref}":
        raise ValueError(f"Check Notizia entry {number}")
    expected_inventory = "LB 0261"
    expected_collection = 690
    if entry.registration:
        expected_inventory = "BM " + entry.inventory[3:].removesuffix("A").zfill(6)
        expected_collection = 868
        year, month, day, serial = entry.registration.split("-")
        key = f"W_{year}-{month}{day}-{serial.replace('A', '-a')}"
        resources = [x["external_resource_key"] for x in row["external_resources"]
                     if x["external_resource_id"] == 92 and x["external_resource"]["abbrev"] == "BM"
                     and x["artifact_id"] == row["id"]]
        if resources != [key] or serial.endswith("A") != entry.inventory.endswith("A"):
            raise ValueError(f"Check full BM registration of no. {number}")
    if (row["museum_no"] != expected_inventory
            or {c["collection_id"] for c in row["collections"]} != {expected_collection}):
        raise ValueError(f"Check inventory of no. {number}")


def edition_row(number, entry):
    pages = ("pp. " if "–" in entry.pages else "p. ") + entry.pages
    locator = f"§4.2, {pages}, text {number}"
    reference = f"§4.1, p. 276 and {locator}"
    if number == 1:
        reference += " and p. 285, table 1"
    closed = number in (1, 5, 7, 9)
    scope = "closed envelope" if closed else "tablet"
    marks = compact(dict(
        scope="component" if entry.inventory.endswith("A") else "item",
        applies_to=entry.inventory, retrieved=OBSERVED, date_as_printed=entry.date,
        measurement_scope=scope, ruling="unruled" if closed or number == 10 else "ruled",
        seal_impression=scope if closed or number == 10 else None,
    ))
    obj = compact(dict(museum_no=entry.inventory, accession_no=entry.registration,
                       dimensions=entry.measure + " mm", artifact_type=scope))
    if number == 2:
        obj.update(artifact_type="envelope fragment with tablet inside",
                   dimensions=f"{entry.measure} mm (outer), 39×34×14* mm (tablet)",
                   preservation="Only part of the envelope reverse text survives. The inner tablet "
                                "is legible on the obverse and at right on the reverse.")
        marks.update(ruling={"tablet": "ruled", "envelope": "unruled"}, seal_impression="envelope",
                     measurement_scope="The first measurement refers to the tablet in its envelope in §4.1 "
                                       "and to the envelope in §4.2. The second refers to the tablet.")
    if number == 3:
        marks["envelope_note"] = "The editor mentions a lost covering on p. 278."
    return dict(
        source_id=p_number(entry.pid), source="europe_notizia", status="confirmed", url=ARTICLE,
        basis=("Primary edition number, BM inventory and full registration including any suffix" if number != 1
               else "Primary edition number, LB inventory and explicit CDLI P number"),
        object=obj, details=marks, publications=[dict(PUBLICATION, type="edition", reference=reference)],
        issues=[dict(kind="bibliography_review", detail=(
            f"CDLI gives p. {entry.cdli_page} for text {number}. The published entry starts on "
            f"p. {entry.pages[:3]}."))],
        resources=[dict(kind="transliteration", locator=locator, url=ARTICLE, credit=AUTHOR, rights=RIGHTS),
                   dict(kind="translation", language="it", locator=locator, url=ARTICLE, credit=AUTHOR,
                        rights=RIGHTS)],
    )


def cited_row(pid, entry):
    locators = [entry.locator] if entry.locator else []
    details = compact(dict(retrieved=OBSERVED, cdli_publication_id=entry.publication_id,
                           cdli_reference=entry.reference, cdli_publication_role=entry.role))
    if pid in TABLE:
        locators.append("p. 285, table 1")
        if entry.printed.endswith("*"):
            details["asterisk"] = "Notizia marks the administrative term še ur5-ra as absent."
    obj = {}
    if pid == 101913:
        obj.update(artifact_type="closed envelope", material="clay")
        details["seal_impression"] = "envelope"
    if pid == 200586:
        details["envelope_note"] = "Notizia suggests that the loan term may have occurred on a lost envelope."
    if pid == 101960:
        details["envelope_note"] = "Notizia suggests that the month may have occurred on a lost envelope."
    if pid == 112405:
        details.update(seal_impression="envelope", reported_seal_owner="Ur-Ĝišbare")
    if pid == 107060:
        details.update(date_as_printed="Š 27/XIdiri", alias_evidence=(
            "https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen-2.pdf#page=9624"),
            alias_reference="AST Ur III (BDTNS), p. 9623, BDTNS 032372")
    pub = dict(PUBLICATION, reference=", ".join(locators), cited_as=entry.printed, type="discussion")
    return compact(dict(
        source="europe_notizia_citations", source_id=p_number(pid), status="confirmed", url=ARTICLE,
        basis="Exact cited publication and item concordance", details=details,
        object=obj, publications=[pub],
    ))


def build(records):
    targets = {entry.pid: (number, entry) for number, entry in EDITIONS.items()}
    cited = TABLE | OTHER
    editions, references = [], []
    for row in records:
        pid = row["id"]
        if pid in targets:
            number, entry = targets[pid]
            check_edition(row, number, entry)
            editions.append(edition_row(number, entry))
        if pid in cited:
            item = cited[pid]
            check_publication(row, item.publication_id, item.reference, item.role)
            if pid == 108392 and row.get("accession_no") != "1894-10-15, 0003":
                raise ValueError("Check CT 1 registration")
            if pid == 107060 and not any(
                x["external_resource_id"] == 1 and x["external_resource_key"].zfill(6) == "032372"
                for x in row["external_resources"]
            ):
                raise ValueError("Check MTBM concordance")
            references.append(cited_row(pid, item))
    for collection, expected in ((editions, targets), (references, cited)):
        collection.sort(key=lambda r: r["source_id"])
        if [r["source_id"] for r in collection] != sorted(map(p_number, expected)):
            raise ValueError("Missing or repeated Notizia citations")
    return editions, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    editions, citations = build(read(args.cdli))
    print(write(args.output_dir / "europe_notizia.jsonl.gz", editions), "editions")
    print(write(args.output_dir / "europe_notizia_citations.jsonl.gz", citations), "citations")


if __name__ == "__main__":
    main()
