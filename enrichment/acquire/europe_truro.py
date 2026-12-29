"""Truro 1 in the Kassiteros Project concordance, with the original Walker reference."""
import argparse
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from ..common import ROOT, read, sha, write
from .europe_molina import check

SOURCE = "europe_truro"
URL = "https://kassiteros.org/research/cuneiform-in-cornwall/"
WORKBOOK = ("https://kassiteros.org/wp-content/plugins/kassiteros-research-cuneiform-cornwall/"
            "assets/downloads/truro-cuneiform-concordance-v0.4.xlsx")
DIGEST = "a003f808d1ccbb3fb4d032f957763f4003c9a8743e04395846d12e1e9bc39f55"
WALKER = "https://www.jstor.org/stable/41637739"


def verify(path):
    if sha(path) != DIGEST:
        raise ValueError("Check Truro workbook version")
    with ZipFile(path) as book:
        strings = ["".join(node.itertext())
                   for node in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))]
        rows = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml")).findall(".//{*}row")
        if len(rows) != 20:
            raise ValueError("Check Truro sheet extent")
        cells = {c.get("r"): strings[int(c.findtext("{*}v"))] if c.get("t") == "s" else c.findtext("{*}v")
                 for c in rows[1].findall("{*}c")}
        if ([cells[key] for key in ("A2", "B2", "C2", "D2", "R2")] !=
                ["Truro 01", "1", "P100286", "CMAG 1923.32.00", "pp. 122–123; Pls XVII–XVIII"]
                or not all(token in cells["V2"] for token in ("de Pass", "1919–1923", "Harding Smith", "1 Nov 1922"))):
            raise ValueError("Check Truro 1 in the concordance")


def record():
    return dict(
        source=SOURCE, source_id="P100286", status="confirmed", url=URL,
        basis="Kassiteros workbook Truro 01, exact P number, inventory and Walker reference",
        identifiers=[dict(scheme="truro", value="01", url=WORKBOOK)],
        object=dict(acquisition="Gift of Alfred Aaron de Pass, 1919–1923, according to Walker’s collection history"),
        publications=[dict(
            key="cdli:7660", authors="C. B. F. Walker", year="1973", designation="AfO 24",
            title="Cuneiform Tablets in the County Museum and Art Gallery, Truro, Cornwall",
            type="catalogue", reference="pp. 122–123, no. 1, pls XVII–XVIII", url=WALKER,
        )],
        details=dict(
            retrieved="2026-12-27", source_credit="Ben Sumpter, The Kassiteros Project",
            rights="Kassiteros draft. See the project page for its licence statement and third-party rights.",
            workbook=WORKBOOK, workbook_sha256=DIGEST, workbook_locator="v0.4, first sheet, row 2",
            historical_collection="W. Harding Smith", collection_sale="Sotheby’s, 1 November 1922",
            collector_history_source="How the tablets reached Truro",
            archaeological_context="Field register for the Gu-edina district of Lagash. Excavated findspot unspecified.",
            coverage="The project reports 19 records, of which 17 are Walker’s numbered tablets.",
        ),
        issues=[dict(kind="acquisition_review", detail=(
            "The agreement on former ownership and the gift does not establish a purchase by de Pass at auction. "
            "The date range applies to the group of seventeen gifts."))],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache:
        verify(args.verify_cache / "truro.xlsx")
    row, = (r for r in read(args.cdli) if r["id"] == 100286)
    check(row, 518, "CMAG 1923.32.00", {7660: "pl. 17 Truro 01"})
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", [record()]), SOURCE)


if __name__ == "__main__":
    main()
