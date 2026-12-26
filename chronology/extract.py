"""Re-extract the date fields from the pinned bulk downloads."""

import argparse
from collections import defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

from girsu import Graph

from .catalogues import CDLI_CONTEXT, DOWNLOADS, FIELDS, HEADER


ORACC = {"oracc": "epsd2/admin/ur3", "oracc_extra": "epsd2/catalogue"}


def records(name, path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DOWNLOADS[name][1]:
            raise ValueError(f"Unexpected {name} snapshot")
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
            if name == "bdtns":
                sid = row["CDLI_no"]
            else:
                key = "artifact_id" if name == "cdli_2026" else "id_text"
                sid = "P" + row[key].zfill(6)
            yield sid, str(number), row


def write(output, name, columns, rows):
    with gzip.GzipFile(output / f"{name}.csv.gz", "wb", mtime=0) as raw:
        with io.TextIOWrapper(raw, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(columns)
            writer.writerows(sorted(rows))


def nisaba(row):
    title = row.get("Publications") or row.get("primary_publication", "")
    match = re.fullmatch(r"Nisaba 33,? (\d{4})", title)
    if match:
        return "Nisaba 33, " + match[1]


def related_editions(editions, targets):
    """A later joint-catalogue identification and three earlier edition rows."""
    for title, links in targets.items():
        group = editions[title]
        if len(links) != 1 or len(group) != 3 or len({r[1] for r in group}) != 1:
            continue
        sid, number = links[0]
        by_name = {name: row for name, _, row in group}
        if set(by_name) != {"cdli", "bdtns", "oracc"} or by_name["bdtns"]["BDTNS_no"] != number:
            continue
        for name, old, row in group:
            yield sid, name, old, "publication", title, row


def extract_references(path, output, ids):
    """CDLI's later dates field lists references, with no separate origin."""
    columns = ("source_id", "locator", "provenience", "external_id",
               "dates_referenced", "alternative_years", *CDLI_CONTEXT)
    rows = []
    for sid, locator, row in records("cdli_2026", path):
        if sid not in ids:
            continue
        if row["retired"] != "0" or None in row or None in row.values():
            raise ValueError(f"Check CDLI 2026 row {locator}")
        resources = zip(row["external_resources"].split("; "),
                        row["external_resources_key"].split("; "), strict=True)
        numbers = "; ".join("bdtns:" + key for name, key in resources if name == "BDTNS")
        rows.append((sid, locator, row["provenience"], numbers, row["dates"],
                     row["alternative_years"], *(row[k] for k in CDLI_CONTEXT)))
    write(output, "cdli_2026", columns, rows)


def extract_all(downloads, output, ids):
    extract_references(downloads / "cdli-2026.csv", output, ids)
    specialist = set()
    identifiers = defaultdict(dict)
    numbers, titles = defaultdict(set), {}
    editions, targets = defaultdict(list), defaultdict(list)
    linked = []
    # Read the BDTNS file last so a blank CDLI_no can be checked against
    # explicit foreign identifiers. A different P-number never counts as blank.
    for name in ("oracc", "oracc_extra", "cdli", "bdtns"):
        url, _ = DOWNLOADS[name]
        rows = []
        for sid, locator, row in records(name, downloads / url.rsplit("/", 1)[1]):
            if name == "oracc_extra" and sid in specialist:
                continue
            title = nisaba(row)
            if sid in ids:
                if None in row or None in row.values():
                    raise ValueError(f"Malformed {name} row {locator}")
                rows.append((sid, locator, *(row.get(k, "") for k in FIELDS[name])))
                if name == "oracc":
                    specialist.add(sid)
                if name == "oracc_extra" and title:
                    targets[title].append((sid, row.get("bdtns_id")))
                number = row.get("bdtns_id")
                if name == "cdli" and row["external_id"].startswith("bdtns:"):
                    number = row["external_id"][6:]
                    titles[sid] = row["designation"].replace(", ", " ")
                if number and re.fullmatch(r"\d{6}", number):
                    identifiers[number][sid] = f"{name}:{locator}"
                    numbers[sid].add(number)
            elif title and name != "oracc_extra":
                editions[title].append((name, sid, dict(row, locator=locator)))
            elif name == "bdtns" and not sid:
                refs = identifiers.get(row["BDTNS_no"], {})
                if len(refs) == 1:
                    (target, ref), = refs.items()
                    # Conflicting CDLI and ePSD2 identifiers require the
                    # same publication. Four CTPSM pointers lead elsewhere.
                    if len(numbers[target]) > 1 and titles.get(target) not in row["Publications"].split(" = "):
                        continue
                    linked.append((target, name, sid, "identifier", ref, dict(row, locator=locator)))
            elif name == "bdtns" and re.fullmatch(r"P\d{6}(?: = P\d{6})+", sid):
                for target in ids.intersection(sid.split(" = ")):
                    linked.append((target, name, sid, "equivalence", sid, dict(row, locator=locator)))
        write(output, name, HEADER[:2 + len(FIELDS[name])], rows)

    linked.extend(related_editions(editions, targets))
    columns = ("source_id", "authority", "original_id", "match_by", "link_ref", *HEADER[1:])
    rows = []
    for sid, name, old, method, ref, row in linked:
        values = [row.get(k, "") for k in FIELDS[name]]
        if None in values:
            raise ValueError(f"Malformed {name} row {row['locator']}")
        values.extend([""] * (len(HEADER) - 2 - len(values)))
        rows.append((sid, name, old, method, ref, row["locator"], *values))
    write(output, "linked", columns, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    graph = Graph()
    identifiers = {r["source_id"] for ds in ("sources", "catalogue") for r in graph.rows(ds)}
    extract_all(args.downloads, args.output, identifiers)
