"""Scheil's 1897 report on a Girsu tablet now catalogued in Munich."""
import argparse
from pathlib import Path

from ..common import ROOT, read, sha, write
from .europe_checks import matches

SOURCE = "europe_scheil"
SCAN = "https://archive.org/details/zeitschriftfuras1218deut"
PDF = "https://archive.org/download/zeitschriftfuras1218deut/zeitschriftfuras1218deut.pdf"
DIGEST = "9df4ff8cf2f35bffdce53eb0940cc0aff48ed3a5a47b196e7a12704543013927"


def record():
    url = f"{PDF}#page=271"
    return dict(
        source=SOURCE, source_id="P332631", url=url, status="confirmed",
        basis="CDLI ZA 12, 261 no. 5 and ZA 91, 211. The animal entry, receipt and year formula agree in sequence.",
        publications=[dict(
            key="cdli:49494", title="Assimilation de trois nouveaux signes archaïques",
            designation="ZA 12", year="1897", authors="V. Scheil", type="discussion",
            reference="p. 261 no. 5 and pp. 263–264", url=url,
        )],
        resources=[dict(
            kind="edition_scan", url=url, printed_page=261, locator="no. 5",
            credit="V. Scheil, ZA 12 (1897). Getty Research Institute scan via the Internet Archive.",
            rights="Historical edition. See the repository for scan rights.", rights_url=SCAN,
        )],
        details=dict(
            retrieved="2026-12-27", scan_sha256=DIGEST, print_format="typeset cuneiform",
            printed_cuneiform_lines=7, historical_report=dict(
                copy_location="Mosul", location_at_publication="unknown", origin="Telloh",
                period_as_printed="2me Dynastie d’Ur",
            ),
            discussion_url=f"{PDF}#page=273",
            discussion="Scheil compares the disputed sign in nos. 3 and 5 in his discussion of livestock.",
            check="The first line uses x for the disputed sign. A short indented line intervenes between the receipt and place name.",
        ),
        issues=[dict(kind="lineation_review", detail=(
            "Scheil prints seven lines, including a short indented fifth line. "
            "The CDLI text has five obverse lines and one reverse line, followed by a separate seal transcription."
        ))],
    )


def check(row):
    keys = {(p["publication_id"], p.get("exact_reference"), p["publication_type"])
            for p in row["publications"]
            if p["entity_id"] == row["id"] and p["publication"]["id"] == p["publication_id"]}
    anchors = ("1(gesz2) ad7 udu", "szu ba-ab-ti", "sza3 ki-tusz", "mu {d}amar-", "@seal 1")
    if (row["id"] != 332631 or row["museum_no"] != "ÄS 1305"
            or {c["collection_id"] for c in row["collections"]} != {970}
            or not {(49494, "261 5", "history"), (56920, "211", "primary")} <= keys
            or not matches(row, *anchors)):
        raise ValueError("Check Munich and Scheil concordance for P332631")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache and sha(args.verify_cache / "za12full.pdf") != DIGEST:
        raise ValueError("Check Getty scan version")
    row, = (r for r in read(args.cdli) if r["id"] == 332631)
    check(row)
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", [record()]), SOURCE)


if __name__ == "__main__":
    main()
