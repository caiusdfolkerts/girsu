"""Read the 2014 British Museum linked data dump without unpacking 48 GB on disk."""
from pathlib import Path
import gzip
import hashlib
import json
import re
import time
import zlib

import requests

URL = ("https://huggingface.co/datasets/dejp3/british-museum-rdf-2014/resolve/"
       "b9f92fad316a64562b7952a6ee5b917c3a906b01/bm_eval.tar.gz")
SHA = "0d23e292c7c97993433db43ad342fc78de5c48a2473a4d34c9f3076bbb983e9f"
OBJECT = "http://collection.britishmuseum.org/id/object/"
PREFIX = b"<" + OBJECT.encode() + b"W"


def chunks():
    """Resume a dropped transfer while keeping the deflate and digest state."""
    h, decoder, pos = hashlib.sha256(), zlib.decompressobj(31), 0
    for attempt in range(6):
        try:
            with requests.get(URL, headers={"Range": f"bytes={pos}-"},
                              stream=True, timeout=100) as response:
                response.raise_for_status()
                if response.status_code == 206:
                    if not response.headers["Content-Range"].startswith(f"bytes {pos}-"):
                        raise ValueError("Unexpected byte range")
                elif pos:
                    raise ValueError("Server does not support resuming")
                for data in response.iter_content(256 * 1024):
                    pos += len(data)
                    h.update(data)
                    yield decoder.decompress(data)
            if decoder.eof:
                break
        except requests.RequestException as e:
            if e.response is not None and 400 <= e.response.status_code < 500:
                raise
        time.sleep(5 * 2**attempt)
    if not decoder.eof or h.hexdigest() != SHA:
        raise ValueError("British Museum RDF archive failed checksum")


def lines(blocks):
    # This pinned tar has a single eval_full.nq member. Skip the PAX and tar
    # headers, frame complete lines even when an IRI crosses a block boundary.
    remaining, tail = 1536, b""
    for block in blocks:
        if remaining:
            block, remaining = block[remaining:], max(0, remaining-len(block))
        block, _, tail = (tail + block).rpartition(b"\n")
        if PREFIX in block:
            for line in block.split(b"\n"):
                if line.startswith(PREFIX):
                    yield line + b"\n"


def relevant(line):
    return any(s in line for s in (
        b"#label>", b"PX_display_wrap>", b"PX_condition>", b"PX_physical_description>",
        b"P23_transferred_title_from>", b"P7_took_place_at>",
        b"/id/bibliography/", b"PX_inscription_script>",
    )) or (b"/acquisition/" in line and b"P2_has_type>" in line)


def acquire(cache):
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    file = cache / f"{SHA}.nq.gz"
    if not file.exists():
        tmp = file.with_suffix(".part")
        with gzip.open(tmp, "wb", compresslevel=3) as out:
            for line in lines(chunks()):
                if relevant(line):
                    out.write(line)
        tmp.replace(file)
    return file


def values(path, wanted):
    """Retain object-level display fields and independent identifier nodes."""
    tables = {}
    with gzip.open(path) as f:
        for line in f:
            if not line.startswith(PREFIX):
                continue
            subject, pred, tail = line[len(PREFIX)-1:].split(b"> ", 2)
            key, _, attr = subject.partition(b"/")
            if key not in wanted:
                continue
            pred = pred.rsplit(b"/", 1)[-1].split(b"#")[-1]
            literal = tail.rpartition(b" <http:")[0].decode("utf-8")
            if pred == b"label" and attr in (b"bigno", b"regno", b"prn", b"codexid", b"otherid"):
                col = attr.decode()
            elif pred == b"PX_display_wrap" and not attr:
                label, _, value = json.loads(literal, strict=False).partition(" ::")
                if not value:
                    continue
                fact, _, qualifier = value.partition(" ::")
                v = fact.strip() + (" :: " + qualifier.strip() if qualifier.strip() else "")
                if v:
                    tables.setdefault(key, {}).setdefault(label, set()).add(v)
                continue
            elif not attr and pred in (b"PX_condition", b"PX_physical_description"):
                col = pred.decode()
            elif (pred in (b"P23_transferred_title_from", b"P7_took_place_at", b"PX_inscription_script")
                  or (pred == b"P2_has_type" and attr.startswith(b"acquisition/"))
                  or (not attr and pred == b"P70i_is_documented_in" and "/id/bibliography/" in literal)):
                col = pred.decode()
            else:
                continue
            value = literal[1:-1] if literal.startswith("<") else json.loads(literal, strict=False)
            if value:
                tables.setdefault(key, {}).setdefault(col, set()).add(value)
    return {key.decode(): {k: sorted(v) for k,v in table.items()} for key,table in tables.items()}


def identifiers(path):
    rx = re.compile(rb"^<http://collection\.britishmuseum\.org/id/object/(W\w+)/(bigno|regno)> "
                    rb'<http://www\.w3\.org/2000/01/rdf-schema#label> "([^"]+)" ')
    with gzip.open(path) as f:
        for line in f:
            if b"#label>" in line and (m := rx.match(line)):
                yield tuple(value.decode() for value in m.groups())
