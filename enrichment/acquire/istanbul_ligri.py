"""Lafont’s Ligri dossier, with independent checks against the archived CDLI records."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re
from html.parser import HTMLParser
import gzip

from ..common import ROOT, compact, p_number, read, write
from .istanbul import publications

URL = "https://cdli.earth/articles/cdlb/2002-3"
DIGEST = "c513fe5b6f43185ce177cc1503b91232fe9362b0b8eb97fca48543894729aa67"
BOOK = dict(
    key="cdlb:2002-3", title="The Toponym Ligriᵏⁱ", authors="Bertrand Lafont",
    year="2002", publication_date="2002-09-11", designation="CDLB 2002:3",
    journal="Cuneiform Digital Library Bulletin", type="citation",
    credit="Bertrand Lafont. © Cuneiform Digital Library Initiative",
    rights="CC BY 4.0", rights_url="https://creativecommons.org/licenses/by/4.0/",
)
# §3 row, printed date, reference, P number, archived museum, CDLI edition and locator.
# None is a reference in the article that is outside the present corpus.
TABLE = (
    (1, "SH46/xi/-", "ZA 91, 209", 212399, "ÄS 1208", 56920, "209"),
    (2, "SS1/xi/23", "TCTI 3, 5469", 501557, "Ist L 05469", 223528, "05469"),
    (3, "SS2/iv/03", "TCTI 3, 6217", 501976, "Ist L 06217", 223528, "06217"),
    (4, "SS2/iv/04", "TCTI 2, 3322", 132566, "Ist L 03322", 39298, "3322"),
    (5, "SS2/iv/08", "TCTI 2, 3243", 132491, "Ist L 03243", 39298, "3243"),
    (6, "SS2/iv/10", "TCTI 1, 660", 110529, "Ist L 00660", 1648545, "660"),
    (7, "SS2/iv/14", "TCTI 3, 5109", 111112, "Ist L 05109", None, None),
    (8, "SS2/iv/15", "TCTI 2, 3319", 132563, "Ist L 03319", 39298, "3319"),
    (9, "SS2/iv/16", "TCTI 2, 3657", 132868, "Ist L 03657", 39298, "3657"),
    (10, "SS2/iv/18", "TCTI 1, 699", 110568, "Ist L 00699", 1648545, "699"),
    (11, "SS2/iv/26", "TCTI 2, 3671", 132881, "Ist L 03671", 39298, "3671"),
    (12, "SS2/iv/29", "TCTI 3, 5016", 501225, "Ist L 05016", 223528, "05016"),
    (13, "SS2/v/01", "TCTI 3, 5048", 501247, "Ist L 05048", 223528, "05048"),
    (14, "SS2/v/02", "SAT 1, 149", 131258, "BM 021280", 38258, "149"),
    (15, "SS2/v/03", "TCTI 3, 5068", 501259, "Ist L 05068", 223528, "05068"),
    (16, "SS2/v/11", "TCTI 3, 5190", 501345, "Ist L 05190", 223528, "05190"),
    (17, "SS2/v/14", "HLC 3, 296 (pl. 128)", 110168, "OIM A31956", 17304, "HLC 296 (pl. 128)"),
    (18, "SS2/v/20!", "TEL 40", 133547, "Ist L — ?", 40641, "40"),
    (19, "SS2/v/21", "TCTI 3, 5203", 501356, "Ist L 05203", 223528, "05203"),
    (20, "SS2/v/22", "TCTI 1, 648", 110517, "Ist L 00648", 1648545, "648"),
    (21, "SS2/v/23", "TCTI 2, 4141", 133311, "Ist L 04141", 39298, "4141"),
    (22, "SS2/v/26", "MVN 13, 381", 117153, "FLP 0279", 24089, "381"),
    (23, "SS2/v/27", "TCTI 3, 6252", 502003, "Ist L 06252", 223528, "06252"),
    (24, "SS2", "BM 105359", None, None, None, None),
    (25, "No date", "DCS 64", None, None, None, None),
    (26, "No date", "TSU 108 iv 13", None, None, None, None),
    (27, "No date", "SET 297 ii 4 (= ASJ 8, 343)", 129706, "RC 0926", 36573, "297"),
    (28, "No date", "Unpublished YBC text in Yale", None, None, None, None),
)

# Cross-checks against CDLI, retaining the edition’s own line numbering.
LINES = {
    1: "obv. 2", 4: "rev. 1", 5: "rev. 3", 6: "rev. 3", 8: "rev. 3",
    9: "rev. 2", 10: "rev. 3", 11: "rev. 3", 14: "rev. 2", 17: "rev. 3",
    18: "rev. 2", 20: "rev. 3", 21: "rev. 2", 22: "rev. 2", 27: "obv. ii 5",
}
OLDER_READING = {4, 5, 6, 9, 10, 11, 14, 18, 20, 21}
DAY_ANCHOR = {6: "rev. 4", 10: "rev. 4", 18: "rev. 7", 20: "rev. 8"}
DIFFERENCES = {
    1: "The study gives month xi without marking intercalation. CDLI specifies the intercalary month.",
    7: "CDLI gives TCTI 3 only in the designation. The publication links are to ITT 3. "
       "Its transcription field has a note about the tablet's location and no numbered lines.",
    8: "The study gives a plural ending for the Ligri group. The CDLI reading lacks that ending.",
    18: "CDLI and BDTNS give day 02. The study marks day 20 with an exclamation point. "
        "The CDLI reverse line 7 also gives 20.",
    27: "The study cites SET 297 ii 4 and ASJ 8 p. 343. CDLI places the term at obverse ii 5, "
        "with an ASJ 8 reference to p. 342. The location determinative is restored.",
}


class TableReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lines = []
        self.line = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.line = []

    def handle_data(self, data):
        if self.line is not None:
            self.line.append(data)

    def handle_endtag(self, tag):
        if tag == "tr":
            self.lines.append(" ".join(" ".join(self.line).split()).replace(" !", "!"))
            self.line = None


def audit_article(path):
    data = gzip.open(path, "rb").read() if path.suffix == ".gz" else path.read_bytes()
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("Check article version")
    reader = TableReader()
    reader.feed(data.decode())
    numbered = [line for line in reader.lines if re.match(r"[0-9]+\.", line)]
    if len(numbered) != len(TABLE) or len(reader.lines) != 31:
        raise ValueError("Unexpected table length")
    for row, (number, date, cited, *_) in zip(numbered, TABLE):
        if not row.startswith(f"{number}. {date} ") or cited not in row:
            raise ValueError(f"Check article row {number}")
    if not any("TSU 108 vii 13" in line for line in reader.lines):
        raise ValueError("Missing second reference on no. 26")


def labels(number):
    if number == 1:
        return ["people of Ligri"]
    if number == 2:
        return ["people of Huhnuri", "people of Marhaši", "people of Ligri"]
    if number == 27:
        return ["people of Ligri"]
    labels = ["people of Ligri"]
    if number != 6:
        labels.insert(0, "palace personnel")
    if 14 <= number <= 23:
        labels.insert(0, "Nanše-kam")
    if 16 <= number <= 23:
        labels.append("cupbearers")
    return labels


def compare(number):
    findings = []
    if number in DIFFERENCES:
        kind = {1: "intercalation", 7: "edition_designation", 8: "form_difference",
                18: "day_difference", 27: "locator_difference"}[number]
        findings.append(dict(kind=kind, detail=DIFFERENCES[number]))
    if number in OLDER_READING:
        findings.append(dict(
            kind="reading_difference",
            detail="Lafont retracts his earlier interpretation of the signs in §1. "
                   "This record's CDLI transcription retains the earlier segmentation.",
        ))
    if number in DAY_ANCHOR and number != 18:
        findings.append(dict(
            kind="day_omitted",
            detail="CDLI metadata leaves the day at 00. The CDLI inscription supports the day cited by Lafont.",
        ))
    if number == 17:
        findings.append(dict(
            kind="collection_history",
            detail="Lafont’s group summary counts two tablets in Pennsylvania. CDLI lists the Haverford tablet in Chicago.",
        ))
    return findings


def build(records):
    wanted = {row[3] for row in TABLE if row[3]}
    checked = {}
    for row in records:
        pid = row["id"]
        if pid in wanted:
            if pid in checked:
                raise ValueError(f"Duplicate CDLI record {pid}")
            checked[pid] = row
    if set(checked) != wanted:
        raise ValueError("Missing Lafont references")
    for number, date, cited, pid, museum, pub, ref in sorted(TABLE, key=lambda x: x[3] or 0):
        if pid is None:
            continue
        row = checked[pid]
        if row["museum_no"] != museum or (pub and ref not in publications(row).get(pub, ())):
            raise ValueError(f"Check museum and edition of {pid}")
        if number == 7 and (row["designation"] != "TCTI 3, 05109" or
                            set(publications(row).get(18242, ())) != {"5109", "05109"}):
            raise ValueError("Check designation of 5109")
        atf = (row.get("inscription") or {}).get("atf")
        if number in LINES and atf is not None:
            if ("i3-gal2 iri" if number in OLDER_READING else "ig-ri2") not in atf:
                raise ValueError(f"Review CDLI reading for {pid}")
        if number in DAY_ANCHOR and atf is not None:
            day = {6: "1(u)", 10: "1(u) 8(disz)", 18: "2(u)", 20: "2(u) 2(disz)"}[number]
            if f"u4 {day}-kam" not in atf:
                raise ValueError(f"Review CDLI day for {pid}")
        status = "candidate" if number == 7 else "asserted"
        citation = compact(dict(
            **BOOK, reference=f"§3 no. {number} ({cited})", cited=cited,
            url=URL, section="3", table_number=number, cdli_publication_id=pub,
            cdli_reference=ref, status=status,
        ))
        details = compact(dict(
            scope="scholarly_citation", cdli_museum_no=museum, study_date=date,
            cdli_date=row.get("dates_referenced"), recipients=labels(number),
            cdli_passage=LINES.get(number), cdli_day_passage=DAY_ANCHOR.get(number),
            group="Lafont’s Tello dossier, §6" if 2 <= number <= 23 else None,
            proposed_edition="TCTI 3, in preparation in 2002" if cited.startswith("TCTI 3") else None,
        ))
        basis = "Exact CDLI edition reference and inventory."
        if number == 7:
            basis = "CDLI designation and inventory agree. No TCTI 3 link in the publication list."
        if number == 18:
            basis = "Unique TÉL number and day in the CDLI inscription. No numeric inventory."
        yield compact(dict(
            source_id=p_number(pid), source="istanbul_ligri", status=status,
            basis=basis, url=URL, publications=[citation], details=details,
            issues=compare(number),
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--article", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_ligri.jsonl.gz")
    args = parser.parse_args()
    if args.article:
        audit_article(args.article)
    print(write(args.output, build(read(args.cdli))), "records")


if __name__ == "__main__":
    main()
