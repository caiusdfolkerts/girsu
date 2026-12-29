"""Two Fitzwilliam accounts in Palmiro Notizia's study of Girsu messenger texts."""
import argparse
from pathlib import Path

from ..common import ROOT, p_number, read, write
from .europe_checks import matches
from .europe_molina import check

SOURCE = "europe_fitzwilliam"
URL = ("https://www.academia.edu/432544/I_testi_dei_messaggeri_da_%C4%9Cirsu_Laga%C5%A1_"
       "della_Terza_Dinastia_di_Ur")
ITEMS = {
    127949: ("FM 56", "p. 145 FM 56", "ki-masz{ki}-ta du-ni", "ba-ba-a szesz lukur"),
    127951: ("FM 57", "p. 147 FM 57", "elam 2(disz) szu ba-ti", "an-sza-an{ki}-ta gen-na"),
}


def record(pid):
    inventory = ITEMS[pid][0]
    details = dict(retrieved="2026-12-27", source_credit="Palmiro Notizia",
                   rights="Author’s copy. Text and illustrations remain with the rights holders.",
                   citation_as_printed=f"Szlechter, RA 59, {inventory}", cited_publication="cdli:35156")
    row = dict(source=SOURCE, source_id=p_number(pid), url=URL, status="confirmed", details=details,
               basis="Fitzwilliam number and RA 59 citation checked against the CDLI reference and text")
    if pid == 127949:
        locator = "p. 312, FM 56 and the table under Prodotti ittici"
        details.update(date_as_printed="-/iii/-", discussion="Six-day allocation for Baba'a, also attested in SAT 1, 151.")
    else:
        locator = "Table 4 and p. 312, FM 57"
        details.update(date_as_printed="-/xi/-", group_size=2, table_quantity="19k",
                       commodity="beer", unit="sila", table_locator="Table 4")
        row["issues"] = [dict(kind="reading_review", detail=(
            "Notizia’s Table 4 gives 19 sila of beer for the group of two. The CDLI obverse lists "
            "one and nine sila on lines 1 and 3. Check the first numeral against the original copy."))]
    row["publications"] = [dict(
        key="cdli:110576", authors="Palmiro Notizia", year="2009", designation="Nisaba 22",
        title="I testi dei messaggeri da Ĝirsu-Lagaš della Terza Dinastia di Ur",
        reference=locator, url=URL, type="discussion",
    )]
    return row


def build(records):
    found = set()
    for row in records:
        pid = row["id"]
        if pid not in ITEMS:
            continue
        inventory, ref, *anchors = ITEMS[pid]
        check(row, 649, inventory, {35156: ref})
        if pid in found or not matches(row, *anchors):
            raise ValueError(f"Check RA 59 concordance for {p_number(pid)}")
        found.add(pid)
    if found != ITEMS.keys():
        raise ValueError("Missing Fitzwilliam references")
    return [record(pid) for pid in sorted(found)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", build(read(args.cdli))), SOURCE)


if __name__ == "__main__":
    main()
