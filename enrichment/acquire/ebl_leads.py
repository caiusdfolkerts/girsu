"""Look up additional eBL keys printed in acquired BDTNS catalogue rows.

Only a search hint is written. In particular, BM numbers with a second
lettered component may have a separate eBL entry with its own CDLI number.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import zlib

from . import bdtns, ebl
from .checkpoint import save


def extra(db, ids, known, public, *, batch=100):
    # Read small batches in key order. No cursor (hence no read lock)
    # is held while parsing the HTML or while the network reader commits.
    last = ""
    while True:
        pages = db.execute("SELECT bid,body FROM pages WHERE bid>? ORDER BY bid LIMIT ?",
                           (last, batch)).fetchall()
        if not pages:
            return
        for bid, body in pages:
            last = bid
            raw = zlib.decompress(body)
            if b"ebl.lmu.de/library/" not in raw:
                continue
            try:
                row = bdtns.parse(bid, raw)
            except ValueError as exc:
                print("BDTNS lead needs review", bid, exc)
                continue
            pids = ids.intersection(row["details"].get("linked_p_ids", ()))
            for item in row["identifiers"]:
                key = item["value"]
                if item["scheme"] == "ebl" and key in public and key not in known:
                    for pid in sorted(pids):
                        yield pid, key, bid


def collect(cache, catalogue):
    links, records = ebl.inputs(catalogue)
    public = set(ebl.loads((cache / "ebl/all").read_bytes()))
    ebl.add_candidates(links, records, public)
    url = (cache / "bdtns/bdtns.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(url, uri=True, timeout=30)) as db:
        leads = sorted(set(extra(db, set(records), links, public)))
    data = "".join(f"{pid}\t{key}\t{bid}\n" for pid, key, bid in leads)
    save(cache / "ebl/priority-bdtns.tsv", data.encode())
    print(len(leads), "BDTNS leads for", len({k for _, k, _ in leads}), "additional eBL keys")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="parent of bdtns and ebl caches")
    parser.add_argument("--cdli", type=Path, required=True)
    args = parser.parse_args()
    collect(args.cache, args.cdli)
