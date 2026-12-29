"""Reconcile earlier editions cited in Notizia's catalogue of travel expenses."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, atf_profile, compact, normalize, p_number, read, write

SOURCE = "https://www.academia.edu/432544/I_testi_dei_messaggeri_da_%C4%9Cirsu_Laga%C5%A1_della_Terza_Dinastia_di_Ur"
TITLE = "I testi dei messaggeri da Ĝirsu-Lagaš della Terza Dinastia di Ur"
# Chapter 6, printed pp. 111–161. Hand-reviewed bibliography and date facts.
# Keys within a tuple are Notizia's short citation, CDLI's exact reference,
# then (date notation, page, ...). Several texts have divergent dates.
REFERENCES = {
    "P108852": ("DAS 70", "70", ("-/x/-", 125)),
    "P108856": ("DAS 75", "75", ("-/ii/28", 160)),
    "P108861": ("DAS 83", "83", ("-/xidiri/30", 127, 142, 157)),
    "P108862": ("DAS 85", "85", ("-/ix/24", 146)),
    "P108863": ("DAS 86", "86", ("[x]/[x]/[x]", 130)),
    "P108878": ("DAS 110", "110", ("AS 9/vi/-", 117)),
    "P108891": ("DAS 126", "126", ("-/xi/9", 140), ("-/xidiri/9", 156)),
    "P108894": ("DAS 129", "129", ("-/ix/3", 117)),
    "P108900": ("DAS 137", "137", ("-/xidiri/19", 127, 130, 155)),
    "P108904": ("DAS 144", "144", ("-/i/30", 157)),
    "P108905": ("DAS 145", "145", ("-/xidiri/28", 122)),
    "P108908": ("DAS 149", "149", ("-/ii/15", 152)),
    "P108909": ("DAS 150", "150", ("-/xidiri/[x]", 130, 155)),
    "P108912": ("DAS 154", "154", ("-/xidiri/16", 156, 158)),
    "P108914": ("DAS 156", "156", ("-/ix/12", 144)),
    "P108915": ("DAS 157", "157", ("-/ix/22", 151)),
    "P108919": ("DAS 165", "165", ("-/ix/1", 130, 156)),
    "P108920": ("DAS 166", "166", ("-/ix/4", 140)),
    "P108922": ("DAS 168", "168", ("-/iii/7", 129, 133)),
    "P108923": ("DAS 169", "169", ("-/xidiri/23", 130, 156, 157, 158)),
    "P108924": ("DAS 170", "170", ("[x]/[vii]/[x]", 139)),
    "P108925": ("DAS 171", "171", ("-/ii/5", 128, 157)),
    "P108926": ("DAS 172", "172", ("-/ii/12", 115)),
    "P108927": ("DAS 174", "174", ("-/ii/22", 128, 157)),
    "P108928": ("DAS 175", "175", ("-/ii/14", 135)),
    "P108929": ("DAS 177", "177", ("-/ix/21", 157)),
    "P108932": ("DAS 180", "180", ("-/xidiri/5", 118, 141)),
    "P108933": ("DAS 181", "181", ("-/ii/6", 128)),
    "P108934": ("DAS 182", "182", ("-/iii/22", 115, 155, 156, 158, 160)),
    "P108935": ("DAS 183", "183", ("-/ix/23", 146, 151, 156)),
    "P108936": ("DAS 184", "184", ("-/ii/7", 128)),
    "P108938": ("DAS 187", "187", ("-/xidiri/13", 151, 156, 160)),
    "P108939": ("DAS 189", "189", ("-/iii/12", 152)),
    "P108940": ("DAS 191", "191", ("-/viii/29", 114, 154, 156, 157)),
    "P108941": ("DAS 192", "182", ("-/ix/9", 112, 145, 151)),
    "P108943": ("DAS 195", "195", ("-/ix/6", 133)),
    "P108944": ("DAS 196", "196", ("-/ii/5", 152, 160)),
    "P108945": ("DAS 197", "197", ("-/ii/10", 136, 141, 152)),
    "P108946": ("DAS 199", "199", ("-/ii/3", 128, 136, 157), ("-/ii/2", 141)),
    "P108947": ("DAS 200", "200", ("-/ix/2", 130)),
    "P108948": ("DAS 201", "201", ("-/xi/24", 146)),
    "P108949": ("DAS 202", "202", ("-/ii/22", 128, 144)),
    "P108950": ("DAS 203", "203", ("-/xidiri/2", 156)),
    "P109336": ("Hilprecht, 4", "140 4", ("-/xidiri/24", 126)),
    "P109337": ("Hilprecht, 5", "140 5", ("-/i/-", 129)),
    "P127673": ("RA 19, 2", "039 002", ("-/ii/[x]", 114, 116, 153)),
    "P127674": ("RA 19, 3", "039 003", ("-/iv/7", 139)),
    "P127675": ("RA 19, 4", "039 004", ("-/ii/29", 113, 129)),
    "P127676": ("RA 19, 6", "039 006", ("-/v/10", 117)),
    "P127677": ("RA 19, 9", "039 009", ("-/iv/14?", 115, 144, 156)),
    "P127678": ("RA 19, 11", "039 011", ("-/-/-", 120, 144)),
    "P127679": ("RA 19, 12", "039 012", ("-/v/-", 159)),
    "P127680": ("RA 19, 18", "040 018", ("-/v/-", 124)),
    "P127681": ("RA 19, 19", "040 019", ("-/vi/16", 131)),
    "P127682": ("RA 19, 20", "040 020", ("-/iii/26", 113, 123)),
    "P127683": ("RA 19, 21", "040 021", ("-/[x]/19", 147)),
    "P127684": ("RA 19, 25", "040 025", ("-/vii/8", 130)),
    "P127686": ("RA 19, 35", "040 035", ("-/iv/22", 116)),
    "P127687": ("RA 19, 39", "040 039", ("-/ii/24", 129, 144)),
    "P127688": ("RA 19, 42", "041 042", ("-/viii/-", 122, 130, 131)),
    "P127689": ("RA 19, 45", "041 045", ("[x]/[x]/[x]", 154)),
    "P127690": ("RA 19, 46", "041 046", ("-/vii/", 149)),
    "P127691": ("RA 19, 46 A", "041 046a", ("-/xii/-", 122, 124, 129)),
    "P127692": ("RA 19, 50", "041 050", ("-/ix/-", 130)),
    "P127693": ("RA 19, 51", "041 051", ("-/iii/9", 115, 122, 133)),
    "P127695": ("RA 19, 57", "041 057", ("-/iii/26", 128), ("-/iii/25", 143)),
    "P127696": ("RA 19, 59", "041 059", ("-/vii/-", 126)),
    "P127698": ("RA 19, 65", "042 065", ("-/vi/-", 160)),
    "P127699": ("RA 19, 73", "042 073", ("-/v/-", 119, 160)),
    "P127700": ("RA 19, 80", "042 080", ("-/x/26", 157)),
    "P127702": ("RA 19, 85", "042 085", ("-/vi/-", 153)),
    "P127704": ("RA 19, 88", "042 088", ("-/iv/16", 161)),
    "P127706": ("RA 19, 90", "042 090", ("-/x/-", 158)),
    "P127713": ("RA 19, 111", "043 111", ("-/x/-", 127, 160)),
    "P127717": ("RA 19, 118", "044 118", ("-/iv/9", 139)),
    "P127718": ("RA 19, MIO 10543", "044 MIO 10543", ("-/xi/-", 131)),
    "P128485": ("RTC 332", "332", ("-/x/6", 156)),
    "P128486": ("RTC 333", "333", ("-/ix/-", 146)),
    "P128487": ("RTC 334", "334", ("-/xii/-", 126)),
    "P128488": ("RTC 335", "335", ("-/iv/-", 120)),
    "P128489": ("RTC 336", "336", ("-/v/-", 126)),
    "P128491": ("RTC 338", "338", ("-/xidiri/-", 141)),
    "P128492": ("RTC 339", "339", ("-/vii/-", 160)),
    "P128493": ("RTC 340", "340", ("-/x/-", 148)),
    "P128494": ("RTC 341", "341", ("-/iv/-", 147)),
    "P128495": ("RTC 342", "342", ("-/iv/-", 134)),
    "P128496": ("RTC 343", "343", ("-/iv/-", 134)),
    "P128497": ("RTC 344", "344", ("-/vi/-", 157)),
    "P128500": ("RTC 347", "347", ("-/xi/-", 158)),
    "P128502": ("RTC 349", "349", ("-/viii/-", 113)),
    "P128503": ("RTC 350", "350", ("-/iv/12", 113, 120, 154)),
    "P128504": ("RTC 351", "351", ("-/ix/-", 149)),
    "P128505": ("RTC 352", "352", ("-/v/-", 156)),
    "P128506": ("RTC 353", "353", ("-/xi/-", 124, 132, 140)),
    "P128507": ("RTC 354", "354", ("-/xii/-", 137)),
    "P128508": ("RTC 355", "355", ("-/i/-", 136)),
    "P128529": ("RTC 376", "376", ("-/iv/-", 138)),
    "P128531": ("RTC 378", "378", ("AS 9/ix/-", 148)),
    "P128533": ("RTC 380", "380", ("AS 8/xii/-", 114)),
    "P128540": ("RTC 387", "387", ("-/xidiri/16", 156, 157, 158), ("-/xidiri/-", 159)),
    "P128541": ("RTC 388", "388", ("-/ii/1", 157)),
    "P128543": ("RTC 390", "390", ("-/xidiri/10", 116, 141, 156)),
    "P128544": ("RTC 391", "391", ("-/-/18", 138, 146)),
    "P128545": ("RTC 392", "392", ("-/ix/10", 146, 151)),
    "P128546": ("RTC 393", "393", ("-/xidiri/24", 130, 142, 146, 156, 157, 158)),
    "P128547": ("RTC 394", "394", ("-/ix/3", 140)),
    "P128548": ("RTC 395", "395", ("-/ix/25", 156)),
    "P128550": ("RTC 397", "397", ("-/ii/11", 136, 141, 157)),
}

# Delimit the disagreements without assigning a preferred calendar date.
DATES = {
    "P108891": ("00.00.11d.09 (intercalated)", "Month xi on p. 140 and xidiri on p. 156."),
    "P108894": ("00.00.03.09", "Month ix day 3 on p. 117. CDLI gives month 3 day 9."),
    "P108926": ("00.00.02.22", "Day 12 on p. 115. CDLI catalogue gives 22."),
    "P108940": ("00.00.08.28", "Day 29 on pp. 114, 154, 156, 157. CDLI catalogue gives 28."),
    "P108946": ("00.00.02.03", "Day 2 on p. 141 differs from day 3 on pp. 128, 136 and 157."),
    "P127695": ("00.00.03.27", "Day 26 on p. 128 and 25 on p. 143. CDLI gives 27."),
    "P128491": ("00.00.11.02", "Intercalary month xi on p. 141. CDLI gives regular month 11."),
}

# Day numerals read in CDLI's ATF at the indicated lines. No text reproduced.
DAY_CHECKS = {
    "P108926": (2363856, "19e36d4c81063bc75085bd29b9478d975b6083ac4d67863c1b8862008d610675",
                "reverse 10", 12),
    "P108940": (2263347, "b585246c725df7fbd934a53f2349aa18633badcc23d71366ec75a3edaf5ab0fe",
                "reverse 14", 28),
}


def locator(citation, ref):
    if citation.startswith("DAS "):
        return 16269, citation
    if citation.startswith("RTC "):
        return 1648732, citation
    if citation.startswith("Hilprecht, "):
        page, no = ref.split()
        if citation != f"Hilprecht, {no}":
            raise ValueError(citation)
        return 16770, f"Studies Hilprecht, p. {page} no. {no}"
    if citation.startswith("RA 19, "):
        page, number = ref.split(" ", 1)
        if number.startswith("MIO "):
            printed, label = number, number
        else:
            printed = number.lstrip("0").replace("a", " A")
            label = "no. " + number.lstrip("0")
        if citation != f"RA 19, {printed}":
            raise ValueError(citation)
        return 34975, f"RA 19, p. {int(page)} {label}"
    raise ValueError(citation)


def checked(item, epsd, louvre):
    pid = p_number(item["id"])
    citation, ref, *dates = REFERENCES[pid]
    key, label = locator(citation, ref)
    if (key, ref) not in {(p["publication_id"], p.get("exact_reference")) for p in item["publications"]}:
        raise ValueError(f"{pid} CDLI publication changed")
    if (epsd["source_id"] != pid or normalize(label) not in
            {normalize(s) for s in epsd["details"]["designation"].split(" = ")}):
        raise ValueError(f"{pid} ePSD2 publication changed")
    if key in (16269, 1648732):
        if normalize(item["designation"]) != normalize(citation):
            raise ValueError(f"{pid} designation differs")
        if pid != "P108941" and citation.split()[-1] != ref:
            raise ValueError(f"{pid} edition number differs")
    distinct_pages = sorted({p for _, *pages in dates for p in pages})
    reference = ("p. " if len(distinct_pages) == 1 else "pp. ") + ", ".join(map(str, distinct_pages))
    pub = dict(key="cdli:110576", type="discussion", designation="Nisaba 22", title=TITLE,
               authors="Palmiro Notizia", year="2009", reference=reference, url=SOURCE)
    details = dict(
        section="6", checked="2026-12-26", cited_publication=f"cdli:{key}",
        cited_label=citation, cdli_reference=ref, oracc_url=epsd["url"],
        oracc_designation=epsd["details"]["designation"],
        date_observations=[dict(notation=date, pages=pages) for date, *pages in dates],
        rights="Bibliographic and date facts only. See the linked publication for rights.",
    )
    issues = []
    if pid in DATES:
        expected, explanation = DATES[pid]
        if expected != item["dates_referenced"]:
            raise ValueError(f"Check revised date for {pid}")
        details["cdli_date"] = expected
        issues.append(dict(kind="date_reading_difference", detail=explanation))
    if pid in DAY_CHECKS:
        number, expected, position, day = DAY_CHECKS[pid]
        inscription = item["inscription"]
        profile = inscription.get("profile") or atf_profile(inscription["atf"])
        if number != inscription["id"] or expected != profile["numbered_sha256"]:
            raise ValueError(f"Check the day in the changed CDLI inscription for {pid}")
        details["cdli_atf_check"] = dict(inscription_id=number, numbered_sha256=expected,
                                         line=position, day=day)
        if pid == "P108926":
            issues.append(dict(kind="cdli_day_disagreement",
                               detail="Reverse 10 in CDLI ATF gives 12. The CDLI catalogue gives 22."))

    basis = "Edition and text number in the chapter 6 tables checked against CDLI and ePSD2."
    if pid in ("P108934", "P108941"):
        museum = louvre[pid]
        if (museum["status"] != "confirmed" or museum["object"]["museum_no"] != item["museum_no"]
                or citation not in {p.get("designation") for p in museum["publications"]}):
            raise ValueError(f"{pid} Louvre DAS check failed")
        details["louvre_url"] = museum["url"]
        basis = "CDLI designation, Louvre inventory and DAS citation, and ePSD2 agree."
        if pid == "P108941":
            issues.append(dict(
                kind="cdli_publication_reference_conflict", key="cdli:16269", value="182", preferred="192",
                detail=("CDLI’s designation, Louvre AO 27425 and ePSD2 identify DAS 192. "
                        "DAS 182 belongs to P108934, Louvre AO 27415."),
            ))
    return compact(dict(source_id=pid, source="paris_notizia", status="confirmed", url=SOURCE, basis=basis,
                        publications=[pub], details=details, issues=issues))


def build(cdli, oracc, louvre):
    epsd = {r["source_id"]: r for r in read(oracc)
            if r["source_id"] in REFERENCES and r["source"] == "oracc"}
    museum = {r["source_id"]: r for r in read(louvre) if r["source_id"] in ("P108934", "P108941")}
    rows = {}
    for item in read(cdli):
        pid = p_number(item["id"])
        if pid in REFERENCES:
            if pid in rows:
                raise ValueError(f"Duplicate CDLI source {pid}")
            rows[pid] = checked(item, epsd[pid], museum)
    if rows.keys() != REFERENCES.keys():
        raise ValueError("Missing cited CDLI sources")
    for pid in sorted(rows):
        yield rows[pid]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--oracc", type=Path, default=ROOT / "evidence/oracc.jsonl.gz")
    parser.add_argument("--louvre", type=Path, default=ROOT / "evidence/louvre.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_notizia.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.oracc, args.louvre)), "chapter 6 references")
