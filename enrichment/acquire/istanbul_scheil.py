"""Visual collation of Scheil’s three articles in ZA XII (1897)."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess

from ..common import ROOT, compact, p_number, read, sha, write
from .istanbul import publications
from .istanbul_journals import SCHEIL

SCAN = "https://archive.org/details/zeitschriftfuras1218deut"
PDF = "https://archive.org/download/zeitschriftfuras1218deut/zeitschriftfuras1218deut.pdf"
DIGEST = "9df4ff8cf2f35bffdce53eb0940cc0aff48ed3a5a47b196e7a12704543013927"
CREDIT = "V. Scheil, ZA 12 (1897). Getty Research Institute scan via the Internet Archive."
ARTICLES = {
    "B000010": ("Assimilation de trois nouveaux signes archaïques", "258–264"),
    "B000011": ("Le dieu-roi Bur-Sin-Planète", "265–266"),
    "B000012": ("Le sens du mot namrak", "266–268"),
}

# Printed line counts exclude dotted lines and other marks of lacunae.
# The historical location always refers to Scheil’s report.
CASES = {
    142520: ("B000010", "p. 260 no. 2", {260: 4}, "Constant. non côté",
             "Two groups of ten animals precede the entry for the source of the delivery. "
             "Scheil prints the disputed sign as x twice and marks a gap before the final line."),
    142521: ("B000010", "pp. 260–261 no. 3", {260: 2, 261: 4},
             "Mossoul, lieu actuel inconnu",
             "The quantity begins with four sixties less one. Scheil prints x in the first line. "
             "The last four lines, including a year formula, continue on the next page."),
    142522: ("B000010", "p. 261 no. 4", {261: 8}, "Constant. non classé",
             "The figures and line divisions agree with the CDLI account of animals and hides. "
             "Scheil uses x in lines 2 and 5 and again before the hide sign in line 6."),
    142525: ("B000011", "pp. 265–266", {265: 6, 266: 5}, None,
             "The lists of workers and their allocations continue on p. 266, followed by a French "
             "translation. Scheil’s historical identification of the royal name differs from CDLI."),
    142526: ("B000012", "pp. 266–267, notebook no. 65", {267: 5}, None,
             "Scheil introduces the text on p. 266 and prints five lines between dotted rules "
             "on p. 267. The first pairs two terms. The proposed continuation is conjectural."),
    142527: ("B000012", "p. 267, notebook no. 66", {267: 6}, None,
             "The six surviving lines follow a dotted rule. The first names the senior official "
             "used in Scheil’s comparison. The reading of the second text does not supply an inventory."),
}
HISTORY = {
    142520: dict(reported_collection="Constantinople", inventory_status="unnumbered"),
    142521: dict(copy_location="Mosul", location_at_publication="unknown"),
    142522: dict(reported_collection="Constantinople", inventory_status="unclassified"),
    142525: dict(copy_location="Mosul", copy_year="1894", location_at_publication="unknown",
                 statement="Scheil reports copying this tablet with one hundred others from Tello."),
    142526: dict(copy_location="Mosul", copy_year="1894", notebook_number="65"),
    142527: dict(notebook_number="66"),
}
ATF = {
    142520: (4, "1(u) udu", "1(u) sila4", "szu ba-ab-ti"),
    142521: (6, "4(gesz2) la2 1(disz) udu", "sza3 gir2-su-ka"),
    142522: (8, "2(u) 5(disz) kusz", "1(gesz2) 1(u) 2(disz) sila4", "mu bad3 mar-tu"),
    142525: (11, "1(u) 2(disz) gurusz", "1(u) 4(disz) geme2", "sza3 gir2-su{ki}"),
    142526: (5, "aga3-us2 u3 nam-ra-ak", "u4 1(disz)-ta u4 2(u) 2(disz)-kam"),
    142527: (6, "szu-{d}en-lil2 aga3-us2-gal", "ki-masz{ki}-sze3 du-ni"),
}


def page_url(page):
    return f"{PDF}#page={page + 10}"


def audit_pdf(path):
    if sha(path) != DIGEST:
        raise ValueError("Check Getty scan version")
    raw = subprocess.check_output(["pdftotext", "-layout", "-f", "268", "-l", "278",
                                   str(path), "-"]).decode()
    pages = {n: " ".join(page.split()) for n, page in enumerate(raw.split("\f"), 258)}
    anchors = {
        258: ("Assimilation de trois nouveaux signes archaïques",),
        260: ("non côté", "Mossoul", "actuel inconnu"),
        261: ("non classé", "Mossoul"),
        265: ("Le dieu-roi Bur-Sin-Planète", "Mossoul en 1894"),
        266: ("Le sens du mot namrak", "Mossoul", "65"),
        267: ("66 de mon cahier",),
    }
    for page, phrases in anchors.items():
        if not all(phrase in pages[page] for phrase in phrases):
            raise ValueError(f"Check ZA 12 p. {page}")


def verify_atf(pid, record):
    item = record["inscription"]
    if "atf" not in item:
        return
    lines = [s for s in item["atf"].splitlines() if re.match(r"[0-9]+'?\. ", s) and "[...]" not in s]
    count, *phrases = ATF[pid]
    if len(lines) != count or not all(phrase in item["atf"] for phrase in phrases):
        raise ValueError(f"Review line anchors at {pid}")


def resources(key, pages, pid):
    def link(kind, page):
        return dict(kind=kind, printed_page=page, url=page_url(page), work="bdtns:" + key,
                    credit=CREDIT, rights="Historical edition. See the repository for scan rights.",
                    rights_url=SCAN)
    for page in pages:
        yield link("edition_scan", page)
    if pid == 142525:
        yield dict(**link("translation", 266), language="French", coverage="published passage")


def build(records):
    targets = {a[0]: a for a in SCHEIL}
    found = {}
    for record in records:
        pid = record["id"]
        if pid not in targets:
            continue
        _, museum, pub, ref, _ = targets[pid]
        if pid in found or record["museum_no"] != museum or ref not in publications(record).get(pub, ()):
            raise ValueError(f"Check CDLI evidence for {pid}")
        verify_atf(pid, record)
        found[pid] = record
    if set(found) != set(CASES):
        raise ValueError("Missing or unexpected Scheil records")
    for pid in sorted(found):
        key, reference, pages, printed, note = CASES[pid]
        title, extent = ARTICLES[key]
        first = min(pages)
        _, museum, pub, ref, _ = targets[pid]
        details = compact(dict(
            cdli_publication_id=pub, cdli_reference=ref, cdli_museum_no=museum,
            print_format="typeset cuneiform", printed_pages=list(pages),
            printed_cuneiform_lines={str(n): count for n, count in pages.items()},
            historical_report=compact(dict(**HISTORY[pid], reported_label=printed)),
            check=note, scan_sha256=DIGEST,
        ))
        if pid == 142526:
            details["history_url"] = page_url(266)
        item = dict(
            key="bdtns:" + key, title=title, authors="V. Scheil", year="1897",
            journal="Zeitschrift für Assyriologie und verwandte Gebiete", volume="12",
            pages=extent, designation="ZA 12", reference=reference,
            type="edition", url=page_url(first),
        )
        issues = []
        if pid == 142525:
            issues.append(dict(
                kind="publication_difference", detail="The separate title begins on p. 265. "
                "The CDLI reference uses the article ending on p. 264. BDTNS identifies the later article.",
            ))
        if pid == 142527:
            issues.append(dict(
                kind="historical_scope", detail="The 1894 copying date and Mosul location apply explicitly "
                "to notebook no. 65. The comparison with no. 66 does not repeat either.",
            ))
        yield compact(dict(
            source="istanbul_scheil", source_id=p_number(pid), status="confirmed",
            basis="Printed cuneiform passage and label checked against the CDLI reference.",
            url=page_url(first), publications=[item], resources=list(resources(key, pages, pid)),
            details=details, issues=issues,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_scheil.jsonl.gz")
    parser.add_argument("--pdf", type=Path)
    args = parser.parse_args()
    if args.pdf:
        audit_pdf(args.pdf)
    print(write(args.output, build(read(args.cdli))), "records")


if __name__ == "__main__":
    main()
