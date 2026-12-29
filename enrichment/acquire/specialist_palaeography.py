"""Checked figure labels in Mathilde Touillon-Ricci's SOAS doctoral thesis."""
import argparse
import gzip
import json
from pathlib import Path
import re

TITLE = "Individuality and Identity in Cuneiform: Personalising Writing Practices in the Neo-Sumerian (Ur III) and Old Assyrian Periods"
URL = "https://eprints.soas.ac.uk/38334/1/Touillon-Ricci_2022.pdf"
# Figure number, printed thesis page, selected explicit BM numbers.
FIGURES = [
    (44, None, [27594]),
    (62, None, [12619]),
    (63, None, [12608]),
    (64, 110, [12249, 27667]),
    (65, 111, [12619]),
    (66, 111, [12326]),
    (95, 130, [14668, 14745, 14706]),
    (96, 130, [27594, 12326]),
    (97, 131, [12498, 12619, 13993]),
    (99, 132, [12345, 25236]),
    (101, 132, [24450]),
    (104, 133, [12249]),
    (198, 197, [14784, 18258, 14493]),
    (200, 198, [14493, 14741, 14661, 18571, 18258, 14930]),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    matches = {}
    wanted = {number for _, _, numbers in FIGURES for number in numbers}
    with gzip.open(args.cdli) as stream:
        for record in map(json.loads, stream):
            raw = record.get("museum_no") or ""
            m = re.fullmatch(r"BM\s*0*(\d+)", raw)
            if not m or int(m[1]) not in wanted:
                continue
            number = int(m[1])
            if number in matches:
                raise ValueError(f"Ambiguous {raw}")
            matches[number] = f"P{record['id']:06d}"
    if matches.keys() != wanted:
        raise ValueError("Check missing inventory matches")
    rows = []
    for number, p in matches.items():
        refs = [{"figure": figure, **({"page": page} if page else {})}
                for figure, page, listed in FIGURES if number in listed]
        publication = {"key": f"soas:38334:{number}", "designation": "Touillon-Ricci 2022",
                       "title": TITLE, "authors": "Mathilde Touillon-Ricci", "type": "study",
                       "year": "2022", "doi": "10.25501/SOAS.00038334", "url": URL,
                       "reference": ", ".join(f"fig. {x['figure']}" for x in refs)}
        rows.append({"source_id": p, "source": "specialist_palaeography", "status": "confirmed",
                     "basis": "printed British Museum figure label and exact inventory",
                     "url": URL, "publications": [publication],
                     "details": {"museum_label": f"BM {number}", "figures": refs,
                                 "rights": "Copyright Mathilde Touillon-Ricci and other rights holders. Links only."}})
    with args.output.open("wb") as stream, gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as out:
        for row in sorted(rows, key=lambda x: x["source_id"]):
            out.write(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")


if __name__ == "__main__":
    main()
