"""Named tablets and historical collections in Molina's 2008 survey, pp. 40–42."""
import argparse
from pathlib import Path

from ..common import ROOT, p_number, read, write

SOURCE = "europe_molina"
URL = (
    "https://www.academia.edu/10126771/_The_Corpus_of_Neo_Sumerian_Tablets_an_Overview_en_S_Garfinkle_"
    "J_C_Johnoson_eds_The_Growth_of_an_Early_State_in_Mesopotamia_Studies_in_Ur_III_Administration_"
    "Biblioteca_del_Pr%C3%B3ximo_Oriente_Antiguo_5_Madrid_2008_pp_19_53"
)
AMHERST = "Lord Amherst of Hackney"
HARDING = "W. Harding-Smith"
BIRMINGHAM = "Birmingham City Museum"
KALAMAZOO = "Kalamazoo Valley Museum"
# Keyed by the printed Amherst numbers. The values retain the museum numbers
# and CDLI identifiers from the checked records, independently of their order.
BIRMINGHAM_ONLY = {
    22: (100860, "1236"), 27: (100865, "1237"), 28: (100866, "1238"),
    31: (100869, "1239"), 32: (100870, "1240"), 33: (100871, "1241"),
    34: (100872, "1242"), 35: (100873, "1243"), 40: (100878, "1244"),
    58: (100896, "1245"), 61: (100899, "1166"), 62: (100900, "0669"),
    64: (100902, "1246"), 66: (100904, "1247"), 69: (100907, "1248"),
    91: (100930, "1249"),
}
# CDLI publication identifiers and references match both editions whenever named.
NAMED = {
    105526: (494, "A.3087_1982", BIRMINGHAM, "Amherst 59 = BCT 2, 286", {8213: "059", 12762: "286"}),
    100932: (494, "A.1401_1982", BIRMINGHAM, "Amherst 93 = BCT 2, 190", {8213: "093", 12762: "190"}),
    105347: (494, "A.1149_1982", BIRMINGHAM, "Amherst 109 = BCT 2, 106", {8213: "109", 12762: "106"}),
    100893: (120, "WML 51.63.167", "Merseyside County Museums",
             "Amherst 55 = Orient 16, 94 no. 138", {8213: "055", 167287: "p. 94 138"}),
    100938: (120, "WML 51.63.163", "Merseyside County Museums",
             "Amherst 99 = Orient 16, 99 no. 151", {8213: "099", 167287: "p. 99 151"}),
    100890: (330, "MRAH O.0639", "Musées Royaux d’Art et d’Histoire",
             "Amherst 52 = RIAA 84 = TSDU 86", {8213: "052", 1641252: "084", 42121: "86"}),
    100882: (409, "FGH —", "Universidad de Santiago de Compostela",
             "Amherst 44 = AuOr 10, p. 89", {8213: "044", 12267: "p. 89 3"}),
    100891: (409, "FGH —", "Universidad de Santiago de Compostela",
             "Amherst 53 = AuOr 10, p. 90", {8213: "053", 12267: "p. 90 4"}),
    100888: (202, "KVM 32.1185", KALAMAZOO, "Amherst 50", {8213: "050"}),
    114378: (1246, "Anonymous 114378", "Anonymous private collection",
             "MVN 5, 158 = MVN 15, 243", {21545: "158", 25571: "243"}),
    114421: (1246, "Anonymous 114421", "Anonymous private collection",
             "MVN 5, 201 = JCS 46, 25 no. 14", {21545: "201", 52903: "p. 25 14"}),
    114368: (202, "KVM 32.1179", KALAMAZOO, "MVN 5, 148", {21545: "148", 350: "§3.10"}),
    114376: (202, "KVM 32.1223", KALAMAZOO, "MVN 5, 156", {21545: "156", 350: "§3.15"}),
}
for number, (pid, inventory) in BIRMINGHAM_ONLY.items():
    NAMED[pid] = (494, f"A.{inventory}_1982", BIRMINGHAM, f"Amherst {number}", {8213: f"{number:03d}"})

# These are collection-level references in the survey. No individual whereabouts
# follow from the group history alone.
HARDING_GROUP = {
    114361: ("030", "141"), 114383: ("089", "163"), 114420: ("045", "200"),
    114446: ("011", "226"), 114452: ("093", "232"), 114481: ("", "261"),
    114511: ("086", "291"),
}
WENGLER = {
    101696: (422, "Wengler 51", 32194, "p. 61 13 Wengler 51"),
    124806: (422, "Wengler 05", 32172, "p. 49 Wengler 5"),
    124807: (422, "Wengler 06", 32172, "p. 50 Wengler 6"),
    124808: (422, "Wengler 08", 32172, "p. 51 13 Wengler 8"),
    124810: (1174, "AOFU Wengler 07", 32172, "p. 51 Wengler 7"),
    124812: (422, "Wengler 16", 32172, "p. 52 16 Wengler 16"),
    124820: (1174, "AOFU Wengler 32", 32172, "p. 57 24 Wengler 32"),
    124835: (422, "Wengler 52", 32194, "p. 63 Wengler 52"),
}
TARGETS = NAMED.keys() | HARDING_GROUP.keys() | WENGLER.keys()


def article(locator):
    return dict(key="molina:bpoa:5:19", authors="Manuel Molina", year="2008",
                title="The Corpus of Neo-Sumerian Tablets: An Overview", designation="BPOA 5",
                type="collection_history", reference=locator, url=URL)


def check(row, cid, inventory, references):
    refs = {(p["publication_id"], (p.get("exact_reference") or "").strip())
            for p in row["publications"]
            if p["entity_id"] == row["id"] and p["publication"]["id"] == p["publication_id"]}
    if ({c["collection_id"] for c in row["collections"]} != {cid}
            or row["museum_no"].strip() != inventory.strip() or not references.items() <= refs):
        raise ValueError(f"Check catalogue anchors for {p_number(row['id'])}")


def record(pid):
    details = dict(retrieved="2026-12-27", source_credit="Manuel Molina",
                   rights="Copyright retained by author and publisher. Link only.")
    row = dict(source=SOURCE, source_id=p_number(pid), url=URL, details=details)
    if pid in NAMED:
        _, _, collection, entry, references = NAMED[pid]
        history = HARDING if pid in (114368, 114376) else AMHERST
        locator = "p. 41 n. 97" if history == HARDING else "p. 40 n. 94"
        row.update(status="confirmed", basis="Named item in the survey with matching CDLI publication and collection")
        details.update(scope="item", historical_collection=history, reported_collection_2008=collection,
                       survey_reference=entry)
        if pid in (114368, 114376):
            details["related_edition"] = "A. Seri, CDLJ 2007:1"
        elif pid in {v[0] for v in BIRMINGHAM_ONLY.values()}:
            details["inventory_source"] = "Watson, BCT 2, p. 125"
        if pid == 100932:
            locator = "p. 40 n. 94 and p. 41 n. 97"
            details["additional_historical_collection"] = HARDING
            row["issues"] = [dict(kind="collection_history_review", detail=(
                "The survey includes BCT 2, 190 under both Amherst and Harding-Smith. "
                "Watson’s proposed earlier provenance does not establish a transfer route."))]
        if 8213 in references:
            row["identifiers"] = [dict(scheme="amherst", value=references[8213], url=URL)]
    else:
        row.update(status="asserted", basis="CDLI inventory and publication identify the collection discussed in the survey")
        details.update(scope="collection")
        if pid in HARDING_GROUP:
            locator = "p. 41 n. 97"
            details.update(historical_collection=HARDING, collection_auction_year=1922,
                           collection_auction_house="Sotheby’s", surveyed_edition="MVN 5")
        else:
            locator = "p. 42 n. 101"
            details.update(historical_collection="B. Wengler", surveyed_edition="OrSP 5" if WENGLER[pid][2] == 32172 else "OrSP 6",
                           published_group_size=38)
    row["publications"] = [article(locator)]
    return row


def build(records):
    found = set()
    for row in records:
        pid = row["id"]
        if pid not in TARGETS:
            continue
        if pid in NAMED:
            cid, inv, _, _, refs = NAMED[pid]
            check(row, cid, inv, refs)
        elif pid in HARDING_GROUP:
            inventory, number = HARDING_GROUP[pid]
            check(row, 585, f"Harding-Smith {inventory}", {21545: number})
        else:
            cid, inv, book, number = WENGLER[pid]
            check(row, cid, inv, {book: number})
        if pid in found:
            raise ValueError(f"Repeated P{pid}")
        found.add(pid)
    if found != TARGETS:
        raise ValueError(f"Missing survey targets {TARGETS - found}")
    return [record(pid) for pid in sorted(found)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", build(read(args.cdli))), SOURCE)


if __name__ == "__main__":
    main()
