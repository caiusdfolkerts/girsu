"""Link the two Girsu entries in Genouillac’s Dréhem volume to the printed plates."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess

from ..common import ROOT, compact, p_number, read, sha, write
from .istanbul import publications

PDF = "https://archive.org/download/latrouvaillededr00genouoft/latrouvaillededr00genouoft.pdf"
DIGEST = "6ed3ac208fec1a6dec17b829dbd2929d752e8a387be8e05e60c80a5c4935623d"
ITEMS = {
    134732: ("Ist PD —", 33991, "59", "XII", 55, "rev. 16–17", "amar-a-a-si", "si-mu-ur4-um"),
    141771: ("Ist Um 3774", 117742, "3774", "XIV", 59, "rev. 6–7", "sze-sag11-ku5", "sza-asz-ru"),
}


def verify_pdf(path):
    if sha(path) != DIGEST:
        raise ValueError("Check Toronto scan")
    pages = subprocess.check_output(["pdftotext", "-layout", str(path), "-"]).decode().split("\f")
    for page, token in ((13, "GENOUILLAC"), (15, "211 documents"), (27, "63, 64"),
                        (28, "Trouv. 59"), (29, "63, 77"), (55, "Planche XII"), (59, "63 rev.")):
        if token not in pages[page - 1]:
            raise ValueError(f"Check OCR near PDF page {page}")


def build(records, folder):
    chosen = {r["id"]: r for r in records if r["id"] in ITEMS}
    oracc = {int(r["source_id"][1:]): r for r in read(folder / "oracc.jsonl.gz")
             if int(r["source_id"][1:]) in chosen}
    for pid, (museum, key, ref, plate, page, lines, month, year) in sorted(ITEMS.items()):
        r = chosen[pid]
        number = "59" if pid == 134732 else "63"
        ora = oracc[pid]
        atf = r["inscription"]["atf"].split("@reverse")[1]
        if (r["museum_no"] != museum or publications(r).get(key) != [ref] or
                f"Trouvaille {number}" not in ora["details"]["designation"].split(" = ") or
                month not in atf or year not in atf):
            raise ValueError(f"Check the printed record {pid}")
        if pid == 141771 and not any(x["publication_id"] == 1659865 for x in r["publications"]):
            raise ValueError("Check the abbreviated Trouvaille 63 reference")
        url = PDF + f"#page={page}"
        publication = dict(
            key="cdli:33991", type="edition", designation="Trouvaille",
            title="La trouvaille de Dréhem. Étude avec un choix de textes de Constantinople et Bruxelles",
            authors="Henri de Genouillac", year="1911", publisher="Paul Geuthner", place="Paris",
            reference=f"pl. {plate} no. {number}", plate=plate, url=url,
        )
        details = dict(
            cdli_publication_id=key, cdli_reference=ref, cdli_museum_no=museum,
            checked_cdli_lines=lines, oracc_designation=ora["details"]["designation"],
            oracc_url=ora["url"], oracc_date=ora["details"]["date_of_origin"],
            cdli_dates_referenced=r["dates_referenced"],
            plate_number=plate, pdf_page=page, scan_sha256=DIGEST,
            collection_context=dict(
                scope="group", url=PDF + "#page=15", page="3",
                note="The introduction describes 67 published items from a first shipment of 211 documents "
                     "to the Imperial Ottoman Museum in Constantinople. It attributes the group to Dréhem.",
            ),
        )
        issues = []
        if pid == 134732:
            details["calendar_references"] = [
                dict(url=PDF + "#page=16", pages="4–10", topic="Personal names"),
                dict(url=PDF + "#page=28", pages="16", topic="Tenth month and year formula"),
            ]
            details["historical_year"] = "Dungi 30 in the author’s chronology"
            details["historical_month"] = "The author identifies the tenth month with the Tello sequence."
            issues.append(dict(
                kind="group_provenience",
                detail="The 1911 collection is attributed as a group to Dréhem. The month is identified "
                       "as part of the Tello sequence and the individual CDLI and ORACC records give Girsu.",
            ))
        else:
            details["cdli_secondary_publication_id"] = 1659865
            details["cdli_provenience"] = r["provenience"]["provenience"]
            details["cdli_provenience_uncertain"] = bool(r.get("is_provenience_uncertain"))
            details["calendar_references"] = [
                dict(url=PDF + "#page=27", pages="15", topic="Month"),
                dict(url=PDF + "#page=29", pages="17", topic="Year formula"),
            ]
            issues.append(dict(
                kind="date_difference",
                detail="CDLI gives Amar-Suen 6, month 11. ORACC gives SH42+ - 01 - 00. The historical "
                       "discussion lists the year formula under Bur-Sin and the month under the Dréhem calendar.",
            ))
            issues.append(dict(
                kind="group_provenience",
                detail="The 1911 introduction attributes the group to Dréhem. This statement concerns "
                       "the shipment as a whole.",
            ))
        copies = [dict(
            kind="hand_copy", face=face, url=url, credit="Henri de Genouillac, 1911",
            rights="Public-domain historical edition. University of Toronto, Robarts Library scan.",
            rights_url="https://archive.org/about/terms",
        ) for face in ("obverse", "reverse")]
        yield compact(dict(
            source_id=p_number(pid), source="istanbul_trouvaille", status="asserted",
            basis="Plate number and both face labels checked against the catalogue and ORACC designation.",
            url=url, publications=[publication], resources=copies, details=details, issues=issues,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_trouvaille.jsonl.gz")
    args = parser.parse_args()
    if args.pdf:
        verify_pdf(args.pdf)
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
