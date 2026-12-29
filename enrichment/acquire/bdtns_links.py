"""Check a bounded sample of published BDTNS image routes without fetching images."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import time

from ..common import ROOT, compact, read
from .bdtns import BASE, UA, session
from .checkpoint import save_json

PREFIX = BASE + "UR3_imagenes/"


def sample(rows):
    groups = defaultdict(set)
    selected = set()
    for row in rows:
        for resource in row.get("resources", ()):
            url = resource["url"]
            if not url.startswith(PREFIX):
                continue
            key = (resource["kind"], url[len(PREFIX):].split("/")[0], url.rsplit(".", 1)[-1])
            groups[key].add(url)
            if row["source_id"] == "P109033":
                selected.add(url)
    # Include rarer capitalizations. Sample both ends of large groups.
    for urls in groups.values():
        selected.add(min(urls))
        if len(urls) >= 100:
            selected.add(max(urls))
    return sorted(selected)


def check(urls, cache, fetch):
    cache.mkdir(parents=True, exist_ok=True)
    client = None
    for url in urls:
        target = cache / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        if target.is_file():
            record = json.loads(target.read_bytes())
            if record["url"] != url:
                raise ValueError(f"Unmatched BDTNS cache entry {target}")
            yield record
            continue
        if not fetch:
            continue
        if client is None:
            client = session()
        item = dict(url=url, method="HEAD", date=datetime.now(timezone.utc).date().isoformat())
        if client.policy and not client.policy.can_fetch(UA, url):
            item["status"] = "policy_excluded"
        else:
            time.sleep(2.5)
            response = client.head(url, timeout=35, allow_redirects=False)
            code = response.status_code
            if code in (401, 403, 429) or code >= 500:
                response.raise_for_status()
            item.update(compact(dict(status=code, location=response.headers.get("Location"),
                mime=response.headers.get("Content-Type"), length=response.headers.get("Content-Length"))))
        save_json(target, item)
        yield item


def run(cache, fetch):
    folder = ROOT / "evidence"
    urls = sample(read(folder / "bdtns.jsonl.gz"))
    receipts = list(check(urls, cache, fetch))
    if len(receipts) != len(urls):
        raise ValueError("Missing BDTNS image sample checks. Keep the dated evidence or resume with --fetch.")
    save_json(folder / "bdtns_links.json", {"receipts":receipts})
    print(Counter((r["status"], r.get("mime")) for r in receipts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    run(args.cache, args.fetch)
