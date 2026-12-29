"""Historical find locations, copies and measurements in Nouvelles fouilles de Tello."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, p_number, read, write
from .paris_publications import volume

NFT = volume(
    231444, "NFT", "Nouvelles fouilles de Tello",
    "Gaston Cros, Léon Heuzey and François Thureau-Dangin", 1910, "nouvellesfouille00crosuoft",
    "0d2493af5d547d89b6d4ba9fd602b0f01d8686a6cbbd6263ba1a625007ade17a",
    "Robarts Library, University of Toronto (sponsor MSN)",
)
PLATE = {
    # Louvre number, location on the page, explicit captions or object description.
    "P121767": (4164, "upper right", "envelope fragment"),
    "P121768": (4198, "right below AO 4164", "bulla"),
    "P121769": (4209, "middle below AO 4237", "tablet, obverse and reverse"),
    "P121770": (4210, "right below AO 4198", "tablet, two drawings"),
    "P121771": (4237, "upper middle", "bulla"),
    "P200631": (4305, "lower left", "tablet, obverse and reverse"),
    "P200632": (4308, "upper left", "tablet, obverse and reverse"),
}
SPECIAL = {
    # CDLI museum number, CDLI cited reference, Louvre reference.
    "P226945": ("AO 04194", "NFT", "NFT p.167-170"),
    "P226946": ("AO 04359", "143", "p. 143"),
    "P480962": ("AO 04201", "p. 248 AO 04201", "p. 248"),
}
SOCKETS = {
    "P226944": ("01", "AO 03298a/b"),
    "P227480": ("02", "AO 03298a/g"),
    "P227481": ("03", "unknown"),
    "P227482": ("04", "unknown"),
}
REVIEWED = PLATE.keys() | SPECIAL.keys() | SOCKETS.keys()


def page(n):
    return NFT.page(n + 14)


def entry(pid, basis, locator, first, kind="edition", status="confirmed"):
    row = NFT.entry(pid, basis, locator, first + 14, kind, status)
    row["source"] = "paris_tello"
    row["details"]["reader_url"] = f"{NFT.url}/page/n{first + 13}/mode/1up"
    return row


def figure(kind, first, reference, scope, french=False):
    return NFT.resource(kind, first + 14, reference, scope, language="fr" if french else None)


def cited_ao(cdli, museum, label, reference, catalogue_ref):
    pid = p_number(cdli["id"])
    if (cdli["museum_no"] != label or not any(c["collection_id"] == 647 for c in cdli["collections"])
            or not any(c["publication_id"] == 231444 and c.get("exact_reference") == reference
                       for c in cdli["publications"])):
        raise ValueError(f"{pid} NFT assignment changed")
    if not museum:
        if pid != "P121768":
            raise ValueError(f"Missing Louvre cross-check {pid}")
        return
    expected = "AO " + str(int(label.split()[1]))
    if (museum["source_id"] != pid or museum["object"]["museum_no"] != expected
            or museum["status"] != "confirmed" or not any(
                c.get("reference") == catalogue_ref and "Nouvelles fouilles" in c.get("citation", "")
                for c in museum["publications"])):
        raise ValueError(f"Revisit Louvre NFT citation for {pid}")


def plate(cdli, museum):
    pid = p_number(cdli["id"])
    number, position, scope = PLATE[pid]
    label = f"AO {number}"
    cited_ao(cdli, museum, f"AO {number:05d}", "185, " + label, "p. 184-185")
    row = entry(pid, "CDLI cites the page and inventory printed above this hand copy.",
                f"p. 185, {label}", 185)
    row["object"] = dict(museum_no=label)
    row["resources"] = [figure("hand_copy", 185, f"p. 185, {label}, {position}", scope)]
    row["details"].update(locator=position, caption_scope=scope)
    if pid in ("P121767", "P121768"):
        on_envelope = pid == "P121767"
        row["resources"].append(figure(
            "translation", 249 if on_envelope else 248, "p. 249 n. 1" if on_envelope else "p. 248 n. 1",
            "seal inscription", True,
        ))
        row["details"]["seal_reference"] = dict(
            page=249 if on_envelope else 248, object_type=scope,
            printed_inventory_in="n. 1", ruler="Dounghi",
            seal_name_as_published="Our-Pasag" if on_envelope else "Our-Doun-pa-è",
        )
    if pid == "P121767":
        row["object"]["preservation"] = "Part of an envelope with a seal impression."
    elif pid == "P121768":
        row["object"]["preservation"] = "Fragment with impressions of a cord knot on the reverse."
        row["details"]["find_context"] = dict(
            place="Tell-des-Tablettes", year=1904, status="candidate", reference="p. 248", url=page(248),
            limit="The excavator expresses uncertainty about the assignment to this campaign.",
        )
        row["details"]["discussion"] = dict(url=page(183), reference="p. 183", scope="seal holder")
    elif pid == "P121771":
        row["details"]["discussion"] = dict(
            url=page(183), reference="p. 183", scope="month name",
            observation="Thureau-Dangin compares the month name with the Nippur calendar.",
        )
    elif pid in ("P200631", "P200632"):
        row["details"]["dating"] = dict(
            url=page(183), reference="p. 183", status="candidate",
            observation="Thureau-Dangin suggests the beginning of the Ur dynasty or shortly before it.",
        )
    return row


def find_plan(letter, position, reference, location):
    number = {"E": 121, "F": 229}[letter]
    return dict(plan=letter, point=position, url=page(number), reference=reference, location=location,
                credit=f"Gaston Cros, NFT (1910), plan {letter}, {NFT.host}", rights=NFT.rights)


def special(cdli, museum):
    pid = p_number(cdli["id"])
    cited_ao(cdli, museum, *SPECIAL[pid])
    basis = "CDLI and the Louvre cite NFT for the same inventory. The cited illustrations were checked."
    if pid == "P226945":
        row = entry(pid, basis, "p. 138 and pp. 167–170", 167)
        row["object"] = dict(type="cone", material="clay")
        row["details"].update(
            find_context=find_plan("E", "b", "p. 138", "Tell H, trench III, northwest corner"),
            excavation_url=page(138),
            limit="The excavator doubts this was the original location. The measured vessel on p. 138 is separate.",
        )
        row["resources"] = [
            figure("hand_copy", 169, "p. 169", "inscription, cols. I–II"),
            figure("transliteration", 167, "pp. 167–168", "cone inscription"),
            figure("translation", 167, "pp. 167–168", "cone inscription", True),
        ]
    elif pid == "P226946":
        row = entry(pid, basis, "p. 143", 143)
        row["object"] = dict(material="whitish marble", dimensions=dict(height="40 mm", diameter="25 mm"))
        row["details"].update(
            find_context=find_plan("E", "d", "p. 143", "Tell H, trench VII, south end, depth 0.15 m"),
            measurements_as_printed="0.040 m × 0.025 m", cdli_seal_no="S006348",
        )
        if cdli["seal_no"] != "S006348":
            raise ValueError("Check seal AO 4359")
        row["resources"] = [
            figure("drawing", 143, "p. 143, left", "cylinder with dimensions"),
            figure("hand_copy", 143, "p. 143, right", "rolled seal design with inscription"),
            figure("translation", 143, "p. 143", "seal legend", True),
        ]
    else:
        row = entry(pid, basis, "pp. 247–248, upper figure on p. 248", 248)
        row["object"] = dict(type="detached seal impression", material="clay")
        row["details"].update(
            find_context=dict(reference="p. 247", url=page(247), year_of_field_sketch=1903,
                              limit="The field sketch did not record an exact location."),
        )
        row["issues"] = [dict(
            kind="object_type_difference",
            detail="CDLI calls AO 4201 a bulla. NFT p. 248 describes a separate model of the impression.",
        )]
        row["resources"] = [
            figure("drawing", 248, "p. 248, upper left", "detached impression"),
            figure("translation", 248, "p. 248, upper text", "seal legend", True),
        ]
    return row


def socket(cdli, source):
    pid = p_number(cdli["id"])
    exemplar, museum = SOCKETS[pid]
    title = f"RIME 3/2.01.04.13, ex. {exemplar}"
    if (cdli["designation"] != title or cdli["museum_no"] != museum
            or cdli["artifact_type"]["artifact_type"] != "socket"
            or not any(p["publication_id"] == 1645537 and
                       p["exact_reference"].lstrip(".") == title.split("3/2.")[1]
                       for p in cdli["publications"])):
        raise ValueError(f"Check RIME socket witness {pid}")
    if pid == "P227481":
        if (not any(p["publication_id"] == 231444 for p in cdli["publications"])
                or source["source_id"] != pid or source["object"]["dimensions"] !=
                dict(height="180.0", width="230.0", thickness="350.0", unit="mm")):
            raise ValueError("Check 1903 doorway discovery")
        row = entry(pid, "CDLI cites NFT. The measurements match the third of the four sockets on pp. 58 and 237.",
                    "p. 9, pp. 56–58 and 237–239", 56)
        row["object"] = dict(
            material="grey-flecked dark diorite", date_discovered="1903",
            dimensions=dict(height="0.18 m", width="0.23 m", length="0.35 m"),
        )
        row["details"].update(
            find_context=find_plan("F", "N", "pp. 9, 58, 237–238", "Tell-des-Tablettes, in situ below the wall"),
            measurements_url=page(237), measurements_reference="p. 237",
            axis_note="Cros calls the third dimension length. CDLI uses its thickness field.",
            comparison=dict(reference="pp. 238–239", url=page(238), observation=(
                "The excavator identifies traces of prior use, a second socket and bitumen under this stone."
            )),
        )
        row["resources"] = [
            figure("hand_copy", 56, "p. 56", "1903 socket inscription"),
            figure("transliteration", 57, "p. 57", "1903 socket inscription"),
            figure("translation", 57, "p. 57", "1903 socket inscription", True),
        ]
    elif pid == "P227482":
        row = entry(pid, "The fourth exemplar of the inscription may correspond to Cros’s 1904 find.",
                    "pp. 58 and 238–239", 238, "comparison", "candidate")
        row["details"].update(
            find_context=find_plan("F", "O", "pp. 58, 238", "Tell-des-Tablettes, opposite the 1903 socket"),
            dimensions_of_1904_find=dict(height="0.25 m", width="0.33 m", length="0.35 m"),
            limit="The discovery order alone cannot prove the identity of RIME exemplar 04.",
        )
    else:
        row = entry(pid, "NFT distinguishes the two earlier Sarzec finds within the four-inscription group.",
                    "pp. 58 and 237", 58, "comparison", "asserted")
        row["details"].update(
            scope="group", historical_group="Earlier pair of Arad-Nannar sockets from Tell-des-Tablettes",
            discussion_url=page(237),
            limit="The report distinguishes an unfinished text but supplies no correspondence with AO suffixes.",
        )
    row["details"].update(cdli_designation=title, cdli_museum_no=museum,
                          group_reference="NFT p. 58", group_url=page(58))
    return row


def build(cdli, louvre, evidence):
    objects = {}
    for r in read(louvre):
        pid = r["source_id"]
        if pid in PLATE or pid in SPECIAL:
            if pid in objects:
                raise ValueError(f"Additional museum entry for {pid}")
            objects[pid] = r
    measurement, = (r for r in read(evidence) if r["source_id"] == "P227481")
    result = {}
    for r in read(cdli):
        pid = p_number(r["id"])
        if pid not in REVIEWED:
            if any(p["publication_id"] == 231444 for p in r.get("publications", ())):
                raise ValueError(f"Additional NFT citation {pid}")
            continue
        if pid in result:
            raise ValueError(f"Duplicate CDLI entry {pid}")
        if pid in SOCKETS:
            row = socket(r, measurement)
        elif pid in PLATE:
            row = plate(r, objects.get(pid))
        else:
            row = special(r, objects[pid])
        if pid in objects:
            row["details"]["louvre_url"] = objects[pid]["url"]
        result[pid] = row
    if set(result) != REVIEWED:
        raise ValueError("Check NFT coverage")
    return [result[pid] for pid in sorted(result)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--louvre", type=Path, default=ROOT / "evidence/louvre.jsonl.gz")
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_tello.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.louvre, args.evidence)), "Tello excavation references")
