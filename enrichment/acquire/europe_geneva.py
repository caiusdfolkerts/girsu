"""Concordance of the Geneva MAH inventory with its own acquisition reports.

The inclusive ranges are the museum's published entry numbers. An item
described in an article has its own separate, individually attested row.
"""
from __future__ import annotations

import argparse
from collections import Counter
import re
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write

OBSERVED = "2026-12-26"
MUSEUM = "Musée d'art et d'histoire de Genève"
HOST = "https://www.e-periodica.ch/"
CAVIGNEAUX = "https://www.unige.ch/lettres/antic/application/files/5314/4101/7734/Orbis.pdf#page=7"
RIGHTS = "ETH-Bibliothek Zürich, E-Periodica. Rights remain with the publisher or other rights holders. Link only."


class Source(NamedTuple):
    year: int
    volume: int
    part: int
    title: str
    author: str
    sha: str
    cdli: int | None = None
    doi: str | None = None


GIFTS = Source(1926, 4, 336, "Acquisitions", MUSEUM,
               "947bb312a6bd4b1440505f01ea48d022f3b010d6015d1a0e262dea80c94624b0")
PURCHASE = Source(1939, 17, 332, "Acquisitions des collections en 1938", MUSEUM,
                  "25ca4273720e7cf5dbe1c1615851e3d0db285e842636a17b26d4fc29b8a37918")
DEONNA = Source(1939, 17, 337, "Une collection de documents cunéiformes au Musée d'Art et d'Histoire",
                "W. Deonna", "d2448704a880d4fad0b0538ea525eaad295409c5c99a79febbdcd5141c65e761",
                1776909, "10.5169/seals-727667")
SOLLBERGER = Source(1948, 26, 202, "Documents cunéiformes au Musée d'Art et d'Histoire",
                    "Edmond Sollberger", "baf49b79286a0dc47dbbee25eac5f5bb81c0422569b38f603e4ef344aab69163",
                    1777518, "10.5169/seals-727497")
GARABEDIAN = Source(1953, 1, 225, "Acquisitions de l'année 1952", MUSEUM,
                    "3224defeec5184283142ef08a73f1f92ab0ca79462d812643de027fda8b48c80")
UR_III = Source(1955, 3, 231, "Acquisitions de l'année 1954", MUSEUM,
                "b6db1aa96d43aedbd6b73338928f4c9ab58351aaf0d4313c3a78e8ba9ad09627")

# Individually named gifts. Ranges elsewhere are handled explicitly below.
GIFT_PAGES = {11762: "10", 11764: "10", 11765: "10–11", 11766: "11", 11769: "11"}
DEONNA_ITEMS = {
    # MAH inventory -> (printed page, entry number if any, CDLI id)
    11762: (29, 7, 113368), 11764: (29, 5, 113307), 11765: (29, 6, 113371),
    11766: (29, 10, 113524), 11769: (29, 13, 145750),
    15859: (32, None, 113348), 15862: (32, None, 113533), 15863: (32, None, 113576),
    15871: (32, None, 113320), 15870: (33, None, 113310),
}


def pdf(source, page):
    return f"{HOST}download/gen-001:{source.year}:{source.volume}::{source.part}/pdf#page={page}"


def publication(source, page, reference, kind="inventory"):
    series = "NS " if source.year >= 1953 else ""
    key = f"cdli:{source.cdli}" if source.cdli else f"genava:{source.year}:{source.part}"
    return compact(dict(
        key=key, title=source.title, authors=source.author, year=str(source.year),
        designation=f"Genava {series}{source.volume}", doi=source.doi,
        reference=reference, type=kind, url=pdf(source, page), sha256=source.sha,
    ))


def members(label):
    """The other side of a join or pairing never inherits a Geneva acquisition."""
    if label == "Ist L 00866 & MAH 16278":
        return [16278]
    if not re.fullmatch(r"MAH [0-9]+(?: [+&] MAH [0-9]+)*", label):
        return []
    return list(map(int, re.findall(r"MAH ([0-9]+)", label)))


def acquisition_row(pid, number, label):
    inventory = f"MAH {number}"
    pubs, issues = [], []
    status = "asserted"
    span, year, description = None, None, None
    if number in GIFT_PAGES:
        status = "confirmed"
        acquisition = "Gift of Alfred Boissier, reported in 1926"
        pages = GIFT_PAGES[number]
        page = 5 if pages.startswith("10") else 6
        pubs.append(publication(GIFTS, page, f"pp. 10–11, inv. {number} (p. {pages})"))
    elif 15849 <= number <= 16682:
        span, year = "15849–16682", 1938
        acquisition = "Purchased from Alfred Boissier in Geneva in 1938"
        description = "834 cuneiform objects"
        pubs.append(publication(PURCHASE, 3, f"p. 2, Orient classique, inv. {span}"))
        pubs.append(publication(DEONNA, 5, f"p. 31, inv. {span}"))
        if number == 16247:
            status = "candidate"
            issues.append(dict(
                kind="inventory_conflict", url=CAVIGNEAUX,
                detail="A literary reference also claims MAH 16247. The range identifies the acquisition "
                       "of that inventory, but its assignment to the administrative CDLI record requires review."))
    elif 19351 <= number <= 19355:
        span, year = "19351–19355", 1952
        acquisition = "Gift of M. Garabedian in 1952"
        description = "One foundation nail, three Ur III economic tablets and one figurine"
        pubs.append(publication(GARABEDIAN, 2, f"p. 1, Asie occidentale, Mésopotamie, inv. {span}"))
    elif 19463 <= number <= 19473:
        span, year = "19463–19473", 1954
        acquisition = "Acquired in 1954"
        description = "Eleven Ur III cuneiform tablets"
        pubs.append(publication(UR_III, 2, f"p. 63, Mésopotamie, inv. {span}"))
    else:
        return None
    basis = "inventory_range" if span else "listed_inventory"
    details = compact(dict(
        retrieved=OBSERVED, source_credit="ETH-Bibliothek Zürich, E-Periodica", rights=RIGHTS,
        basis=basis, field_basis={"acquisition": basis}, inventory_range=span,
        source_number=str(number), applies_to=inventory, acquisition_year=year,
        acquisition_group=description, scope="component" if inventory != label else "inventory",
    ))
    return compact(dict(
        source="europe_mah", source_id=p_number(pid), status=status, url=pubs[0]["url"], basis=basis,
        object=dict(museum_no=inventory, collection=MUSEUM, acquisition=acquisition),
        publications=pubs, issues=issues, details=details,
    ))


def deonna(row, number):
    page, item, pid = DEONNA_ITEMS[number]
    if row["id"] != pid or row["museum_no"] != f"MAH {number}":
        raise ValueError(f"Check MAH {number}")
    ref = f"p. {page}, " + (f"no. {item}, " if item else "") + f"inv. {number}"
    article = publication(DEONNA, page - 26, ref, "catalogue")
    obj = dict(collection=MUSEUM, museum_no=row["museum_no"])
    details = dict(retrieved=OBSERVED, rights=RIGHTS, description_year=1939)
    issues = []
    if number in GIFT_PAGES:
        obj["acquisition"] = "Gift of Alfred Boissier"
    if number == 11762:
        details["seal_impressions"] = "Repeated impressions attributed to the scribe Ur-Sin"
    elif number == 11764:
        details["seal_impressions"] = "Seal attributed to the scribe Ur-Ningirsu"
    elif number == 11765:
        details.update(seal_impressions="Repeated impressions with a poorly legible legend",
                       historical_structure="Reported to enclose a duplicate")
    elif number == 11766:
        refs = [p for p in row["publications"] if p["publication_id"] == DEONNA.cdli]
        if len(refs) != 1 or refs[0].get("exact_reference") != "029, no. 11":
            raise ValueError("Check CDLI citation of MAH 11766")
        issues.append(dict(kind="bibliography_review", detail=(
            "CDLI cites Deonna p. 29 no. 11. MAH 11766 is no. 10. No. 11 describes MAH 11767.")))
        details["earlier_description"] = "The 1926 acquisition report on p. 11 describes a refired tablet."
        details["earlier_description_url"] = pdf(GIFTS, 6)
    elif number == 11769:
        details["language"] = "Sumerian"
    elif number == 15859:
        details.update(historical_structure="One tablet described as encased in the other",
                       seal_impressions="Seal attributed to Utumu")
    elif number in (15862, 15871):
        details["relative_size"] = "small"
    elif number == 15863:
        obj.update(material_color="reddish", artifact_type="brick")
        details["columns"] = "multiple"
        issues.append(dict(kind="object_type_review", detail=(
            "Deonna calls MAH 15863 a brick. CDLI catalogues it as a tablet.")))
    elif number == 15870:
        obj["material_color"] = "brown"
        details.update(seal_impressions="Both faces, attributed to Ur-Ninmarki",
                       historical_structure="Reported to enclose a duplicate")
    return compact(dict(
        source="europe_deonna", source_id=p_number(pid), url=article["url"], status="confirmed",
        basis="Individually printed MAH inventory in Deonna's catalogue",
        object=obj, publications=[article], issues=issues, details=details,
    ))


def sollberger(row):
    refs = [p for p in row["publications"] if p["publication_id"] == SOLLBERGER.cdli]
    if (row["id"] != 113302 or row["museum_no"] != "MAH 16104"
            or len(refs) != 1 or refs[0].get("exact_reference") != "p. 63"):
        raise ValueError("Check Sollberger citation of MAH 16104")
    pub = publication(SOLLBERGER, 19, "p. 63, III (a)–(b), fig. 5 (a)–(b)", "discussion")
    resources = [
        dict(kind="transliteration", url=pdf(SOLLBERGER, 19), locator="p. 63, III (a)–(b)"),
        dict(kind="hand_copy", url=pdf(SOLLBERGER, 27), locator="fig. 5 (a)–(b), upper left"),
    ]
    for item in resources:
        item.update(scope="two year formulae only", credit=SOLLBERGER.author, rights=RIGHTS)
    return dict(
        source="europe_sollberger", source_id="P113302", status="confirmed", url=pub["url"],
        basis="MAH 16104 and CDLI article reference on p. 63",
        object=dict(collection=MUSEUM, museum_no="MAH 16104", artifact_type="tablet",
                    dimensions="0.15 × 0.16 (unit unstated)", material_color="yellow"),
        publications=[pub], resources=resources, details=dict(retrieved=OBSERVED, relative_size="large"),
        issues=[dict(kind="dimensions_review", detail="The published measurement has no explicit unit. "
                     "Both values are retained without conversion.")],
    )


def build(records):
    used = set()
    acqs, catalogues, studies = [], [], []
    for row in records:
        if not any(c["collection_id"] == 293 for c in row.get("collections", ())):
            continue
        label = row["museum_no"]
        nums = members(label)
        if not nums:
            raise ValueError(f"Check MAH number {label}")
        for number in nums:
            acquisition = acquisition_row(row["id"], number, label)
            if number in used or acquisition is None:
                raise ValueError(f"Missing or ambiguous MAH number {number}")
            used.add(number)
            acqs.append(acquisition)
            if number in DEONNA_ITEMS:
                catalogues.append(deonna(row, number))
            if number == 16104:
                studies.append(sollberger(row))
    if (len({x["source_id"] for x in acqs}) != 251 or len(catalogues) != 10 or len(studies) != 1
            or Counter(x["details"].get("inventory_range") for x in acqs) != {
                None: 5, "15849–16682": 248, "19351–19355": 1, "19463–19473": 2}):
        raise ValueError("Check Geneva concordance")
    return [sorted(items, key=lambda x: (x["source_id"], x["object"]["museum_no"]))
            for items in (acqs, catalogues, studies)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    for name, items in zip(("mah", "deonna", "sollberger"), build(read(args.cdli)), strict=True):
        print(write(args.output_dir / f"europe_{name}.jsonl.gz", items), name, "records")


if __name__ == "__main__":
    main()
