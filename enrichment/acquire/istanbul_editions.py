"""Reconcile Istanbul publication references with independent edition histories.

Run python3 -m enrichment.acquire.istanbul_editions. Details apply to the
cited works. No object measurements, museum assignments or excavation dates
are inferred here.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, write
from .istanbul import ISTANBUL, TCTI_1, TCTI_2, issue, l_numbers, publications
from .istanbul_reviews import JAOS, ZA

ITT_IV, ITT_V = 62024, 18567
MVN_6, MVN_7 = 21834, 22257
TEL, TCTI_3 = 40641, 223528
ORANT_15 = 231473
BAUER = ("https://www.phil.uni-wuerzburg.de/fileadmin/04080300/Team/"
         "Dokumente/AoN_9_17.pdf#page=2")
RLA = "https://rla.badw.de/fileadmin/user_upload/Files/RLA/03_Abkverz_Ende_Nov2018.pdf"
HUBER = ("https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/"
         "a463ff06-c5be-4697-a786-8a9859927453/content")
NOUGAYROL = "https://www.persee.fr/doc/ephe_0000-0002_1968_num_81_77_16523"
MOLINA = ("https://www.academia.edu/115342373/"
          "_Il_corpus_della_documentazione_economico_amministrativa_in_F_Pomponio_ed_"
          "Il_regno_della_Terza_Dinastia_di_Ur_Studi_Semitici_NS_25_Roma_2023_pp_39_87")

# Ordering gives priority to the work with the most specific history. The
# secondary sources describe editions and are not indexed as item studies.
EDITION = {
    ORANT_15: {
        "designation": "OrAnt 15, pp. 1–9", "year": "1976",
        "editor": "V. Donbaz and W. W. Hallo",
        "edition_history": {
            "title": "Monumental Texts from Pre-Sargonic Lagash",
            "copyist": "V. Donbaz",
            "scope": "Ten dedicatory inscriptions from Tello and an oval plaque of Uruinimgina.",
            "caution": "Bauer summarizes the edition without naming EŞ 5295.",
        },
        "citation": "J. Bauer, Altorientalistische Notizen 9–17 (1980), §9, opening paragraph",
        "url": BAUER,
    },
    ITT_IV: {
        "designation": "ITT 4", "year": "1912", "editor": "L. Delaporte",
        "edition_history": {
            "excavator": "Ernest de Sarzec", "campaign_years_in_title": ["1898", "1900"],
            "scope": "both campaigns collectively",
        },
        "citation": "Reallexikon der Assyriologie, abbreviations, ITT 4",
        "url": RLA + "#page=97",
    },
    TEL: {
        "designation": "TÉL", "year": "1968", "editor": "Maurice Lambert",
        "edition_history": {
            "copyist": "Charles Virolleaud", "place_of_copying": "Musée impérial ottoman, Constantinople",
            "months_of_copying": ["1900-07", "1900-08"], "texts_reported": 310,
            "series": "Cahiers de la Société asiatique 19",
        },
        "citation": "J. Nougayrol, Charles Virolleaud (1968), p. 97",
        "url": NOUGAYROL, "bibliography_url": RLA + "#page=157",
    },
    TCTI_3: {
        "designation": "TCTI 3",
        "edition_history": {
            "reported_as": "announced as forthcoming by Molina (2023)",
            "named_editors": ["Bertrand Lafont", "Fatma Yıldız"],
            "anticipated_contents": "more than 1,600 transliterations",
        },
        "citation": "M. Molina, Il corpus della documentazione economico-amministrativa (2023), §1.4.1",
        "url": MOLINA,
    },
    ITT_V: {
        "designation": "ITT 5", "year": "1921", "editor": "H. de Genouillac",
        "citation": "E.-M. Huber, Girsu-Texte der Akkade-Zeit im Louvre (2022), p. 5",
        "url": HUBER + "#page=12",
    },
    MVN_6: {
        "designation": "MVN 6", "year": "1977",
        "edition_history": {"inventory_range_in_title": "7001-7600", "part": "I"},
        "citation": "E.-M. Huber, Girsu-Texte der Akkade-Zeit im Louvre (2022), s.v. MVN 6",
        "url": HUBER + "#page=529",
    },
    MVN_7: {
        "designation": "MVN 7", "year": "1978",
        "edition_history": {"inventory_range_in_title": "7601-8200", "part": "II"},
        "citation": "E.-M. Huber, Girsu-Texte der Akkade-Zeit im Louvre (2022), s.v. MVN 7",
        "url": HUBER + "#page=529",
    },
}


def inventory_tokens(museum_no):
    """Keep 7814a separate from 7814b. Never strip arbitrary suffixes."""
    suffixed = re.fullmatch(r"Ist L (0*7814[ab])", museum_no or "")
    return [suffixed[1]] if suffixed else list(l_numbers(museum_no))


def numeric_part(token):
    return int(token.rstrip("ab"))


def equivalent(token, reference):
    return token.lstrip("0") == reference.lstrip("0")


def compare_inventory(ref, inventories):
    """A trailing + is a reference to a component, not a complete list."""
    if not re.fullmatch(r"(?:[0-9]+|7814[ab])(?:\s*\+\s*[0-9]+)*\+?", ref):
        return "non_numeric"
    parts = [s.strip() for s in ref.rstrip("+").split("+")]
    remaining = list(inventories)
    for part in parts:
        token = next((token for token in remaining if equivalent(token, part)), None)
        if token is None:
            return "disagreement"
        remaining.remove(token)
    if ref.endswith("+") or remaining:
        return "component"
    if len(parts) > 1:
        return "composite"
    return "agreement"


def edition(key, ref, inventories, shared):
    item = dict(EDITION[key], cdli_publication_id=key, cdli_reference=ref, status="asserted")
    problems = []
    if key == ORANT_15:
        if ref != "p. 9 ES 5295":
            raise ValueError(f"Unreviewed OrAnt 15 reference {ref!r}")
        problems.append(issue("period_difference",
                              "The edition title specifies pre-Sargonic Lagash. "
                              "CDLI assigns the vase to Ur III. Its date needs individual verification."))
    if key == ITT_V:
        # Huber discusses the Akkadian groups only. Do not extrapolate her
        # descriptions to the Ur and presargonic groups of the same volume.
        if not ref.isdecimal() or not any(equivalent(tok, ref) for tok in inventories):
            return None
        if 9251 <= int(ref) <= 9324:
            span, form = "9251-9324", "copies"
        elif 9390 <= int(ref) <= 9472:
            span, form = "9390-9472", "summaries"
        else:
            return None
        item["edition_history"] = {
            "inventory_range": span, "presentation": form,
            "period_of_group_in_survey": "Akkadian",
            "caution": "Huber notes uncertainty about provenance and possible later material.",
        }
        problems.append(issue("period_difference",
                              "The survey groups this ITT V range with Akkadian texts. The corpus assigns Ur III."))
    if key in (ITT_IV, ITT_V, TCTI_3):
        check = item["reference_vs_inventory"] = compare_inventory(ref, inventories)
        if check == "disagreement":
            problems.append(issue("edition_inventory",
                                  f"The {item['designation']} number differs from the L inventory in CDLI."))
        elif check == "non_numeric":
            problems.append(issue("incomplete_inventory",
                                  "This designation does not supply a complete numeric inventory."))
        if key == ITT_IV and "+" in ref and any(int(n) > 8200 for n in re.findall("[0-9]+", ref)):
            problems.append(issue("component_scope",
                                  "The reference includes a join beyond the MVN inventory ranges."))
    elif key in (MVN_6, MVN_7):
        lo, hi = map(int, item["edition_history"]["inventory_range_in_title"].split("-"))
        members = [tok for tok in inventories if lo <= numeric_part(tok) <= hi]
        if members:
            item["inventory_digits_in_range"] = members
        else:
            problems.append(issue("edition_inventory",
                                  f"No explicit L inventory in the {item['designation']} range."))
        if not ref.isdecimal():
            problems.append(issue("edition_locator",
                                  f"Nonstandard {item['designation']} locator retained in full."))
    elif key == TEL:
        item["has_numeric_cdli_inventory"] = bool(inventories)
    if shared:
        item["also_cited_by"] = sorted(shared)
        problems.append(issue("shared_edition_reference",
                              f"More than one Istanbul record cites {item['designation']} {ref}."))
    if problems:
        item["status"] = "candidate"
    return item, problems


def tcti_title(record):
    """Some designations name TCTI 3 without a normal publication link.

    A similarly numbered ITT 3 citation is never a substitute. Retain the
    title-specific CDLI ID when one exists. A designation alone is weaker.
    """
    label = record.get("designation") or ""
    hit = re.fullmatch(r"TCTI 3, ([0-9]{5})", label)
    if not hit:
        return None
    cited_ids = [link["publication_id"] for link in record.get("publications", ())
                 if link.get("publication", {}).get("designation") == label]
    return hit[1], cited_ids


def tcti_contexts(record, inventories):
    """Keep only concrete TCTI 1 page locators and explicit joins in either part.

    The reviews identify sections. They do not independently establish that
    each of the CDLI references to these sections has the correct page.
    """
    grouped = defaultdict(list)
    for p in record.get("publications", ()):
        key, ref = p["publication_id"], p.get("exact_reference") or ""
        if key in (TCTI_1, TCTI_2) and ref and not ref.isdecimal():
            role = p.get("publication_type")
            roles = grouped[key, ref]
            if role and role not in roles:
                roles.append(role)
    for (key, ref), roles in grouped.items():
        number = 1 if key == TCTI_1 else 2
        item = dict(
            designation=f"TCTI {number}", cdli_publication_id=key, cdli_reference=ref,
            year="1989" if number == 1 else "1996", cdli_roles=roles, status="asserted",
            editor="B. Lafont and F. Yıldız", url=ZA + "6" if number == 1 else JAOS,
            citation=("W. Sallaberger, ZA 82 (1992), pp. 137–138" if number == 1 else
                      "M. Molina, JAOS 121 (2001), p. 143"),
        )
        problems = []
        if "+" in ref:
            numbers = re.findall(r"[0-9]+", ref)
            check = compare_inventory("+".join(numbers), inventories)
            history = {"inventory_components": numbers, "reference_vs_inventory": check}
            if number == 2:
                # The review describes the section as spanning L 2544–4713.
                # A modern joined component need not be from the same series.
                history["section_range"] = "L 2544–4713"
                if outside := [n for n in numbers if not 2544 <= int(n) <= 4713]:
                    history["outside_section_range"] = outside
            if check == "disagreement":
                item["status"] = "candidate"
                problems.append(issue("tcti_components",
                                      "The L components in the CDLI inventory and TCTI reference differ."))
        else:
            m = re.fullmatch(r"(?:p\. )?([0-9]+)(?:-([0-9]+))?(?: \(copy( obv\.)?\)|: (missing|destroyed))?", ref)
            if not m or number != 1:
                raise ValueError(f"Unreviewed TCTI locator {ref!r}")
            lo, hi = int(m[1]), int(m[2] or m[1])
            if 25 <= lo <= hi <= 194:
                section, span = "texts and collations", "25–194"
                item["url"] = ZA + "7"
            elif 273 <= lo <= hi <= 282:
                section, span = "hand copies", "273–282"
            elif 283 <= lo <= hi <= 296:
                section, span = "photographs", "283–296"
            else:
                raise ValueError(f"Unreviewed TCTI 1 section {ref!r}")
            history = compact(dict(
                section=section, section_pages=span, pages=list(range(lo, hi + 1)),
                face="obverse" if m[3] else None, cdli_condition_annotation=m[4],
                basis="CDLI locator within a section identified by the reviewer",
            ))
            if inventories == ["00731"] and lo == 194:
                item["status"] = "candidate"
                problems.append(issue("tcti_page",
                                      "The citation p. 194 for L 731 is out of sequence. "
                                      "CDLI cites the same page for L 1037."))
        item["edition_history"] = history
        yield compact(item), problems


def build(records):
    selected, cited = {}, defaultdict(set)
    titles = {}
    for r in records:
        if not any(c["collection_id"] in ISTANBUL for c in r.get("collections", ())):
            continue
        pid = p_number(r["id"])
        if pid in selected:
            raise ValueError(f"Duplicate Istanbul record {pid}")
        links = publications(r)
        refs = [(key, ref) for key in EDITION for ref in dict.fromkeys(links.get(key, ()))]
        if TCTI_3 not in links and (title := tcti_title(r)):
            titles[pid] = title
            refs.append((TCTI_3, title[0]))
        contexts = list(tcti_contexts(r, inventory_tokens(r.get("museum_no"))))
        if refs or contexts:
            selected[pid] = r.get("museum_no") or "", refs, contexts
            for key, ref in refs:
                cited[key, ref].add(pid)

    for pid in sorted(selected):
        museum_no, refs, supplements = selected[pid]
        inventories = inventory_tokens(museum_no)
        contexts, problems = [], []
        for key, ref in refs:
            result = edition(key, ref, inventories, cited[key, ref] - {pid})
            if result:
                item, warnings = result
                if key == TCTI_3 and pid in titles:
                    item.pop("cdli_publication_id")
                    item["cdli_designation"] = "TCTI 3, " + item.pop("cdli_reference")
                    if titles[pid][1]:
                        item["cdli_title_publication_ids"] = titles[pid][1]
                    else:
                        item["status"] = "candidate"
                        item["basis"] = "artifact designation only"
                contexts.append(item)
                problems.extend(warnings)
        for item, warnings in supplements:
            contexts.append(item)
            problems.extend(warnings)
        if not contexts:
            continue
        # A doubtful secondary MVN locator does not invalidate a distinct,
        # unambiguous ITT IV reference. A contrary ITT number stays doubtful.
        yield compact(dict(
            source="istanbul_editions", source_id=pid, url=contexts[0]["url"],
            status=contexts[0]["status"], issues=problems,
            basis=("CDLI designation in the Istanbul collections" if pid in titles
                   else "CDLI publication identifier and reference in the Istanbul collections"),
            details=compact(dict(scope="edition", cdli_museum_no=museum_no, editions=contexts)),
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_editions.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli))), "Istanbul edition-context rows")


if __name__ == "__main__":
    main()
