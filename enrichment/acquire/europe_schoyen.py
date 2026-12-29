"""Cross-check Schøyen MS 1726 against the collection's published bibliography."""
import argparse
from pathlib import Path

from ..common import ROOT, read, sha, write
from .europe_molina import check

SOURCE = "europe_schoyen"
BIB = "https://www.schoyencollection.com/120-about-schoyen-collection?start=8"
SERIES = "https://www.schoyencollection.com/bibiolgraphy-images-pictorial-reference/schoyen-collection-series"
DIGESTS = {
    "schoyen": "675dc7ab1dfac7ac685cb50cc9a26075c3a8c8450bb50f1cdcfeebe8ed3670a8",
    "schoyen2": "e3483f219d56267ac8c0b82773712de5247a5b00d2e62a5b339cfe854d27c4b7",
}


def record():
    return dict(
        source=SOURCE, source_id="P114422", status="confirmed", url=BIB,
        basis="The collection bibliography gives Sollberger 1978, tablet 202. CDLI matches that item and MS 1726.",
        identifiers=[dict(scheme="schoyen_ms", value="1726", url=BIB, basis="CDLI inventory and BDTNS")],
        publications=[dict(
            key="cdli:21545", type="edition", authors="E. Sollberger", year="1978",
            title="The Pinches Manuscript", designation="MVN 5", reference="no. 202", url=BIB,
        ), dict(
            key="cdli:83446", type="edition", authors="Jacob L. Dahl", year="2020",
            title="Ur III Texts in the Schøyen Collection", designation="CUSAS 39",
            reference="no. 80", url=SERIES, series="Manuscripts in the Schøyen Collection 31",
            locator_source="CDLI and BDTNS",
        )],
        details=dict(
            retrieved="2026-12-27", source_credit="The Schøyen Collection",
            rights="Collection bibliography. Link only.", source_sha256=DIGESTS["schoyen"],
            series_sha256=DIGESTS["schoyen2"],
            locator="Sollberger, The Pinches Manuscript, tablet no. 202",
            scope="The bibliography identifies the item by edition number. The series list identifies the later volume.",
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--bdtns", type=Path, default=ROOT / "evidence/bdtns.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache:
        for name, digest in DIGESTS.items():
            if sha(args.verify_cache / name) != digest:
                raise ValueError(f"Check Schøyen bibliography {name}")
    row, = (r for r in read(args.cdli) if r["id"] == 114422)
    check(row, 186, "MS 1726", {21545: "202", 83446: "80"})
    bdtns, = (r for r in read(args.bdtns) if r["source_id"] == "P114422")
    refs = {(p["abbreviation"], p["reference"]) for p in bdtns["publications"]}
    if (not bdtns["object"]["museum_no"].startswith("MS 1726 ")
            or not {("MVN 05", "202"), ("CUSAS 39", "080")} <= refs):
        raise ValueError("Check BDTNS concordance for MS 1726")
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", [record()]), SOURCE)


if __name__ == "__main__":
    main()
