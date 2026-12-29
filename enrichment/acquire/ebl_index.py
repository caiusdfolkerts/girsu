"""Harvest the eBL public Ur III search, retaining only Girsu catalogue facts.

A search hit attests an eBL museum number, not a reciprocal CDLI link.
Use the parallel individual-record observations for those links and for joins.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import quote

import requests

from . import ebl
from .checkpoint import save, save_json
from ..common import ROOT, compact, read, write

SIZE = 200
PREFIX = "https://www.ebl.lmu.de/api/"
AGENT = "Girsu-catalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)"


class Reader:
    """One sequential queue for search and register requests per run."""
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": AGENT})
        robots = self.session.get(ebl.ROOT + "robots.txt", timeout=40)
        robots.raise_for_status()
        if 'Allow: /' not in robots.text or 'Disallow:' in robots.text:
            raise RuntimeError("Review updated eBL robots.txt before proceeding")
        self.delay = max(10, int(re.search(r'Crawl-delay:\s*(\d+)', robots.text)[1]))
        self.last = time.monotonic()

    def request(self, route, params=None, body=None, allow_404=False, attempts=4):
        for attempt in range(attempts):
            time.sleep(max(0, self.delay * (2 ** attempt) + self.last - time.monotonic()))
            try:
                response = self.session.request("GET" if body is None else "POST",
                    PREFIX + route, params=params, json=body, timeout=(15, 90))
                if response.status_code == 404 and allow_404:
                    return response
                response.raise_for_status()
                return response
            except requests.RequestException as error:
                if attempt + 1 == attempts or (error.response is not None and error.response.status_code < 500):
                    raise
            finally:
                self.last = time.monotonic()


def selected(item, documents, links, index_key):
    key = ebl.number(item["museumNumber"])
    if key not in links:
        return
    if item.get("thumbnailPath") and item["thumbnailPath"] != "/fragments/" + key + "/thumbnail/small":
        raise ValueError(f"Check eBL key {key!r} against {item['thumbnailPath']!r}")
    # Reuse the same extraction as individual records. The query's catalogue
    # supplies the CSL bibliography separately from the reference locators.
    for ref in item.get("references") or []:
        ref["document"] = documents.get(ref["id"])
    data = ebl.extract(item, key, links)
    for resource in data.get("resources", []):
        if resource.get("kind") == "photo" and key.startswith("BM."):
            resource["credit"], resource["rights"] = ebl.MUSEUM_CREDITS["THE_BRITISH_MUSEUM"]
    return {"key": key, "facts": data, "page": index_key}


def page_size(offset, bounds):
    """Stay inside a known failing block instead of rechecking its good half."""
    end = offset + SIZE - offset % SIZE
    return min([end, *(b for b in bounds if b > offset)]) - offset


def harvest(cache, links, filters=None, label="ur3", retry_gaps=False):
    """Save derived facts and source receipts, never whole private/no-store responses."""
    filters = filters or {"scriptPeriod": "Ur III"}
    folder = cache / "search" / label
    folder.mkdir(exist_ok=True, parents=True)
    client = None
    offset = 0
    known = set()
    total = None
    failures = 0
    bounds = set()
    while not (cache / "pause-search").exists():
        path = folder / f"{offset:06d}.jsonl.gz"
        gap = folder / f"{offset:06d}.gap.json"
        if gap.exists() and not path.exists() and not retry_gaps:
            skipped = json.loads(gap.read_text())
            if skipped["filters"] != filters or skipped["offset"] != offset:
                raise ValueError(f"Stale eBL search gap: {gap}")
            offset += skipped["limit"]
            if offset >= skipped["total"]:
                break
            continue
        if path.exists():
            receipt, *matches = read(path)
            if receipt["filters"] != filters or receipt["offset"] != offset:
                raise ValueError(f"Use a fresh cache path for changed filters or page sizes: {path}")
        else:
            if client is None:
                client = Reader()
            # Keep each block aligned so re-running a small failed slice can
            # never overlap the next cached page. A bad item can cause HTTP
            # 500 for an entire result page. Isolate that offset, record it as
            # unobserved, and stop if failures look like a server outage.
            limit = page_size(offset, bounds)
            failed = []
            if gap.exists():
                limit = json.loads(gap.read_text())["limit"]
            while True:
                try:
                    response = client.request("fragments/query",
                        {**filters, "limit": limit, "offset": offset}, attempts=2 if limit == 1 else 1)
                    failures = 0
                    break
                except requests.HTTPError as error:
                    if error.response.status_code != 500 or (not total and limit == 1):
                        raise
                    failures += 1
                    if failures > 10:
                        raise
                    failed.append(limit)
                    bounds.add(offset + limit)
                    print("HTTP 500 at", offset, "limit", limit, flush=True)
                    if limit == 1:
                        skipped = {"url": error.response.url, "filters": filters, "offset": offset,
                                   "total": total, "limit": 1, "status": 500,
                                   "utc": error.response.headers.get("Date"), "page": f"{label}/{offset}"}
                        skipped["failed_limits"] = failed
                        save_json(gap, skipped)
                        break
                    limit //= 2
            if gap.exists() and failures:
                offset += 1
                if offset >= total:
                    break
                continue
            page = response.json()
            items = page["items"]
            keys = [ebl.number(row["museumNumber"]) for row in items]
            receipt = {"url": response.url, "filters": filters, "offset": offset,
                       "utc": response.headers.get("Date"), "length": len(items),
                       "total": page["totalDocuments"], "page": f"{label}/{offset}",
                       "sha256": hashlib.sha256(response.content).hexdigest(),
                       "identifiers_sha256": hashlib.sha256(ebl.compact(keys)).hexdigest()}
            if total is not None and receipt["total"] != total:
                raise ValueError(f"eBL result set changed at offset {offset}, start a new snapshot")
            if not items and offset < receipt["total"]:
                raise ValueError(receipt)
            matches = [hit for row in items if (hit := selected(
                row, page.get("bibliographyDocuments") or {}, links, receipt["page"]))]
            receipt["matched"] = len(matches)
            if failed:
                receipt["failed_limits"] = failed
            write(path, [receipt, *matches])
            print(offset, receipt["total"], len(matches), flush=True)
        if receipt["identifiers_sha256"] in known:
            raise ValueError(f"Repeated page at {offset}")
        known.add(receipt["identifiers_sha256"])
        bounds.update(offset + n for n in receipt.get("failed_limits", ()))
        total = receipt["total"]
        offset += receipt["length"]
        if offset >= receipt["total"]:
            break


def registrations(rows):
    """Compare whole museum and registration numbers, retaining letter suffixes."""
    known = defaultdict(set)
    for row in rows:
        if row["status"] != "confirmed":
            continue
        obj = row.get("object", {})
        inventory = re.fullmatch(r"([0-9]+)(?:,?([a-zA-Z]))?", obj.get("museum_no", ""))
        accession = obj.get("accession_no")
        if not inventory or not accession:
            continue
        value = "BM." + inventory[1]
        if inventory[2]:
            value += "." + inventory[2].upper()
        component = row.get("details", {}).get("scope") == "component"
        known[value, accession.casefold()].add((row["source_id"], component))
    return known


def assemble(cache, links, explicit, records, public, known=None):
    receipts, matches = [], {}
    for path in sorted((cache / "search").glob("*/*.jsonl.gz")):
        receipt, *rows = read(path)
        receipts.append(receipt)
        for row in rows:
            key = row["key"]
            if key in matches:
                if row["facts"] != matches[key]["facts"]:
                    raise ValueError(f"Review two sets of eBL facts for {key}")
                continue
            matches[key] = row
    for path in sorted((cache / "search").glob("*/*.gap.json")):
        if not path.with_name(path.name.replace(".gap.json", ".jsonl.gz")).exists():
            receipts.append(json.loads(path.read_text()))
    ROOT.joinpath("evidence/ebl_search.json").write_text(
        json.dumps(receipts, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    for pid, key in sorted((p, k) for k in matches for p in links.get(k, [])):
        row = matches[key]
        land = ebl.LANDING + quote(key, safe="")
        status = "asserted" if key in explicit and len(links[key]) == 1 else "candidate"
        facts = row["facts"].copy()
        details = facts.setdefault("details", {})
        details["query_page"] = row["page"]
        details["inventory_listed"] = key in public
        canonical = records[pid].get("museum_no")
        details["explicit_cdli_link"] = key in explicit
        basis = ("CDLI eBL key returned by eBL search" if key in explicit else
                 "Unique inventory form without an explicit eBL concordance")
        accession = facts.get("object", {}).get("accession_no", "")
        verified = (known or {}).get((key, accession.casefold()), set())
        if len(verified) == 1 and len(links[key]) == 1 and next(iter(verified))[0] == pid:
            status = "confirmed"
            basis = "eBL museum number and full registration match British Museum evidence"
            details["bm_registration_checked"] = True
            facts["object"]["collection"] = "THE_BRITISH_MUSEUM"
        if (pid, True) in verified or (canonical and re.search(r'[&+]', canonical)):
            details["scope"] = "component"
        summary = details.get("media_summary", {})
        primary = summary.get("primary", {})
        thumbnail = primary.get("thumbnail")
        if thumbnail and thumbnail.get("url", "").startswith("/media/"):
            # The search returns a relative URL under the API root.
            thumbnail["url"] = PREFIX + thumbnail["url"].lstrip("/")
            facts.setdefault("resources", []).append({"kind": "thumbnail",
                "media_id": primary["id"], "url": thumbnail["url"],
                "format": thumbnail.get("mimeType"), "role": "preview"})
        issues = []
        if key in explicit and len(links[key]) != 1:
            issues.append({"kind": "ebl_shared_key", "detail": key, "records": links[key]})
        if canonical and (comparable := ebl.museum_key(canonical.rstrip(" .?"))) and comparable != key:
            details["alternate_inventory_form"] = canonical
        yield compact({"source": "ebl_search", "source_id": pid, "url": land, "status": status,
            "basis": basis,
            "identifiers": [{"scheme": "ebl", "value": key, "url": land}],
            "issues": issues, **facts})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--retry-gaps", action="store_true")
    args = parser.parse_args()
    links, records = ebl.inputs(args.cdli)
    explicit = set(links)
    public = set(ebl.loads((args.cache / "all").read_bytes()))
    ebl.add_candidates(links, records, public)
    if args.fetch:
        harvest(args.cache, links, retry_gaps=args.retry_gaps)
    output = ROOT / "evidence/ebl_search.jsonl.gz"
    known = registrations(read(ROOT/"evidence/bm.jsonl.gz"))
    print(write(output, assemble(args.cache, links, explicit, records, public, known)))
    print(Counter(r["status"] for r in read(output)))
    # A reciprocal CDLI number on the full record can adjudicate a
    # one-sided link or an inventory-only candidate. Spend the scarce
    # individual requests there before revisiting double-checked records.
    confirmed = {r["identifiers"][0]["value"] for r in read(output) if r["status"] == "confirmed"}
    lines = (f"{pid}\t{key}\n" for key in sorted(links.keys() - confirmed)
             for pid in sorted(set(links[key])))
    save(args.cache / "priority-remaining.tsv", "".join(lines).encode())


if __name__ == "__main__":
    main()
