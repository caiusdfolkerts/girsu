"""Cripps's Girsu barley:silver ratios, preserving repeated observations and conflicting links."""
import argparse
import gzip
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, p_number, read, write

SOURCE = "europe_cripps"
URL = "https://cdli.earth/articles/cdlj/2017-2"
DIGEST = "5d0bd9ad15788b296ad335e5e1673c0e8d9a2cab2186b88397a38413f8f4a523"
TITLE = "The Structure of Prices in the Neo-Sumerian Economy (I): Barley:Silver Price Ratios"
CREDIT = "Eric L. Cripps, Cuneiform Digital Library Journal 2017:2"
RIGHTS = "CC BY 4.0 for the article. Separate terms apply to artifact images."
LICENCE = "https://creativecommons.org/licenses/by/4.0/"


class Entry(NamedTuple):
    citation: str
    cdli_pub: tuple[int, str] | None
    table: int
    mean: int
    unit: str
    observations: tuple[tuple[int, str, int], ...]


# Tables 1 through 7 and the appendix. Row numbers count from the first
# data row of the complete appendix, including the other proveniences.
ITEMS = {
    102229: Entry('ASJ 8,111 29', (9774, 'p. 111 29'), 7, 300, 'še-bi', ((69, 'Š 48', 300),)),
    102519: Entry('ASJ 13, 230 74', (10057, 'p. 230 74'), 3, 240, 'še-bi', ((30, 'Š 43', 240),)),
    108393: Entry('CT 1, pl. 4-5, BM 17744', (15873, 'pl. 04-05, BM 017744'), 3, 300, 'še-bi', ((7, 'Š 35', 300),)),
    108494: Entry('CT 7, pl. 5-6, BM 12934', (15969, 'pl. 05-06, BM 012934'), 1, 300, 'še-bi', ((68, 'Š 48', 300),)),
    108514: Entry('CT 7, pl. 21, BM 13165', (15969, 'pl. 21, BM 013165'), 3, 240, 'še-bi', ((20, 'Š 40', 240),)),
    108562: Entry('CT 7, pl.46, BM 17774', (15969, 'pl. 46, BM 017774'), 2, 300, 'še-bi', ((22, 'Š 42', 300),)),
    108598: Entry('CT 9, pl. 44, BM 19038', (16045, 'pl. 44, BM 019038'), 1, 299, 'še-bi', (
        (60, 'Š 47', 299), (61, 'Š 47', 299), (62, 'Š 47', 300),
        (63, 'Š 47', 296),
    )),
    108634: Entry('CT 10, pl. 44, BM 18962', (16084, 'pl. 44, BM 018962'), 2, 240, 'še-bi', ((21, 'Š 42', 240),)),
    108785: Entry('CTNMC 53', (16206, '53'), 3, 300, 'še-bi', ((1, 'Š 31', 300), (3, 'Š 32', 300), (4, 'Š 33', 300))),
    109917: Entry('HLC 39 (pl. 70)', (17304, 'HLC 039 (pl. 070)'), 2, 240, 'še-bi', ((24, 'Š 42', 240),)),
    109959: Entry('HLC 81 (pl. 32)', (17304, 'HLC 081 (pl. 032)'), 3, 300, 'še-bi', ((18, 'Š 40', 300),)),
    109969: Entry('HLC 91 (pl. 31)', (17304, 'HLC 091 (pl. 031)'), 1, 300, 'še-bi', ((37, 'Š 45', 300), (38, 'Š 45', 300))),
    110144: Entry('HLC 270 (pl. 125)', (17304, 'HLC 270 (pl. 125)'), 2, 240, 'še-bi', ((28, 'Š 43', 240),)),
    110297: Entry('HSS 4, 24', (17696, '24'), 2, 271, 'še-bi', ((23, 'Š 42', 300), (27, 'Š 43', 242))),
    111470: Entry('ITT 5, 6760', (18567, '6760'), 7, 300, 'ku3-bi', ((118, 'ŠS 4', 300),)),
    111486: Entry('ITT 5, 6776', (18567, '6776'), 7, 300, 'ku3-bi', ((119, 'ŠS 4', 300),)),
    112310: Entry('JMEOS 12, 41 3488', (19674, 'p. 41 3488'), 6, 300, 'še-bi', ((131, 'ŠS 9', 300),)),
    112879: Entry('MCS 8, 74 Liv 51 63 34', (20200, '74 Liv 51 63 34'), 3, 200, 'še-bi', ((73, 'AS 1', 200),)),
    114606: Entry('MVN 6, 151', (21834, '151'), 7, 120, 'ku3-bi', ((15, 'Š 39', 120),)),
    114891: Entry('MVN 6, 507', (21834, '507'), 2, 300, 'še-bi', ((117, 'ŠS 4', 300),)),
    115569: Entry('MVN 8, 179', (22709, '179'), 1, 317, 'še-bi', (
        (34, 'Š 45', 300), (53, 'Š 47', 376), (54, 'Š 47', 307),
        (55, 'Š 47', 300), (56, 'Š 47', 300),
    )),
    115654: Entry('MVN 9, 11', (22961, '011'), 6, 270, 'še-bi', ((65, 'Š 47', 270), (66, 'Š 47', 270))),
    115739: Entry('MVN 9, 96', (22961, '096'), 2, 300, 'še-bi', ((9, 'Š 38', 300),)),
    116090: Entry('MVN 11, 76', (23330, '76'), 2, 300, 'še-bi', ((29, 'Š 43', 300),)),
    116115: Entry('MVN 11, 101', (23330, '101'), 4, 300, 'ku3-bi', ((32, 'Š 44', 300),)),
    116437: Entry('MVN 12, 175', (23579, '175'), 1, 300, 'še-bi', ((57, 'Š 47', 300), (58, 'Š 47', 300))),
    122924: Entry('NYPL 387', (29986, '387'), 5, 360, 'gur-ta', ((105, 'AS 9', 360),)),
    134007: Entry('TIM 6, 2', (40970, '2'), 1, 307, 'še-bi', (
        (42, 'Š 46', 294), (43, 'Š 46', 300), (44, 'Š 46', 300),
        (45, 'Š 46', 346), (46, 'Š 46', 299), (47, 'Š 46', 300),
    )),
    134291: Entry('TLB 3, 150', (110387, '150'), 2, 300, 'še-bi', ((10, 'Š 38', 300),)),
    135692: Entry('TUT 119', (42566, '119'), 1, 300, 'še-bi', ((35, 'Š 45', 300), (36, 'Š 45', 300))),
    202717: Entry('PPAC 5, 707', (110505, '707'), 2, 333, 'še-bi', ((31, 'Š 43', 333),)),
    210010: Entry('LB 557', None, 7, 300, 'še-bi', ((59, 'Š 47', 300),)),
    235256: Entry('KM 89534', None, 3, 300, 'še-bi', ((72, 'AS 1', 300),)),
    283811: Entry('Nisaba 7, 7', (54456, '7'), 1, 300, 'še-bi', (
        (74, 'AS 1', 300), (75, 'AS 1', 297), (76, 'AS 1', 300),
        (77, 'AS 1', 300), (78, 'AS 1', 303), (79, 'AS 1', 290),
        (80, 'AS 1', 307), (81, 'AS 1', 300), (82, 'AS 1', 300),
        (83, 'AS 1', 300), (84, 'AS 1', 300),
    )),
    283815: Entry('Nisaba 7, 11', (54456, '11'), 7, 300, 'ku3-bi', ((156, 'Undated', 300), (157, 'Undated', 300))),
    283825: Entry('Nisaba 7, 21', (54456, '21'), 1, 299, 'še-bi', ((16, 'Š 39', 299),)),
    330158: Entry('CM 26, 143', (100007, '143'), 3, 300, 'še-bi', ((40, 'Š 46', 300), (41, 'Š 46', 300))),
    355968: Entry('Nisaba 13, 53', (137799, '53'), 2, 300, 'še-bi', ((13, 'Š 39', 300),)),
    355969: Entry('Nisaba 13, 54', (137799, '54'), 2, 300, 'še-bi', ((8, 'Š 37', 300),)),
    374634: Entry('Nisaba 18, 95', (137939, '95'), 2, 300, 'še-bi', ((14, 'Š 39', 300),)),
}
SNELL = {
    108393, 108494, 108514, 108562, 108598, 108634, 108785, 109969, 111486,
    112310, 114891, 115739, 116115, 122924, 134007, 134291, 135692,
}
# A printed reference can identify an object even when the table's P link
# points elsewhere. The appendix agrees with the printed edition and CDLI.
LINK_CONFLICTS = {110144: 109917, 374634: 374364}
COMPARISONS = {
    113491: ("MVN 2, 192", (20625, "192"), "§7.2.1.6", 283825, "Possible identification of the scribe Datimu"),
    116058: ("MVN 11, 44", (23330, "44"), "§8.1.8", 108785, "Seal of Šeškalla, son of Ur-Baba"),
    380222: ("PPAC 5, 1559", (110505, "1559"), "§8.1.8", 108785, "Seal of Šeškalla, son of Ur-Baba"),
    115347: ("MVN 7, 534", (22257, "534"), "§8.1.8", 108785, "Possible basket inventory for the account"),
    102046: ("ASJ 3, 158 122", (9575, "p. 158 122"), "§8.1.8", 108785, "Possible institutional role of Šeškalla"),
    134009: ("TIM 6, 4", (40970, "4"), "§8.4.3", 115654, "Labour account for milling and transport"),
    102770: ("Atiqot 4, pl. 2 7", (6621, "pl. 04 07"), "§8.4.3", 115654, "Labour account for milling and transport"),
    283814: ("Nisaba 7, 10", (54456, "10"), "§8.5.4", 210010, "Possible complementary account of Madga barley"),
}
EXCERPTS = {
    115569: "§7.2.1.1, reverse v 8–14",
    283825: "§7.2.1.6",
    115739: "§7.2.1.7",
    134291: "§7.2.2.3",
}
TABLES = {
    1: "Silver paid in lieu of barley deliveries against arrears",
    2: "Individual accounts with silver paid in lieu of barley",
    3: "Expenditures from barley assets",
    4: "Barley expenditures in merchant accounts",
    5: "Loans of silver with repayment in barley",
    6: "Silver receipts with barley equivalent",
    7: "Miscellaneous disbursements with barley or silver equivalent",
}


def article(reference):
    return dict(key="bdtns:B007277", title=TITLE, year="2017", authors="Eric L. Cripps",
                type="discussion", designation="CDLJ 2017:2", reference=reference, url=URL)


def record(pid):
    details = dict(retrieved="2026-12-26", source_credit=CREDIT, rights=RIGHTS,
                   rights_url=LICENCE, source_sha256=DIGEST, publication_date="2017-12-26")
    row = dict(source=SOURCE, source_id=p_number(pid), url=URL, status="confirmed", details=details)
    if pid in COMPARISONS:
        citation, _, section, other, topic = COMPARISONS[pid]
        details.update(scope="comparison", cited_edition=citation, compared_with=p_number(other), topic=topic)
        row.update(basis="P link in the discussion and matching edition reference",
                   publications=[article(f"{section}, {citation}")])
        if pid == 102770:
            row.update(status="candidate", basis="Explicit P link and matching item, conflicting plate number")
            row["issues"] = [dict(kind="publication_locator_review", detail=(
                "Cripps gives Atiqot 4, pl. 2 no. 7. CDLI gives pl. 04 no. 7. The plate requires verification."))]
        return row
    item = ITEMS[pid]
    locations = [f"Table {item.table}", "appendix, " + item.citation]
    if pid == 115739:
        locations.append("appendix refers to Table 1")
    if pid in EXCERPTS:
        locations.append(EXCERPTS[pid])
    row.update(basis="Appendix P link and matching CDLI publication and item or inventory",
               publications=[article(", ".join(locations))])
    details.update(scope="price analysis", cited_edition=item.citation, table=item.table,
                   account_type=TABLES[item.table], table_mean=item.mean, unit="sila of barley per shekel of silver",
                   expression=item.unit, listed_in_snell_table_6=pid in SNELL,
                   observations=[dict(appendix_row=n, date_as_printed=date, ratio=ratio)
                                 for n, date, ratio in item.observations])
    if pid in LINK_CONFLICTS:
        wrong = p_number(LINK_CONFLICTS[pid])
        row["issues"] = [dict(kind="article_link_difference", detail=(
            f"Table 2 links {item.citation} to {wrong}. The appendix and CDLI agree on {p_number(pid)}."))]
    if pid == 109917:
        row["issues"] = [dict(kind="article_link_difference", detail=(
            "Table 2 links both HLC 39 and HLC 270 to this P ID. Only HLC 39 matches the CDLI record. "
            "HLC 270 has its own appendix link to P110144."))]
    if pid == 115739:
        row["issues"] = [dict(kind="locator_review", detail=(
            "The appendix cites Table 1. The item appears in Table 2 and is discussed in §7.2.1.7."))]
    if pid == 112310:
        details.update(receipt_reference="§8.4.4", silver_mina="5/6", barley_gur=50)
    if pid == 108785:
        details.update(additional_observation=dict(
            date_as_printed="Š 34", ratio=300, source="§8.1.7", scope="discussion only"))
    if pid in EXCERPTS:
        locator = EXCERPTS[pid]
        if pid == 115569:
            locator += ", excerpt only"
        row["resources"] = [dict(kind=kind, url=URL, locator=locator, credit=CREDIT, rights=RIGHTS,
                                 rights_url=LICENCE, **extra)
                            for kind, extra in (("transliteration", {}), ("translation", {"language": "en"}))]
    return row


def verify(path):
    from lxml import html

    raw = gzip.decompress(path.read_bytes())
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Check version of Cripps's article")
    doc = html.fromstring(raw)
    if (doc.xpath("//meta[@name='citation_title']/@content") != [TITLE]
            or not doc.xpath("//a[@rel='license' and contains(@href,'/by/4.0/')]")):
        raise ValueError("Check Cripps article metadata")
    tables = doc.xpath("//table")
    included = set()
    for number, index in enumerate((2, 6, 8, 9, 10, 11, 12), 1):
        for tr in tables[index].xpath(".//tr")[1:]:
            cells = [" ".join(td.text_content().split()) for td in tr.xpath("./td")]
            if cells[-2] != "Girsu":
                continue
            pid, = [p for p, item in ITEMS.items() if item.citation == cells[0]]
            item = ITEMS[pid]
            linked = LINK_CONFLICTS.get(pid, pid)
            if (tr.xpath(".//a[starts-with(@href,'/P')]/@href") != [f"/{p_number(linked)}"]
                    or number != item.table or int(cells[-1]) != item.mean or pid in included):
                raise ValueError(f"Check summary table for {pid}")
            included.add(pid)
    if included != ITEMS.keys():
        raise ValueError("Check Girsu summary coverage")
    observed = set()
    for n, tr in enumerate(tables[13].xpath(".//tr")[1:], 1):
        cells = [" ".join(td.text_content().split()) for td in tr.xpath("./td")]
        if "(Girsu)" not in cells[0]:
            continue
        pid = int(tr.xpath(".//a/@href")[0][2:])
        item = ITEMS[pid]
        date, ref = cells[0].split("(Girsu)")
        number = 1 if pid == 115739 else item.table
        if ((n, date.strip(), int(cells[2])) not in item.observations
                or item.unit != cells[1] or ref.strip().endswith("***") != (pid in SNELL)
                or ref.strip().removesuffix("***").replace(" ", "") != item.citation.replace(" ", "")
                or not cells[3].startswith(f"Table {number}.")):
            raise ValueError(f"Check appendix row {n}")
        observed.add(n)
    if observed != {n for item in ITEMS.values() for n, _, _ in item.observations}:
        raise ValueError("Check appendix coverage")
    for pid, (citation, _, section, _, _) in COMPARISONS.items():
        paragraphs = doc.xpath(f"//p[.//a[@href='/{p_number(pid)}']]")
        if not paragraphs or not any(citation in " ".join(p.text_content().split()) for p in paragraphs):
            raise ValueError(f"Check comparison {pid} at {section}")


def build(records):
    targets = ITEMS.keys() | COMPARISONS.keys()
    found = set()
    for row in records:
        pid = row["id"]
        if pid == 374364 and (row["museum_no"] != "BM 093430" or row["publications"]):
            raise ValueError("Review competing P link in Table 2")
        if pid not in targets:
            continue
        key = ITEMS[pid].cdli_pub if pid in ITEMS else COMPARISONS[pid][1]
        refs = {(p["publication_id"], p.get("exact_reference")) for p in row["publications"]
                if p["entity_id"] == pid and p["publication"]["id"] == p["publication_id"]}
        if pid in found or (key is not None and key not in refs):
            raise ValueError(f"Check publication for {p_number(pid)}")
        if key is None and row["museum_no"] != {210010: "LB 0557", 235256: "KM 89534"}[pid]:
            raise ValueError(f"Check inventory for {p_number(pid)}")
        found.add(pid)
    if found != targets:
        raise ValueError("Missing Girsu references")
    return [record(pid) for pid in sorted(found)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache:
        verify(args.verify_cache / "cdlj-2017-2.gz")
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", build(read(args.cdli))), SOURCE)


if __name__ == "__main__":
    main()
