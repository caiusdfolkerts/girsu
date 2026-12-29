"""Item-specific citations and readings in Reid, IRSH 68:S31 (2023), pp. 15–32."""
import argparse
from pathlib import Path

from ..common import ROOT, p_number, read, write

DOI = "10.1017/S0020859022000864"
ARTICLE = "https://doi.org/" + DOI
PDF = ("https://www.cambridge.org/core/services/aop-cambridge-core/content/view/"
       "63F85846BCF0661180D19F3ECE24864F/S0020859022000864a.pdf/"
       "punishment-for-the-coercion-of-labour-during-the-ur-iii-period.pdf")
# Museum number, earlier publication ID, exact text reference, printed page,
# note and passage in Reid.
REFERENCES = {
    "FLP 2029": (24089, "242", 22, "34", "MVN 13, 242"),
    "SM 1899.02.034": (17696, "8", 22, "34", "HSS 4, 8"),
    "OIM A32029": (17304, "HLC 374 (pl. 141)", 30, "70–71", "HLC 374, pl. 141"),
    "BM 014313": (16084, "pl. 24-25, BM 014313", 30, "72", "CT 10, pl. 24"),
}


def collect(cdli):
    rows = {}
    for record in read(cdli):
        mark = record.get("museum_no")
        if mark not in REFERENCES:
            continue
        work, number, page, note, cited = REFERENCES[mark]
        if mark in rows or not any(r["publication_id"] == work and r.get("exact_reference") == number
                                   for r in record["publications"]):
            raise ValueError(f"Check Reid concordance at {mark}")
        url = f"{PDF}#page={page - 14}"
        locator = f"p. {page}, n. {note}, {cited}"
        publication = dict(key=f"doi:{DOI}", doi=DOI,
                           title="Punishment for the Coercion of Labour during the Ur III Period",
                           authors="J. Nicholas Reid", year="2023", designation="IRSH 68:S31",
                           reference=locator, url=url, type="discussion")
        row = dict(source="american_reid", source_id=p_number(record["id"]), status="confirmed", url=url,
                   basis="Reid’s inventory and earlier edition agree with the CDLI record.",
                   publications=[publication])
        if mark == "FLP 2029":
            row["details"] = dict(subject="More than 140 Amorite men working as millers, Amar-Suen 2.",
                                  cited_study="Heimpel, Kaskal 6 (2009), p. 45")
            row["issues"] = [dict(kind="repository_name",
                                  detail="The note calls the repository the Free Library of Pennsylvania. "
                                         "CDLI identifies the Free Library of Philadelphia.")]
        elif mark == "SM 1899.02.034":
            row["details"] = dict(subject="Blind men working as millers.",
                                  cited_study="Heimpel, Kaskal 6 (2009), p. 45")
        elif mark == "OIM A32029":
            if not record["dates_referenced"].startswith("Šulgi.48.05.15"):
                raise ValueError("Check HLC 374 date")
            row["details"] = dict(date="Šulgi 48, month 5, day 15",
                                  subject="Women replacing absent husbands or brothers in the workforce.",
                                  reading="Reid discusses Maekawa’s reconstruction and proposes a reading "
                                          "involving weapons in rev. ii 6, by comparison with CT 10 pl. 24.")
            row["resources"] = [
                dict(kind="translation", locator="p. 30, rev. i 4–16 and ii 6", url=url, credit="J. Nicholas Reid"),
                dict(kind="transliteration", locator="p. 30 n. 71, rev. i 4–16 and ii 6", url=url,
                     credit="K. Maekawa, discussed by J. Nicholas Reid")]
        rows[mark] = row
    if rows.keys() != REFERENCES.keys():
        raise ValueError("Check missing Reid citations")
    rows["OIM A32029"]["relations"] = [dict(
        kind="compared_with", status="asserted", identity_merge=False, target=rows["BM 014313"]["source_id"],
        evidence="Reid 2023 p. 30 nn. 71–72 compares CT 10 pl. 24 with HLC 374 rev. ii 6.",
        url=rows["OIM A32029"]["url"])]
    return sorted(rows.values(), key=lambda row: row["source_id"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/american_reid.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, collect(args.cdli)))


if __name__ == "__main__":
    main()
