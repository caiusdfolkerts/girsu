"""Girsu attributions of former Adab records listed in OIP 138 Appendix B."""
import argparse
import gzip
import json
from pathlib import Path
import re

BASE = "https://isac-assets.s3.amazonaws.com/isac-publications/oip138.pdf"
TITLE = "The Ur III Administrative Tablets from Adab in the Collection of the Oriental Institute Museum"
# Printed rows headed Girsu, Table B.3. Preserve joins and suffixes.
PAGE_144 = ("761", "763", "817", "824", "848", "853", "880", "930", "960", "1041",
            "1084", "1122", "1125", "1145b", "1146(+A1188)", "1147", "1148",
            "1149+A1187(+)A1187a(+)A1187b", "1150")
PAGE_145 = ("1151", "1152", "1153", "1157", "1158", "1169", "1170", "1171",
            "1172", "1173", "1174", "1175", "1176", "1177", "1178", "1179",
            "1180", "1181", "1182", "1183", "1184", "1185", "1189", "1191")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    records = {}
    wanted = {re.match(r"\d+", label)[0] for label in PAGE_144 + PAGE_145 + ("635",)}
    with gzip.open(args.cdli) as stream:
        for record in map(json.loads, stream):
            raw = record.get("museum_no") or ""
            match = re.match(r"OIM A\s*0*(\d+)", raw)
            if not match:
                continue
            key = match[1]
            if key not in wanted:
                continue
            if key in records:
                raise ValueError(f"Ambiguous OIM inventory: {key}")
            records[key] = (f"P{record['id']:06d}", raw)
    rows = []
    for page, labels in [(143, ("635",)), (144, PAGE_144), (145, PAGE_145)]:
        table = "B.2" if page == 143 else "B.3"
        for label in labels:
            key = re.match(r"\d+", label)[0]
            if key not in records:
                continue
            p, raw = records[key]
            inventory = "A" + label
            identical = bool(re.fullmatch(r"OIM A\s*0*" + re.escape(label), raw))
            url = f"{BASE}#page={page + 31}"
            row = {"source_id": p, "source": "specialist_adab",
                   "status": "confirmed" if identical else "candidate",
                   "basis": "exact OIM inventory" if identical else "shared OIM number with conflicting suffix or join",
                   "url": url, "details": {"museum_label": inventory, "printed_page": page,
                                            "table": table, "historical_assignment": "Adab",
                                            "rights": "© 2012 The University of Chicago. Links only."},
                   "object": {"provenience": "Girsu"},
                   "publications": [{"key": f"oip138:{inventory}", "designation": "OIP 138, Appendix B",
                                     "title": TITLE, "authors": "Benjamin Studevent-Hickman",
                                     "year": "2012", "type": "study", "reference": f"table {table}, p. {page}, {inventory}",
                                     "url": url}]}
            if not identical:
                row["issues"] = [{"kind": "inventory_variant",
                                  "detail": f"OIP 138 {inventory} | CDLI {raw}"}]
            if page == 143:
                row["details"]["attribution"] = "probable Girsu, inferred from personal names and the Ningirsu administration"
                row["object"]["dimensions"] = "12.7 × 8.5 × 3.1 cm"
            rows.append(row)
    with args.output.open("wb") as stream, gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as out:
        for row in sorted(rows, key=lambda x: x["source_id"]):
            out.write(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")


if __name__ == "__main__":
    main()
