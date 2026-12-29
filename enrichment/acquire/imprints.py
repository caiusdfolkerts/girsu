"""Recover separate publication places and publishers from library MARC fields."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
from pathlib import Path
import time
from xml.etree import ElementTree

from ..common import ROOT, compact, read, write
from .bibliography_collect import BASE, MARC, api_get, api_session, bnf, marc, parameters


FILE = ROOT / "inputs/imprints.jsonl.gz"


def parse(registry, body, date):
    """Preserve subfield order. 264/214 indicators distinguish printing and publication."""
    root = ElementTree.fromstring(body)
    for problem in root.findall(".//{*}diagnostic"):
        raise ValueError(" ".join(problem.itertext()))
    if registry == "k10plus":
        decode, records, tags, codes = marc, ".//" + MARC + "record", ("260", "264"), "abc"
    elif registry == "bnf":
        decode, records, tags, codes = bnf, ".//{*}recordData/{*}record", ("210", "214"), "acd"
    else:
        raise ValueError(registry)
    checksum = hashlib.sha256(body).hexdigest()
    for item in root.findall(records):
        if registry == "k10plus":
            # Use the same MARC non-sorting markers convention as the
            # independently collected checksum-bound library record.
            for subfield in item.iter(MARC + "subfield"):
                if subfield.text:
                    subfield.text = subfield.text.translate({0x98: None, 0x9c: None})
        row = decode(item)
        fields = []
        for f in item.findall("{*}datafield"):
            tag = f.attrib["tag"]
            if tag in tags:
                ind = f.get("ind2", " ").strip()
                parts = [[s.get("code"), " ".join(s.text.split())] for s in f
                         if s.text and s.get("code") in codes]
                if parts:
                    fields.append(compact(dict(tag=tag, indicator=ind, parts=parts)))
        yield dict(ref=registry + ":" + row["id"], fetched=date, sha256=checksum,
                   imprint=row.get("publisher", []), fields=fields)


def publication(record):
    """Do not carry over a distribution, copyright or manufacture statement."""
    places, firms = [], []
    for field in record["fields"]:
        if field["tag"] in ("264", "214") and field.get("indicator") != "1":
            continue
        publisher = "c" if field["tag"] in ("210", "214") else "b"
        for code, text in field["parts"]:
            if code == "a" and text not in places:
                places.append(text)
            if code == publisher and text not in firms:
                firms.append(text)
    return compact(dict(address=places, publisher=firms))


def acquire(cache, registry, ids, fetch):
    session = None
    cache.mkdir(parents=True, exist_ok=True)
    for start in range(0, len(ids), 20):
        batch = ids[start:start + 20]
        token = hashlib.sha256(" ".join(batch).encode()).hexdigest()[:20]
        target = cache / f"{registry}-{token}.xml.gz"
        if target.exists():
            body = gzip.decompress(target.read_bytes())
        else:
            if not fetch:
                raise FileNotFoundError(f"{target} is absent. Use --fetch to acquire it.")
            if session is None:
                session, interval = api_session(BASE[registry])
            query = [f'pica.ppn="{i}"' if registry == "k10plus" else
                     f'bib.persistentid any "ark:/12148/{i}"' for i in batch]
            time.sleep(max(6 if registry == "bnf" else 4, interval))
            response = api_get(session, BASE[registry], parameters(registry, query))
            response.raise_for_status()
            body = response.content
            # Validate the XML and diagnostics before committing a cache entry.
            list(parse(registry, body, None))
            tmp = target.with_suffix(".part")
            tmp.write_bytes(gzip.compress(body, mtime=0))
            tmp.replace(target)
        fetched = datetime.fromtimestamp(target.stat().st_mtime, timezone.utc).date().isoformat()
        found = set()
        for row in parse(registry, body, fetched):
            identifier = row["ref"].partition(":")[2]
            if identifier in batch:
                found.add(identifier)
                yield row
        print(registry, start + len(batch), "of", len(ids), "missing", sorted(set(batch) - found), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="request uncached batches through SRU")
    parser.add_argument("--works", type=Path, default=ROOT / "evidence/bibliography.jsonl.gz")
    parser.add_argument("--output", type=Path, default=FILE)
    args = parser.parse_args()
    wanted = {r["ref"]: r["publisher"] for w in read(args.works) for r in w["details"]["records"]
              if r["registry"] in ("bnf", "k10plus") and r.get("publisher")}
    kept = {r["ref"]: r for r in read(args.output)
            if wanted.get(r["ref"]) == r["imprint"]} if args.output.exists() else {}
    for registry in ("k10plus", "bnf"):
        ids = sorted(ref.split(":", 1)[1] for ref in wanted.keys() - kept.keys()
                     if ref.startswith(registry + ":"))
        for row in acquire(args.cache, registry, ids, args.fetch):
            if row["imprint"] == wanted[row["ref"]]:
                kept[row["ref"]] = row
    if missing := sorted(wanted.keys() - kept.keys()):
        raise SystemExit(f"Review missing or changed records before replacing imprints: {missing}")
    print(write(args.output, (kept[k] for k in sorted(kept))), "library records")


if __name__ == "__main__":
    main()
