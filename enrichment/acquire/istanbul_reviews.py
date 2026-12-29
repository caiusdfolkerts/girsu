"""Published corrections and item references from reviews of TCTI 1 and 2.

Run python3 -m enrichment.acquire.istanbul_reviews. All source readings were
indexed by hand. This module checks them against the CDLI collection,
inventory and publication fields, without merging the cited objects.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write
from .istanbul import TCTI_1, TCTI_2, issue, publications

ZA = "https://epub.ub.uni-muenchen.de/6413/1/6413.pdf#page="
JAOS = "https://www.jstor.org/stable/606761"
JAOS_COPY = ("https://www.academia.edu/10126973/B_Lafont_and_F_Yildiz_Tablettes_"
             "Cun%C3%A9iformes_de_Tello_au_Mus%C3%A9e_dIstanbul_datant_de_l%C3%A9poque_de_la_"
             "IIIe_Dynastie_dUr_II_Journal_of_the_American_Oriental_Society_121_1_2001_143_144")
ZA_KEY, JAOS_KEY = "bdtns:B006102", "bdtns:B001170"
REVIEW = {
    ZA_KEY: dict(
        authors="Walther Sallaberger", designation="ZA 82", year="1992", type="review",
        title="Review of Lafont and Yıldız, Tablettes cunéiformes de Tello au Musée d’Istanbul I",
        url="https://epub.ub.uni-muenchen.de/6413/",
    ),
    JAOS_KEY: dict(
        authors="Manuel Molina", designation="JAOS 121.1", year="2001", type="review",
        title="Review of Lafont and Yıldız, Tablettes cunéiformes de Tello au Musée d’Istanbul II",
        url=JAOS,
    ),
}

# Each note concerns the number and passage as discussed in the review.
# Entries with several numbers refer to a single group observation.
ZA_NOTES = (
    ((620, 720, 740, 871, 876, 897, 899, 988), 137, "numeral forms",
     "Round impressions mark livestock on hand and wedges mark outgoings in these accounts."),
    ((736,), 137, "n. 1", "Distinct types of numerals mark classes of workers."),
    ((723,), 138, "chronological table", "The reviewer reads the alternative as Šulgi 44, "
     "correcting Šulgi 43, and favours Ibbi-Suen 3."),
    ((630,), 138, "n. 2", "Reassign to Ibbi-Suen 2 in the chronological table."),
    ((934,), 138, "n. 2", "The attribution to Amar-Suen 9 is questioned."),
    ((837,), 138, "n. 2", "Add to Šū-Suen 1 in the chronological table."),
    ((952,), 138, "n. 2", "Add to Šū-Suen 8 in the chronological table."),
    ((761,), 138, "RT 18 concordance, note on TCTI 1 761",
     "The reviewer explicitly assigns the older ITT reference 761 to TCTI 1 791."),
    ((875,), 138, "v 17–vi 25", "Earlier partial copy attributed to F. Thureau-Dangin, RA 3, p. 134."),
    ((951, 952, 954), 138, "edition practice",
     "TCTI 1 reports negative impressions on the insides of the envelopes."),
    ((906,), 138, "n. 4, ii 3", "A pointer to the copy is missing in TCTI 1."),
    ((987,), 138, "n. 4, line 5", "Correction of the spelling ma to má."),
    ((994,), 138, "n. 4 continuing on p. 139, seal ii 3", "Correction of šu to šul."),
    ((1005,), 139, "continuation of n. 4, line 7", "The note number should be 9."),
    ((998,), 139, "continuation of n. 4, TCTI 1 p. 260, no. 998b line 2",
     "The suggested name reading is Lugal-ušum-gal."),
    ((875, 898, 1021), 139, "messenger accounts",
     "The group includes provisions for messengers, offerings and feed for donkeys or poultry."),
    ((836, 837, 841, 842, 843, 863, 991, 995, 997), 139, "travel station labels",
     "The reviewer locates the station named on this group of clay labels at Girsu."),
    ((839, 840, 858, 993), 139, "travel station labels",
     "The reviewer locates the station named on this group of clay labels at Gu’aba."),
    ((1002,), 139, "travel station label", "The reviewer locates the named station at Kinunir."),
    ((1030,), 139, "iii 7, iv 6 and 9", "Collective reference to a group of travellers."),
    ((778,), 139, "lines 7–8", "Two verbal forms occur together in the entry on travel from Sabum."),
    ((625,), 140, "ii 2, ii 6–7 and iv 4",
     "Bakers’ annual account, month x of Ibbi-Suen 1 to month ix of Ibbi-Suen 2. "
     "The reviewer estimates about 60 workers."),
    ((641,), 140, "lines 17 and 23", "Travel in connection with a stolen ox and moving cattle across a river."),
    ((737,), 140, "vi 4–8, also v 21 and vi 15",
     "ITT II/1 4175 is proposed as a parallel for restoring the section on royal deliveries."),
    ((742,), 140, "iii 13–15 and iv 5",
     "Work at a Tigris weir for a boat carrying birds. The reviewer reads 43 labourers for one day."),
    ((824, 1003), 140, "closing formula", "The formula is interpreted as the closing date of a final account."),
    ((872,), 140, "column A", "The use of beer as cattle feed is questioned."),
    ((1004,), 140, "comparison with the earlier edition",
     "The reviewer identifies a text printed under ITT II/1 with PDT 2 1336."),
    ((1030,), 140, "i 5 and iii 4′", "Annual sheep expenditure in the messenger accounts. "
     "A new reading is suggested for a poorly preserved passage."),
    ((638, 885, 1020), 140, "comparisons at 1030 i 5", "NIM as a designation for a group of people."),
    ((914,), 140, "n. 8, line 35", "Comparison for the occupational term for baker."),
)
ZA_NIM_LINES = {638: "32", 885: "8", 1020: "17"}
RT_CONCORDANCE = {
    # TCTI inventory -> RT reference, edition label actually printed by Sallaberger.
    959: ("65", "ITT II/1 959"),
    791: ("66b", "ITT II/1 761 = TCTI 1 791"),
    985: ("66c", "TCTI 1 985"),
    955: ("67a", "ITT II/1 955"),
    967: ("67b", "ITT II/1 967"),
    973: ("67c", "TCTI 1 973"),
    957: ("69", "ITT II/1 957"),
}
JAOS_REFERENCES = {
    2751: "T. Fish and M. Lambert, RA 57 (1963), p. 96 no. 15",
    3372: "P. Michalowski, Letters from Early Mesopotamia (1993), p. 99 no. 186",
    3390: "M. Lambert, RA 54 (1960), p. 128 no. 31",
    3418: "P. Michalowski, Letters from Early Mesopotamia (1993), p. 110 no. 220",
    3538: "H. Neumann, AoF 23 (1996), pp. 257–259",
    3600: "P. Michalowski, Letters from Early Mesopotamia (1993), p. 60 no. 89",
    3608: "P. Michalowski, Letters from Early Mesopotamia (1993), p. 98 no. 185",
    3649: "H. de Genouillac, RA 7 (1909), p. 161",
    3704: "G. Pettinato, OrAnt 7 (1968), p. 171 no. 5",
    3757: "M. Lambert, RA 57 (1963), p. 197 no. 52",
    3859: "B. Lafont, Mélanges H. Limet (1996), p. 89",
    4123: "M. Lambert, RA 57 (1963), p. 197 no. 53",
    4338: "G. Pettinato, OrAnt 7 (1968), p. 177 no. 18",
}
JAOS_NOTES = {
    2567: (143, "line 3 and TCTI 2 p. 369", "Proposed reading gan-dab₅."),
    2677: (143, "line 2 and TCTI 2 p. 281, continuing on p. 144",
           "The reviewer favours interpreting the workers as substitutes."),
    2707: (144, "line 3 and TCTI 2 pp. 372–373",
           "Discussion of variant spellings for a category of personnel."),
    2810: (144, "iii 4 and TCTI 2 pp. 305 and 371", "Tentative reading U₁₈-di."),
    2816: (144, "iv 8", "A female donkey branded with the mark of Ningirsu. Parallel in BM 27844."),
    3211: (144, "line 1 and TCTI 2 p. 370", "The reviewer distinguishes two terms for reeds."),
    3240: (144, "line 1 and TCTI 2 p. 370", "The reviewer distinguishes two terms for reeds."),
    3264: (144, "line 2 and TCTI 2 p. 375", "Proposed reading Etum for E.TUM."),
    3354: (144, "line 3 and TCTI 2 pp. 305 and 371", "Tentative reading U₁₈-di."),
    3495: (144, "line 10", "Suggested new reading of an irrigation term."),
}

# Related witnesses for which a second publication label or collection number
# is available. These are individually guarded to exclude homonymous series.
# P id, museum, publication id, exact CDLI reference, cited label, page, gloss.
RELATED = (
    (111011, "Ist L 04175", 17906, "4175", "ITT II/1 4175", 140,
     "Proposed restoration of TCTI 1 737 vi 4–8 from this parallel."),
    (111291, "Ist L 06270", 18242, "6270", "ITT 3 6270", 140,
     "Parallel for the closing dates of TCTI 1 824 and 1003."),
    (111296, "Ist L 06332", 18242, "6332", "ITT III 6332", 139,
     "Spelling of a plural verbal form for travel."),
    (111513, "Ist L 06803", 18567, "6803", "ITT 5 6803", 140,
     "Comparison with a damaged passage in TCTI 1 1030 iii 4′."),
    (133553, "Ist L — ?", 40641, "46", "TÉL 46 = ITT V 9667", 139,
     "Explicit edition concordance in the comparison of messenger accounts."),
    (130358, "PUL Ex 0864", 37507, "8", "STA 8", 139, "Comparison of messenger accounts."),
    (128483, "AO 03467", 1648732, "330", "RTC 330", 139, "Rare plural form of the verb for going."),
    (128488, "AO 03472", 1648732, "335", "RTC 335", 139, "Rare plural form of the verb for going."),
    (135807, "VAT 02448", 42566, "213", "TUT 213", 139, "Rare plural form of the verb for going."),
    (113448, "MAH 16638", 20625, "149", "MVN 2 149 line 1", 139,
     "Collective reference to a group of travellers."),
    (109963, "OIM A31754", 17304, "HLC 085 (pl. 058)", "HLC 2, pl. 58 no. 85 rev. 8", 139,
     "Note 7 points to Maeda’s collation, ASJ 2 (1980), p. 206."),
    (145635, "BM 025208", 39028, "42", "TCS 1 42 line 4", 144,
     "Variant spelling compared in the discussion of TCTI 2 2707."),
    (113531, "MAH 16223", 20625, "232", "MVN 2 232 rev. 15", 144,
     "Variant spelling compared in the discussion of TCTI 2 2707."),
    (206170, "BM 013667", 28140, "29", "BM 13667", 144,
     "Comparison with TCTI 2 2677 on replacement workers. MVN 22 announced as forthcoming."),
    (211379, "BM 022871", 52941, "p. 183, 3", "BM 22871 lines 5′ and 13′", 144,
     "Comparison with TCTI 2 2810 and 3354. Festschrift Pettinato no. 3 announced as forthcoming."),
    (211386, "BM 027844", 52982, "p. 319 7", "BM 27844", 144,
     "Edition and translation of a legal record about a branded male donkey. "
     "The reviewer reads a Lu-Narua seal, Egibile and Ibbi-Suen 5, month VI."),
)

CAUTIONS = {
    761: ("CDLI assigns RT 18 66b to L 761. The review assigns the older ITT 761 text to TCTI 1 791. "
          "The modern L 761 record concerns a different transaction."),
    791: ("CDLI assigns RT 18 66b to P110631 and also has a separately catalogued reading at P128363. "
          "The review's concordance concerns the published text. Object identity is unresolved."),
    875: "CDLI cites RA 3 p. 135 with a narrower selection of lines. The review gives p. 134.",
    898: "The review prints 898. ITT II/1 898 is missing and CDLI has no comparable reading.",
    1004: ("The historical catalogue and its appendix both use 1004. The review’s reference to PDT 2 "
           "does not establish which physical piece corresponds to L 1004."),
}


def indexed_notes():
    """Key the handwritten notes to the expected inventory and printed edition."""
    notes = defaultdict(list)
    for numbers, page, locator, subject in ZA_NOTES:
        for n in numbers:
            passage = locator
            if n in ZA_NIM_LINES:
                passage += ", line " + ZA_NIM_LINES[n]
            notes[TCTI_1, n].append(compact(dict(
                page=page, passage=passage, note=subject,
                scope="group" if len(numbers) > 1 else "single entry",
                numbers=list(numbers) if len(numbers) > 1 else None,
            )))
    for n, (rt, reference) in RT_CONCORDANCE.items():
        notes[TCTI_1, n].append(compact(dict(
            page=138, passage="RT 18 concordance", reference_in_review=reference,
            parallel_in_review=f"RT 18 {rt}", scope="publication correspondence",
            note="Scheil omits line 6." if n == 967 else None,
        )))
    for n, ref in JAOS_REFERENCES.items():
        notes[TCTI_2, n].append(dict(page=143, passage=f"L. {n}", reference_in_review=ref,
                                     scope="supplement to the bibliography"))
    for n, (page, locator, subject) in JAOS_NOTES.items():
        notes[TCTI_2, n].append(dict(page=page, passage=locator, note=subject, scope="single entry"))
    return notes


def review(pid, museum, label, page_notes, number=None):
    pages = sorted({note["page"] for note in page_notes})
    key = ZA_KEY if pages[0] <= 141 else JAOS_KEY
    pub = REVIEW[key]
    reference = ("p. " if len(pages) == 1 else "pp. ") + ", ".join(map(str, pages)) + ", " + label
    url = ZA + str(pages[0] - 131) if key == ZA_KEY else JAOS_COPY
    works = [dict(pub, key=key, reference=reference)]
    if key == ZA_KEY:
        # LMU's deposited copy has five preliminary leaves. Link the
        # first cited page directly. Each note also has its own pointer.
        works[0].update(url=url, work_url=pub["url"])
    warnings = []
    status = "confirmed"
    if number in CAUTIONS:
        warnings.append(issue("review_reference", CAUTIONS[number], number))
        if number in (898, 1004):
            status = "candidate"
    if pid == "P133553":
        works.append(dict(
            key="cdli:18567", designation="ITT 5", type="cited_edition", reference="9667",
            basis="Sallaberger, ZA 82, p. 139 explicitly equates TÉL 46 and ITT V 9667.", url=url,
        ))
    if number == 3600:
        works.append(dict(
            key="bdtns:B000765", designation="WAW 3", type="cited_edition",
            title="Letters from Early Mesopotamia", authors="Piotr Michalowski",
            year="1993", reference="p. 60 no. 89", basis="Molina, JAOS 121, p. 143", url=JAOS,
        ))
    resources = []
    if pid == "P211386":
        for kind, language in (("transliteration", "sux"), ("translation", "en")):
            resources.append(dict(kind=kind, language=language, url=url, work=key,
                                  credit="Manuel Molina, JAOS 121 (2001), p. 144, BM 27844",
                                  rights="Link only. American Oriental Society."))
    observations = []
    for note in page_notes:
        link = ZA + str(note["page"] - 131) if key == ZA_KEY else JAOS_COPY
        observations.append(dict(note, url=link))
    return compact(dict(
        source_id=pid, source="istanbul_reviews", status=status, url=url,
        basis=("Reviewed edition reference" if museum == "Ist L — ?" else
               "Reviewed edition and inventory reference checked against CDLI"),
        publications=works, issues=warnings, resources=resources,
        details=dict(scope="published review", cdli_museum_no=museum,
                     review_subject=label, observations=observations),
    ))


def build(records):
    notes = indexed_notes()
    lookup = {num: fields for num, *fields in RELATED}
    selected = {}
    for r in records:
        museum = r.get("museum_no") or ""
        pid = p_number(r["id"])
        if r["id"] in lookup:
            expected, pub, ref, label, page, subject = lookup[r["id"]]
            if museum != expected or ref not in publications(r).get(pub, ()):
                raise ValueError(f"Check comparison {pid}")
            note = dict(page=page, passage=label, scope="cited witness", note=subject)
            row = review(pid, museum, label, [note])
        elif museum.startswith("Ist L ") and any(c["collection_id"] == 326 for c in r.get("collections", ())):
            part = museum.split("+")[0].strip()[6:]
            if not part.isdecimal():
                continue
            n = int(part)
            pub = TCTI_1 if n < 1039 else TCTI_2
            if (pub, n) not in notes:
                continue
            expected = "Ist L 01021+ 01022" if n == 1021 else f"Ist L {n:05d}"
            ref = {824: "824 (+ L. 27774)", 1021: "1021 + 1022"}.get(n, str(n))
            if museum != expected or ref not in publications(r).get(pub, ()):
                raise ValueError(f"Check TCTI reference {pid}")
            label = f"TCTI {1 if pub == TCTI_1 else 2} {ref}"
            row = review(pid, museum, label, notes[pub, n], n)
        else:
            continue
        if pid in selected:
            raise ValueError(f"Duplicate review record {pid}")
        selected[pid] = row
    yield from (selected[pid] for pid in sorted(selected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_reviews.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli))), "TCTI review rows")


if __name__ == "__main__":
    main()
