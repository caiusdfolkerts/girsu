"""Public eBL media lists. Read the metadata, never download the works."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

import requests

from ..common import ROOT, compact, read, write
from .checkpoint import save_json
from .ebl_index import PREFIX, Reader
from .ebl import MUSEUM_CREDITS


def targets(directory):
    """Include individual catalogue records even outside the Ur III search.

    Compare the exact museum key within a P record. A fragment's status
    cannot be inherited from a more securely identified sibling.
    """
    matches = defaultdict(dict)
    for row in read(directory / "ebl_search.jsonl.gz"):
        summary = row["details"].get("media_summary", {})
        if summary.get("count"):
            key = row["identifiers"][0]["value"]
            pid = row["source_id"]
            matches[key][pid] = (pid, row["status"], summary,
                                 row["details"].get("scope", "record"), row["url"])
    for direct in (directory / "ebl.jsonl.gz", directory / "ebl_supplement.jsonl.gz"):
        if not direct.exists():
            continue
        for row in read(direct):
            pid = row["source_id"]
            for ident in row["identifiers"]:
                if ident["scheme"] != "ebl":
                    continue
                key = ident["value"]
                data = row["details"][key]
                summary = data.get("media_summary", {})
                if data.get("http_status") != 200 or not summary.get("count"):
                    continue
                old = matches[key].get(pid)
                status = ident["status"]
                if old and status == "asserted" and old[1] == "confirmed":
                    status = old[1]
                scope = old[3] if old else row["details"].get("scope", "record")
                matches[key][pid] = (pid, status, summary, scope, ident["url"])
    return {key: list(rows.values()) for key, rows in matches.items()}


def priority(item):
    key, matches = item
    s = matches[0][2]
    return (not s.get("primary"), s.get("count", 0) <= 1, key)


def fetch(cache, table, limit=None):
    cache.mkdir(parents=True, exist_ok=True)
    client = None
    seen = {next(read(file))["key"] for file in cache.glob("*.jsonl.gz")}
    n = failures = 0
    for key, hits in sorted(table.items(), key=priority):
        if (cache / "stop").exists() or (limit is not None and n >= limit):
            break
        if key in seen:
            continue
        if not client:
            client = Reader()
        name = key if re.fullmatch(r"[a-zA-Z0-9._-]+", key) else hashlib.sha256(key.encode()).hexdigest()
        try:
            response = client.request("media", {"fragment": key}, allow_404=True)
        except requests.HTTPError as error:
            if error.response is None or error.response.status_code not in (500, 502, 503, 504):
                raise
            failures += 1
            save_json(cache / "deferred" / (name + ".json"),
                      {"key":key, "url":error.response.url, "status":error.response.status_code})
            if failures >= 2:
                raise
            print("Deferred media listing", key, error.response.status_code, flush=True)
            continue
        failures = 0
        data = response.json().get("media", []) if response.ok else []
        receipt = {"key": key, "url": response.url, "utc": response.headers.get("Date"),
                   "sha256": hashlib.sha256(response.content).hexdigest(),
                   "status": response.status_code}
        write(cache / (name + ".jsonl.gz"), [receipt, *data])
        n += 1
        print(n, key, len(data), hits[0][2]["count"], flush=True)


def representation(item, media_id, key):
    """Check that the server really assigned this image to the measured object."""
    url = urlsplit(item["url"])
    if (url.scheme or url.netloc or not url.path.startswith(f"/media/{media_id}/")
            or parse_qs(url.query).get("fragment") != [key]):
        raise ValueError(f"Media path or fragment mismatch {key} {item['url']}")
    return compact(dict(url=PREFIX + item["url"].lstrip("/"), format=item["mimeType"],
                        width=item.get("width"), height=item.get("height")))


def image_notice(attribution):
    """Only explicit file terms and named copyright notices. A funding line is a credit."""
    for line in (attribution or "").splitlines():
        if not line.startswith("Copyright: "):
            continue
        if line == "Copyright: Yale Babylonian Collection (Peabody Museum)":
            return line
        if line == "Copyright: Friedrich-Schiller-Universität Jena, CC-BY-NC-SA 4.0":
            return "CC-BY-NC-SA 4.0"
        if re.search(r"\. Published under a CC BY NC 4\.0 license\.$", line):
            return "CC BY NC 4.0"


def resource(key, item):
    media_id = item["id"]
    rep = item["representations"]
    original = representation(rep["original"], media_id, key)
    display = representation(rep["display"], media_id, key) if rep.get("display") else None
    thumbs = {k: representation(v, media_id, key) for k, v in (rep.get("thumbnails") or {}).items() if v}
    credit, terms = MUSEUM_CREDITS.get("THE_BRITISH_MUSEUM" if key.startswith("BM.") else "", (None, None))
    notice = image_notice(item.get("attribution"))
    kind = {"PHOTO": "photo", "COPY": "hand_copy"}.get(item["type"], "media")
    notes = item.get("caption") or ""
    face = notes.casefold() if notes.lower() in {"obverse", "reverse", "left edge", "right edge",
                                                  "top edge", "bottom edge"} else None
    return compact({**original, "kind": kind, "ebl_type": item["type"], "media_id": media_id,
        "credit": item.get("attribution") or credit, "museum_credit": credit,
        "rights": notice or terms, "museum_rights": terms if notice else None,
        "rights_source": "eBL image attribution" if notice else "eBL museum terms" if terms else None,
        "face": face,
        "primary": item.get("isPrimary"), "sort_order": item.get("sortOrder"),
        "references": item.get("references"), "display": display, "thumbnails": thumbs})


def records(cache, table, receipts):
    for path in sorted(cache.glob("*.jsonl.gz")):
        receipt, *items = read(path)
        key = receipt["key"]
        receipts.append(receipt)
        for pid, status, summary, scope, landing in table.get(key, []):
            issues = []
            resources = [resource(key, item) for item in items]
            for image in resources:
                museum = image.get("museum_rights")
                if museum and museum != image["rights"]:
                    issues.append(dict(
                        kind="ebl_photo_terms_differ", value=image["media_id"],
                        image_rights=image["rights"], museum_rights=museum,
                        detail="The photograph attribution and eBL museum notice state different "
                               "terms. Check both notices before reuse."))
            ids = {x["media_id"] for x in resources}
            if len(items) != len(ids):
                raise ValueError(f"Duplicate eBL media ID for {key}")
            primary = summary.get("primary", {}).get("id")
            if primary and primary not in ids:
                issues.append(dict(kind="ebl_primary_unlocated", value=primary))
            if len(items) != summary["count"]:
                issues.append(dict(kind="ebl_media_count_change", summary=summary["count"], returned=len(items)))
            yield compact(dict(source="ebl_media", source_id=pid, url=receipt["url"],
                basis="eBL public media list for the catalogue museum key",
                status=status if resources else "unresolved", resources=resources, issues=issues,
                identifiers=[dict(scheme="ebl", value=key, url=landing)],
                details=dict(scope=scope, media_key=key, status=receipt["status"])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    cache = args.cache / "media"
    folder = ROOT / "evidence"
    table = targets(folder)
    if args.fetch:
        fetch(cache, table, args.limit)
    receipts = []
    data = list(records(cache, table, receipts))
    checks = cache / "checks.json"
    manifest = dict(requested=len(table), receipts=receipts,
                    legacy_photo_checks=json.loads(checks.read_text()) if checks.exists() else [])
    (folder / "ebl_media.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(write(folder / "ebl_media.jsonl.gz", data), len(receipts), len(table))
    print(Counter(r["kind"] for row in data for r in row.get("resources", [])))


if __name__ == "__main__":
    main()
