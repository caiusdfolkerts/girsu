"""Checked page references, seal legends and inventories in Janneau's 1911 study."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, atf_profile, p_number, read, write
from .paris_publications import volume


DYN = volume(
    1648044, "DynChal", "Une dynastie chaldéenne. Les rois d’Ur",
    "Charles Guillaume Janneau", 1911, "unedynastiechald00jannuoft",
    "31d7c8b06a8355c7515567d115028e20e20f19ae540ecb642eaa7b97d4dbd86c",
    "Robarts Library, University of Toronto (sponsor University of Toronto)",
)
# CDLI citation, CDLI inventory, CDLI seals (not present as S numbers in the book).
CITED = {
    "P108815": ("p. 50 15", "AO 02458", ("S006100",)),
    "P108825": ("p. 48 14", "AO 02473", ("S002723", "S003470", "S005208")),
    "P108832": ("p. 51 16", "AO 02463", ("S005160",)),
    "P109301": ("p. 32 07", "AO —", ()),
    "P121767": ("p. 12, 04", "AO 04164", ("S006174",)),
    "P121768": ("p. 16 05", "AO 04198", ("S006158",)),
    "P128582": ("p. 54 18", "AO 02450", ("S000043",)),
    "P200613": ("p. 35, 11", "AO —", ("S003773",)),
    "P200647": ("p. 33 08", "AO —", ("S002888",)),
    "P200648": ("p. 34 09-10", "AO —", ("S004626",)),
}
LOUVRE_CITES = {
    "P108815": "p. 50, Dyn. chald. 15",
    "P108825": "p. 48, Dyn. chald. 14",
    "P121767": "p. 12, Dyn. chald. 4",
    "P128570": "p. 11 note 4",
    "P128582": "p. 54-55, Dyn. chald. 18",
    "P226946": "p. 10-11, Dyn. chald. 3",
}
# Numbered examples in the notes. Each gives both AO and RTC explicitly.
# No. 8 in the note to p. 40 supplies no RTC locator.
MESSENGERS = {
    # RTC     P           AO    first  printed page and note
    337: ("P128490", 3474, 40, "p. 40 n. 1, no. 1"),
    357: ("P128510", 3495, 40, "p. 40 n. 1, no. 2"),
    353: ("P128506", 3490, 40, "p. 40 n. 1, no. 3"),
    350: ("P128503", 3487, 40, "pp. 40–41, p. 40 n. 1, no. 4"),
    334: ("P128487", 3471, 41, "p. 41, continuation of p. 40 n. 1, no. 5"),
    326: ("P128479", 3463, 41, "p. 41, continuation of p. 40 n. 1, no. 6"),
    346: ("P128499", 3483, 41, "p. 41, continuation of p. 40 n. 1, no. 7"),
    366: ("P128519", 3506, 41, "p. 41, continuation of p. 40 n. 1, no. 9"),
    351: ("P128504", 3488, 41, "p. 41, continuation of p. 40 n. 1, no. 10"),
    345: ("P128498", 3482, 41, "p. 41, continuation of p. 40 n. 1, no. 11"),
    327: ("P128480", 3464, 41, "p. 41 n. 1"),
    322: ("P128475", 3459, 41, "pp. 41–42, p. 41 n. 2, no. 1"),
    323: ("P128476", 3460, 42, "p. 42, continuation of p. 41 n. 2, no. 2"),
    329: ("P128482", 3466, 42, "p. 42, continuation of p. 41 n. 2, no. 3"),
    328: ("P128481", 3465, 42, "p. 42 n. 1"),
    325: ("P128478", 3462, 42, "p. 42 n. 2"),
}
# The year numbers below refer to positions in Janneau's tables. Comparison,
# eponym and restoration references are not attestations of a complete date.
DATES = {
    # RTC: (physical record, first page, locator, reign as printed, years, role)
    273: ("P128427", 13, "p. 13 n. 5", "Dungi", (1,), "year formula"),
    274: ("P128428", 13, "p. 13 n. 6", "Dungi", (3,), "year formula"),
    275: ("P128429", 13, "p. 13 n. 6 and p. 14 n. 1", "Dungi", (3, 4), "restoration"),
    276: ("P128430", 13, "p. 13 nn. 4, 6 and p. 14 nn. 1–2", "Dungi", (3, 4, 5), "series and comparison"),
    277: ("P128431", 14, "p. 14 n. 2", "Dungi", (5,), "year formula"),
    278: ("P128432", 14, "p. 14 n. 2, RTC 276–280", "Dungi", (5,), "comparison within cited range"),
    279: ("P128433", 14, "p. 14 n. 2, RTC 276–280", "Dungi", (5,), "comparison within cited range"),
    280: ("P128434", 14, "p. 14 n. 2, RTC 276–280", "Dungi", (5,), "comparison within cited range"),
    281: ("P128435", 14, "p. 14 n. 3", "Dungi", (6,), "year formula"),
    282: ("P128436", 14, "p. 14 n. 4", "Dungi", (7,), "year formula"),
    283: ("P128437", 14, "p. 14 n. 4", "Dungi", (7,), "alternative year formula"),
    284: ("P128438", 14, "p. 14 n. 5", "Dungi", (8,), "year formula"),
    285: ("P128439", 14, "p. 14 nn. 5–6", "Dungi", (8, 9), "year formula and comparison"),
    288: ("P128441", 15, "p. 15 n. 15", "Dungi", (32,), "governor"),
    402: ("P128555", 15, "p. 15 n. 16", "Dungi", (33,), "alternative year formula"),
    299: ("P128452", 36, "p. 36 nn. 3–4", "Dungi", (37, 38), "spelling and governor"),
    423: ("P128576", 36, "p. 36 n. 5", "Dungi", (39,), "spelling"),
    414: ("P128567", 36, "p. 36 nn. 5–6", "Dungi", (39, 40), "spelling and governor"),
    424: ("P128577", 36, "p. 36 n. 6", "Dungi", (40,), "alternative year formula"),
    289: ("P128442", 37, "p. 37 n. 7", "Dungi", (48,), "governor"),
    291: ("P128444", 43, "p. 43 n. 1", "Bur Sin", (1,), "governor"),
    292: ("P128445", 43, "p. 43 n. 1", "Bur Sin", (1,), "governor"),
    296: ("P128449", 43, "p. 43 n. 3", "Bur Sin", (3,), "governor"),
    298: ("P128451", 43, "p. 43 n. 5 and p. 52 n. 2", "Bur Sin", (5,), "governor"),
    303: ("P128456", 44, "p. 44 n. 1", "Bur Sin", (8,), "alternative year formula"),
    308: ("P128461", 44, "p. 44 nn. 1–2 and p. 49 nn. 1–2", "Bur Sin", (8, 9), "year formulas"),
    295: ("P128448", 50, "p. 50 n. 2", "Gimil Sin", (6,), "alternative year formula"),
    404: ("P128557", 51, "p. 51 n. 1", "Gimil Sin", (7,), "comparison"),
    309: ("P128462", 52, "p. 52 n. 2", "Gimil Sin", (9,), "year formula"),
}
SEAL_NOTES = {
    # RTC, P, page, location, CDLI seal numbers, scope of the published extracts.
    417: ("P128570", 11, "p. 11 n. 4", ("S004265",), "seal legend"),
    418: ("P128571", 37, "p. 37 n. 8", ("S006148",), "seal legend in RTC 418"),
    425: ("P128578", 46, "p. 46 n. 3", ("S005889",), "seal legend and date"),
    428: ("P128581", 50, "p. 50 n. 1", ("S002057",), "seal legend and date"),
    431: ("P128584", 58, "pp. 58–59, p. 58 n. 7", ("S002148", "S002384", "S005950", "S005951"),
          "four seal legends"),
}
EXTRA = {"P128417", "P128418", "P127283", "P226934", "P226945", "P226946"}
REVIEWED = CITED.keys() | EXTRA | {r[0] for table in (MESSENGERS, DATES, SEAL_NOTES) for r in table.values()}


def page(n):
    return DYN.page(n + 20)


def entry(pid, basis, locator, first, kind="edition", status="confirmed"):
    row = DYN.entry(pid, basis, locator, first + 20, kind, status)
    row["source"] = "paris_janneau"
    row["details"]["reader_url"] = f"{DYN.url}/page/n{first + 19}/mode/1up"
    return row


def resource(kind, first, reference, scope):
    return DYN.resource(kind, first + 20, reference, scope, language="fr" if kind == "translation" else None)


def readings(first, locator, scope):
    return [resource(kind, first, locator, scope) for kind in ("transliteration", "translation")]


def references(cdli, key):
    return [p.get("exact_reference") for p in cdli.get("publications", ()) if p["publication_id"] == key]


def seals(cdli):
    return tuple(sorted(s["seal_no"] for s in cdli.get("seals", ())))


def check_atf(row, cdli, number, expected):
    inscription = cdli["inscription"]
    profile = inscription.get("profile") or atf_profile(inscription["atf"])
    if inscription["id"] != number or profile["numbered_sha256"] != expected:
        raise ValueError(f"Revisit inscription {number}")
    row["details"]["cdli_atf_check"] = dict(inscription_id=number, numbered_sha256=expected)


def check_rtc(cdli, rtc):
    ref = "418-419" if rtc == 418 else str(rtc)
    if cdli["designation"] != f"RTC {ref}" or references(cdli, 1648732) != [ref]:
        raise ValueError(f"RTC {rtc}: recheck the correspondence")


def museum_check(row, cdli, museum, number, alternate=None):
    pid = row["source_id"]
    label = f"AO {number}"
    if (cdli["museum_no"] != (alternate or f"AO {number:05d}") or
            not any(c["collection_id"] == 647 for c in cdli["collections"])):
        raise ValueError(f"Check CDLI inventory {pid}")
    row["object"] = dict(museum_no=label)
    if museum is None:
        if pid not in ("P108832", "P121768"):
            raise ValueError(f"Expected a Louvre entry for {pid}")
        return
    if museum["source_id"] != pid or museum["object"]["museum_no"] != label or museum["status"] != "confirmed":
        raise ValueError(f"Check Louvre record {pid}")
    row["details"]["louvre_url"] = museum["url"]


def direct(cdli, museum):
    pid = p_number(cdli["id"])
    exact, expected, seal_ids = CITED[pid]
    if (references(cdli, 1648044) != [exact] or cdli["museum_no"] != expected or seals(cdli) != seal_ids or
            not any(c["collection_id"] == 647 for c in cdli["collections"])):
        raise ValueError(f"Check CDLI citation for {pid}")
    basis = "CDLI cites the figure. The drawing and associated notes were checked in the scan."
    if pid in ("P108815", "P108825"):
        fourth = pid == "P108815"
        figure, first, note, field = ("XV", 50, 4, 18) if fourth else ("XIV", 48, 1, 30)
        loc = f"p. {first}, fig. {figure}"
        row = entry(pid, basis, f"{loc} and p. 49 n. {note}", first)
        number = f"AOTc {field}"
        printed_field = f"AOT, c, {field}"
        if museum["object"].get("excavation_no") != number:
            raise ValueError(f"Check AOTc at {pid}")
        row["object"] = dict(excavation_no=printed_field)
        row["details"].update(louvre_url=museum["url"], louvre_field_number=number,
                              identification_url=page(49), seal_count_in_note=1 if fourth else 3)
        row["resources"] = [resource("hand_copy", first, loc, "obverse, reverse and seal impressions")]
        if fourth:
            row["resources"].extend(readings(49, "pp. 49–50, p. 49 n. 4", "seal legend with gaps"))
            row["resources"].append(resource("hand_copy", 49, "p. 49 n. 4", "year formula"))
        else:
            row["resources"].extend(readings(49, "p. 49 n. 1", "three seal legends"))
            row["details"]["state_in_1911"] = "Tablet still inside its envelope."
            row["details"]["seal_impressions_reported"] = [
                dict(order_in_note=1, obverse="present"),
                dict(order_in_note=2, obverse=3, upper_edge=1),
                dict(order_in_note=3, reverse=3, side_edge=1),
            ]
    elif pid == "P108832":
        row = entry(pid, basis, "p. 51 fig. XVI and n. 1, continued on p. 52", 51)
        museum_check(row, cdli, museum, 2463)
        row["resources"] = [
            resource("hand_copy", 51, "p. 51, fig. XVI", "obverse, reverse and seal impressions"),
            resource("hand_copy", 52, "p. 52, top", "seal legend"),
            *readings(51, "p. 51 n. 1", "year formula"),
            *readings(52, "p. 52, top", "seal legend"),
        ]
    elif pid == "P109301":
        row = entry(pid, basis, "p. 32 n. 1, fig. VII", 32)
        row["details"].update(historical_collection="Paul Toscanne, private collection (1911)",
                              limit="The cited page gives no later owner or AO number.")
        row["resources"] = [
            resource("hand_copy", 32, "p. 32, fig. VII", "obverse and reverse"),
            resource("translation", 32, "p. 32 n. 1", "tablet"),
        ]
    elif pid in ("P121767", "P121768"):
        fragment = pid == "P121767"
        first, note, figure, number = (12, 12, "IV", 4164) if fragment else (16, 17, "V", 4198)
        loc = f"p. {first}, fig. {figure}"
        ref = f"p. {note} n. {2 if fragment else 1}"
        row = entry(pid, basis, f"{loc} and {ref}", first)
        museum_check(row, cdli, museum, number)
        row["resources"] = [
            resource("drawing", first, loc, "seal impression on clay"),
            resource("hand_copy", note, ref, "seal legend"),
            *readings(note, ref, "seal legend"),
        ]
        if not fragment:
            row["details"].update(
                reverse_observation="Janneau interprets marks on the reverse as traces of wickerwork.",
                comparison_url=page(56), comparison_reference="p. 56 n. 3",
            )
    elif pid == "P128582":
        check_rtc(cdli, 429)
        row = entry(pid, basis, "pp. 54–56, fig. XVIII and p. 54 n. 1", 54)
        museum_check(row, cdli, museum, 2450)
        check_atf(row, cdli, 2315461, "dbc548f81b54d63b7b554b0ab9d804f7995ee7c5b81134d7310121c375269085")
        row["resources"] = [
            resource("hand_copy", 54, "p. 54, fig. XVIII", "obverse"),
            resource("hand_copy", 55, "p. 55, fig. XVIII", "reverse"),
            resource("hand_copy", 55, "p. 55, lower half", "seal legend"),
            *readings(54, "pp. 54–55, p. 54 n. 1", "tablet"),
            *readings(55, "pp. 55–56, continuation of p. 54 n. 1", "seal legend"),
        ]
        row["details"].update(comparison_urls=[page(52), page(56)],
                              comparison_reference="p. 52 n. 2 and p. 56, including n. 3")
        row["issues"] = [
            dict(kind="historical_publication_distinction", detail=(
                "Janneau treats AO 2450 and RTC 429 separately. CDLI, BDTNS and the Louvre identify them."
            )),
            dict(kind="reading_difference", detail=(
                "Janneau reads four minas on the obverse and restores the month as Šekintar. "
                "The CDLI transcription gives eight minas and munu4-gu7."
            )),
        ]
    elif pid == "P200613":
        row = entry(pid, basis, "pp. 34–35, fig. XI on p. 35", 35)
        check_atf(row, cdli, 2101560, "f2873ee0afaea5a20baa98e54c00997e6cbf45c3593301ec879338315a558982")
        row["details"].update(
            historical_collection="Private collection, unnamed (1911)", discussion_url=page(34),
            further_reference="p. 60 n. 1", further_url=page(60),
            limit="The illustrated seal legend is distinct from the separate Susa object in fig. XII.",
        )
        row["resources"] = [
            resource("drawing", 35, "p. 35, fig. XI", "seal impression"),
            resource("hand_copy", 35, "p. 35, below fig. XI", "seal legend"),
            *readings(35, "p. 35, below fig. XI", "seal legend"),
        ]
        row["issues"] = [dict(kind="reading_difference", detail=(
            "Janneau reads the seal owner's name as Ur-dingir-Si-na. "
            "CDLI seal 1 line 1 gives ma!-an-szum2-na."
        ))]
    elif pid == "P200647":
        row = entry(pid, basis, "pp. 32–33, fig. VIII on p. 33", 33)
        row["details"].update(discussion_url=page(32), seal_owner_as_published="Lu-gid-da",
                              limit="Both illustrations have the caption VIII. The lower scene is reconstructed.")
        row["resources"] = [
            resource("hand_copy", 33, "p. 33, upper fig. VIII", "inscribed surface with seal impression"),
            resource("drawing", 33, "p. 33, lower fig. VIII", "reconstructed seal design"),
            *readings(33, "p. 33, beneath fig. VIII", "seal legend"),
        ]
    elif pid == "P200648":
        row = entry(pid, basis, "p. 34, figs. IX–X", 34)
        row["details"]["seal_owner_as_published"] = "Ur-Nigin-gar"
        row["resources"] = [
            resource("drawing", 34, "p. 34, fig. IX", "seal impression"),
            resource("hand_copy", 34, "p. 34, fig. X", "inscribed surface with seal impression"),
            *readings(34, "p. 34, under figs. IX–X", "seal legend and quoted document lines"),
        ]
    else:
        raise ValueError(pid)
    row["details"]["cdli_reference"] = exact
    if seal_ids:
        row["details"]["cdli_seal_numbers"] = list(seal_ids)
    return row


def messengers(items, museums):
    for rtc, (pid, number, first, loc) in MESSENGERS.items():
        cdli, museum = items[pid], museums[pid]
        check_rtc(cdli, rtc)
        ref = f"RTC {rtc}"
        if not any(pub.get("reference") == ref for pub in museum["publications"]):
            raise ValueError(f"Check {ref} in Louvre bibliography")
        label = f"AO {number}"
        basis = "The printed AO and RTC numbers agree with the Louvre. CDLI identifies the RTC text."
        row = entry(pid, basis, f"{loc}, {label}, {ref}", first)
        museum_check(row, cdli, museum, number, "AO 03163" if rtc == 326 else None)
        row["details"].update(rtc_reference=ref, cdli_museum_no=cdli["museum_no"])
        row["resources"] = readings(first, loc, "quoted messenger text")
        if rtc == 326:
            row["issues"] = [dict(kind="cdli_inventory_conflict", value=cdli["museum_no"],
                                  detail="Janneau explicitly pairs AO 3463 with RTC 326 on p. 41.")]
        yield row


def dates(items):
    for rtc, (pid, first, loc, reign, years, role) in DATES.items():
        check_rtc(items[pid], rtc)
        grouped = role == "comparison within cited range"
        row = entry(pid, "The printed RTC citation matches the numbered edition in CDLI.",
                    loc, first, "comparison", "asserted" if grouped else "confirmed")
        row["details"].update(
            rtc_reference=f"RTC {rtc}", role_in_note=role,
            year_table=dict(ruler_as_printed=reign, entries=list(years)),
            limit="Numbers in Janneau’s chronological table are not new dates for the object.",
        )
        if grouped:
            row["details"].update(scope="group", printed_range="RTC 276–280")
        if rtc == 308:
            row["details"].update(second_table=dict(ruler_as_printed="Gimil Sin", entries=[1, 2]),
                                  second_table_url=page(49))
        elif rtc == 298:
            row["details"]["further_reference_url"] = page(52)
        yield row


def seal_notes(items, museums):
    for rtc, (pid, first, loc, seal_ids, scope) in SEAL_NOTES.items():
        cdli = items[pid]
        check_rtc(cdli, rtc)
        if seals(cdli) != seal_ids:
            raise ValueError(f"Check seals at {pid}")
        row = entry(pid, "Janneau expressly cites this RTC text in the note on the seal.",
                    f"{loc}, RTC {rtc}", first)
        row["details"].update(rtc_reference=f"RTC {rtc}", cdli_seal_numbers=list(seal_ids))
        row["resources"] = readings(first, loc, scope)
        if rtc == 417:
            museum_check(row, cdli, museums[pid], 3544)
        elif rtc == 418:
            row["details"]["limit"] = "The note names RTC 418. CDLI groups RTC 418 and 419."
        elif rtc == 425:
            museum = museums[pid]
            if not any(n["value"] == "AOTc 31" for n in museum["details"]["numbers"]):
                raise ValueError("Check catalogue label at RTC 425")
            row["details"].update(louvre_url=museum["url"], historical_label="AOT, c. 31, rev.",
                                  louvre_catalogue_number="AOTc 31")
        elif rtc == 431:
            row["details"].update(
                seal_count_in_note=4,
                limit="The seal numbers are given as a set. No match by order between the two editions.",
            )
        yield row


def extra(items, museums):
    for pid, rtc, number in (("P128417", 262, 3332), ("P128418", 263, 3331)):
        check_rtc(items[pid], rtc)
        row = entry(pid, "The AO and RTC labels in the note identify the same object in CDLI and the Louvre.",
                    f"p. 5 n. 1, AO {number}, RTC {rtc}", 5, "comparison")
        museum_check(row, items[pid], museums[pid], number)
        row["details"].update(rtc_reference=f"RTC {rtc}", scope_of_comparison="reverse legend")
        yield row

    pid = "P127283"
    check_rtc(items[pid], 430)
    row = entry(pid, "The note compares the seal legend on RTC 430 with that on AO 2450.",
                "p. 56, continuation of p. 54 n. 1, RTC 430", 56, "comparison")
    row["details"].update(
        rtc_reference="RTC 430",
        observation="Janneau notes a difference in the title of the father of Arad Nannar.",
    )
    row["relations"] = [dict(kind="published_seal_comparison", target="P128582",
                             evidence="Janneau (1911), p. 56", identity_merge=False)]
    yield row

    pid = "P226934"
    row = entry(pid, "AO 246 and its five-mina inscription agree with the Louvre weight.",
                "p. 53 n. 3, AO 246", 53)
    museum_check(row, items[pid], museums[pid], 246)
    if museums[pid]["object"]["type"] != "poids":
        raise ValueError("Check identification of AO 246")
    row["object"].update(type="weight", material="polished diorite", preservation="Small chip and some wear.",
                         dimensions=dict(length="0,21", circumference="0,29", diameter="0,09 à 0,10",
                                         mass="2 kg. 510975"))
    row["details"].update(
        unit_note="The note leaves the linear unit implicit. Preserve the printed weight notation.",
        nominal_weight="5 minas", shape="ellipsoidal",
        further_reference="J. Oppert, Les Poids chaldéens, RA 5, p. 57 fig. 2 and p. 58, as cited by Janneau",
    )
    row["resources"] = readings(53, "p. 53 n. 3", "weight inscription")
    yield row

    pid = "P226945"
    row = entry(pid, "The printed AO number and Tello cone agree with CDLI and the Louvre.",
                "p. 6 n. 3, AO 4194", 6)
    museum_check(row, items[pid], museums[pid], 4194)
    row["resources"] = readings(6, "p. 6 n. 3", "cone inscription, cols. I–II")
    yield row

    pid = "P226946"
    row = entry(pid, "The Louvre cites this figure for AO 4359. The note supplies the same inventory.",
                "p. 10 fig. III and p. 11 n. 3, AO 4359", 10)
    museum_check(row, items[pid], museums[pid], 4359)
    if items[pid]["seal_no"] != "S006348":
        raise ValueError("Check AO 4359")
    row["object"]["material"] = "white marble"
    row["details"].update(cdli_seal_no="S006348", seal_owner_as_published="Ni-kal-la")
    row["resources"] = [
        resource("drawing", 10, "p. 10, fig. III", "rolled seal design and legend"),
        resource("hand_copy", 11, "p. 11 n. 3", "seal legend"),
        *readings(11, "p. 11 n. 3", "seal legend"),
    ]
    yield row


def build(cdli, louvre, supplementary):
    items, museums, museum_citations = {}, {}, {}
    for path in (louvre, supplementary):
        for r in read(path):
            pid = r["source_id"]
            found = [p.get("reference") for p in r.get("publications", ())
                     if "Janneau" in p.get("citation", "") and "Une dynastie" in p.get("citation", "")]
            if found:
                museum_citations[pid], = found
            if pid in REVIEWED:
                if pid in museums:
                    raise ValueError(f"Multiple Louvre entries for {pid}")
                museums[pid] = r
    if museum_citations != LOUVRE_CITES:
        raise ValueError("Janneau references in Louvre catalogue changed")
    for r in read(cdli):
        pid = p_number(r["id"])
        if bool(references(r, 1648044)) != (pid in CITED):
            raise ValueError(f"Changed CDLI citation for {pid}")
        if pid in REVIEWED:
            if pid in items:
                raise ValueError(f"Duplicate CDLI entry for {pid}")
            items[pid] = r
    if items.keys() != REVIEWED:
        raise ValueError("Check reviewed CDLI records")
    result = {pid: direct(items[pid], museums.get(pid)) for pid in CITED}
    for subset in (messengers(items, museums), dates(items), seal_notes(items, museums), extra(items, museums)):
        for row in subset:
            pid = row["source_id"]
            if pid in result:
                raise ValueError(f"Check repeated citation {pid}")
            result[pid] = row
    if result.keys() != REVIEWED:
        raise ValueError("Incomplete coverage")
    for pid, loc in museum_citations.items():
        result[pid]["details"].update(louvre_url=museums[pid]["url"], louvre_reference=loc)
    return [result[pid] for pid in sorted(result)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--louvre", type=Path, default=ROOT / "evidence/louvre.jsonl.gz")
    parser.add_argument("--supplementary", type=Path, default=ROOT / "evidence/paris_louvre.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_janneau.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.louvre, args.supplementary)), "Janneau references")
