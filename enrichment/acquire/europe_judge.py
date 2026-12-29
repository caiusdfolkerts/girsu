"""Source-specific identification and dating evidence from Zólyomi's prosopography."""
import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write
from .europe_checks import matches

SOURCE = "europe_judge"
CREDIT = "Gábor Zólyomi"
URL = "https://www.academia.edu/34428312/The_Secret_Life_of_Lu_Ningirsu_the_Judge"
PUB = dict(key="cdlb:2017:2", year="2017", designation="CDLB 2017:2", authors=CREDIT,
           title="The Secret Life of Lu-Ningirsu, the Judge", type="discussion", url=URL)


class Citation(NamedTuple):
    inventory: str
    cited: str
    location: str
    observation: str
    table: int | None = None
    chronology: str | None = None
    seal: str | None = None
    issue: str | None = None


# Table 4 row numbers are explicit. Source dating estimates stay separate
# from the date formulae. No reconstructed identity is used for matching.
ITEMS = {
    108394: Citation("BM 017745", "BM 17745", "p. 5 §6.1(iii)", "The author probably excludes this namesake."),
    108802: Citation("AO 24074", "DAS 2", "pp. 1, 3–4 §§2.1, 5.1, Table 1", "Judicial bulla, seal 2",
                     18, "not earlier than ŠS 7", "S006024"),
    108808: Citation("AO 24076", "DAS 10", "pp. 1, 3–4 §§2.1, 5.1, Table 1", "Judicial bulla, seal 2",
                     19, "not earlier than ŠS 7", "S006024"),
    109047: Citation("AO 27521", "DAS 332bis", "p. 4 Table 2", "Third judge on a three-person panel",
                     10, "before ŠS 9"),
    116340: Citation("BM 017882", "MVN 12, 78", "p. 5 §7.3(i)", "Lu-dingira and Lu-Baba, possible relatives",
                     seal="S002802", issue="The publication cites S002802. CDLI associates S002803, also found on Rochester 216."),
    122928: Citation("NYPLC 293", "NYPL 391", "p. 3 §4.2", "Ration list (?) and possible Namnun official",
                     27, "IS 2", issue="The cited obverse ii 5 differs from the name at reverse i 7 in the CDLI reading. "
                                       "The association of that individual with the judge remains open."),
    127759: Citation("MAH 16520", "MAH 16520", "p. 6 §7.4", "Balanced account of Lu-Baba, son of Ur-gigir",
                     chronology="Š 43"),
    128320: Citation("MAG 54.58.16", "Rochester 216", "p. 6 §7.3(ii)", "Lu-dingira and Lu-Baba, possible relatives",
                     seal="S002803"),
    128584: Citation("AO 24077", "RTC 431", "pp. 1, 3–4 §§2.1, 5.1, Table 1", "Judicial bulla, seal 3",
                     26, "IS 1–2", "S005950"),
    129800: Citation("BM 016136", "SNAT 26", "p. 6 §7.4", "Recorded receipt by Lu-Baba, son of Ur-gigir",
                     chronology="Š 43, month v"),
    142562: Citation("VAT 12823", "VAT 12823", "p. 4 Table 2", "Third judge on a three-person panel, ditila (?)",
                     13, "before ŠS 9"),
    202492: Citation("BM 028850", "BM 28850", "pp. 2–4 §§3.1, 5.1, Table 1", "Judicial bulla, seal 1",
                     17, "ŠS 7–9", "S003158"),
    249038: Citation("Bod B 020", "AAICAB 1/3 pl. 204, Bod B 20 (127)", "p. 5 §7.2",
                     "Lu-Ningirsu as intermediary for his father", 6, "ŠS 6, intercalary month xi"),
    283834: Citation("BM 023335", "Nisaba 7, 30", "p. 3 §4.1", "Balanced account, possible Namnun brewer",
                     16, "ŠS 9", "S003183"),
    283847: Citation("BM 025191", "Nisaba 7, 43", "p. 3 §4.2", "Balanced account (?), possible Namnun official",
                     30, "IS 3"),
    317349: Citation("BM 016046", "BPOA 1, 33", "p. 5 §7.1", "Lu-Ningirsu as intermediary for his father",
                     28, "IS 2"),
    318887: Citation("BM 019472", "BM 19472", "p. 2 n. 3", "Molina's 16 March 2017 collation distinguishes a namesake",
                     seal="S003172", issue="The note cites IS 3, month ii. The CDLI date refers to Amar-Suen."),
    375914: Citation("BM 095539", "BM 95539", "p. 4 Table 2 and n. 18", "Third judge on a three-person panel",
                     9, "ŠS 8"),
}
REFERENCES = {
    108802: (16269, "2"), 108808: (16269, "10"), 109047: (16269, "332bis"),
    116340: (23579, "78"), 122928: (29986, "391"), 128320: (35297, "216"),
    128584: (1648732, "431"), 129800: (36935, "26"), 249038: (1785906, ". 204, Bod B 20 (127)"),
    283834: (54456, "30"), 283847: (54456, "43"), 317349: (110425, "33"),
}


def check(row):
    pid = row["id"]
    item = ITEMS[pid]
    if row["museum_no"] != item.inventory:
        raise ValueError(f"Check inventory for {p_number(pid)}")
    if pid in REFERENCES:
        work, ref = REFERENCES[pid]
        if sum(p["publication_id"] == work and p["publication"]["id"] == work
               and p["entity_id"] == pid and p.get("exact_reference") == ref
               and p["publication_type"] == "primary" for p in row["publications"]) != 1:
            raise ValueError(f"Check edition for {p_number(pid)}")
    if item.seal:
        expected = "S002803" if pid == 116340 else item.seal
        if expected not in {s["seal_no"] for s in row["seals"]}:
            raise ValueError(f"Check seal for {p_number(pid)}")
    if pid == 122928 and not matches(row, "lu2-[{d}]nin#-gir2-su nin-gu-la"):
        raise ValueError("Check NYPL 391 reading")


def record(pid):
    item = ITEMS[pid]
    loc = item.location + (f"; p. 7 Table 4, item {item.table}" if item.table else "")
    details = compact(dict(retrieved="2026-12-27", source_credit=CREDIT,
                           rights="© Cuneiform Digital Library Initiative. Link only.",
                           cited_as=item.cited, observation=item.observation,
                           table_4_item=item.table, author_chronology=item.chronology,
                           cited_seal=item.seal))
    if item.table in (10, 13, 17, 18, 19, 26):
        details.update(chronology_basis="Editorial estimate based on panel composition and chronology",
                       date_status="candidate")
    if item.table in (16, 27, 30):
        details["identity_status"] = "candidate"
    issues = [dict(kind="source_review", detail=item.issue)] if item.issue else []
    return compact(dict(source=SOURCE, source_id=p_number(pid), status="asserted",
                        basis="Exact cited edition and inventory" if pid in REFERENCES else "Exact cited inventory",
                        url=URL, publications=[dict(PUB, reference=f"{loc}, {item.cited}")],
                        details=details, issues=issues))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    found = set()
    for row in read(args.cdli):
        if row["id"] in ITEMS:
            check(row)
            if row["id"] in found:
                raise ValueError("Repeated catalogue item")
            found.add(row["id"])
    if found != ITEMS.keys():
        raise ValueError("Missing cited tablet")
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", (record(pid) for pid in sorted(found))), SOURCE)


if __name__ == "__main__":
    main()
