"""Verify the Rifat Bey collection numbers in BE 1/2 for two Tello tablets."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess

from ..common import ROOT, compact, p_number, read, sha, write
from .istanbul import publications

PDF = ("https://archive.org/download/old-babylonian-inscriptions-chiefly-from-nippur-part-ii-"
       "plates-36-70-and-xvi-xxx/Old%20babylonian%20inscriptions%2C%20chiefly%20from%20"
       "Nippur%2C%20part%20II%20Plates%2036-70%20and%20XVI-XXX.pdf")
DIGEST = "a6a48cd03cb17c8f50cd1ac3c0c7564251e1bfd70573263119b3d1a91a62b1cb"
# Both entries use centimeters, length × width × thickness. Each entry
# gives the largest dimension in the corresponding direction.
ITEMS = {
    132415: dict(museum="Ist L 03160", number="124", historical_no="242", plate=53,
                 dimensions_cm=[20.1, 18.5, 4.3], date="Dungi", material="Reddish-brown baked clay with black spots",
                 preservation="Fragment", obverse=[23, 30, 35, 22, 22, 25], reverse=[21, 15, 10, 27, 35, 18]),
    105554: dict(museum="Ist —", number="126", historical_no="256", plate=56,
                 dimensions_cm=[20.5, 19.9, 3.8], date="Bur-Sin II", material="Reddish-brown baked clay",
                 preservation="Parts of obverse columns I–III, VI and VII and reverse column I are missing.",
                 obverse=[32, 19, 32, 31, 31, 30, 21], reverse=[30, 23, 21, 20, 23, 15, 10]),
}


def verify_pdf(path):
    if sha(path) != DIGEST:
        raise ValueError("Check Hilprecht scan")
    pages = subprocess.check_output(["pdftotext", "-layout", str(path), "-"]).decode().split("\f")
    for page, token in ((10, "Coll. Rifat Bey"), (11, "Tello"), (57, "centimeters"),
                        (61, "20.1 x 18.5 x 4.3"), (61, "19.9 X 3.8")):
        if token not in pages[page - 1]:
            raise ValueError(f"Check OCR near PDF page {page}")


def build(records, folder):
    chosen = {r["id"]: r for r in records if any(x["publication_id"] == 13072 for x in r.get("publications", ()))}
    if set(chosen) != set(ITEMS):
        raise ValueError("Check BE 1/2 coverage")
    evidence = {name: {int(x["source_id"][1:]): x for x in read(folder / f"{name}.jsonl.gz")
                       if int(x["source_id"][1:]) in chosen} for name in ("bdtns", "oracc", "istanbul_itt")}
    for pid, row in sorted(ITEMS.items()):
        r = chosen[pid]
        bdt = evidence["bdtns"][pid]
        ora = evidence["oracc"][pid]
        number, plate = row["number"], row["plate"]
        locator = f"pl. {plate}-{plate+1} no. {number}"
        link, = [x for x in bdt["publications"] if x.get("key") == "bdtns:B000006"]
        dimensions = dict(zip(("height", "width", "thickness"), row["dimensions_cm"]))
        if (r["museum_no"] != row["museum"] or publications(r).get(13072) != [number] or
                link["reference"] != locator or "BE 1-2 " + locator not in ora["details"]["designation"].split(" = ") or
                "×".join(str(round(x * 10)) for x in row["dimensions_cm"]) != bdt["object"]["dimensions"]):
            raise ValueError(f"Check plate concordance for {pid}")
        source = PDF + "#page=61"
        details = dict(
            cdli_publication_id=13072, cdli_reference=number, cdli_museum_no=row["museum"],
            bdtns_url=bdt["url"], bdtns_dimensions=bdt["object"]["dimensions"], oracc_url=ora["url"],
            historical_collection="Musée Impérial Ottoman, Constantinople",
            historical_date=row["date"], historical_number=row["historical_no"],
            historical_copy="Copied in Constantinople in 1894.",
            gift_source=PDF + "#page=10", gift_continuation=PDF + "#page=11",
            dimensions_key=PDF + "#page=57", printed_dimensions_order="height × width × thickness",
            printed_dimensions_unit="cm", printed_dimensions_scope="largest measurement",
            printed_face_shape=dict(obverse="flat", reverse="rounded"),
            lines_by_column=dict(obverse=row["obverse"], reverse=row["reverse"]),
            printed_totals=dict(obverse=sum(row["obverse"]), reverse=sum(row["reverse"])),
            scan_sha256=DIGEST, checked="2026-12-27",
            credit="American Philosophical Society, 1896. ETANA scan via Internet Archive.",
        )
        issues = []
        if pid == 132415:
            itt = evidence["istanbul_itt"][pid]
            if itt["object"]["dimensions"]["height_mm"] != 105:
                raise ValueError("Check ITT II/2 fragment")
            details["itt_dimensions"] = itt["object"]["dimensions"]
            details["itt_url"] = itt["url"]
            issues.append(dict(
                kind="dimension_difference",
                detail="Hilprecht gives 20.1 × 18.5 × 4.3 cm. The 1911 ITT entry gives 105 × 160 mm "
                       "for a fragment. The dimensions refer to different descriptions of the tablet.",
            ))
        else:
            issues.append(dict(
                kind="historical_date",
                detail="Hilprecht assigns the tablet to Bur-Sin II. CDLI gives Amar-Suen year 5.",
            ))
        publication = dict(
            key="cdli:13072", designation="BE 1/2", authors="Hermann V. Hilprecht",
            title="Old Babylonian Inscriptions Chiefly from Nippur, Part II", type="edition",
            series="The Babylonian Expedition of the University of Pennsylvania, Series A",
            publisher="American Philosophical Society", year="1896", place="Philadelphia",
            reference=f"p. 63, plates {plate}–{plate+1}, no. {number}", url=source,
        )
        copies = [dict(kind="hand_copy", face=face, url=PDF + f"#page={plate+32+offset}",
                       credit="Hermann V. Hilprecht, 1896", rights="Historical print edition.",
                       plate=str(plate + offset)) for offset, face in enumerate(("obverse", "reverse"))]
        yield compact(dict(
            source_id=p_number(pid), source="istanbul_hilprecht", status="confirmed",
            basis="Plate number, text number, dimensions and Tello provenance checked against BDTNS and ORACC.",
            url=source, publications=[publication], resources=copies,
            identifiers=[dict(scheme="rifat_bey_collection", value=row["historical_no"], url=source)],
            object=dict(dimensions=dict(unit="cm", **dimensions), material=row["material"],
                        preservation=row["preservation"], provenience="Tello",
                        acquisition="Gift of Rifat Bey to the Imperial Ottoman Museum, Constantinople."),
            details=details, issues=issues,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_hilprecht.jsonl.gz")
    args = parser.parse_args()
    if args.pdf:
        verify_pdf(args.pdf)
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
