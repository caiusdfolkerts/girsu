"""Direct citations of Girsu texts in Molina's year-name lists."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from ..common import ROOT, compact, normalize, p_number, read, write

URL = "https://www.academia.edu/115342260/_I_nomi_di_anno_in_F_Pomponio_ed_Il_regno_della_Terza_Dinastia_di_Ur_Studi_Semitici_NS_25_Roma_2023_pp_259_298"
TITLE = "I nomi di anno"
VOLUME = "F. Pomponio (ed.), Il regno della Terza Dinastia di Ur, Studi Semitici NS 25"

# Article citation, CDLI publication and exact reference, then one or more
# (printed page, Molina's label) pairs. Letters on Ur-Namma labels are local
# to the cited system. Asterisks mark uncertain positions in the sequence.
EDITIONS = {
    "P104798": ("Babyl. 8, HG 1", 12330, "09, HG 01", (264, "SH09")),
    "P109134": ("DoCu Strasbourg 49", 63638, "49", (264, "SH08 A")),
    "P115866": ("MVN 10 93", 23176, "93", (266, "SH17")),
    "P116013": ("RA 73, p. 30 no. 28", 35195, "p. 30 28", (263, "SH05 A")),
    "P127973": ("RA 65, p. 19 no. 1", 35178, "p. 19 1", (264, "SH06")),
    "P127974": ("RA 65, p. 19 no. 2", 35178, "p. 19 2", (264, "SH06")),
    "P127975": ("RA 65, p. 19 no. 3", 35178, "p. 19 3", (264, "SH06")),
    "P127976": ("RA 65, p. 20 no. 4", 35178, "p. 20 4", (264, "SH06")),
    "P127977": ("RA 65, p. 20 no. 5", 35178, "p. 20 5", (264, "SH06")),
    "P127978": ("RA 65, p. 20 no. 6", 35178, "p. 20 6", (264, "SH06")),
    "P127979": ("RA 65, p. 20 no. 7", 35178, "p. 20 7", (264, "SH07")),
    "P127980": ("RA 65, p. 20 no. 8", 35178, "p. 20 8", (264, "SH07")),
    "P128416": ("RTC 261", 1648732, "261", (261, "UNa")),
    "P128417": ("RTC 262", 1648732, "262", (261, "UNa")),
    "P128418": ("RTC 263", 1648732, "263", (261, "UNa")),
    "P128420": ("RTC 265", 1648732, "265", (261, "UNc")),
    "P128421": ("RTC 266", 1648732, "266", (263, "SH03*")),
    "P128422": ("RTC 268", 1648732, "268", (269, "SH23 C")),
    "P128423": ("RTC 269", 1648732, "269", (261, "UNe")),
    "P128424": ("RTC 270", 1648732, "270", (265, "SH14 B*")),
    "P128425": ("RTC 271", 1648732, "271", (261, "UNg*")),
    "P128426": ("RTC 272", 1648732, "272", (264, "SH06")),
    "P128427": ("RTC 273", 1648732, "273", (262, "SH01")),
    "P128428": ("RTC 274", 1648732, "274", (263, "SH04 B")),
    "P128429": ("RTC 275", 1648732, "275", (263, "SH05 A")),
    "P128430": ("RTC 276", 1648732, "276", (263, "SH04 B"), (263, "SH05 A"), (264, "SH06")),
    "P128431": ("RTC 277", 1648732, "277", (264, "SH06")),
    "P128432": ("RTC 278", 1648732, "278", (264, "SH06")),
    "P128433": ("RTC 279", 1648732, "279", (264, "SH06")),
    "P128434": ("RTC 280", 1648732, "280", (264, "SH06")),
    "P128435": ("RTC 281", 1648732, "281", (264, "SH07")),
    "P128436": ("RTC 282", 1648732, "282", (264, "SH08 A")),
    "P128437": ("RTC 283", 1648732, "283", (264, "SH08 A")),
    "P128439": ("RTC 285", 1648732, "285", (264, "SH09"), (265, "SH10")),
    "P128440": ("RTC 286", 1648732, "286", (265, "SH10")),
    "P200585": ("ZA 90, p. 169 AO 29700", 52934, "169, AO 29700", (265, "SH10"), (268, "SH22 C*")),
    "P200586": ("ZA 90, p. 167 AO 7872", 52934, "167, AO 07872", (268, "SH22 C*")),
    "P200631": ("NFT p. 185 AO 4305", 231444, "185, AO 4305", (267, "SH21 A")),
    "P200632": ("NFT p. 185 AO 4308", 231444, "185, AO 4308", (261, "UNd")),
    "P217004": ("RTC 232", 1648732, "232", (265, "SH14 B*")),
}

# Each of these P numbers occurs explicitly with the following museum label.
DIRECT = {
    "P234852": ("KM 89061", 287, "AMB-06c"),
    "P341960": ("ANM 3707", 268, "SH22 C*"),
    "P388615": ("LB 48", 264, "SH08 A"),
    "P389004": ("LB 489", 269, "SH24/SH31/SH33"),
    "P406557": ("SM 1909.05.446", 269, "SH23 C"),
    "P453231": ("NMS A.1907.690.17", 268, "SH22 C*"),
    "P491924": ("AO 3366", 261, "UNe"),
}


def additional_years(path=Path(__file__).with_suffix(".tsv")):
    """Keep distinct P records and edition locators. A repeated citation is one row."""
    rows = {}
    seen = {(f"cdli:{pub}", ref) for _, pub, ref, *_ in EDITIONS.values()}
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            pid = row["source_id"]
            locator = (row["work"], row["reference"])
            if pid in EDITIONS or pid in DIRECT or pid in rows or locator in seen:
                raise ValueError(f"{pid} repeated Molina citation or locator")
            rows[pid] = row
            seen.add(locator)
    return rows


ADDITIONS = additional_years()
BDTNS = {p for p, r in ADDITIONS.items() if r["work"].startswith("bdtns:")}
REVIEWED = set(EDITIONS) | set(DIRECT) | set(ADDITIONS)

# A citation in the discussion can be secure even when the passage
# leaves the date or the genre open. Keep it outside the year-name lists.
DISCUSSION = {
    268: "Molina compares the attestations of Šabanasig.",
    273: "Molina discusses the oracle consultation for Enmaḫgalana. He leaves AS03 and AS04 open.",
    288: "Molina cites the Girsu example under AMB-08b in support of AS09.",
}
ARCHIVES = {
    "P379796": "Molina uses this document to mark the end of the Girsu series.",
    "P320044": "Molina reports the catalogue entry but says he could not verify the text.",
    "P114999": "Molina cites this tablet at the start of the Girsu messenger series.",
    "P133500": "Molina cites this tablet at the end of the Girsu messenger series.",
    "P320380": "Molina considers a possible further messenger text. The genre is tentative.",
}


def discussion(pid, page):
    detail = ARCHIVES.get(pid) or DISCUSSION[page]
    note = 8 if page == 273 else 18 if pid == "P320044" else None
    return compact(dict(page=page, note=note, detail=detail))


def bdtns_anchor(spec, pub):
    # A study can discuss another tablet on the identical page. In
    # particular, Studi Mayer p. 62 is the edition of P208505 and a
    # discussion of P200585.
    kind = "cataloguing" if spec["cited_label"].startswith(("CBT ", "ITT ")) else "edition"
    return (pub.get("type") == kind and pub.get("key") == spec["work"]
            and pub.get("designation") == spec["reference"])


def match_bdtns(pid, item, oracc, bdtns):
    """Check full citations and inventories where CDLI lacks the printed locator."""
    spec = ADDITIONS[pid]
    label = spec["cited_label"]
    if (not bdtns or bdtns["source_id"] != pid or bdtns["status"] != "confirmed"
            or bdtns["details"].get("linked_p_ids") != [pid]
            or normalize(label) != normalize(spec["reference"])
            or not any(bdtns_anchor(spec, p) and p.get("key_status") == "confirmed"
                       for p in bdtns["publications"])):
        raise ValueError(f"{pid} BDTNS citation changed")
    mark = item["museum_no"]
    if pid == "P214731":
        if mark != "Ist L 07662" or oracc["object"]["museum_no"] != "L. 07662":
            raise ValueError(f"{pid} ITT inventory changed")
    else:
        if normalize(mark) != normalize(oracc["object"]["museum_no"]):
            raise ValueError(f"{pid} inventory changed")
        if label.startswith("CBT "):
            if normalize(label.split(", ", 1)[1]) != normalize(mark):
                raise ValueError(f"{pid} CBT inventory changed")
        elif normalize(label) not in {normalize(s) for s in oracc["details"]["designation"].split(" = ")}:
            raise ValueError(f"{pid} ORACC citation changed")
    return label, spec["work"], [(int(spec["page"]), spec["label"])]


def match(item, oracc, bdtns=None):
    pid = p_number(item["id"])
    if pid != oracc["source_id"]:
        raise ValueError(f"{pid} ORACC mismatch")
    if pid in DIRECT:
        inventory, page, code = DIRECT[pid]
        if normalize(inventory) != normalize(oracc["object"]["museum_no"]):
            raise ValueError(f"{pid} ORACC inventory changed")
        cdli_number = "NMSA 3707" if pid == "P341960" else inventory
        if normalize(item["museum_no"]) != normalize(cdli_number):
            raise ValueError(f"{pid} CDLI inventory changed")
        return f"CDLI {pid} ({inventory})", None, [(page, code)]
    if pid in BDTNS:
        return match_bdtns(pid, item, oracc, bdtns)
    if pid in ADDITIONS:
        spec = ADDITIONS[pid]
        label, ref = spec["cited_label"], spec["reference"]
        pub = int(spec["work"].removeprefix("cdli:"))
        observations = [(int(spec["page"]), spec["label"])]
    else:
        label, pub, ref, *observations = EDITIONS[pid]
    if not any(n["publication_id"] == pub and n.get("exact_reference") == ref for n in item["publications"]):
        raise ValueError(f"{pid} publication or locator changed")
    if normalize(label) not in {normalize(s) for s in oracc["details"]["designation"].split(" = ")}:
        raise ValueError(f"{pid} ORACC publication changed")
    return label, f"cdli:{pub}", observations


def entry(item, oracc, bdtns=None):
    pid = p_number(item["id"])
    label, pub, observations = match(item, oracc, bdtns)
    if pid in BDTNS:
        basis = "Molina’s reference checked against the BDTNS bibliography, CDLI inventory and ePSD2."
    elif pub:
        basis = "Molina’s edition citation checked against CDLI and ePSD2."
    else:
        basis = "Molina explicitly names the P number and museum label. ORACC corroborates both."
    dates = []
    issues = []
    # Nisaba 33 940 is also cited under SH24 B on the following page.
    passage = discussion(pid, 268) if pid == "P361973" else None
    for page, code in observations:
        if not code:
            passage = discussion(pid, page)
            continue
        reason = None
        if code.endswith("*"):
            reason = "Molina marks the chronological placement as uncertain."
        if code == "SH22 C*":
            reason = "Molina questions SH12 and prefers a place near SH23. SH22 C* remains tentative."
        if code == "SH10" and pid == "P200585":
            reason = "Molina questions this reading on p. 268."
        if code == "AMB-06c":
            reason = "Ambiguous formula SH39 or SS06. The group discussion does not settle this tablet."
        if code == "SH24/SH31/SH33":
            reason = "Molina explicitly leaves the three-way attribution unresolved."
        if pid == "P202591":
            reason = "Molina places a question mark after the reference to BM 25978."
        dates.append(compact(dict(page=page, label=code, status="candidate" if reason else "asserted",
                                  qualification=reason)))
    if pid == "P217004":
        issues.append(dict(kind="questioned_citation", detail="The reference to RTC 232 itself has a question mark."))
    if pid == "P202591":
        issues.append(dict(kind="questioned_citation", detail="Molina prints CBT 3 BM 25978 with a question mark."))
    if any(d["status"] == "candidate" for d in dates):
        issues.append(dict(kind="uncertain_year_name", detail="See the qualifications on each source label."))
    pages = sorted({page for page, _ in observations} | ({passage["page"]} if passage else set()))
    reference = ("p. " if len(pages) == 1 else "pp. ") + ", ".join(map(str, pages))
    if passage and passage.get("note"):
        reference += f', n. {passage["note"]}'
    publication = dict(type="discussion", designation="Molina 2023, ch. IX", title=TITLE, year="2023",
                       authors="Manuel Molina", volume_title=VOLUME, reference=reference, url=URL)
    details = compact(dict(
        checked="2026-12-29" if pid in ADDITIONS else "2026-12-26",
        section="IX", cited_publication=pub, cited_label=label,
        cited_reference=ADDITIONS.get(pid, {}).get("reference"),
        bdtns_url=bdtns["url"] if pid in BDTNS else None,
        discussion=passage, cdli_dates_referenced=item.get("dates_referenced"),
        chronology="Molina 2023, pp. 259–298. Labels belong to the author’s chronology.",
        oracc_url=oracc["url"], oracc_designation=oracc["details"]["designation"],
        rights="Bibliographic and chronological references only. See the linked publication for rights.",
    ))
    details["year_name_observations"] = dates
    return compact(dict(
        source_id=pid, source="paris_years", status="candidate" if pid in ("P217004", "P202591") else "confirmed",
        url=URL, basis=basis, publications=[publication], details=details, issues=issues,
    ))


def build(cdli, oracc, bdtns=ROOT / "evidence/bdtns.jsonl.gz"):
    indexed = {r["source_id"]: r for r in read(oracc)
               if r["source_id"] in REVIEWED and r["source"] == "oracc"}
    rows = {}
    bibliography = {}
    # Reject an exact locator reused on another P. The item number alone
    # is common across editions and cannot establish the match.
    refs = {(r["work"], r["reference"]): pid for pid, r in ADDITIONS.items()}
    for row in read(bdtns):
        pid = row["source_id"]
        for pub in row.get("publications", ()):
            owner = refs.get((pub.get("key"), pub.get("designation")))
            if owner and owner != pid and bdtns_anchor(ADDITIONS[owner], pub):
                raise ValueError(f"{owner} BDTNS citation also occurs on {pid}")
        if pid in BDTNS:
            if pid in bibliography:
                raise ValueError(f"Multiple BDTNS sources for {pid}")
            bibliography[pid] = row
    for item in read(cdli):
        pid = p_number(item["id"])
        for pub in item.get("publications", ()):
            owner = refs.get((f'cdli:{pub["publication_id"]}', pub.get("exact_reference")))
            if owner and owner != pid:
                raise ValueError(f"{owner} CDLI citation also occurs on {pid}")
        if pid in REVIEWED:
            if pid in rows:
                raise ValueError(f"Duplicate CDLI source {pid}")
            rows[pid] = entry(item, indexed[pid], bibliography.get(pid))
    if rows.keys() != REVIEWED:
        raise ValueError("Missing cited CDLI sources")
    for pid in sorted(rows):
        yield rows[pid]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--oracc", type=Path, default=ROOT / "evidence/oracc.jsonl.gz")
    parser.add_argument("--bdtns", type=Path, default=ROOT / "evidence/bdtns.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_years.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.oracc, args.bdtns)), "year-name citations")
