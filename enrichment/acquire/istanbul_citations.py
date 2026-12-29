"""Checked comparative citations in two studies of Ur III administration."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write
from .istanbul import issue, publications

CUPBEARER = dict(
    key="doi:10.1163/15692124-12341306", doi="10.1163/15692124-12341306",
    title=("The Cupbearer and the Cult-Priest in the Temple: "
           "External and Internal Cultic Practitioners in Early Bronze Age Mesopotamia"),
    authors="Walther Sallaberger", designation="Sallaberger 2019", abbreviation="JANER 19",
    journal="Journal of Ancient Near Eastern Religions", volume="19", pages="90–111", year="2019",
)
TAG = dict(
    key="anabasis:12297",
    title=("The New “pisan-dub-ba” Tablet from the Time of the Ur III Dynasty, "
           "in the Collection of the National Museum in Wrocław (Poland)"),
    authors="Marek Stępień", designation="Stępień 2025", abbreviation="Anabasis 14–15",
    journal="Anabasis. Studia Classica et Orientalia", volume="14–15",
    pages="7–21", year="2025", issue_year="2023–2024", publication_date="2025-12-27",
)
CUP_PDF = ("https://www.sprachwiss.uni-muenchen.de/ueber_uns/personen/lmu/sallaberger/"
           "publ_sallaberger/wasa_2019_janer19_cupbearer.pdf")
TAG_PDF = "https://journals.ur.edu.pl/anabasis/article/download/12297/11166/27759"

# P, CDLI inventory, publication and reference, BDTNS number when printed,
# study reference, page, note, our anchor in the archived edition, subject.
TEMPLE = (
    (100855, "Anonymous 100855", 8213, "017", None, "Amherst 17", 103, 41,
     "obv. iii 10, 17", "Duties of a priest serving a term in the cult."),
    (101553, "MM 0578", 8661, "258", None, "AnOr 7 258", 100, 30,
     "rev. 1–2", "The cupbearer and offerings for fields."),
    (102601, "M 33", 10117, "p. 113 22", None, "ASJ 16 p. 113 no. 22", 100, 30,
     "obv. 1–4", "The cupbearer and a sacrifice for young animals."),
    (110600, "Ist L 00731", 1648732, "401", None, "RTC 401", 100, None,
     "obv. i 2–3, 13", "A cupbearer at Šulgi’s temple. The cited passage in the record gives the office."),
    (116472, "BM 012979", 23579, "210", None, "MVN 12 210", 100, 29,
     "rev. 1 and seal 1–3", "The office of Lugal-ušumgal in the text differs from that on his seal."),
    (119679, "BM 012293", 26934, "59", None, "MVN 17 059", 103, 41,
     "obv. i 10–13", "A comparison for priests serving terms of duty."),
    (131395, "BM 020870a", 38258, "286", "036032", "SAT 1 286", 103, None,
     "rev. 2–3 and seal 1–4", "The two offices of Lu-gegunu appear in the receipt and on his seal."),
    (145891, "ASM 12144", 1777279, "053 97", None, "JCS 52 p. 18 no. 97", 100, 30,
     "obv. 1–3", "The cupbearer and a sacrifice for young animals."),
    (234805, "KM 89012", None, None, "167967", "BDTNS 167967", 100, 30,
     "rev. 1–3", "The cupbearer and a sacrifice for young animals."),
    (355936, "BM 098139", 137799, "21", "169269", "Nisaba 13 021", 103, None,
     "tablet obv. 4, envelope rev. 1 and seal 1–3",
     "Atu’s term as a priest is compared with his title of cupbearer in the seal legend."),
    (378170, "BM 086688", 110505, "831", "064346", "PPAC 5 0831", 103, None,
     "obv. 3 and seal 1–3", "Sallaberger assigns the seal’s title of cupbearer to Utukam’s father."),
)

# P, CDLI inventory, checked publication and reference, Stępień's reference,
# obverse line in the archived edition for the personal name.
COMPARISONS = (
    (108972, "AO 02544", 16269, "234", "DAS 234", 4),
    (108972, "AO 02544", 35159, "p. 7 9", "RA 62 p. 7 no. 9", 4),
    (109374, "AO 12993", 1648110, "128 35", "FT 2 pl. 50 AO 12933 = RA 54 p. 128 no. 35", 2),
    (127913, "BM 014239", 35097, "p. 105 93", "RA 58 p. 106 no. 93", 5),
    (127914, "BM 014291", 35097, "p. 106 94", "RA 58 p. 106 no. 94", 5),
    (127915, "BM 014237", 35097, "p. 106 95", "RA 58 p. 106 no. 95", 2),
    (127916, "BM 014177", 35097, "p. 106 96", "RA 58 p. 106 no. 96", 2),
    (200447, "MRAH O.0331", 1641252, "200", "RIAA 200", 2),
    (205740, "BM 027337", 110505, "715", "PPAC 5 715", 3),
    (205775, "BM 029783", None, None, "BM 29783", 3),
    (205798, "BM 014057", 28140, "206", "MVN 22 206", 5),
)
CAUTIONS = {
    108972: ("edition_overlap", "The study lists DAS 234 and RA 62 p. 7 no. 9 separately. "
              "CDLI and ORACC index both on AO 2544."),
    109374: ("inventory_difference", "The study prints AO 12933. RA 54 p. 128 no. 35 points to "
              "AO 12993 in CDLI. The CDLI citation of FT 2 pl. 50 also gives AO 12993."),
    127913: ("page_difference", "The study gives p. 106. CDLI and ORACC index no. 93 on p. 105."),
    127914: ("partial_name", "The archived CDLI reading restores part of the name."),
    145891: ("page_difference", "CDLI gives p. 53 no. 97. ORACC gives the same page as the study, p. 18."),
    200447: ("commodity_difference", "The study groups these records as food transactions. "
             "The archived CDLI reading of RIAA 200 obv. 1 gives a weight of silver, partly restored."),
    205775: ("catalogue_difference", "The study reports this reference absent from BDTNS. "
             "CDLI and ORACC both give BDTNS 056618."),
    205798: ("uncertain_name", "The archived CDLI reading marks the name and its context as uncertain."),
}
ALIAS = {
    108972: "RA 62, p. 7 no. 9 = DAS 234 = AO 02544",
    109374: "FT 2 pl. 50 AO 12993",
    127913: "RA 58, p. 105 no. 93 = BM 014239",
    145891: "JCS 52, p. 18 no. 97 = ASM 12144",
    205775: "BM 029783",
}

# SHA-256 of the CDLI inscriptions consulted for the line anchors.
EDITION = {
    100855: "ad6badf17f59840a87abc8f0d63658c6ca3cc0a42c7d730e016d7a720a308b95",
    101553: "cc993799c4be42a7c9e9161faf6b4b852ef826ce247c2c812a074c11afad0151",
    102601: "e778a1834d6d3bb4b8b7a8dc653d4a65fc96cb90b993adc0cb83ee7f1f72f3b1",
    108972: "1ea48badbd386df9e20b4b073d86ab44f3e3f4ccf8cb430809437c1674d64dbc",
    109374: "9e4818089b77e3310d61f47874566b1ec85ee035411d9bea20f03b09b770af57",
    110600: "9bef35266751303156f7a5826d85b829ceb9e393f8fcd43f9a3e8489204acccb",
    111714: "8973d3f8d9327d3e969816d377769b7ff6af90d1f2f699ddae711978937cedf6",
    116472: "9b4254b10b90f13598d51a2461927943235db00e212ccd289f4e77a41eac543e",
    119679: "96126a69cb8a54eb64c306ccc8aa8b86ec2d2977447697ccd806e7f0a8926687",
    127913: "00498422a8bd70342c004b49bdc4b1b4deff67837d43463166511a600136ae6c",
    127914: "070f5d5e093b5c74e35280b5e8a633a1631faddbde3a3aba93380330c80499d0",
    127915: "c3b15e33f1f8382b974801635b9aca5de072c850314523e22d30a0e2cdff5dce",
    127916: "7b6ef2ec0480d410cab75fc856f4a7eb8fa83e70e9ef97fa32af10890e11c0b8",
    131395: "ef5da47dad69127f2b137b86d262a05517d0b78d66062c60c63642dfdd2ed77b",
    145891: "c599dedcaa488295bdaf283b0be6e5d23737477b5871d30f85a405b59e198cd7",
    200447: "04be0e0d34125f0f1e982cc9c4135e3c616b0ad9a28c6c9170c0fcbd7446ea40",
    205740: "caa00f19ae3b5a32f58220aacd35ed4fa1669c42f85742cd5bb021d4eccd9c90",
    205775: "744ad929a0f50ff9543de177e27d748a49eb7eba066773f610ac605a61148c7d",
    205798: "86f6f18c054a22e021465e0cc163e5d9a8170670312f8b314f9e3a160fa29532",
    234805: "690d160c34f8d8ecc1053fb52416aec531b5721dd9a738cd5bdecb1a5f4c8109",
    355936: "7b209ae84ffd601936a54d8df282142a08479551c331550ceebb787505c4ccd4",
    378170: "db6a3e4f2000f8524337b52e5952df2f5eaf68df7ebaaa62eedcf7bd182fd302",
}


def aliases(folder):
    found = {}
    for row in read(folder / "oracc.jsonl.gz"):
        number = int(row["source_id"][1:])
        if number not in ALIAS:
            continue
        if row["status"] not in ("asserted", "confirmed") or row["details"]["designation"] != ALIAS[number]:
            raise ValueError(f"Check ORACC designation for {number}")
        if number == 205775 and ("bdtns", "056618") not in {
                (x["scheme"], x["value"]) for x in row.get("identifiers", ())}:
            raise ValueError("Check BDTNS reference on BM 29783")
        if number in found:
            raise ValueError(f"Duplicate ORACC designation for {number}")
        found[number] = dict(source="oracc", designation=ALIAS[number], url=row["url"])
    if set(found) != set(ALIAS):
        raise ValueError("Missing ORACC supporting designation")
    return found


def references():
    yield from TEMPLE
    yield (111714, "Ist L 08215", 18567, "8215", None, "ITT 5 8215", 11, 26,
           "obv. 1–2, rev. 2–6", "A basket label for settlement accounts. Šu-Suen 9 is the end of the recorded period.")
    for i, museum, pub, ref, cited, line in COMPARISONS:
        yield (i, museum, pub, ref, None, cited, 13, 29, f"obv. {line}",
               "Stępień cites the name Ur-abba when weighing a restoration on MNWr XXI-90.")


def crosscheck(row, museum, pub, ref, bdt):
    number = row["id"]
    links = publications(row)
    if row["museum_no"] != museum or (pub and ref not in links.get(pub, ())):
        raise ValueError(f"Check inventory and reference for {number}")
    if number == 109374 and "pl. 50 AO 12993" not in links.get(1664850, ()):
        raise ValueError("Check FT 2 reference for AO 12993")
    expected = "056618" if number == 205775 else bdt
    if expected and expected not in {e["external_resource_key"] for e in row.get("external_resources", ())
                                     if e["external_resource_id"] == 1}:
        raise ValueError(f"Check BDTNS number for {number}")
    item = row["inscription"]
    digest = sha256(item["atf"].encode()).hexdigest() if "atf" in item else item["profile"]["sha256"]
    if digest != EDITION[number]:
        raise ValueError(f"Line anchors require review for {number}")


def citation(number, cited, page, note, bdt, topic):
    book, url = (CUPBEARER, CUP_PDF + f"#page={page - 89}") if page >= 100 else (TAG, TAG_PDF + f"#page={page - 6}")
    ref = f"p. {page}" + (f" n. {note}" if note else "") + f" ({cited})"
    item = compact(dict(
        **book, type="citation", reference=ref, page=page, footnote=note,
        annotation=topic, url=url, cited=cited, cited_bdtns=bdt,
    ))
    if number == 109374:
        item["basis"] = "Via the RA reference only. The printed AO label conflicts."
    return item


def build(records, supporting):
    checked = {}
    for record in records:
        i = record["id"]
        if i in EDITION:
            if i in checked:
                raise ValueError(f"Duplicate record {i}")
            checked[i] = record
    if set(checked) != set(EDITION):
        raise ValueError("Missing study record")
    result = {}
    for i, museum, pub, ref, bdt, cited, page, note, line, topic in references():
        crosscheck(checked[i], museum, pub, ref, bdt)
        entry = citation(i, cited, page, note, bdt, topic)
        if i not in result:
            status = "confirmed" if (bdt and pub) or i == 108972 else "asserted"
            details = compact(dict(
                scope="scholarly_citation", cdli_museum_no=museum,
                checked_cdli_lines=line, cdli_inscription_sha256=EDITION[i], supporting=supporting.get(i),
            ))
            if page == 13:
                details["comparison_scope"] = "personal name only"
                details["study_year"] = "Šu-Suen 9"
            if pub:
                details["checked_references"] = []
            result[i] = dict(
                source="istanbul_citations", source_id=p_number(i), status=status, url=entry["url"],
                basis="Printed citation checked against CDLI, with disagreements recorded separately.",
                details=details, publications=[], issues=[issue(*CAUTIONS[i])] if i in CAUTIONS else [],
            )
        item = result[i]
        if pub:
            item["details"]["checked_references"].append(dict(cdli_publication_id=pub, cdli_reference=ref))
        item["publications"].append(entry)
        if i == 131395:
            item["publications"].append(citation(
                i, "SAT 1 286", 100, 29, None, "The offices of priest and cupbearer of Meslamtaea."))
    if set(result) != set(checked):
        raise ValueError("Study citations and inscription anchors disagree")
    for number in sorted(result):
        yield compact(result[number])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_citations.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli), aliases(args.evidence_dir))), "cited records")


if __name__ == "__main__":
    main()
