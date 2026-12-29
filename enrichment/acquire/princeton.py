"""Princeton C0848. One public finding-aid series lists Chiera's Ex numbers.

Use only the single-item nodes supplied by the library. C0848 also includes
several other series. A Walker/Banks, Scheide, PTS or catalogue-of-texts
number is not an Ex number.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import time

from ..common import ROOT, compact, read, write
from .cdli_api import AGENT
from .robots import RobotFileParser

HOST = "https://findingaids.princeton.edu"
COLLECTION = HOST + "/catalog/C0848"
SERIES = "C0848_c000000001"
TOC = HOST + "/toc?node=" + SERIES
INPUT = ROOT / "inputs/princeton.jsonl.gz"
INVENTORY = re.compile(r"PUL Ex 0*([1-9][0-9]*)")
DEPT = "Manuscripts Division, Department of Special Collections, Princeton University Library"


def fetch(cache):
    """Retrieve the collection, the four series headings and the requested list."""
    import requests
    cache.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers["User-Agent"] = AGENT
    robots = s.get(HOST + "/robots.txt", timeout=40, allow_redirects=False)
    if robots.status_code != 200 or b"<html" in robots.content.lower():
        raise ValueError("Check Princeton finding aid access")
    policy = RobotFileParser()
    policy.parse(robots.text.splitlines())
    agents = (AGENT, "GPTBot", "ChatGPT-User", "OAI-SearchBot")
    delay = max([12] + [policy.crawl_delay(a) or 0 for a in agents])
    for name, url in (("pulcatalog", COLLECTION), ("pultoc", HOST + "/toc?node=C0848&full=true"),
                      ("pultoc0001", TOC)):
        path = cache / (name + ".gz")
        if path.exists() and path.with_suffix(".json").exists():
            continue
        if not all(policy.can_fetch(a, url) for a in agents):
            raise RuntimeError(f"Restricted URL {url}")
        time.sleep(delay)
        response = s.get(url, timeout=60, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f"Stop and check Princeton response {response.status_code}")
        if name != "pulcatalog" and not isinstance(response.json(), list):
            raise ValueError("Unexpected table of contents")
        body = response.content
        path.write_bytes(gzip.compress(body, mtime=0))
        path.with_suffix(".json").write_text(json.dumps({
            "status": 200, "url": url, "headers": {"date": response.headers.get("Date")},
            "sha256": hashlib.sha256(body).hexdigest(),
        }) + "\n")


def nodes(entries):
    """Avoid assigning a group heading, unnumbered record or a reused component ID."""
    from lxml import html
    seen = set()
    for entry in entries:
        key = entry["id"]
        href = entry["a_attr"]["href"]
        if (key in seen or not re.fullmatch(r"C0848_c[0-9]+", key)
                or href != "/catalog/" + key):
            raise ValueError(f"Check Princeton component ID {key}")
        seen.add(key)
        doc = html.fromstring(entry["text"])
        titles = doc.xpath('//span[@class="text"]/text()')
        if len(titles) != 1:
            raise ValueError(f"Check Princeton label {key}")
        title = titles[0].partition(",")[0].strip()
        match = re.fullmatch(r"Ex 0*([1-9][0-9]*)\.?", title)
        if match and not entry.get("children"):
            yield dict(number=match[1], label=title, id=key, url=HOST + href,
                       online=entry["li_attr"]["data-online-content"])


def snapshot(cache, numbers):
    from lxml import html
    receipts = []

    def data(name, url):
        raw = gzip.decompress((cache / f"{name}.gz").read_bytes())
        meta = json.loads((cache / f"{name}.json").read_bytes())
        digest = hashlib.sha256(raw).hexdigest()
        if (meta["status"], meta["url"], meta["sha256"]) != (200, url, digest):
            raise ValueError(f"Check Princeton cache {name}")
        receipts.append(dict(url=url, date=meta["headers"]["date"], sha256=digest))
        return raw

    root = html.fromstring(data("pulcatalog", COLLECTION))
    if "Princeton Cuneiform Collection" not in root.text_content() or DEPT not in root.text_content():
        raise ValueError("Check Princeton series description")
    toc = json.loads(data("pultoc", HOST + "/toc?node=C0848&full=true"))
    series, = [e for e in toc if e["id"] == SERIES]
    if "Clay Tablets Catalogued by Edward Chiera" not in series["text"]:
        raise ValueError("Check Princeton series heading")
    entries = json.loads(data("pultoc0001", TOC))
    retained = [row for row in nodes(entries) if row["number"] in numbers]
    yield dict(receipts=receipts, series=SERIES, series_size=len(entries))
    yield from retained


def scope(evidence):
    for row in read(evidence / "cdli.jsonl.gz"):
        obj = row.get("object", {})
        if 366 not in obj.get("collection_ids", ()):
            continue
        mark = obj.get("museum_no", "")
        match = INVENTORY.fullmatch(mark)
        yield row["source_id"], mark, match[1] if match else None


def reconcile(holdings, suspect, snapshot, sta):
    manifest, *rows = snapshot
    by_mark = defaultdict(list)
    for record in rows:
        by_mark[record["number"]].append(record)
    counts = Counter(number for _, _, number in holdings if number)
    for pid, inventory, number in holdings:
        candidate = None
        if pid == "P130354" and number is None and sta:
            # A separately reviewed proposal in american_sta, not an assignment
            # from an unsigned Princeton node. Never add the printed Ex 183.
            candidate = "182"
        hits = by_mark.get(number or candidate, [])
        if not hits:
            yield dict(source="princeton", source_id=pid, url=COLLECTION, scope="collection",
                       status="unresolved", basis="CDLI collection 366",
                       details=dict(collection="C0848", inventory=inventory),
                       issues=[dict(kind="princeton_no_single_mark", value=inventory)])
            continue
        for item in hits:
            ambiguous = candidate or len(hits) != 1 or counts[number] > 1 or pid in suspect
            reason = "Princeton C0848 Chiera series and a single matching Ex number"
            issues = []
            if candidate:
                reason = "STA 4, american_sta inventory review proposes Ex 182"
                issues.append(dict(kind="princeton_inventory_candidate", value=item["label"]))
            elif ambiguous:
                reason = "Ex mark matched. Check inventory, text assignment and other catalogue entries."
                issues.append(dict(kind="princeton_disputed_mark", value=inventory))
            yield compact(dict(
                source="princeton", source_id=pid, status="candidate" if ambiguous else "confirmed",
                url=item["url"], basis=reason, issues=issues,
                object=dict(collection="Princeton Cuneiform Collection (C0848)", department=DEPT,
                            museum_no=item["label"]),
                identifiers=[dict(scheme="princeton", value=item["id"], url=item["url"])],
                details=dict(collection_url=COLLECTION, toc_url=TOC, series=manifest["series"],
                             cdli_inventory=inventory, finding_aid_online_flag=item["online"],
                             evidence="series entry")))


def run(directory, cache=None, source=INPUT):
    holdings = sorted(scope(directory))
    suspect = {r["source_id"] for r in read(directory / "american_princeton.jsonl.gz")
               if r["status"] in {"candidate", "unresolved"}}
    sta = any(r["source_id"] == "P130354" and
              r.get("details", {}).get("inventory_review", {}).get("ex182", {}).get("status") == "candidate"
              for r in read(directory / "american_sta.jsonl.gz"))
    if cache:
        numbers = {n for _, _, n in holdings if n}
        if sta:
            numbers.add("182")
        write(source, snapshot(cache, numbers))
    rows = list(reconcile(holdings, suspect, read(source), sta))
    print(write(directory / "princeton.jsonl.gz", rows), Counter(r["status"] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="update the scoped finding-aid list from this cache")
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        if not args.cache:
            parser.error("--fetch requires --cache")
        fetch(args.cache)
    run(ROOT / "evidence", args.cache)
