"""Greco's archive of pasture plots, including source-specific dates and herd counts."""
import argparse
import gzip
from hashlib import sha256
from pathlib import Path
import re
from typing import NamedTuple

from ..common import ROOT, p_number, read, write

SOURCE = "europe_greco"
URL = "https://cdli.earth/articles/cdlj/2021-2"
DIGEST = "62f82d7cc295ba5bc8305a3f3125e28734ae0535919206e01ef6d2ffa36757b3"
TITLE = "An Archive of Pasture Plots from Ur-III Ĝirsu"
CREDIT = "Angela Greco, Cuneiform Digital Library Journal 2021:2"
RIGHTS = "CC BY 4.0 for the article. Separate terms apply to artifact images."
LICENCE = "https://creativecommons.org/licenses/by/4.0/"


class Entry(NamedTuple):
    pid: int
    citation: str
    cdli_book: int
    cdli_reference: str
    date: str
    numbered_lines: int
    count: tuple[str, int, int] | None = None


# Text numbers in §5. Counts are the author's, with plus signs retained.
# The numbered lines include lacunae and a numbered blank line.
ITEMS = {
    1: Entry(113377, "MVN 2, 78", 20625, "78", "Š 32/-", 23, ("1573", 1315, 258)),
    2: Entry(100858, "Amherst 20", 8213, "020", "Š 44//IS 3/-", 33, ("2025+", 923, 1104)),
    3: Entry(134229, "TLB 3, 88", 110387, "88", "AS 5/IS 4", 28, ("708+", 568, 140)),
    4: Entry(134230, "TLB 3, 89", 110387, "89", "ŠS 1/-", 29, ("526+", 406, 120)),
    5: Entry(108416, "CT 1, pl. 35, BM 12230", 15873, "pl. 35, BM 012230", "ŠS 1/-", 51, ("8911", 8727, 184)),
    6: Entry(134228, "TLB 3, 87", 110387, "87", "ŠS 6/-", 20, ("436", 432, 4)),
    7: Entry(109915, "HLC 1, 37", 17304, "HLC 037 (pl. 005)", "ŠS 8/-", 33, ("2220", 1726, 494)),
    8: Entry(114423, "MVN 5, 203", 21545, "203", "ŠS 8/-", 28, ("1797+", 1401, 396)),
    9: Entry(114424, "MVN 5, 204", 21545, "204", "ŠS 8/-", 61, ("3544+", 2949, 595)),
    11: Entry(110612, "TCTI 1, 743", 1648545, "743", "ŠS 9/-", 10, ("146+", 82, 64)),
    12: Entry(110672, "TCTI 1, 802", 1648545, "802", "ŠS 9/-", 19, ("2286", 2207, 79)),
    13: Entry(110720, "TCTI 1, 850", 1648545, "850", "IS 3/-", 40, ("1963+", 1077, 886)),
    14: Entry(133342, "TCTI 2, 4176", 39298, "4176", "IS 3/-", 13, ("647+", 596, 51)),
    15: Entry(133344, "TCTI 2, 4178", 39298, "4178", "IS 3/-", 41, ("1078+", 998, 80)),
    17: Entry(110641, "TCTI 1, 771", 1648545, "771", "[...]", 18, ("356+", 288, 68)),
    18: Entry(133343, "TCTI 2, 4177", 39298, "4177", "[...]", 28, ("734+", 685, 49)),
    19: Entry(115383, "MVN 7, 583", 22257, "583", "Š 35/-", 14, ("524", 494, 30)),
    20: Entry(114596, "MVN 6, 140", 21834, "140", "Š 36/-", 13, ("5", 2, 3)),
    21: Entry(114723, "MVN 6, 276", 21834, "276", "Š 27/48", 40, ("693+", 451, 242)),
    22: Entry(114821, "MVN 6, 415", 21834, "415", "AS 1/-", 20),
    23: Entry(114913, "MVN 6, 545", 21834, "545", "AS 1/-", 29, ("840+", 688, 152)),
    24: Entry(114601, "MVN 6, 145", 21834, "145", "AS 9/-", 29, ("6", 4, 2)),
    25: Entry(114396, "MVN 5, 176", 21545, "176", "ŠS 1/-", 25, ("6", 1, 5)),
    26: Entry(114912, "MVN 6, 544", 21834, "544", "ŠS 1/-", 32, ("1842", 954, 888)),
    27: Entry(132309, "TCTI 2, 2702", 39298, "2702", "ŠS 8/-", 8),
    28: Entry(133766, "TÉL 250", 40641, "250", "IS 3/-", 31, ("2108+", 1407, 701)),
    29: Entry(114914, "MVN 6, 546", 21834, "546", "[...]", 82, ("1993+", 1296, 697)),
}
OUTSIDE = {10: 209417, 16: 109005}
TARGETS = {item.pid: no for no, item in ITEMS.items()}
CONFLICTS = {
    2: "The stated 2025+ animals differ from the sum of the two stated subtotals, 2027.",
    8: "The estimate of 1797+ in §5.1.8.1.2 differs from 2033+ in the comparison in §5.2.28.1.2.",
    19: "The estimate of 524 in §5.2.19.1.2 differs from 540 in the comparison in §5.2.23.1.2.",
}


def section(number):
    return f"§5.{'1' if number <= 18 else '2'}.{number}"


def count_source(number):
    if number == 13:
        return "§5.1.10.1.2"
    if number == 25:
        return "§5.25.1.4"
    return section(number) + ".1"


def common(pid, reference, kind):
    return dict(
        source=SOURCE, source_id=p_number(pid), url=URL, status="confirmed",
        basis="Direct P link in Greco and matching CDLI publication and item number",
        details=dict(retrieved="2026-12-26", source_credit=CREDIT, rights=RIGHTS,
                     rights_url=LICENCE, source_sha256=DIGEST, publication_date="2022-01-24"),
        publications=[dict(key="bdtns:B006946", title=TITLE, year="2021", authors="Angela Greco",
                           type=kind, designation="CDLJ 2021:2", reference=reference, url=URL)],
    )


def record(pid):
    if pid == 100286:
        row = common(pid, "§5.1.2.1.2 and n. 114", "discussion")
        row["url"] = URL + "#r114"
        row["basis"] = "Direct P link in Greco’s discussion of Amherst 20, checked against the Truro 1 reference"
        row["details"].update(scope="comparison", comparison="Amherst 20, P100858",
                              proposed_identification="Field of Ur-Igalim", identification_status="candidate")
        return row
    number = TARGETS[pid]
    item = ITEMS[number]
    locator = f"{section(number)}, text {number}, {item.citation}"
    row = common(pid, locator, "edition")
    details = row["details"]
    details.update(text_number=number, cited_edition=item.citation, edition_date=item.date,
                   form="lenticular" if number <= 18 else "rectangular",
                   numbered_lines=item.numbered_lines, archive="Pasture plots from Ur III Girsu")
    row["resources"] = [dict(kind=kind, url=URL, locator=locator, credit=CREDIT, rights=RIGHTS,
                             rights_url=LICENCE, **extra)
                        for kind, extra in (("transliteration", {}), ("translation", {"language": "en"}))]
    if item.count:
        total, sheep, goats = item.count
        details["author_count"] = dict(total=total, sheep=sheep, goats=goats,
                                       source=count_source(number), scope="author’s estimate")
        if number in (20, 24, 25):
            details["author_count"]["total_basis"] = "Sum of the two published counts"
    if number in CONFLICTS:
        row["issues"] = [dict(kind="quantity_review", detail=CONFLICTS[number])]
    if number == 5:
        details["alternative_total"] = dict(total=7377, source="§5.1.5.1.2",
                                            basis="Lower valuation of obverse I 11 through II 11")
    if number in (2, 3, 21):
        details["date_status"] = "candidate"
        details["date_note"] = {
            2: "§1.0.4 lists both Š 44 and IS 3 with question marks.",
            3: "The heading gives AS 5/IS 4. The opening list and the chronological table in §1.0.4 give AS 5.",
            21: "§1.0.4 lists both Š 27 and Š 48 with question marks.",
        }[number]
    elif item.date == "[...]":
        details["date_status"] = "unknown"
    if number == 22:
        details["partial_count"] = dict(sheep=2, source="§5.2.22.1.3", scope="new field")
    if number == 21:
        details.update(form_status="candidate", form_basis="The left-edge inscription suggests a square format, n. 4.")
    if number == 27:
        details["count_status"] = "Individual quantities unavailable, §5.2.27.1.1"
    if number == 8:
        details["historical_number"] = "Amherst 144"
    if number == 9:
        details["historical_number"] = "Amherst 145"
    if number == 18:
        row["issues"] = [dict(kind="locator_review", detail=(
            "The collection list in §1.0.3 repeats no. 17. The edition identifies TCTI 2, 4177 as no. 18."))]
    return row


def verify(path):
    from lxml import html

    raw = gzip.decompress(path.read_bytes())
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Check version of the pasture archive")
    doc = html.fromstring(raw)
    if (doc.xpath("//meta[@name='citation_title']/@content") != [TITLE]
            or not doc.xpath("//a[@rel='license' and contains(@href,'/by/4.0/')]")):
        raise ValueError("Check Greco article metadata")
    links = doc.xpath("//a[starts-with(@href,'/P')]")[:29]
    tables = doc.xpath("//table")[2:31]
    if len(links) != 29 or len(tables) != 29:
        raise ValueError("Check Greco archive extent")
    for number, (link, table) in enumerate(zip(links, tables), 1):
        if number in OUTSIDE:
            if link.get("href") != f"/{p_number(OUTSIDE[number])}":
                raise ValueError("Review out-of-corpus reference")
            continue
        entry = ITEMS[number]
        heading_node = table.xpath(
            "./preceding::*[self::h3 or self::p][contains(.,'Text ') and contains(.,'§5.') and .//a][1]"
        )[0]
        heading = " ".join(heading_node.text_content().split())
        date = entry.date if entry.date == "[...]" else f"({entry.date})"
        lines = [tr for tr in table.xpath(".//tr") if re.match(r"^\d+", tr.text_content().strip())]
        if (link.get("href") != f"/{p_number(entry.pid)}" or link.text_content().strip() != entry.citation
                or not heading.startswith(f"{section(number)}. Text {number}: {entry.citation} {date}")
                or len(lines) != entry.numbered_lines
                or not all(len(tr.xpath("./td")) == 3 for tr in lines)):
            raise ValueError(f"Check Greco text {number}")
        if entry.count:
            total, sheep, goats = entry.count
            paragraphs = doc.xpath(f"//p[contains(.,'{count_source(number)}')]")
            commentary = " ".join(" ".join(p.text_content().split()) for p in paragraphs)
            terms = (f"{sheep} sheep", f"{goats} goat")
            if number not in (20, 24, 25):
                terms += (total,)
            if not all(token in commentary for token in terms):
                raise ValueError(f"Check Greco totals for text {number}")
    if not doc.xpath("//p[contains(.,'§5.1.2.1.2.')]/a[@href='/P100286']"):
        raise ValueError("Check Truro comparison")


def build(records):
    found = set()
    for row in records:
        pid = row["id"]
        if pid in OUTSIDE.values():
            raise ValueError("Review corpus membership of the two additional tablets")
        if pid not in TARGETS and pid != 100286:
            continue
        if pid == 100286:
            key = (7660, "pl. 17 Truro 01")
        else:
            item = ITEMS[TARGETS[pid]]
            key = (item.cdli_book, item.cdli_reference)
        refs = {(p["publication_id"], p.get("exact_reference")) for p in row["publications"]
                if p["entity_id"] == pid and p["publication"]["id"] == p["publication_id"]}
        if pid in found or key not in refs:
            raise ValueError(f"Check Greco publication reference for {p_number(pid)}")
        found.add(pid)
    if found != TARGETS.keys() | {100286}:
        raise ValueError("Missing pasture publication references")
    return [record(pid) for pid in sorted(found)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache:
        verify(args.verify_cache / "cdlj-2021-2.gz")
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", build(read(args.cdli))), SOURCE)


if __name__ == "__main__":
    main()
