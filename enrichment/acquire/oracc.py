"""Public ORACC catalogue and edition evidence, restricted to Girsu CDLI IDs."""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import time
import zipfile
import zlib

from ..common import gaps_only

try:
    from orjson import loads
except ImportError:
    from json import loads


HOST = "https://oracc.museum.upenn.edu"
RIGHTS = "CC0 1.0 (ORACC JSON export)"
HASHES = {
    "epsd2/catalogue": "961485955202e62b698ab9d05d4aca72ff091d09aaa13ccb83c6531906c2e253",
    "epsd2/admin/ur3": "b220f3ee0707912d3c9c7dd5532b00a55248ba5f7b9c81ff5df121c53da69d92",
    "epsd2/admin/lagash2": "f4b3f06763b72ba6d3691c06d3e58be4d529adcce707eb7b8744c4b1966a87c4",
    "epsd2/admin/oakk": "4d4eaf78ba1fa6d91af070c3931154bcfe9f5a2f2af21c392ef8a38d12e99c63",
    "epsd2/royal": "f94bacbfecaed8741aa5cdd0239075d122976fdff2729ddac84303cfde6b997e",
    "etcsri": "66991601df193a5cb93bccf92e9051e86a98fbb668a9dd343477d14f0c9d54d6",
}
LITERARY = {
    "catalogue.json": (1438781, 105936, "8928ab74cb0e0f39b295c097639a649157723583924ea287897e42e837673e1e"),
    "Q000333.json": (27011103, 96366, "e66f8ace9190ee6dd76feaff4f49495767e60415cb9b1c13799d18731141d969"),
}
CREDITS = {
    "admin": "CDLI; ePSD staff (lemmatization)",
    "epsd2": "Pennsylvania Sumerian Dictionary Project (ePSD2)",
    "etcsri": "ETCSRI project, led by Gábor Zólyomi",
}
P_ID = re.compile(r"P[0-9]{6}")
CATALOGUE_FIELDS = ("designation", "period", "genre", "subgenre", "supergenre",
                    "language", "date_of_origin", "object_type", "status")
OBJECT_FIELDS = ("museum_no", "accession_no", "excavation_no", "provenience")


def load_cdli(path, seal_claims=None, seal_texts=None):
    records = {}
    with gzip.open(path, "rb") as stream:
        for line in stream:
            record = loads(line)
            p = f"P{record['id']:06d}"
            if seal_texts is not None and record.get("seal_no"):
                profile = (record.get("inscription") or {}).get("profile", {})
                seal_texts[p] = (record["seal_no"], profile.get("numbered_sha256"))
            if seal_claims is not None:
                for event in record.get("seals", ()):
                    target = (event.get("seal") or {}).get("id")
                    symbol = (event.get("seal_no") or "").strip()
                    if target and target != 533185 and symbol and symbol != "S999999":
                        seal_claims[p].add((f"P{target:06d}", symbol, event["id"]))
            keys = set()
            for item in record.get("external_resources", []):
                if item["external_resource"]["abbrev"] == "BDTNS":
                    key = item["external_resource_key"].strip()
                    keys.add(key.zfill(6) if key.isdigit() else key)
            records[p] = (record.get("museum_no"), keys)
    return records


def archive_path(project, args):
    filename = project.replace("/", "-") + ".zip"
    path = args.ur3 if project == "epsd2/admin/ur3" and args.ur3 else args.cache / filename
    if not path.exists() and args.download:
        if path != args.cache / filename:
            raise FileNotFoundError(path)
        partial = path.with_suffix(".part")
        subprocess.run(["curl", "-fsS", "--retry", "2", "--retry-delay", "3",
                        "-o", str(partial), f"{HOST}/json/{filename}"], check=True)
        with partial.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != HASHES[project]:
                raise ValueError(f"{filename} has changed since the pinned release")
        partial.replace(path)
        time.sleep(2)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != HASHES[project]:
        raise ValueError(f"Unexpected release of {path}: {digest}")
    return path


def catalogue(archive, project):
    data = loads(archive.read(f"{project}/catalogue.json"))
    if data["project"] != project or "CC0" not in data["license"]:
        raise ValueError(f"Unexpected project or rights statement: {project}")
    return data["UTC-timestamp"], data["members"]


def selected(archive, project, ids):
    """Read the P entries of the pinned, indented catalogues in bounded memory.

    The downloadable ePSD2 catalogue exceeds 100 MB before JSON parsing.
    Its validated release uses a separate line per member and consistent
    object indentation. Refuse a different layout rather than losing rows.
    """
    rows = {}
    member = re.compile(rb'^    "([^"]+)": \{\s*$')
    with archive.open(f"{project}/catalogue.json") as lines:
        header = []
        for line in lines:
            if line.strip() == b'"members": {':
                break
            header.append(line)
        else:
            raise ValueError(f"No members in {project}")
        info = loads(b"".join(header) + b'"members":{}}')
        if info["project"] != project or "CC0" not in info["license"]:
            raise ValueError(f"Unexpected project or rights statement: {project}")
        for line in lines:
            if line.startswith(b'  }'):
                return info["UTC-timestamp"], rows
            match = member.match(line)
            if not match:
                raise ValueError(f"Unexpected catalogue entry in {project}: {line[:64]!r}")
            pid = match[1].decode()
            keep = pid in ids
            block = [b'{']
            for line in lines:
                if line.startswith(b'    }'):
                    break
                if keep:
                    block.append(line)
            if keep:
                if pid in rows:
                    raise ValueError(f"Repeated {pid} in {project}")
                rows[pid] = loads(b"".join(block) + b'}')
    raise ValueError(f"Truncated ORACC catalogue: {project}")


def literary_file(args, filename):
    """Fetch one pinned ZIP member via a byte range instead of the full literary archive."""
    start, size, digest = LITERARY[filename]
    path = args.cache / f"literary-{filename}"
    if not path.exists() and args.download:
        raw = subprocess.check_output([
            "curl", "-fsS", "--max-filesize", "1000000", "-r", f"{start}-{start + size + 1023}",
            f"{HOST}/json/epsd2-literary.zip",
        ])
        if not raw.startswith(b"PK\x03\x04"):
            raise ValueError("Unexpected ZIP header")
        offset = 30 + sum(struct.unpack_from("<HH", raw, 26))
        data = zlib.decompress(raw[offset:offset + size], -15)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected literary file: {filename}")
        path.write_bytes(data)
        time.sleep(2)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected literary file: {filename}")
    return data


def edition_stats(data, identifier, project):
    if (data["textid"] != identifier or data["project"] != project
            or "CC0" not in data["license"]):
        raise ValueError(f"Mismatched CDL entry: {project}/{identifier}")
    counts = Counter()
    only_gaps = True
    stack = list(data["cdl"])
    while stack:
        node = stack.pop()
        stack.extend(node.get("cdl", []))
        if node.get("node") == "l" and node.get("f", {}).get("form"):
            counts["words"] += 1
            if only_gaps and not gaps_only(node["f"]["form"]):
                only_gaps = False
            if node["f"].get("cf"):
                counts["citation_forms"] += 1
        if node.get("type") == "line-start":
            counts["lines"] += 1
    result = {key: counts[key] for key in ("lines", "words", "citation_forms")}
    if only_gaps and counts["words"] and not counts["citation_forms"]:
        result["placeholders_only"] = True
    return result


def resources(project, identifier, counts, translations=()):
    if not counts["words"]:
        return []
    credit = CREDITS["admin" if project.startswith("epsd2/admin/") else project.split("/")[0]]
    ref = {"url": f"{HOST}/{project}/{identifier}", "project": project,
           "credit": credit, "rights": RIGHTS}
    if identifier.startswith("Q"):
        ref.update(scope="composite", target=identifier)
    kind = "annotated_edition" if counts["citation_forms"] else "transliteration"
    if counts.get("placeholders_only"):
        kind = "edition_record"
        ref["coverage"] = "Only unreadable signs in the word forms"
    results = [dict(ref, kind=kind, **counts)]
    for language in sorted(translations):
        results.append(dict(ref, kind="translation", language=language))
    return results


def row_for(rows, p):
    return rows.setdefault(p, {"source_id": p, "source": "oracc",
                               "status": "asserted", "basis": "explicit CDLI P identifier",
                               "details": {}})


def issue(row, kind, detail):
    row.setdefault("issues", []).append({"kind": kind, "detail": detail})


def inventory_difference(a, b):
    """Flag different numbers under a common prefix, preserving both raw labels."""
    def parts(value):
        prefix = re.match(r"[A-Za-z]+", value)
        return (prefix[0].casefold() if prefix else "", {int(n) for n in re.findall(r"[0-9]+", value)})

    left, nums = parts(a)
    right, other = parts(b)
    return bool(left and left == right and nums and other and nums.isdisjoint(other))


def add_catalogue(rows, ids, archive):
    project = "epsd2/catalogue"
    stamp, members = selected(archive, project, ids)
    for p in sorted(ids.keys() & members.keys()):
        entry = members[p]
        if entry["id_text"] != p:
            raise ValueError(p)
        row = row_for(rows, p)
        url = f"{HOST}/{project}/{p}"
        row["url"] = url
        row["identifiers"] = [{"scheme": "oracc", "value": f"{project}/{p}", "url": url}]
        info = row["details"]
        info.update(catalogue_timestamp=stamp, catalogue_project=entry["project"])
        info.update({key: entry[key] for key in CATALOGUE_FIELDS if entry.get(key)})
        obj = {key: entry[key] for key in OBJECT_FIELDS if entry.get(key)}
        if obj:
            row["object"] = obj
        museum, bdtns = ids[p]
        if museum and obj.get("museum_no") and inventory_difference(museum, obj["museum_no"]):
            issue(row, "museum_number_difference",
                  f"ePSD2 {obj['museum_no']} | CDLI {museum}")
        if entry.get("bdtns_id"):
            value = entry["bdtns_id"]
            ref = {"scheme": "bdtns", "value": value}
            if bdtns and value not in bdtns:
                ref["status"] = "candidate"
                issue(row, "bdtns_difference", f"ePSD2 {value} | CDLI {', '.join(sorted(bdtns))}")
            row["identifiers"].append(ref)
        if entry.get("primary_publication"):
            row["publications"] = [{"designation": entry["primary_publication"],
                                    "type": "primary", "key": f"oracc:{p}:primary"}]
        if entry.get("publication_history"):
            info["publication_history"] = entry["publication_history"]


def add_administrative(rows, ids, archive, project):
    stamp, members = selected(archive, project, ids)
    for p in sorted(ids.keys() & members.keys()):
        if members[p]["id_text"] != p:
            raise ValueError(p)
        row = row_for(rows, p)
        if "catalogue_timestamp" not in row["details"]:
            entry = members[p]
            row["object"] = {key: entry[key] for key in OBJECT_FIELDS if entry.get(key)}
            row["details"].update({key: entry[key] for key in CATALOGUE_FIELDS if entry.get(key)})
            row["publications"] = [{"designation": entry["primary_publication"],
                                    "type": "primary", "key": f"oracc:{p}:primary"}]
            external = entry.get("external_id", "")
            if re.fullmatch(r"bdtns:[0-9]{6}", external):
                row["identifiers"] = [{"scheme": "bdtns", "value": external.split(":")[1],
                                       "field": "external_id"}]
            for key in ("atf_source", "author", "author_remarks", "subgenre_remarks"):
                if entry.get(key):
                    row["details"][key] = entry[key]
        data = loads(archive.read(f"{project}/corpusjson/{p}.json"))
        counts = edition_stats(data, p, project)
        row["details"].update(edition_project=project, edition_catalogue_timestamp=stamp,
                              edition_timestamp=data["UTC-timestamp"])
        url = f"{HOST}/{project}/{p}"
        row["url"] = url
        row.setdefault("identifiers", []).append({"scheme": "oracc", "value": f"{project}/{p}", "url": url})
        if counts["words"]:
            row["resources"] = resources(project, p, counts)
            if counts.get("placeholders_only"):
                issue(row, "unreadable_edition", "Only unreadable signs occur in the ORACC P edition.")
        else:
            issue(row, "empty_edition", "ORACC CDL file contains no word forms")


def add_composites(rows, ids, project, stamp, members, read_edition, seal_texts=None):
    for q, entry in sorted(members.items()):
        if not q.startswith("Q"):
            continue
        field = "cdli_id_numbers" if project == "etcsri" else "sources"
        hits = ids.keys() & set(P_ID.findall(entry.get(field, "")))
        composite = entry.get("cdli_composite_id")
        if composite in ids:
            hits.add(composite)
        if not hits:
            continue
        if entry["id_composite"] != q:
            raise ValueError(q)
        if entry.get("seal_id") == "Sx":
            for p in sorted(hits):
                issue(row_for(rows, p), "dummy_seal_group",
                      f"ETCSRI {q} lists {p} in the Sx placeholder group. "
                      "This grouping identifies neither a specific seal nor a seal edition.")
            continue
        refs = []
        data = read_edition(q)
        if data:
            counts = edition_stats(loads(data), q, project)
            refs = resources(project, q, counts, entry.get("trans", []))
        for p in sorted(hits):
            row = row_for(rows, p)
            url = f"{HOST}/{project}/{q}"
            row.setdefault("url", url)
            link = {"kind": "composite_id" if p == composite else "listed_exemplar",
                    "target": q, "project": project, "url": url,
                    "designation": entry["designation"], "catalogue_timestamp": stamp,
                    "evidence": "cdli_composite_id" if p == composite else field}
            for key in ("rime_no", "primary_edition", "seal_id", "cdli_composite_id", "publication_history"):
                if entry.get(key):
                    link[key] = entry[key]
            row.setdefault("relations", []).append(link)
            copies = [dict(item) for item in refs]
            # The pinned ETCSRI member names the YBC exemplar from Umma.
            # Its legend agrees with the ePSD2 reading on that exemplar.
            if (project == "etcsri" and p == composite == "P458399" and q == "Q004423"
                    and entry.get("cdli_id_numbers") == "P145132" and entry.get("seal_id") == "S005689"
                    and data and hashlib.sha256(data).hexdigest() ==
                    "c0c3f0902a724ac4b325bd09108c4fbc535fde91901d1e84cfca26a9eb8c336c"
                    and (seal_texts or {}).get(p) == ("S005689",
                    "ae6ec5fc85d62cdc08d95c8b7003d3512c10e4ce61a4f066dca80808efc59c93")):
                row.setdefault("issues", []).append(dict(kind="etcsri_seal_legend_conflict",
                    target=q, symbol=entry["seal_id"], exemplar=entry["cdli_id_numbers"],
                    exemplar_url=f"{HOST}/epsd2/admin/ur3/P145132",
                    detail="ETCSRI cites YBC 03915 (P145132, Umma) with a royal legend naming "
                           "Lugal-me-lam. CDLI P458399 and carrier P204236 name Lu-Ninšubur."))
                for item in [link, *copies]:
                    item["status"] = "candidate"
            if refs:
                # The same Q resource may have different carrier assignments.
                row.setdefault("resources", []).extend(copies)


def check_composite_ids(row):
    targets = {link["target"] for link in row.get("relations", [])
               if link["kind"] == "composite_id"}
    if len(targets) > 1:
        issue(row, "multiple_composite_ids", "Same CDLI composite assigned to " + ", ".join(sorted(targets)))
        for item in row.get("relations", []) + row.get("resources", []):
            if item.get("target") in targets:
                item["status"] = "candidate"


def check_seal_exemplars(rows, claims):
    """Compare explicit ETCSRI exemplar assignments with identified CDLI seals.

    The Q edition belongs to the composite. Only its association with a
    particular carrier is disputed. Absence from the list has no effect.
    """
    for pid, row in rows.items():
        known = claims.get(pid)
        if not known:
            continue
        for link in row.get("relations", ()):
            if link.get("project") != "etcsri" or link["kind"] != "listed_exemplar":
                continue
            owner, symbol = link.get("cdli_composite_id"), link.get("seal_id")
            if not owner or not symbol or any((p, s) == (owner, symbol) for p, s, _ in known):
                continue
            q = link["target"]
            detail = "ETCSRI lists this exemplar under a different seal from the CDLI impression."
            if (pid, q, owner, symbol) == ("P318768", "Q004342", "P478011", "S005078"):
                detail += (" The ETCSRI edition of Q004342 reads ensi₂, the registered P478011 "
                           "reads di-ku₅ and the carrier reads ša₃-tam.")
            warning = dict(kind="etcsri_seal_assignment_conflict", carrier=pid, target=q,
                           seal=owner, symbol=symbol, url=link["url"], detail=detail,
                           cdli=[dict(seal=p, symbol=s, link_id=e) for p,s,e in sorted(known)])
            row.setdefault("issues", []).append(warning)
            if owner in rows:
                rows[owner].setdefault("issues", []).append(warning)
            link["status"] = "candidate"
            for item in row.get("resources", ()):
                if item.get("project") == "etcsri" and item.get("target") == q:
                    item["status"] = "candidate"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--ur3", type=Path, help="Reuse a local epsd2-admin-ur3.zip")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--download", action="store_true", help="Fetch absent public archive releases")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    claims = defaultdict(set)
    seal_texts = {}
    ids = load_cdli(args.cdli, claims, seal_texts)
    rows = {}
    for project in HASHES:
        with zipfile.ZipFile(archive_path(project, args)) as archive:
            if project == "epsd2/catalogue":
                add_catalogue(rows, ids, archive)
            elif project.startswith("epsd2/admin/"):
                add_administrative(rows, ids, archive, project)
            else:
                stamp, members = catalogue(archive, project)
                files = set(archive.namelist())

                def read_edition(q):
                    member = f"{project}/corpusjson/{q}.json"
                    return archive.read(member) if member in files else None

                add_composites(rows, ids, project, stamp, members, read_edition, seal_texts)
        print(project, len(rows), flush=True)
    literary = loads(literary_file(args, "catalogue.json"))
    add_composites(rows, ids, "epsd2/literary", literary["UTC-timestamp"], literary["members"],
                   lambda q: literary_file(args, f"{q}.json"))
    check_seal_exemplars(rows, claims)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    temp = args.output.with_suffix(".part")
    with temp.open("wb") as stream, gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as out:
        for p, row in sorted(rows.items()):
            check_composite_ids(row)
            if not row["details"]:
                del row["details"]
            out.write(json.dumps(row, sort_keys=True, ensure_ascii=False,
                                 separators=(",", ":")).encode() + b"\n")
    temp.replace(args.output)


if __name__ == "__main__":
    main()
