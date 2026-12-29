"""Audit Istanbul letter editions mentioned in Yıldız’s survey."""
from __future__ import annotations

import argparse
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, sha, write
from .istanbul import ISTANBUL, publications

TCS = 39028
RA = 1657629
YILDIZ = "https://dergipark.org.tr/en/download/article-file/12673#page=1"
DIGEST = "0ca726374bfc9387621a20ff020793b0168c07cdb43467d133427d007a35762d"
WORKS = {
    TCS: dict(key="bdtns:B000400", authors="Edmond Sollberger", year="1966",
              title="The Business and Administrative Correspondence under the Kings of Ur",
              designation="TCS 1", series="Texts from Cuneiform Sources", volume="1"),
    RA: dict(key="bdtns:B000726", authors="Bertrand Lafont", year="1990",
             title="Nouvelles lettres du temps des rois d’Ur",
             designation="RA 84", journal="Revue d’Assyriologie et d’Archéologie Orientale",
             volume="84", pages="165–169"),
}

# CDLI’s compound inventory entries, and the explicit alternative to a
# queried suffix. The order and component boundaries are material here.
COMPOUNDS = {
    111360: ("Ist L 06553 + 06591", "L 06553+L 06591", "L. 06553+L. 06591"),
    145700: ("Ist L 00866 & MAH 16278", "MAH 16278 (tab.) + L 00866 (env., Istanbul Archaeological Museum)",
             "MAH 16278 (tab.) + L. 00866 (env., Istanbul Archaeological Museum)"),
    145705: ("Ist L 11051bis ?", "L 11041", "L. 11041"),
}


def inventory(pid, cdli):
    if pid in COMPOUNDS:
        expected, bdt, ora = COMPOUNDS[pid]
        if cdli != expected:
            raise ValueError(f"Check compound or uncertain inventory at {pid}")
        return bdt, ora
    number = re.fullmatch(r"Ist L ([0-9]{5})", cdli)
    if not number:
        raise ValueError(f"Check L number for {pid}")
    return "L " + number[1], "L. " + number[1]


def select(records):
    chosen = {}
    seen = set()
    for row in records:
        if not ISTANBUL.intersection(x["collection_id"] for x in row.get("collections", ())):
            continue
        pid = row["id"]
        links = publications(row)
        for key in (TCS, RA):
            for ref in links.get(key, ()):
                if pid in chosen or (key, ref) in seen:
                    raise ValueError(f"Ambiguous letter {pid}")
                chosen[pid] = (key, ref, row)
                seen.add((key, ref))
    if len(chosen) != 88 or {ref for key, ref in seen if key == RA} != {f"169 {i}" for i in range(1, 5)}:
        raise ValueError("Check letter coverage")
    return chosen


def read_labels(folder, ids):
    result = {}
    for name in ("bdtns", "oracc"):
        selected = {}
        for record in read(folder / f"{name}.jsonl.gz"):
            pid = int(record["source_id"][1:])
            if pid in ids:
                if pid in selected:
                    raise ValueError(f"Duplicate evidence for {pid}")
                selected[pid] = record
        if set(selected) != ids:
            raise ValueError(f"Missing evidence in {name}")
        result[name] = selected
    return result


def compare(pid, key, ref, cdli, bdt, ora):
    museum = cdli["museum_no"]
    bdt_no, ora_no = inventory(pid, museum)
    if bdt["status"] != "confirmed" or bdt["details"].get("genre") != "Letter-order":
        raise ValueError(f"Check BDTNS link for {pid}")
    if bdt["object"]["museum_no"] != bdt_no or ora["object"]["museum_no"] != ora_no:
        raise ValueError(f"Check publication inventory for {pid}")
    if key == TCS:
        label = f"TCS 1 {int(ref):03d}" + (" (tab.)" if pid == 145700 else "")
    else:
        page, number = ref.split()
        label = f"RA 84, p. {page} no. {number}"
    link = next(x for x in bdt["publications"] if x["designation"] == label)
    if link["key"] != WORKS[key]["key"] or label not in ora["details"]["designation"].split(" = "):
        raise ValueError(f"Check letter reference for {pid}")
    expected = {x["external_resource_key"] for x in cdli["external_resources"] if x["external_resource_id"] == 1}
    for authority in (bdt, ora):
        if {x["value"] for x in authority["identifiers"] if x["scheme"] == "bdtns"} != expected:
            raise ValueError(f"Check BDTNS number for {pid}")
    return link


def inventory_correction(folder):
    for row in read(folder / "bdtns_remarks.jsonl.gz"):
        if row["source_id"] != "P145705":
            continue
        correction = next(x for x in row["issues"] if x["kind"] == "remark_inventory_correction")
        if (correction["as_published"], correction["corrected"], correction["other_tablet"]) != (
                "L. 11051", "L. 11041", "ZA 53 80 20"):
            raise ValueError("Check the TCS 1 189 correction")
        return dict(source="bdtns_remarks", url=row["url"], **correction)
    raise ValueError("Missing inventory correction for TCS 1 189")


def build(records, folder):
    chosen = select(records)
    labels = read_labels(folder, set(chosen))
    correction = inventory_correction(folder)
    for pid in sorted(chosen):
        key, ref, cdli = chosen[pid]
        bdt = labels["bdtns"][pid]
        ora = labels["oracc"][pid]
        link = compare(pid, key, ref, cdli, bdt, ora)
        details = dict(
            scope="edition_concordance", cdli_museum_no=cdli["museum_no"],
            cdli_publication_id=key, cdli_reference=ref,
            oracc_designation=ora["details"]["designation"], oracc_url=ora["url"],
            bdtns_museum_no=bdt["object"]["museum_no"], bdtns_url=bdt["url"],
            edition_context=dict(
                scope="group", source="F. Yıldız, Anadolu Araştırmaları 15 (1999), p. 257",
                url=YILDIZ, note=("Yıldız credits Sollberger with most of the Istanbul Lagaš letters."
                                 if key == TCS else "Yıldız credits Lafont with four letters."),
            ),
        )
        issues = []
        if pid == 145700:
            details["edition_context"]["scope"] = "group, with a split holding"
            details["component"] = "Tablet in Geneva, envelope in Istanbul according to BDTNS and ORACC."
            issues.append(dict(
                kind="component_scope", detail="TCS 1 177 concerns the tablet. The Istanbul envelope appears under TCTI 1 866.",
            ))
        if pid == 145705:
            details["inventory_correction"] = correction
            issues.append(dict(
                kind="inventory_difference",
                detail="CDLI queries L 11051bis. BDTNS and ORACC give L 11041. The BDTNS note cites TCS 1 "
                       "pp. 10 and 152 and distinguishes ZA 53 no. 20, P142555.",
            ))
        publication = dict(
            **WORKS[key], type="edition", reference=link["reference"], url=link["url"],
            status="asserted", formats=link["formats"], format_source="BDTNS",
        )
        yield compact(dict(
            source_id=p_number(pid), source="istanbul_letters", status="asserted",
            basis="Unique CDLI edition number checked against the BDTNS and ORACC designations.",
            url=link["url"], publications=[publication], details=details, issues=issues,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_letters.jsonl.gz")
    args = parser.parse_args()
    if args.pdf and sha(args.pdf) != DIGEST:
        raise ValueError("Check the Yıldız scan")
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
