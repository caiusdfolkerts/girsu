"""Identify the Birmingham seal concordance and individual notes in Sallaberger's review."""
import argparse
from pathlib import Path

from ..common import ROOT, p_number, read, sha, write
from .europe_checks import matches

URL = ("https://www.assyriologie.uni-muenchen.de/personen/professoren/sallaberger/"
       "publ_sallaberger/wasa_1994_rez-birmingham2.pdf")
DIGEST = "04868e21abfce851319823728aef4dfded04e6ff3091a01921c9fcce70d6fe8c"
SOURCE = "europe_birmingham"
CREDIT = "Walther Sallaberger"
RIGHTS = "© 1994 Akademie Verlag GmbH. Link only."
NOTES = {
    # Text number, Birmingham inventory, printed column, scan page, discussion.
    105272: (31, "A.1133_1982", 539, 9, "Classified as a letter in the review."),
    105290: (49, "A.1139_1982", 540, 9, "Obverse i 13–14. The reviewer interprets one tenth of the beer bread as a retained portion."),
    105441: (200, "A.1429_1982", 545, 12, "Seal concordance. S36 in the volume's list of seal legends belongs to text 200."),
    105453: (212, "A.1424_1982", 539, 9, "Note 3. Addition to the place-name index at line 7."),
    105517: (277, "A.1438_1982", 539, 9, "Note 4. Addition to the glossary at line 3."),
}
# Review numbers in another work's numbering system. Require matching
# museum numbers, exact plates and a shared accounting term before use.
PARALLELS = {
    108474: (15906, "pl. 44-47, BM 021338", "CT 3, 44 i 7–9"),
    108475: (15906, "pl. 48-50, BM 021340", "CT 3, 50:120:26,5"),
    108575: (16045, "pl. 21, BM 019036", "CT 9, 21 ii 12–13"),
    127604: (234, "065 042-045", "RA 10, 65 nos. 42–43 rev. 4"),
}


def primary(row, work, reference):
    return sum(p["publication_id"] == work and p["publication"]["id"] == work
               and p["entity_id"] == row["id"] and p.get("exact_reference") == reference
               and p["publication_type"] == "primary" for p in row["publications"]) == 1


def article(pid, column, page, reference, note):
    url = f"{URL}#page={page}"
    return dict(source=SOURCE, source_id=p_number(pid), status="asserted",
                basis="Explicit edition number in the review and unique primary publication match",
                url=url, publications=[dict(key="cdli:1597583", designation="OLZ 89 (1994)",
                    authors=CREDIT, year="1994", type="discussion", reference=f"col. {column}, {reference}",
                    title="Review of P. Watson, Catalogue of cuneiform tablets in Birmingham City Museum, vol. 2",
                    url=url)], details=dict(retrieved="2026-12-27", source_sha256=DIGEST,
                                            source_credit=CREDIT, rights=RIGHTS, observation=note))


def review(row):
    pid = row["id"]
    number, inventory, column, page, note = NOTES[pid]
    if (row["museum_no"] != inventory or not primary(row, 12762, str(number))
            or {c["collection_id"] for c in row["collections"]} != {494}):
        raise ValueError(f"Check BCT 2, no. {number}")
    result = article(pid, column, page, f"BCT 2 {number}", note)
    details = result["details"]
    if number == 200:
        if [s["seal_no"] for s in row["seals"]] != ["S004948"]:
            raise ValueError("Check seal association")
        details.update(volume_seal_label="S36", seal_list="BCT 2, pp. 259–262",
                       cdli_seal="S004948", seal_scope="BCT 2 numbering")
    if number == 49:
        details.update(review_quantities_litres=[14740, 1474], review_location="i 13–14")
        result["relations"] = [dict(kind="accounting_parallel", target=p_number(other),
                                    evidence=f"OLZ 89, col. 540, {reference}")
                               for other, (_, _, reference) in PARALLELS.items()]
    return result


def comparison(row):
    pid = row["id"]
    work, reference, label = PARALLELS[pid]
    if (not primary(row, work, reference) or not matches(row, "lahtan2")
            or (pid != 127604 and row["museum_no"] != reference.split(", ")[-1])):
        raise ValueError(f"Check comparison {label}")
    result = article(pid, 540, 9, label, "Comparison with BCT 2 49 on the accounting of beer bread.")
    result["details"]["compared_with"] = "P105290"
    if pid == 127604:
        result["details"].update(scope="component", applies_to=["Cugnin 042", "Cugnin 043"])
    if pid == 108475:
        result["issues"] = [dict(kind="locator_review", detail=(
            "The reference after plate 50 is unclear. The plate and accounting term identify the tablet."))]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache and sha(args.verify_cache / "bct2.pdf") != DIGEST:
        raise ValueError("Check source PDF")
    output = {}
    for row in read(args.cdli):
        pid = row["id"]
        if pid in NOTES or pid in PARALLELS:
            if pid in output:
                raise ValueError("Duplicate CDLI ID")
            output[pid] = review(row) if pid in NOTES else comparison(row)
    if output.keys() != NOTES.keys() | PARALLELS.keys():
        raise ValueError("Incomplete review data")
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", (output[k] for k in sorted(output))), SOURCE)


if __name__ == "__main__":
    main()
