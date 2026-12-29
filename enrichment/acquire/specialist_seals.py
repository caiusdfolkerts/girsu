"""Explicit seal and envelope sections in ORACC administrative CDL files."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import re
import zipfile

from enrichment.acquire.oracc import HOST, RIGHTS, archive_path, loads

PROJECTS = ("epsd2/admin/ur3", "epsd2/admin/lagash2", "epsd2/admin/oakk")


def sections(document):
    stack = list(reversed(document["cdl"]))
    current_object = None
    current = None
    parts = []
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.get("cdl", [])))
        kind = node.get("type")
        subtype = node.get("subtype") or ""
        if kind == "object":
            current_object = subtype
            current = None
        elif kind == "surface":
            current = None
            if re.fullmatch(r"seal(?: [0-9]+)?", subtype):
                role = "seal_section"
            elif current_object == "object seal":
                role = "seal_object"
            elif current_object == "object sealing":
                role = "sealing_object"
            elif current_object == "envelope":
                role = "envelope"
            else:
                continue
            current = {"role": role, "lines": 0, "numbered_lines": 0, "words": 0, "citation_forms": 0}
            if current_object:
                current["object"] = current_object
            if subtype:
                current["surface"] = subtype
            for key in ("label", "ref"):
                if node.get(key):
                    current[key] = node[key]
            parts.append(current)
        if current is None:
            continue
        if kind == "line-start":
            current["lines"] += 1
            if node.get("n"):
                current["numbered_lines"] += 1
            if node.get("ref"):
                current.setdefault("first_line", node["ref"])
                current["last_line"] = node["ref"]
        elif node.get("node") == "l" and node.get("f", {}).get("form"):
            current["words"] += 1
            if node["f"].get("cf"):
                current["citation_forms"] += 1
        elif kind == "nonx" and node.get("state"):
            current.setdefault("nontext_states", Counter())[node["state"]] += 1
    return parts


def read_archive(path, project, ids):
    with zipfile.ZipFile(path) as archive:
        for member in archive.namelist():
            if not member.startswith(project + "/corpusjson/"):
                continue
            p = member.rsplit("/", 1)[-1].removesuffix(".json")
            if p not in ids:
                continue
            document = loads(archive.read(member))
            if document["project"] != project or document["textid"] != p or "CC0" not in document["license"]:
                raise ValueError(f"Unexpected CDL member: {member}")
            parts = sections(document)
            if not parts:
                continue
            yield {"source_id": p, "source": "specialist_seals", "status": "asserted",
                   "basis": "explicit CDL object or surface marker", "url": f"{HOST}/{project}/{p}",
                   "details": {"project": project, "archive_member": member,
                               "timestamp": document["UTC-timestamp"], "portions": parts,
                               "rights": RIGHTS, "credit": "CDLI; ePSD staff (lemmatization)"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--ur3", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    with gzip.open(args.cdli, "rb") as stream:
        ids = {f"P{record['id']:06d}" for record in map(loads, stream)}
    rows = []
    for project in PROJECTS:
        path = archive_path(project, args)
        rows.extend(read_archive(path, project, ids))
    with args.output.open("wb") as stream, gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as out:
        for row in sorted(rows, key=lambda x: x["source_id"]):
            out.write(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
    print(len(rows), "records")


if __name__ == "__main__":
    main()
