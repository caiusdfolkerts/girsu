"""Reacquire open scan inputs for checking plate and page transcriptions."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from literature_access import PublicAccess
from literature_articles import JRAS
from literature_review import CT, SCANS, ct_url


SUFFIX = {"ocr": "_djvu.xml", "pdf": ".pdf", "jp2": "_jp2.zip", "sequence": "_scandata.xml"}


def verify(data, file):
    if len(data) != int(file["size"]):
        raise ValueError(f"Truncated file: {file['name']}")
    if file.get("sha1") and hashlib.sha1(data).hexdigest() != file["sha1"]:
        raise ValueError(f"Checksum mismatch: {file['name']}")


def acquire_leaf(cache, number, leaf):
    """Request a specified, checksummed JP2 leaf, never the surrounding zip."""
    cache.mkdir(parents=True, exist_ok=True)
    with Path(__file__).with_name("literature_checksums.tsv").open(encoding="utf-8") as file:
        rows = [r for r in csv.DictReader(file, delimiter="\t")
                if int(r["publication_id"]) == number and r["scan_url"].endswith(f"_{leaf:04d}.jp2")]
    if len(rows) != 1:
        raise ValueError(f"Expected one checked JP2 leaf {leaf} for publication {number}")
    url = rows[0]["scan_url"]
    names = [JRAS[number][0]] if number in JRAS else [name for name, _ in SCANS[number]]
    name = next(n for n in names if url.startswith(f"https://archive.org/download/{n}/"))
    prefix = name.rsplit(".", 1)[-1] if number in JRAS else name
    filename = f"{prefix}_{leaf:04d}.jp2"
    archive = f"{prefix}_jp2.zip"
    if url != f"https://archive.org/download/{name}/{archive}/{prefix}_jp2/{filename}":
        raise ValueError(f"Unexpected JP2 path for publication {number}")
    path = cache / filename
    if path.exists():
        data = path.read_bytes()
    else:
        client = PublicAccess(6)
        metadata = cache / f"archive.org.{name}"
        if not metadata.exists():
            raw = client.get(f"https://archive.org/metadata/{name}").content
            if json.loads(raw).get("metadata", {}).get("identifier") != name:
                raise ValueError(f"Unexpected metadata for {name}")
            metadata.write_bytes(raw)
        item = json.loads(metadata.read_bytes())
        file = next(f for f in item["files"] if f["name"] == archive)
        if (item["metadata"].get("identifier") != name or
                str(item["metadata"].get("access-restricted-item", "")).lower() in ("true", "1") or
                str(file.get("private", "")).lower() in ("true", "1")):
            raise SystemExit(f"Restricted or unrecognized file: {archive}")
        data = client.get(url, timeout=100).content
    if hashlib.sha256(data).hexdigest() != rows[0]["sha256"]:
        raise ValueError(f"Changed JP2 leaf: {filename}")
    if not path.exists():
        path.write_bytes(data)
    print(filename, len(data), rows[0]["sha256"], flush=True)


def acquire(cache, numbers, formats=("pdf",), part=None):
    cache.mkdir(parents=True, exist_ok=True)
    pending = {}
    client = PublicAccess(5)
    for number in numbers:
        if number in CT:
            if tuple(formats) != ("pdf",) or (part and part != CT[number][1]):
                raise ValueError("The indicated Cuneiform Texts part is available only as a PDF")
            path = cache / (CT[number][0] + ".pdf")
            if not path.exists():
                data = client.get(ct_url(number), timeout=100).content
                if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
                    raise ValueError(f"Unrecognized or incomplete PDF: {number}")
                tmp = path.with_suffix(".pdf.tmp")
                tmp.write_bytes(data)
                tmp.replace(path)
                print(path.name, len(data), hashlib.sha256(data).hexdigest(), flush=True)
            continue
        for name, volume in SCANS[number]:
            if part is not None and volume != part:
                continue
            for fmt in formats:
                path = cache / (name + SUFFIX[fmt])
                if not path.exists():
                    pending.setdefault(name, []).append(path)
    if not pending:
        return
    for name, paths in pending.items():
        metadata = cache / f"archive.org.{name}"
        if metadata.exists():
            item = json.loads(metadata.read_bytes())
        else:
            raw = client.get(f"https://archive.org/metadata/{name}").content
            item = json.loads(raw)
            if item.get("metadata", {}).get("identifier") != name:
                raise ValueError(f"Unexpected metadata for {name}")
            metadata.write_bytes(raw)
        if str(item["metadata"].get("access-restricted-item", "")).lower() in ("true", "1"):
            raise SystemExit(f"Restricted item: {name}")
        for path in paths:
            file = next(f for f in item["files"] if f["name"] == path.name)
            if str(file.get("private", "")).lower() in ("true", "1"):
                raise SystemExit(f"Restricted file: {path.name}")
            data = client.get(f"https://archive.org/download/{name}/{path.name}", timeout=100).content
            verify(data, file)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
            print(path.name, len(data), hashlib.sha256(data).hexdigest(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--publication", type=int, nargs="+", choices=SCANS.keys() | CT.keys() | JRAS.keys(), required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--format", nargs="+", choices=SUFFIX)
    mode.add_argument("--leaf", type=int, help="one checked JP2 file number from literature_checksums.tsv")
    parser.add_argument("--part", help="limit inspection to one named part, for example II/1")
    args = parser.parse_args()
    if args.leaf is not None:
        if len(args.publication) != 1 or args.part or args.publication[0] in CT:
            parser.error("--leaf needs one Internet Archive publication and no --part")
        acquire_leaf(args.cache, args.publication[0], args.leaf)
    else:
        if set(args.publication) & JRAS.keys():
            parser.error("Use --leaf with JRAS volumes")
        acquire(args.cache, args.publication, args.format or ["pdf"], args.part)
