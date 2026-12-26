"""Re-extract the date fields from the pinned bulk downloads."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import zipfile

from girsu import Graph

from .catalogues import DOWNLOADS, HEADER


ORACC = {"oracc": "epsd2/admin/ur3", "oracc_extra": "epsd2/catalogue"}


def records(name, path):
    if name in ORACC:
        with zipfile.ZipFile(path) as archive:
            cat = json.loads(archive.read(ORACC[name] + "/catalogue.json"))
        for sid, row in cat["members"].items():
            if not sid.startswith("P"):
                continue
            if row["id_text"] != sid:
                raise ValueError(f"Inconsistent catalogue key {sid}")
            locator = sid if name == "oracc" else row["project"] + ":" + sid
            yield sid, locator, row
        return
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t" if name == "bdtns" else ",")
        for number, row in enumerate(reader, 2):
            # Count CSV records, not physical lines. CDLI id is a database key.
            sid = row["CDLI_no"] if name == "bdtns" else "P" + row["id_text"].zfill(6)
            yield sid, str(number), row


ORACC_FIELDS = ("date_of_origin", "provenience", "bdtns_id", "dates_referenced", "date_remarks")
FIELDS = {
    "bdtns": ("Date", "Provenience", "BDTNS_no"),
    "oracc": ORACC_FIELDS,
    "oracc_extra": ORACC_FIELDS,
    "cdli": ("date_of_origin", "provenience", "external_id", "dates_referenced",
             "date_remarks", "alternative_years", "accounting_period", "date_updated"),
}


def extract(name, path, ids, output):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DOWNLOADS[name][1]:
            raise ValueError(f"Unexpected {name} snapshot")
    rows = []
    for sid, locator, row in records(name, path):
        if sid in ids:
            if None in row or None in row.values():
                raise ValueError(f"Malformed {name} row {locator}")
            rows.append((sid, locator, *(row.get(k, "") for k in FIELDS[name])))
    with gzip.GzipFile(output / f"{name}.csv.gz", "wb", mtime=0) as raw:
        with io.TextIOWrapper(raw, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(HEADER[:2 + len(FIELDS[name])])
            writer.writerows(sorted(rows))
    return {row[0] for row in rows}


def extract_all(downloads, output, ids):
    def write(name, wanted):
        url, _ = DOWNLOADS[name]
        return extract(name, downloads / url.rsplit("/", 1)[1], wanted, output)

    write("bdtns", ids)
    write("cdli", ids)
    # The joint catalogue repeats the specialist project's assignments.
    # Keep the latter intact for the 08b control population.
    specialist = write("oracc", ids)
    write("oracc_extra", ids - specialist)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    graph = Graph()
    identifiers = {r["source_id"] for ds in ("sources", "catalogue") for r in graph.rows(ds)}
    extract_all(args.downloads, args.output, identifiers)
