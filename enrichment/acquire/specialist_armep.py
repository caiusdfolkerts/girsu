"""Public ORACC ARMEP metadata, with manuscript and composite links kept distinct."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import time
import zlib

try:
    from orjson import loads
except ImportError:
    from json import loads

BASE = "https://oracc.museum.upenn.edu/armep/"
ZIP = "https://oracc.museum.upenn.edu/json/armep.zip"
LMU = "https://www.armep.gwi.uni-muenchen.de/#documents/"
FILES = {
    "catalogue": (143512089, 3396700, "063163cc36618f31d04969ff0a8c4089c4996af1bed3e6ceb0d1c10d9c288781"),
    "corpus": (223385294, 69034, "7639f2f9fe0edf2619ea9c36232d5cf605d4d5d3d85cad2c16e1874906940ae7"),
}


def archive_member(cache, name, download):
    start, size, digest = FILES[name]
    path = cache / f"armep-{name}.json.gz"
    if not path.exists() and download:
        data = subprocess.check_output([
            "curl", "-fsS", "--max-filesize", "4000000", "-r", f"{start}-{start + size + 1023}", ZIP
        ])
        if not data.startswith(b"PK\x03\x04"):
            raise ValueError(f"Incorrect ZIP offset for {name}")
        offset = 30 + sum(struct.unpack_from("<HH", data, 26))
        raw = zlib.decompress(data[offset:offset + size], -15)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Unexpected download for {name}")
        path.write_bytes(gzip.compress(raw, compresslevel=2, mtime=0))
        time.sleep(2)
    raw = gzip.decompress(path.read_bytes())
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected cache entry for {name}")
    data = loads(raw)
    if data["project"] != "armep" or "CC0" not in data["license"]:
        raise ValueError("Check project and data rights")
    return data


def cdli_index(path):
    ids = set()
    keys = set()
    with gzip.open(path) as stream:
        for record in map(loads, stream):
            p = f"P{record['id']:06d}"
            ids.add(p)
            for ext in record.get("external_resources", []):
                if ext["external_resource"]["abbrev"] == "ARMEP":
                    if ext["external_resource_key"] != p:
                        raise ValueError(f"Unexpected link for {p}")
                    keys.add(p)
    return ids, keys


def metadata(entry):
    details = {key: entry[key] for key in ("designation", "period", "ruler", "genre",
               "language", "text_manu", "object_type", "manu_number", "text_equals_manu")
               if entry.get(key)}
    obj = {key: entry[key] for key in ("collection", "material", "provenience") if entry.get(key)}
    if entry.get("pleiades_id"):
        details["place"] = {"pleiades_id": entry["pleiades_id"],
                            "coordinates": json.loads(entry["pleiades_coord"]),
                            "scope": "provenience"}
    return details, obj


def rows_for(ids, keys, catalogue, proxies):
    members = catalogue["members"]
    rows = {}
    for identifier, entry in sorted(members.items()):
        is_manuscript = identifier.startswith("P")
        p = identifier if is_manuscript else entry.get("cdli_id")
        if p not in ids or not re.fullmatch(r"[PQ][0-9]{6}", identifier):
            continue
        if entry.get("cdli_id", p) != p or entry.get("id_text" if is_manuscript else "id_composite") != identifier:
            raise ValueError(f"Unexpected CDLI identifier: {identifier}")
        url = BASE + identifier
        detail, obj = metadata(entry)
        if identifier in proxies:
            detail["edition_project"] = proxies[identifier]
        row = rows.setdefault(p, {"source_id": p, "source": "specialist_armep", "url": url,
                                  "status": "asserted", "basis": "ARMEP catalogue CDLI association",
                                  "details": {"catalogue_timestamp": catalogue["UTC-timestamp"],
                                              "rights": "CC0 1.0 (ORACC JSON export)",
                                              "credit": "ARMEP, Jamie Novotny and Karen Radner"},
                                  "identifiers": []})
        role = "manuscript" if is_manuscript else "composite"
        row["details"][role] = detail
        row["identifiers"].append({"scheme": "armep", "value": identifier, "url": url,
                                   "role": role})
        if is_manuscript:
            row["object"] = obj
            if p in keys:
                row["status"] = "confirmed"
                row["basis"] = "reciprocal CDLI and ARMEP identifiers"
                row["details"]["cdli_lmu_url"] = LMU + p
            q = entry.get("related_comp_id")
            if q:
                comp = members[q]
                if p not in comp["related_manu"].split("; "):
                    raise ValueError(f"Nonreciprocal manuscript link: {p} {q}")
                relation = {"kind": "listed_exemplar", "target": q, "url": BASE + q,
                            "evidence": "related_comp_id and related_manu", "designation": comp["designation"]}
                if q in proxies:
                    relation["edition_project"] = proxies[q]
                row.setdefault("relations", []).append(relation)
        else:
            if "object" not in row:
                detail["composite_metadata"] = obj
            relation = {"kind": "composite_id", "target": identifier, "url": url,
                        "evidence": "cdli_id on composite", "designation": entry["designation"]}
            if entry.get("seal_id"):
                relation["seal_id"] = entry["seal_id"]
            row.setdefault("relations", []).append(relation)
        if p == "P472746" and identifier == "Q005351":
            row["status"] = "candidate"
            row["issues"] = [{"kind": "multiple_composite_ids",
                              "detail": "ARMEP Q005351. ETCSRI also lists Q009241 under this CDLI composite."}]
    if keys - rows.keys():
        raise ValueError(f"Missing explicit ARMEP IDs: {keys - rows.keys()}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    ids, keys = cdli_index(args.cdli)
    catalogue = archive_member(args.cache, "catalogue", args.download)
    proxies = archive_member(args.cache, "corpus", args.download)["proxies"]
    rows = rows_for(ids, keys, catalogue, proxies)
    with args.output.open("wb") as stream, gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as out:
        for p, row in sorted(rows.items()):
            out.write(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
    print(len(rows), "records")


if __name__ == "__main__":
    main()
