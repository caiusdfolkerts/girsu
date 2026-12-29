"""Checked references for two CT-read tablets in the De Liagre Böhl collection."""
import argparse
import gzip
import json
from pathlib import Path

TITLE = "Two Ur III texts in the De Liagre Böhl collection at Leiden"
CREDIT = "Dominique Ngan-Tillard and R. de Boer"
DOI = "10.2143/BIOR.75.3.3285888"
URL = "https://repository.tudelft.nl/file/File_26c5bc24-6909-4b0d-9b5b-6ff254ef372f#page=2"
INVENTORIES = {"LB 2640": "P525001", "LB 2720": "P525003"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    matches = {}
    with gzip.open(args.cdli) as stream:
        for record in map(json.loads, stream):
            museum = record.get("museum_no")
            if museum in INVENTORIES:
                p = f"P{record['id']:06d}"
                if p != INVENTORIES[museum] or museum in matches:
                    raise ValueError(f"Unexpected {museum} match")
                if not any("de Liagre Böhl" in c["collection"]["collection"] for c in record["collections"]):
                    raise ValueError(f"Unexpected collection for {museum}")
                matches[museum] = p
    if matches != INVENTORIES:
        raise ValueError("Missing Leiden tablets")
    with args.output.open("wb") as stream, gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as out:
        for museum, p in sorted(matches.items()):
            ref = {"url": URL, "credit": CREDIT, "rights": "Copyright. Link only.",
                   "scope": "tablet and envelope", "section": museum}
            row = {"source_id": p, "source": "specialist_leiden", "status": "confirmed",
                   "basis": "exact inventory within the De Liagre Böhl collection", "url": URL,
                   "object": {"museum_no": museum, "provenience": "Girsu" if museum == "LB 2640" else "southern Iraq"},
                   "details": {"method": "X-ray micro-CT", "scan_date": "2018-04"},
                   "publications": [{"key": f"bior:75:{museum}", "designation": "BiOr 75 (3/4), 283–286",
                                      "title": TITLE, "authors": CREDIT, "year": "2018", "type": "edition",
                                      "reference": museum, "doi": DOI, "url": URL}],
                   "resources": [dict(ref, kind="transliteration"), dict(ref, kind="translation", language="en")]}
            out.write(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")


if __name__ == "__main__":
    main()
