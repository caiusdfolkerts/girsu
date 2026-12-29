"""CSV line references and PDF table concordances with checked critical locators."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

from ..common import ROOT, compact, read, write
from .zenodo import file_bytes, file_entry, get_metadata, manifest_entry

HERE = Path(__file__).parent
PRICES = "17896021"
FAMILY = "24507860"


def checked(cache, zid, ext, download):
    record = get_metadata(cache, zid, download)
    body = file_bytes(cache, record, download, ext)
    info = file_entry(record, ext)
    meta = manifest_entry(record)
    meta.update(file=info["key"], file_url=info["links"]["content"],
                repository_checksum=info["checksum"], sha256=hashlib.sha256(body).hexdigest())
    return meta, body


def publication(meta, **fields):
    return compact(dict(key="doi:" + meta["doi"], doi=meta["doi"], authors=meta["authors"],
                        title=meta["title"], year=meta["date"][:4], url=meta["url"], **fields))


def prices(meta, body, ids):
    # A finite, reviewed concordance, not general resolution from similar titles.
    # Includes two secondary publication designations (Comptabilité and TCTI).
    with (HERE / "rauchhaus_17896021.tsv").open(encoding="utf-8") as f:
        keys = {row["designation"]: row["source_id"] for row in csv.DictReader(f, delimiter="\t")}
    table = csv.DictReader(io.StringIO(body.decode("cp1252"), newline=""), delimiter=";")
    grouped = defaultdict(list)
    for n, row in enumerate(table, 2):
        text = " ".join(row["Reference"].replace(" ,", ", ").split())
        label = re.split(r" (?:[or]\. |iii\?? \d)", text, maxsplit=1)[0]
        if label not in keys:
            if row["Provenance"] == "?irsu":
                raise ValueError(f"Unmatched Rauchhaus reference {text}")
            continue
        pid = keys[label]
        if pid not in ids:
            continue
        grouped[pid].append(publication(meta, type="study_data", csv_row=n, designation=label,
            reference=row["Reference"], line=text[len(label):].strip(),
            study_date=row["Date"], study_provenance=row["Provenance"]))
    for pid, pubs in grouped.items():
        yield dict(source="zenodo_studies", source_id=pid, url=meta["url"], status="asserted",
                   basis="Reviewed unique work and text designation in Reference",
                   publications=pubs, details=dict(deposit=PRICES),
                   resources=[dict(kind="study_data", format="CSV", url=meta["file_url"],
                                   credit="Felix Rauchhaus", rights="CC BY-NC 4.0")])


def concordance(pages):
    """Table 4 uses a separate BDTNS and P-number column. Dashes are not links."""
    for page in range(19, 23):
        if not pages[page-1].strip().endswith(str(page)):
            raise ValueError(f"Unexpected pagination, check p. {page}")
        for line in pages[page-1].splitlines():
            match = re.fullmatch(r"(.+?) (\d{6}) (P\d{6})", " ".join(line.split()))
            if match:
                label, bd, pid = match.groups()
                if pid == "P500114":  # wraps across three lines
                    label = "Organisation administrative, Diss., T. 6, Talon-Vanderroost 1, 202-210"
                yield pid, bd, label, page


def family(meta, body, ids):
    if meta["sha256"] != "d1838f4f0acb94847836d262f538f1847b2c720fc667e7a6594597711012d932":
        raise ValueError("Check manual locators against the new PDF")
    pages = subprocess.run(["pdftotext", "-layout", "-", "-"], input=body,
                           capture_output=True, check=True).stdout.decode().split("\f")
    locators = defaultdict(list)
    with (HERE / "pottorf_24507860.tsv").open(encoding="utf-8") as f:
        for record in csv.DictReader(f, delimiter="\t"):
            locators[record["source_id"]].append(record)
    matched = set()
    for pid, bd, label, p in concordance(pages):
        if pid not in ids:
            continue
        if pid in matched:
            raise ValueError(f"Multiple concordance entries for {pid}")
        matched.add(pid)
        status = "asserted"
        issues = []
        if bd in ids[pid]:
            status = "confirmed"
        elif ids[pid]:
            issues.append(dict(kind="study_bdtns_conflict", study=[bd], cdli=sorted(ids[pid])))
            status = "candidate"
        citations = [publication(meta, type="concordance", designation=label, page=p, table=4,
                                  reference=f"p. {p}, table 4", bdtns=bd)]
        for row in locators[pid]:
            section = row["section"]
            table = int(section) if section.isdecimal() else None
            note = int(section[2:]) if section.startswith("n.") else None
            page = int(row["page"])
            # p. 6 explicitly lists attestations *omitted* from the tables.
            role = "discussed_as_uncertain" if section == "context" else "study"
            citations.append(publication(meta, type=role, page=page, table=table, note=note,
                designation=label, line=row["lines"], reference=f"p. {page}" +
                (f", table {table}" if table else f", n. {note}" if note else "")))
        for page in range(2, 6):
            if re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", " ".join(pages[page-1].split())):
                citations.append(publication(meta, type="discussion", designation=label, page=page,
                                              reference=f"p. {page}"))
        resources = [dict(kind="study", format="PDF", page=page,
                          url=meta["file_url"] + f"#page={page}",
                          credit="Andrew Pottorf", rights="CC BY 4.0")
                     for page in sorted({c["page"] for c in citations})]
        yield compact(dict(source="zenodo_studies", source_id=pid, url=meta["url"], status=status,
                    basis="Explicit P number and BDTNS pair in table 4",
                    identifiers=[dict(scheme="bdtns", value=bd)], publications=citations, issues=issues,
                    resources=resources, details=dict(deposit=FAMILY, concordance_page=p)))
    if missing := (locators.keys() & ids.keys()) - matched:
        raise ValueError(f"Missing PDF concordance for {sorted(missing)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    output = ROOT / "evidence"
    ids = {x["source_id"]: {i["value"] for i in x["identifiers"]
            if i["scheme"] == "bdtns" and i.get("status") != "candidate"}
           for x in read(output / "cdli.jsonl.gz")}
    records, manifest = [], {}
    for zid, ext, extract in ((PRICES, "csv", prices), (FAMILY, "pdf", family)):
        meta, body = checked(args.cache, zid, ext, args.fetch)
        rows = list(extract(meta, body, ids))
        meta.update(objects=len(rows), citations=sum(len(x["publications"]) for x in rows))
        manifest[zid] = meta
        records.extend(rows)
        print(zid, meta["objects"], meta["citations"], "citations")
    (output / "zenodo_studies.json").write_text(json.dumps(manifest, indent=2, sort_keys=True,
        ensure_ascii=False) + "\n")
    write(output / "zenodo_studies.jsonl.gz", records)


if __name__ == "__main__":
    main()
