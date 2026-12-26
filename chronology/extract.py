"""Re-extract the date fields from three independently versioned bulk downloads."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import zipfile

from girsu import Graph

REFS = Path(__file__).with_name("refs")
# No live calls during a build. See SOURCES.md for attribution and formats.
DOWNLOADS = {
    "bdtns": (
        "https://raw.githubusercontent.com/niekveldhuis/sumnet/"
        "5a574dfed8d58d8c339af6cd62c3175968d40d44/QUERY_catalogue.txt",
        "c02f7e0ecc01582cfd571edef566f17459825f8467f906e8599e46fbbd3daf7d",
    ),
    "cdli": (
        "https://media.githubusercontent.com/media/cdli-gh/data/"
        "f90ba9d295c1266bde300c0ea8ea4442a8158d3d/cdli_cat.csv",
        "2e3232f75325b61c4d1e788d4d8c074c6230a947aed422110f9f35a6e353d09c",
    ),
    "oracc": (
        "https://oracc.museum.upenn.edu/json/epsd2-admin-ur3.zip",
        "b220f3ee0707912d3c9c7dd5532b00a55248ba5f7b9c81ff5df121c53da69d92",
    ),
}


def records(name, path):
    if name == "oracc":
        with zipfile.ZipFile(path) as archive:
            cat = json.loads(archive.read("epsd2/admin/ur3/catalogue.json"))
        for sid, row in cat["members"].items():
            if row["id_text"] != sid:
                raise ValueError(f"Inconsistent catalogue key {sid}")
            yield sid, sid, row
        return
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t" if name == "bdtns" else ",")
        for number, row in enumerate(reader, 2):
            # Count CSV records, not physical lines. CDLI id is a database key.
            sid = row["CDLI_no"] if name == "bdtns" else "P" + row["id_text"].zfill(6)
            yield sid, str(number), row


FIELDS = {
    "bdtns": ("Date", "Provenience", "BDTNS_no"),
    "oracc": ("date_of_origin", "provenience", "bdtns_id", "dates_referenced", "date_remarks"),
    "cdli": ("date_of_origin", "provenience", "external_id", "dates_referenced",
             "date_remarks", "alternative_years", "accounting_period", "date_updated"),
}
HEADER = ("source_id", "locator", "date", "provenience", "external_id",
          "dates_referenced", "date_remarks", "alternative_years", "accounting_period", "date_updated")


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    graph = Graph()
    identifiers = {r["source_id"] for ds in ("sources", "catalogue") for r in graph.rows(ds)}
    for key, (url, _) in DOWNLOADS.items():
        extract(key, args.downloads / url.rsplit("/", 1)[1], identifiers, args.output)
