"""Public publication metadata. See literature.md for query and review procedure."""
import argparse
import collections
import gzip
import hashlib
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

import requests

if __package__:
    from .literature_access import PublicAccess
else:
    from literature_access import PublicAccess

ENDPOINT = {
    "crossref": "https://api.crossref.org/works",
    "bnf": "https://catalogue.bnf.fr/api/SRU",
    "dnb": "https://services.dnb.de/sru/dnb",
    "archive": "https://archive.org/advancedsearch.php",
}
INTERVAL = {"bnf": 6, "crossref": 2, "dnb": 3, "archive": 4}


def artifacts(path):
    """Prefer current records with the archival fallback, or one supplied JSONL."""
    if path.is_dir():
        if __package__:
            from .cdli_inputs import snapshots
        else:
            sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
            from enrichment.acquire.cdli_inputs import snapshots
        for _, archived, current in snapshots(path):
            yield current or archived
    else:
        with gzip.open(path) as src:
            yield from map(json.loads, src)


def publications(path):
    counts = collections.Counter()
    records = {}
    for artifact in artifacts(path):
        for ref in artifact["publications"]:
            number = ref["publication_id"]
            pub = ref["publication"]
            # Single-artifact responses can add authors, editors, journal and
            # entry_type to the shorter payload returned by the search API.
            previous = records.setdefault(number, {})
            if number != pub["id"] or any(previous[k] != pub[k] for k in previous.keys() & pub.keys()):
                raise ValueError(f"Inconsistent publication {number}")
            previous.update(pub)
            counts[number] += 1
    return [(number, count, records[number]) for number, count in counts.most_common()]


def folded(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def query(pub, source):
    title = pub.get("title") or pub.get("book_title", "")
    if not title or len(title) < 6:
        return None
    title = unicodedata.normalize("NFC", title)
    year = pub.get("year", "")[:4]
    book = pub.get("entry_type_id") in (2, 6, 8)
    if source == "crossref":
        if year.isdigit() and int(year) < 1900:
            return None
        return {"query.bibliographic": " ".join(
            [title, pub.get("volume", ""), pub.get("pages", ""), year]
        ).strip(), "rows": 6, "select": (
            "DOI,title,author,container-title,volume,issue,page,published,ISBN,ISSN,type,"
            "publisher,URL,license"
        )}
    if source == "archive":
        if not book or not year.isdigit() or int(year) > 1930:
            return None
        phrase = re.split(r"[:.;]", title)[0].replace('"', "")
        return {"q": 'title:("' + phrase + '") AND mediatype:texts', "output": "json",
                "rows": 50, "fl[]": ["identifier", "title", "date", "volume", "creator",
                                        "publisher", "rights", "contributor", "access-restricted-item"]}
    if not book:
        return None
    phrase = re.split(r"[:.;]", title)[0].replace('"', "")
    if not phrase:
        return None
    if source == "bnf":
        return {"version": "1.2", "operation": "searchRetrieve",
                "query": f'bib.title all "{phrase}"', "maximumRecords": 30}
    if source == "dnb":
        return {"version": "1.1", "operation": "searchRetrieve",
                "query": f'tit="{phrase}"', "maximumRecords": 20,
                "recordSchema": "MARC21-xml"}
    raise ValueError(source)


def acquire(pubs, source, cache, limit):
    cache.mkdir(parents=True, exist_ok=True)
    endpoint = ENDPOINT[source]
    session = PublicAccess(INTERVAL[source])
    errors = 0
    fetched = 0
    for number, count, pub in pubs:
        params = query(pub, source)
        if params is None:
            continue
        path = cache / f"{source}-{number}.json.gz"
        if path.exists():
            continue
        if limit and fetched >= limit:
            break
        try:
            response = session.get(endpoint, params=params, timeout=40)
            if source in ("bnf", "dnb"):
                if b"searchRetrieveResponse" not in response.content:
                    raise ValueError("Invalid SRU response")
            else:
                response.json()
            data = {"url": response.url, "sha256": hashlib.sha256(response.content).hexdigest(),
                    "date": response.headers.get("Date"), "body": response.text}
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False).encode(), mtime=0))
            tmp.replace(path)
            errors = 0
            fetched += 1
            print(source, number, count, len(response.content), flush=True)
        except (requests.RequestException, ValueError) as err:
            print(source, number, str(err), flush=True)
            errors += 1
            if errors >= 3:
                raise
            time.sleep(20 * errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--source", choices=ENDPOINT, required=True)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    acquire(publications(args.cdli), args.source, args.cache, args.limit)


if __name__ == "__main__":
    main()
