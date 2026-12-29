"""Item-specific studies of Istanbul texts, keyed by reviewed edition references.

Run python3 -m enrichment.acquire.istanbul_studies. The builder is offline.
It emits summaries, bibliographical references and links, never editions.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, write
from .istanbul import ISTANBUL, ITT_II, TCTI_2, issue, publications
from .istanbul_editions import ITT_V, NOUGAYROL, TCTI_3, TEL

COMPTABILITE, YILDIZ, NG = 1649743, 117484, 52942
VIR_SCAN = ("https://archive.org/download/comptabilitchal00virogoog/"
            "comptabilitchal00virogoog.pdf#page=")
LETTERS = "https://dergipark.org.tr/en/pub/iuanadolu/article/13612"
LETTERS_SCAN = "https://dergipark.org.tr/en/download/article-file/12673#page="
JUDGE = "https://www.academia.edu/34428312/The_Secret_Life_of_Lu_Ningirsu_the_Judge"

# Number, printed opening page, topic as interpreted in 1903. Page numbers
# refer to the transcription. The facing page carries Virolleaud's French.
COMPTABILITE_TOPICS = {
    7: (8, "Grain allocations. The date concerns an appointment at Eridu."),
    8: (8, "Grain for cultivators and personnel of temples including Šulgi and Ningishzida."),
    9: (10, "Lu-kalla receives royal grain from Nin-ana in the year of Hunuri's destruction."),
    10: (12, "Grain provisions moved by boat. The date concerns an appointment at Eridu."),
    11: (12, "Provisions and wages for hired workers. A scribe is named."),
    12: (14, "Rations for canal workers in the year of the destruction of Šašru."),
    13: (14, "Grain transfers to several places."),
    14: (16, "Royal grain. The date concerns the western wall."),
    15: (16, "Royal grain and oxen. The date concerns an appointment at Eridu."),
    16: (18, "Obligations and oaths involving several debtors, including a wife."),
    17: (20, "Grain reserves and expenditure."),
    18: (22, "Grain for seed and transport. Scribes are named."),
    19: (24, "Flour and other products in two issues for pay."),
    20: (26, "Wages in flour and drink."),
    21: (26, "Festival at Ur. The date concerns the accession of Gimil-Sin."),
    22: (28, "Fragmentary record of provisions and offerings including grain and flour."),
    23: (30, "Boats listed by carrying capacity with named persons."),
    24: (30, "Boat cargoes including grain for the mill, flour, water and drink."),
    25: (32, "Boats carrying grain for milling and provisions."),
    26: (34, "Sheep and the first day of the festival of Tammuz."),
    27: (34, "45 sheep and 35 rams in the year after Hunuri's destruction."),
    28: (36, "Female and male donkeys. Temple of Ningirsu."),
    29: (36, "Donkeys and plough oxen."),
    30: (38, "Ox described as ten years old."),
    31: (38, "Two cows and an ox from Sabum."),
    32: (40, "Cow valued at six and a half shekels of silver. Oaths."),
    33: (42, "Oxen and donkeys across three year formulae. Household of Amar-Sin."),
    34: (42, "Feed rates for cattle, sheep, birds and other animals."),
    35: (44, "Dead sheep and a textile worker of Girsu. The date concerns a large boat."),
    36: (46, "Hides of oxen, calves and sheep at Tigabba."),
    37: (46, "Hides for herders. The account mentions Girsu, Nina and the temple of Nina."),
    38: (50, "Grades and weights of cloth and wages of spinners."),
    39: (52, "Wool for different grades of cloth, including dark cloth."),
    40: (52, "Wool weights and long garments."),
    41: (54, "Bales of cloth by grade and weight."),
    42: (54, "Garment and wool for people of the temple of Bau."),
    43: (56, "Garments by weight, including a garment of Gimil-Sin."),
    44: (56, "Dates and other palm products. A gardener of Girsu."),
    45: (58, "Carpenters and palm products."),
    46: (60, "Timber and tools, including tamarisk."),
    47: (62, "Reeds and the mouth of the Girsu river."),
    48: (62, "Size in cubits of a reed mat for the governor's palace."),
    49: (64, "Rush mats and bundles of wood for wages."),
    50: (64, "Rush mats."),
    51: (66, "Reeds for construction. Several fields are named."),
    52: (66, "Shipbuilding timbers and masts over five days."),
    53: (70, "Bronze objects by weight."),
    54: (72, "Copper and bronze implements."),
    57: (78, "Grain shares for named recipients."),
    63: (92, "Flour rations for named recipients including gardeners at the temple of Nina."),
    69: (122, "Fragmentary allocations with named personnel and fathers."),
    70: (128, "Two sons of A-kalla. The date mentions Hunuri."),
    74: (136, "Sheep offerings in the festival months of Tammuz, Šulgi and Bau."),
}
# Reviewed against the October CDLI records. These three CDLI references
# normalize to IX. They must not be joined to each other or given equal weight.
IX = {
    "P133516": ("09", "Labour account with a different date formula in TÉL 10."),
    "P133608": ("09", "List of personnel in TÉL 100."),
    "P133651": ("009", "Nin-ana, Lu-kalla, royal grain and the Hunuri year agree with TÉL 139."),
}
PREFACE = dict(
    scope="part I collectively", locator="Avant-propos, London, 1903-03-08",
    url=VIR_SCAN + "13", excavator="Ernest de Sarzec", site="Telloh",
    campaign_year="1894", copyist="Charles Virolleaud",
    place_of_copying="Musée impérial ottoman, Constantinople", month_of_copying="1900-09",
)
VIR_37 = dict(
    pages="46–49", year_formula_subject="destruction of Simanum",
    sheepskins_by_place={"Girsu": 32, "Nina": 38}, sheepskins_total=70,
    donkey_hides_total=6, locator="pp. 48–49, transcription and translation",
)
LINE_ALIGNMENT = {4, 6, 8, 12, 28, 50, 54, 56, 66}


def virolleaud(pid, ref, links):
    match = re.fullmatch(r"([0-9]+)( \(col\. 2\))?", ref)
    if not match:
        raise ValueError(f"Unreviewed Comptabilité locator {ref!r}")
    n = int(match[1])
    if not 1 <= n <= 6 and n not in COMPTABILITE_TOPICS:
        raise ValueError(f"Unreviewed Comptabilité entry {n}")
    if bool(match[2]) != (n == 18):
        raise ValueError(f"Unexpected component scope {ref!r}")
    part = "I" if n <= 54 else "II"
    item = dict(
        work="C. Virolleaud, Comptabilité chaldéenne (1903)", part=part, number=n,
        cdli_publication_id=COMPTABILITE, cdli_reference=ref,
        scope="column reference" if match[2] else "numbered text",
        status="asserted", url=VIR_SCAN + ("11" if part == "I" else "149"),
    )
    warnings = []
    if n == 9:
        expected, comparison = IX[pid]
        if ref != expected:
            raise ValueError(f"Changed reference to IX for {pid}")
        item["comparison_with_cdli"] = comparison
        item["other_citations_of_number"] = sorted(set(IX) - {pid})
        if pid != "P133651":
            item["status"] = "candidate"
            warnings.append(issue("number_conflict",
                                  "Two citations of 09 differ from IX. The wording fits 009 on P133651."))
            return item, warnings
        warnings.append(issue("number_reused",
                              "Two other records cite 09. Only the 009 reading fits the named parties and year."))
    if part == "I":
        item["group_history"] = PREFACE
        if TEL in links:
            item["related_copying_report"] = dict(
                scope="TÉL edition", cdli_references=links[TEL], months=["1900-07", "1900-08"],
                citation="J. Nougayrol, Charles Virolleaud (1968), p. 97", url=NOUGAYROL,
                caution="The two accounts give different copying months and may concern different sets of copies.",
            )
    if n in COMPTABILITE_TOPICS:
        page, item["subject_in_1903"] = COMPTABILITE_TOPICS[n]
        item["printed_start"] = page
        if page in LINE_ALIGNMENT:
            item["erratum"] = dict(
                url=VIR_SCAN + "154", pages=f"{page}–{page+1}",
                warning="Transcription and translation lines are out of alignment.",
            )
    else:
        item["scope"] = "part I preface only"
        warnings.append(issue("scan_gap",
                              "The Harvard scan lacks the first seven numbered pages. No entry reading supplied."))
    if n == 37:
        item["account_in_1903"] = VIR_37
    return item, warnings


# Number, L inventory, printed page, addressee, topic, notes on condition
# and date. The names follow the modern editor, with damaged names marked.
TURKISH_LETTERS = {
    1: (8246, 261, "Giri-amu", "Two cattle for Šeš-kalla.",
        {"date_in_edition": "Šulgi 37", "date_subject": "construction of the land wall"}),
    2: (9012, 261, "priest", "One head of cattle for Nidupae.", {}),
    3: (9013, 261, "Ur-Igalim", "Royal barley for Ur-Lama, mentioning Ur-Nanše.",
        {"date_in_edition": "Šulgi 33", "date_subject": "third destruction of Ganhar", "last_page": 262}),
    4: (9014, 262, "Ur-Lama", "Barley rations for Kalla and Lugal-hegal.", {}),
    5: (9015, 262, "Ur-Baba", "Distribution of 43 ships’ masts to Ur-šaga.",
        {"preservation_report": "Indistinct passage on the obverse."}),
    6: (9016, 263, "Addamu", "Barley wages for 20 workers for one day, charged to Lu-kirizal.", {}),
    7: (9017, 263, "priest", "Barley for 17 guards associated with sheep.", {}),
    8: (9018, 263, "[Ur]-Ningišzida", "Bitumen for Ur-Igalim.",
        {"seal_report": "Impression illegible.", "commentary": "p. 263 n. 4 on the unit sar"}),
    9: (9019, 264, "Lugal-mu", "Five named people and wool from a dead animal. Sense uncertain.",
        {"preservation_report": "Much of the reverse broken."}),
    10: (9020, 264, "Dudu", "Royal oath and provisions of beer and bread.",
         {"preservation_report": "Reverse entirely broken."}),
    11: (9021, 265, "Na-[ni]", "Service to Lu-gišgigir and a comparison with a brother.",
         {"commentary": "p. 265 n. 5 on the disputed verb"}),
    12: (9022, 265, "Na-ni", "Five gur of barley, possibly for troops. Sense uncertain.",
         {"preservation_report": "Continuation damaged."}),
    13: (9023, 265, "Ur-tur", "Barley for workers who delivered reeds. Ur-Nanše is mentioned.", {}),
    14: (9024, 266, "Ur-sagub", "Cultivation of a merchant’s field by Ur-Baba.", {}),
    15: (9025, 266, "[Lu]-bagar", "Return of a priestess’s document and its tablet container.", {}),
    16: (9026, 266, "Ur-Igalim", "Two porters. Simurum and Umma are mentioned.",
         {"preservation_report": "Broken first sign and lower lines, p. 266 n. 7."}),
    17: (9027, 267, "[Lu]-Igimaše", "Release of a priest of Ningirsu.",
         {"reverse_report": "Uninscribed."}),
    18: (9028, 267, None, "Five minas of wool for Ir-Baba, son of Diku.",
         {"address_report": "First line lost.", "seal_report": "Sealed, impression illegible."}),
}


def yildiz(ref, inventory):
    match = re.fullmatch(r"p\. ([0-9]+) ([0-9]+)", ref)
    if not match:
        raise ValueError(f"Unreviewed Yıldız locator {ref!r}")
    n = int(match[2])
    l_number, page, addressee, topic, notes = TURKISH_LETTERS[n]
    verified = inventory == l_number and int(match[1]) == page
    item = compact(dict(
        work="F. Yıldız, Sumerce yazılı kısa iş mektupları, Anadolu Araştırmaları 15 (1999)",
        cdli_publication_id=YILDIZ, cdli_reference=ref, number=n, printed_start=page,
        inventory=f"L. {l_number}", scope="letter", url=LETTERS,
        status="confirmed" if verified else "candidate",
        addressee_in_edition=addressee, subject_in_edition=topic, **notes,
    ))
    warnings = []
    if not verified:
        warnings.append(issue("letter_locator", "The printed inventory or page differs from CDLI."))
    if n in (9, 10):
        warnings.append(issue("reverse_description",
                              "Yıldız describes damage. The CDLI ATF has a blank-space marker on the reverse."))
    resources = []
    for kind, pdf_page in (("transliteration", page), ("translation", notes.get("last_page", page))):
        resources.append(compact(dict(
            kind=kind, url=LETTERS_SCAN + str(pdf_page - 256),
            language="tr" if kind == "translation" else "sux",
            credit=f"Fatma Yıldız, Anadolu Araştırmaları 15 (1999), p. {pdf_page}, no. {n}",
            rights="Link only. See the article page for terms.", status=item["status"],
        )))
    return item, warnings, resources


# Reviewed references in Zólyomi's prosopographical study. These compact
# descriptors are indices into the study, not identifications of people.
# The seal numbers refer to reported impressions only.
JUDGE_REFS = {
    # publication ID, ref -> page/locator, reported date, topic, seal
    (TCTI_3, 5170): ("p. 2 n. 5", "ŠS 4/xi", "Lu-gula, barley, labour and flour", None),
    (TCTI_3, 4768): ("p. 2 n. 6", "AS 9/x", "Abba-kalla, Egibile granary", None),
    (TCTI_3, 5941): ("p. 3 n. 10", "ŠS 7", "Ambartur grain, Girsu weavers’ wages", None),
    (TCTI_3, 4867): ("p. 3 n. 14", "IS 2", "Lu-gula, barley delivery by Urnig", "S004589"),
    (TCTI_3, 6466): ("pp. 4–5 §5.6", "lost", "Labour groups, servants of two judges", None),
    (TCTI_2, 3854): ("p. 2 §§3.1–2", "ŠS 2", "Lu-Ningirsu, Dumuzi administration", "S003158"),
    (TCTI_2, 2620): ("p. 2 §3.3", "ŠS 3/iv", "Lu-Ningirsu, Black-Mound field", None),
    (TCTI_2, 4004): ("p. 2 §3.4", "ŠS 3", "Silver, unnamed Dumuzi official", None),
    (TCTI_2, 4293): ("p. 2 §3.5", "ŠS 4", "Lu-Ningirsu, Ningirsu-azida-Nanše granary", None),
    (TCTI_2, 2732): ("p. 2 §3.5", "ŠS 2", "Ur-saga, Dumuzi administration", None),
    (TCTI_2, 2658): ("p. 2 n. 6", "ŠS 4/xii", "Lu-gula, Egibile granary", None),
    (TCTI_2, 4248): ("p. 2 nn. 4, 7", "ŠS 5", "Lu-gula, son of E-ki’ag", "S002901"),
    (TCTI_2, 3891): ("p. 2 n. 8", "ŠS 6", "Seed barley, Lu-gula’s seal", None),
    (TCTI_2, 2565): ("p. 3 §3.7", "ŠS 4", "Utua, unnamed Dumuzi official", None),
    (TCTI_2, 3950): ("p. 3 n. 11", "ŠS 6", "Utua, possibly the granary supervisor", "S005737"),
    (TEL, 208): ("p. 3 n. 9", "ŠS 6", "Fragmentary account, Lu-gula", None),
    (TEL, 94): ("p. 3 n. 13", "ŠS 9/i", "Cattle, revised restoration of Lu-gula", None),
    (ITT_II, 944): ("p. 4 §5.5", "ŠS 9", "Recovered donkeys, judges as bystanders", None),
    (ITT_V, 6764): ("p. 5 §6.1 ii", "lost", "Court door timbers, uncertain namesake", None),
    (NG, 42): ("p. 2 n. 7", "ŠS 4", "Lu-gula, debt and oath", None),
    (NG, 180): ("p. 5 §7.2", "ŠS 1", "Lu-Baba, proposed kinship", None),
}
# Table 2, including questioned and restored occurrences.
for _number, _date in (
    (3, "ŠS 7"), (223, "ŠS 8"), (76, "ŠS 9"), (106, "ŠS"), (67, "IS 1"),
    (103, "IS 1"), (25, "IS 1"), (224, "IS 1–2"), (8, "?"), (147, "?"),
):
    _topic = "Judicial panel" + (", pisan-dub-ba tag" if _number in (223, 224) else "")
    JUDGE_REFS[NG, _number] = "p. 4 table 2", _date, _topic, None
JUDGE_SERIES = {TCTI_3: "L", TCTI_2: "TCTI 2", TEL: "TÉL", ITT_II: "ITT 2", ITT_V: "ITT 5", NG: "NG"}
READING_NOTES = {
    (TCTI_3, 4768): "The 420 litres in n. 6 differ from the quantity in CDLI obv. 1.",
    (TCTI_3, 4867): "The 228,600 litres in n. 14 and CDLI's translated 4,842 gur require review.",
    (TCTI_3, 5941): "The note gives Girsu where the CDLI translation gives Lagash.",
}


def zolyomi(key, ref, inventory):
    n = int(ref)
    locator, date, topic, seal = JUDGE_REFS[key, n]
    # The author cites the inventory (L), not the modern TCTI 3 designation.
    # Require both sources to agree on a single inventory for those objects.
    item = compact(dict(
        work="G. Zólyomi, The Secret Life of Lu-Ningirsu, the Judge, CDLB 2017:2",
        scope="study citation", locator=locator, url=JUDGE, date_in_study=date,
        citation_in_study=f"{JUDGE_SERIES[key]} {n}", cdli_publication_id=key,
        cdli_reference=ref, topic=topic, seal_in_study=seal, status="asserted",
    ))
    warnings = []
    if key in (TCTI_2, TCTI_3, ITT_II, ITT_V):
        if inventory == n:
            item["status"] = "confirmed"
        else:
            item["status"] = "candidate"
            warnings.append(issue("study_inventory", "Number disagrees with the sole L number expected."))
    if key == TCTI_3:
        item["source_of_reading"] = "B. Lafont, unpublished transliterations credited on p. 2 n. 5"
    if (key, n) in READING_NOTES:
        warnings.append(issue("reading_difference", READING_NOTES[key, n]))
    if key == NG and n in (3, 76, 67, 103, 25, 8, 147):
        item["caution"] = "Table 2 marks uncertain or restored names."
    return item, warnings


def build(records):
    selected, cited = {}, defaultdict(set)
    for r in records:
        if not any(c["collection_id"] in ISTANBUL for c in r.get("collections", ())):
            continue
        pid = p_number(r["id"])
        links = publications(r)
        refs = [(k, ref) for k in (COMPTABILITE, YILDIZ, *JUDGE_SERIES)
                for ref in dict.fromkeys(links.get(k, ()))
                if k in (COMPTABILITE, YILDIZ) or ref.isdecimal() and (k, int(ref)) in JUDGE_REFS]
        if refs:
            if pid in selected:
                raise ValueError(f"Duplicate Istanbul record {pid}")
            selected[pid] = r.get("museum_no") or "", links, refs
            for key, ref in refs:
                cited[key, ref].add(pid)

    for pid in sorted(selected):
        museum, links, refs = selected[pid]
        match = re.fullmatch(r"Ist L ([0-9]+)", museum)
        inventory = int(match[1]) if match else None
        studies, warnings, resources = [], [], []
        for key, ref in refs:
            if key == COMPTABILITE:
                item, issues = virolleaud(pid, ref, links)
            elif key == YILDIZ:
                item, issues, urls = yildiz(ref, inventory)
                resources.extend(urls)
            else:
                item, issues = zolyomi(key, ref, inventory)
            if len(cited[key, ref]) > 1:
                item["status"] = "candidate"
                item["shared_citation"] = sorted(cited[key, ref] - {pid})
            studies.append(item)
            warnings.extend(issues)
        yield compact(dict(
            source="istanbul_studies", source_id=pid, url=studies[0]["url"],
            status=studies[0]["status"], issues=warnings,
            basis=("Study locator, CDLI inventory and publication reference"
                   if studies[0]["status"] == "confirmed"
                   else "CDLI publication identifier and reference in the Istanbul collections"),
            resources=resources,
            details=compact(dict(scope="item_study", cdli_museum_no=museum, studies=studies)),
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_studies.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli))), "Istanbul study rows")


if __name__ == "__main__":
    main()
