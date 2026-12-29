"""Interrogate the published numbering ranges in the John Rylands Library guide."""
import argparse
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, sha, write

SOURCE = "europe_rylands"
GUIDE = ("https://www.library.manchester.ac.uk/rylands/special-collections/"
         "search/published-catalogues/cuneiform/")
DIGEST = "ca09ece122d8a1512511e3704eab57ad67b54f2bd5e64cf74c614a41b2e4d3be"
FISH = dict(key="cdli:63694", authors="T. Fish", designation="CST (JRL)", year="1932",
            title="Catalogue of the Sumerian Tablets in the John Rylands Library", url=GUIDE)
GOMI = dict(key="cdli:14302", authors="Tohru Gomi", designation="BJRL 64", year="1981–82",
            title="Ur III texts in the John Rylands University Library of Manchester", url=GUIDE)
RAWI = dict(key="cdli:51918", authors="Farouk Al-Rawi", designation="Iraq 62", year="2000",
            title="Cuneiform inscriptions in the collections of the John Rylands Library, University of Manchester",
            doi="10.2307/4200481", url="https://doi.org/10.2307/4200481")
RANGES = ((1, 884, FISH), (932, 1018, GOMI), (1019, 1102, RAWI))
TARGETS = {
    # CDLI id, exact primary work, primary reference, complete Rylands token.
    106795: (14302, "p. 98 1", "JRL 0978+1008"),
    106796: (14302, "p. 98 2", "JRL 0998"),
    107541: (63694, "28", "JRL 0028"),
    107542: (63694, "29", "JRL 0029"),
    107544: (63694, "31", "JRL 0031"),
    107546: (63694, "33", "JRL 0033"),
    107547: (63694, "34", "JRL 0034"),
    108125: (63694, "609", "JRL 0609"),
    108245: (63694, "728", "JRL 1039"),
    108388: (63694, "881 +", "JRL 0881"),
    108390: (63694, "883", "JRL 0883"),
    145568: (51918, "043-44 JRL 1040", "JRL 1040"),
    145575: (51918, "055 JRL 1082", "JRL 1082"),
    145581: (51918, "055 JRL 1088c", "JRL 1088c"),
    374322: (63694, "30", "JRL 0030"),
}


def check(row):
    work, reference, inventory = TARGETS[row["id"]]
    if (40 not in {c["collection_id"] for c in row["collections"]}
            or inventory not in re.split(r" [\+&] ", row["museum_no"])
            or sum(p["publication_id"] == work and p["publication"]["id"] == work
                   and p["entity_id"] == row["id"] and p.get("exact_reference") == reference
                   and p["publication_type"] == "primary" for p in row["publications"]) != 1):
        raise ValueError(f"Check Rylands inventory {inventory}")


def record(pid):
    _, ref, token = TARGETS[pid]
    numbers = [int(x) for x in re.findall(r"[0-9]+", token)]
    lo, hi, publication = next((lo, hi, pub) for lo, hi, pub in RANGES if all(lo <= n <= hi for n in numbers))
    span = f"Cuneiform {lo}–{hi}"
    details = dict(retrieved="2026-12-27", source_sha256=DIGEST, scope="component" if pid in (108388, 374322) else "inventory",
                   applies_to=token, catalogue_range=span, primary_reference=ref,
                   source_credit="John Rylands Library, University of Manchester",
                   rights="University of Manchester. Guide and publication links only.")
    issues = []
    if pid in (107541, 107542):
        issues.append(dict(kind="locator_review", detail=(
            "The historical CDLI reference to Iraq 62, p. 22, catalogue 1029 recurs for both JRL 0028 and JRL 0029. "
            "The primary entries remain distinct.")))
    if pid == 108245:
        issues.append(dict(kind="inventory_review", detail=(
            "The primary reference CST 728 and present inventory JRL 1039 fall in different ranges. "
            "The library guide supplies no individual renumbering history.")))
    if pid == 145581:
        details["suffix"] = "c"
        details["scope"] = "numbered series only"
    if publication == RAWI:
        details["pages_review"] = "The library gives pp. 21–64. The publisher gives pp. 21–63."
    return compact(dict(source=SOURCE, source_id=p_number(pid), url=GUIDE, status="asserted",
                        basis="Library's published inventory range and exact CDLI component",
                        publications=[dict(publication, type="inventory", reference=span)],
                        details=details, issues=issues))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache and sha(args.verify_cache / "rylands2.html") != DIGEST:
        raise ValueError("Check library guide")
    found = set()
    for row in read(args.cdli):
        if any(c["collection_id"] == 40 for c in row["collections"]):
            check(row)
            if row["id"] in found:
                raise ValueError("Duplicate Rylands record")
            found.add(row["id"])
    if found != TARGETS.keys():
        raise ValueError("Unexpected Rylands selection")
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", (record(pid) for pid in sorted(found))), SOURCE)


if __name__ == "__main__":
    main()
