"""Reconcile reviewed Girsu citations in Sallaberger's two-volume calendar study."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path
import re
from typing import NamedTuple

from ..common import PID, ROOT, compact, p_number, read, sha, write

KEY = "bdtns:B001093"
DOI = "10.1515/9783110889253"
LMU = "https://epub.ub.uni-muenchen.de/"
PDF = {
    1: LMU + "6382/1/6382.pdf",
    2: LMU + "27703/1/Sallaberger_Walther_Der_kultische_Kalender_der_Ur_III-Zeit.pdf",
}
SHA256 = {
    1: "71087844a253762d7b110bf8333b1996e283cddabd189f983de54fb5843c4c12",
    2: "4b4c23caab471f1265e7f63453a43f4e49b3d5730a625c1707d63aa1d628353a",
}
TABLES = {
    "6": (10, 13, "livestock transactions for lunar feasts"),
    "28": (54, 58, "beer, flour and oil for lunar offerings at Girsu"),
    "54": (92, 92, "outstanding mašdaria deliveries at Puzriš-Dagan"),
    "56": (93, 94, "Girsu gifts without a named festival"),
    "57": (94, 96, "Girsu gifts with a named festival"),
    "79c": (136, 136, "Girsu offerings to Iškur of Karkar"),
    "84c": (146, 146, "general festival expenses in the Umma chapter"),
    "97.1": (160, 160, "field rites grouped under Umma"),
    "101": (171, 171, "the mouth-opening rite for Gudea"),
    "102": (172, 172, "lamentation rites for Ning̃išzida"),
    "103": (172, 173, "Šulgi’s festival in month vii"),
    "104": (173, 173, "Bawu’s festival in month viii and bridal gifts"),
    "105a": (174, 174, "harp procession around the city"),
    "105b": (174, 174, "harp rites at Igi-e-Unug"),
    "106a": (175, 176, "rites at city gates, possibly for young livestock"),
    "107": (178, 181, "rites by canals, fields and gardens"),
}
# The diagnosis applies to a particular citation, not every reference to that tablet.
DOUBTFUL = {
    ("P110631", 2, 58): (
        "inventory_difference", "The 1993 concordance links ITT 2 761 to TCTI 1 791 and RT 18 66b. "
        "Current L 761 and L 791 have different texts. See P110661 and the TCTI 1 review in ZA 82 p. 138."),
    ("P110606", 1, 169): (
        "possible_miscitation", "The chapter treats a similar dairy calculation under TCTI 1 878 "
        "on p. 161. Retain the printed TCTI 1 737 as a candidate here."),
    ("P114377", 1, 298): (
        "possible_miscitation", "The cited MVN 5 157 line 7 does not agree with the archived reading. "
        "Compare MVN 5 257 line 7 on p. 295. No substitution made."),
}
DIFFERENCES = {
    ("P108459", 1, 132): (
        "plate_difference", "CT 3 pl. 13 in note 628, pl. 19 in CDLI. BM 14609 agrees."),
    ("P108469", 1, 287): (
        "line_difference", "The index specifies 1–13. The passage here is 1–3."),
    ("P133625", 1, 284): (
        "page_difference", "RevSém 11 p. 12 no. VI here and in the index, p. 78 no. 6 in CDLI. "
        "The reference uses the explicit TÉL number."),
    ("P133635", 1, 283): (
        "index_difference", "The index gives p. 283 n. 1376. The printed discussion is on p. 283 with n. 1319."),
    ("P133788", 2, 95): (
        "uncertain_equivalence", "The explicit TÉL 270 is indexed. The author marks ITT 5 9486 with a question mark."),
    ("P130340", 2, 146): (
        "date_difference", "Table 84c dates SDU 47:11 f. to ŠS 8. Volume I p. 259 dates lines 6 f. to ŠS 7."),
    ("P202324", 2, 13): (
        "registration_suffix", "Note e uses 95-10-17,1046e. The 2014 British Museum data have "
        "1895,1017.1046. The suffix is not used to assign a component."),
    ("P206219", 1, 95): (
        "page_difference", "The main text gives Amorites p. 38 and the index p. 40 for CBT 13617."),
    ("P134287", 2, 173): (
        "line_difference", "The index begins the second passage at iii 1. The table gives iii 2–3."),
    ("P113448", 2, 174): (
        "line_difference", "The index gives 7–11, the table 7–9."),
    ("P111206", 2, 95): (
        "date_difference", "Table 57 gives ix AS 8. The discussion in I p. 167 gives x AS 8."),
    ("P116120", 2, 94): (
        "date_difference", "Table 57 begins the period at xii AS 3. Table 104 and I p. 282 give xi AS 3."),
}
CONTEXT = {
    "P101553": "The author discusses the text with the Umma evidence in I p. 265 and II table 97.1.",
    "P128330": "The comparison appears in the chapter on Umma.",
    "P130340": "The discussion and table 84c belong to the chapter on Umma.",
    "P117250": "Table 54 groups the item with Puzriš-Dagan.",
}
REGISTRATIONS = {"P204397": "95-10-17,407", "P202324": "95-10-17,1046e", "P129839": "96-3-28,495"}

# Three otherwise unnumbered Istanbul records have unqualified ITT 5
# concordances in tables 56–57. These are edition labels. The question
# mark on the separate TÉL 270 equation stays with the original citation.
CONCORDANCES = {"P133507": "9848", "P133511": "9487", "P133581": "9501"}

# The calendar predates Ontario II. Only the proposed counterpart has an
# exact CDLI edition anchor. Never treat a manuscript number as its alias.
TORONTO = "P209838"
TORONTO_BASIS = "Toronto 652 in Sigrist’s manuscript (I p. xiv) may correspond to Ontario 2 458."

# Selected passages in volume I with extended readings. Qualify every link
# as an excerpt. Some cover only a single clause of an account.
READINGS = {
    ("P108824", 123): "DAS 29, fish for Nippur",
    ("P114731", 124): "MVN 6 287 iii 8–11",
    ("P130020", 166): "SNATBM 260 reverse i 1–5",
    ("P111206", 166): "ITT 3 5552, note 782",
    ("P111160", 278): "ITT 3 5271 lines 11–15",
    ("P113471", 278): "MVN 2 172, pp. 278–279",
    ("P121769", 285): "NFT 185 AO 4209 lines 1–23, pp. 285–286",
    ("P124726", 286): "Orient 16 112 lines 7–20",
    ("P127954", 289): "RA 62 no. 3, cedar offering",
    ("P135701", 290): "TUT 128 viii",
    ("P110053", 292): "HLC 3 pl. 104 no. 178, festival expenses",
    ("P117152", 292): "MVN 13 380 column vi, line 59 onward",
    ("P132594", 292): "L. 3352, flour expenditure communicated by B. Lafont",
    ("P111479", 292): "ITT 5 6769 reverse, pp. 292–293",
    ("P110204", 293): "HLC 3 pl. 132 no. 333 lines 3–4",
    ("P132242", 297): "L. 2631, note 1379",
    ("P132422", 297): "L. 3167, note 1379",
}
TRANSLITERATIONS = {
    ("P130340", 259): "Forde SDU 47 lines 6–7, offering for Dumuzi",
    ("P111011", 166): "ITT 2 4175, seal notation",
    ("P110606", 166): "TCTI 1 737 v 12–19 and vi 4–16",
    ("P108839", 293): "DAS 50 columns i, vi and x and closing formula",
    ("P111087", 293): "ITT 3 5027, livestock",
    ("P114598", 293): "MVN 6 142 reverse lines 7–8",
    ("P127984", 293): "RA 66 p. 27 B i 39–41",
    ("P113440", 294): "MVN 2 141 lines 3–6 and reverse 4–7",
    ("P114477", 295): "MVN 5 257 with partial translations and note 1372",
    ("P133553", 295): "TÉL 46 column iv, proposed restoration",
    ("P110204", 296): "HLC 3 pl. 132 no. 333 reverse lines 4–5",
    ("P100894", 296): "Amherst 56, livestock and beer",
}


class Entry(NamedTuple):
    volume: int
    page: int
    last: int | None
    section: str
    table: str
    note: str
    location: str
    cited: str
    index_page: int | None
    index_note: str
    date: str
    annotation: str
    publication_id: int | None
    reference: str
    pid: str

    @property
    def anchor(self):
        return self.publication_id, self.reference


def load(path=Path(__file__).with_suffix(".tsv")):
    with path.open(encoding="utf-8", newline="") as src:
        reader = csv.DictReader(src, delimiter="\t")
        if tuple(reader.fieldnames) != Entry._fields:
            raise ValueError("Changed locator columns")
        entries = []
        for fields in reader:
            for k in ("volume", "page", "last", "index_page", "publication_id"):
                fields[k] = int(fields[k]) if fields[k] else None
            row = Entry(**fields)
            valid = row.location in ("main", "note", "both", "indirect")
            valid &= bool(row.note) == (row.location != "main")
            valid &= bool(row.reference and row.cited and PID.fullmatch(row.pid))
            valid &= not row.index_page or 206 <= row.index_page <= 221
            valid &= not row.index_note or bool(row.index_page and row.note)
            if row.volume == 1:
                valid &= bool(row.section and not row.table and not row.date)
                valid &= 1 <= row.page <= 302 and row.last in (None, row.page + 1)
                valid &= bool(re.fullmatch(r"[IV]+(?:\.\d+)+", row.section))
            elif row.volume == 2:
                start, end, _ = TABLES[row.table]
                valid &= start <= row.page <= end and not row.section and row.last is None
            else:
                valid = False
            if not valid:
                raise ValueError(f"Check locator row {reader.line_num}")
            entries.append(row)
    if len(set(entries)) != len(entries):
        raise ValueError("Duplicate locator")
    return entries


def verify(records, entries):
    """Check exact catalogue anchors afresh. A P number alone never establishes a match."""
    anchors = {entry.anchor for entry in entries}
    hits = defaultdict(set)
    wanted = {entry.pid for entry in entries}
    museum = {}
    for row in records:
        pid = p_number(row["id"])
        inventory = row.get("museum_no", "")
        if pid in wanted:
            if pid in museum:
                raise ValueError(f"Repeated artifact {pid}")
            museum[pid] = inventory
        if (None, inventory) in anchors:
            hits[None, inventory].add(pid)
        for link in row.get("publications", ()):
            key = link["publication_id"], link.get("exact_reference")
            if key in anchors:
                if link.get("publication", {}).get("id", key[0]) != key[0]:
                    raise ValueError(f"Inconsistent publication for {pid}")
                hits[key].add(pid)
    for entry in entries:
        if hits[entry.anchor] != {entry.pid}:
            raise ValueError(f"Review {entry.anchor} for {entry.pid}, found {sorted(hits[entry.anchor])}")
    return museum


def pdf_page(volume, page):
    # One-based PDF pages, using the offsets observed on the cited pages only.
    return page + (17 if volume == 1 else 5 if page <= 13 else 8)


def url(volume, page):
    return PDF[volume] + "#page=" + str(pdf_page(volume, page))


def citation(e):
    pages = f"pp. {e.page}–{e.last}" if e.last else f"p. {e.page}"
    location = f"§{e.section}" if e.section else "table " + e.table
    parts = [("I" if e.volume == 1 else "II") + " " + pages, location]
    if e.note:
        parts.append(("nn. " if "–" in e.note else "n. ") + e.note)
    reference = ", ".join(parts) + " (" + e.cited + ")"
    via = dict(source="cdli")
    if e.publication_id:
        via.update(publication_id=e.publication_id, reference=e.reference)
    else:
        via["inventory"] = e.reference
    item = compact(dict(
        key=KEY, designation="Sallaberger 1993", abbreviation="Kultische Kalender",
        title="Der kultische Kalender der Ur III-Zeit", authors="Walther Sallaberger",
        year="1993", type="citation", reference=reference, doi=DOI,
        cdli_publication_id=1515097, volume=e.volume, page=e.page, end_page=e.last,
        pdf_page=pdf_page(e.volume, e.page), url=url(e.volume, e.page),
        section=e.section, table=e.table, footnote=e.note, location=e.location,
        topic=TABLES[e.table][2] if e.table else None, cited=e.cited, via=via,
        date_label=e.date, annotation=e.annotation, index_page=e.index_page,
        index_url=url(2, e.index_page) if e.index_page else None, index_note=e.index_note,
    ))
    if e.table == "6" and e.note == "e":
        item["registration_as_cited"] = REGISTRATIONS[e.pid]
    key = e.pid, e.volume, e.page
    if e.pid == TORONTO:
        if e.anchor != (55442, "458") or e.cited.split(" Rs.")[0] != "Toronto 652":
            raise ValueError(f"Check the manuscript reference for {TORONTO}")
        via["basis"] = "Proposed counterpart to Toronto 652"
    item["status"] = "candidate" if e.pid == TORONTO or key in DOUBTFUL else "asserted"
    issue = DOUBTFUL.get(key) or DIFFERENCES.get(key)
    if key == ("P202324", 2, 13) and e.note != "e":
        issue = None
    if e.table and e.pid == "P133633":
        issue = ("page_difference", "RevSém 11 p. 78 no. IV in the index and table, p. 77 no. 4 "
                 "in CDLI. The reference uses the explicit TÉL number.")
    return item, dict(kind=issue[0], detail=issue[1], reference=reference) if issue else None


def resources(pid, citations):
    seen = set()
    for item in citations:
        if item.get("volume") != 1 or item["status"] != "asserted":
            continue
        for page in range(item["page"], item.get("end_page", item["page"]) + 1):
            key = pid, page
            passage = READINGS.get(key) or TRANSLITERATIONS.get(key)
            if not passage or key in seen:
                continue
            seen.add(key)
            info = dict(scope="excerpt", url=url(1, page), work=KEY, passage=passage,
                        rights="Link only. Walter de Gruyter, 1993.",
                        credit=f"Walther Sallaberger, Der kultische Kalender der Ur III-Zeit I, p. {page}")
            yield dict(info, kind="transliteration", language="sux")
            if key in READINGS:
                yield dict(info, kind="translation", language="de")


def build(records, entries):
    museum = verify(records, entries)
    links, issues = defaultdict(list), defaultdict(list)
    for e in entries:
        item, issue = citation(e)
        links[e.pid].append(item)
        if issue:
            issues[e.pid].append(issue)
    for pid in sorted(links):
        if pid in CONTEXT:
            issues[pid].append(dict(kind="regional_context", detail=CONTEXT[pid]))
        if pid == TORONTO:
            issues[pid].append(dict(
                kind="possible_equivalence", url="https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=061008",
                detail=TORONTO_BASIS + " Compare the quantities in reverse i′ 7–10 and Bu-ga in ii′ 11–14. "
                "The indexed copy of ZA 91 p. 87 has differing inventory and month readings."))
        if number := CONCORDANCES.get(pid):
            source, = [p for p in links[pid] if p.get("table") in ("56", "57")]
            if not source["cited"].endswith(f"(= ITT 5 {number})"):
                raise ValueError(f"Check concordance on {pid}")
            links[pid].append(dict(
                key="cdli:18567", designation="ITT 5", reference=number, type="cited_edition",
                status="asserted", basis="Sallaberger 1993, " + source["reference"], url=source["url"],
            ))
        status = "asserted" if any(p["status"] == "asserted" for p in links[pid]) else "candidate"
        yield compact(dict(
            source="sallaberger", source_id=pid, url="https://doi.org/" + DOI, status=status,
            basis=TORONTO_BASIS if pid == TORONTO else
                  "Exact CDLI edition and reference or museum number, checked for uniqueness in this corpus.",
            publications=links[pid], issues=issues[pid], resources=list(resources(pid, links[pid])),
            details=compact(dict(scope="scholarly_citation", cdli_museum_no=museum[pid])),
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/sallaberger.jsonl.gz")
    parser.add_argument("--volume1", type=Path, help="optionally check the consulted LMU PDF")
    parser.add_argument("--volume2", type=Path, help="optionally check the consulted LMU PDF")
    args = parser.parse_args()
    for volume, path in enumerate([args.volume1, args.volume2], 1):
        if path and sha(path) != SHA256[volume]:
            raise ValueError(f"Unexpected source PDF for volume {volume}")
    entries = load()
    count = write(args.output, build(read(args.cdli), entries))
    print(count, "Girsu records linked to", len(entries), "Sallaberger citations")


if __name__ == "__main__":
    main()
