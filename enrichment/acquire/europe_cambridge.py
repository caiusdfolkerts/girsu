"""Cambridge University Library tablets in Iraq 76 and named comparisons."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write

OBSERVED = "2026-12-26"
ARTICLE = ("https://www.academia.edu/9979362/Mesag_reports_a_murder_cuneiform_tablets_in_the_"
           "collections_of_Norwich_Castle_Museum_and_Cambridge_University_Library")
AUTHORS = "Eleanor Robson and Gábor Zólyomi"
RIGHTS = "Link to author's copy. Edition and illustrations remain with the rights holders."
PUB = dict(
    key="cdli:216171", designation="Iraq 76, pp. 189–203", authors=AUTHORS, year="2014",
    title="Mesag Reports a Murder: Cuneiform Tablets in the Collections of Norwich Castle Museum "
          "and Cambridge University Library", doi="10.1017/irq.2014.7", url=ARTICLE,
)


class Parallel(NamedTuple):
    museum_no: str
    work: int
    reference: str
    cited_as: str


# The article explicitly prints these eight P numbers. The other reference
# in n. 12, P108822, is outside this corpus.
PARALLELS = {
    109950: Parallel("OIM A31741 + OIM A31742a + frags.", 17304,
                     "HLC  072 + 054 frags (pl. 024 + 081)", "HLC 54 + 72"),
    112980: Parallel("AO 02460", 20317, "p. 279 1", "Metal 279 1"),
    134298: Parallel("LB 0270 & 0414", 110387, "157-158", "TLB 3, 157-8"),
    128580: Parallel("AO 27303", 1648732, "427", "RTC 427"),
    206650: Parallel("BM 102176", 110425, "313", "BPOA 1, 313"),
    110706: Parallel("Ist L 00836", 17906, "836", "ITT 2, 836"),
    110707: Parallel("Ist L 00837", 17906, "837", "ITT 2, 837"),
    133387: Parallel("Ist L 04226", 39298, "4226", "TCTI 2, 4226"),
}
EDITIONS = {
    480085: ("CUL BS Artefacts.14", "199-201"),
    480086: ("CUL BS Artefacts.15", "200-202"),
}


def check(row, inventory, work, reference):
    refs = [p for p in row["publications"] if p["publication_type"] == "primary"]
    if (row["museum_no"] != inventory or len(refs) != 1 or refs[0]["publication_id"] != work
            or refs[0]["publication"]["id"] != work or refs[0]["entity_id"] != row["id"]
            or refs[0]["exact_reference"] != reference):
        raise ValueError(f"Check Cambridge citation {p_number(row['id'])}")
    if row["id"] in EDITIONS and {c["collection_id"] for c in row["collections"]} != {1045}:
        raise ValueError("Check British and Foreign Bible Society holding")


def edition_row(pid):
    first = pid == 480085
    museum, reference = EDITIONS[pid]
    pages = reference.replace("-", "–")
    obj = dict(museum_no=museum, collection="Cambridge University Library",
               acquisition="On deposit with the British and Foreign Bible Society collection",
               artifact_type="tablet" if first else "tablet fragment")
    details = dict(retrieved=OBSERVED, historical_holding_reference="p. 199, Cambridge University Library",
                   found_in_collection="Early 2013 by Jill Whitelock, Keeper of Special Collections",
                   measurement_order=["width", "height", "thickness"], measurement_unit="mm")
    issues = [dict(kind="bibliography_review", detail=(
        "CDLI's work designation gives pp. 189–192. The article spans pp. 189–203."))]
    links = []
    if first:
        obj.update(dimensions="30 mm wide × 32 mm high × 13 mm thick", preservation="complete",
                   provenience="Girsu, considered almost certain")
        details.update(
            description_locator="pp. 199–200", measurement_values=["30", "32", "13"],
            storage_report="Fleece-lined cardboard box with a sticker numbered 6",
            lines_by_face={"obverse": 4, "reverse": 5, "top": 2},
            date_in_edition="Amar-Suen 8", subject="Receipt of wool (?)",
            place_basis="Comparison with other attestations of the estate administrator",
        )
        issues.append(dict(kind="dimensions_review", detail=(
            "The edition explicitly gives width 30 and height 32 mm. CDLI gives width 32 and height 30.")))
        links.extend([dict(kind="hand_copy", face=face, locator=f"p. 201, fig. 7, {face}")
                      for face in ("obverse", "reverse")])
        locator = "p. 200, CUL BS Artefacts.14"
    else:
        obj.update(dimensions="88* mm wide × 52* mm high × 23* mm thick",
                   preservation="Lower half only. Heavily abraded obverse. Reverse lost.",
                   provenience="Girsu")
        details.update(
            description_locator="p. 200", measurement_values=["88*", "52*", "23*"],
            storage_report="Flat square white cardboard box",
            obverse_lines_per_column=[8, 11, 7], subject="Five-month labour balance for a grain mill",
            restoration_note="The authors restore uncertain readings in the drawing and transliteration "
                             "with the aid of P109950. Numerical entries differ.",
            comparison_date="Šulgi 47–48, the period given for the parallel HLC 54 + 72",
        )
        issues.extend([
            dict(kind="dimensions_review", detail=(
                "The edition gives 88* × 52* × 23* mm in width, height, thickness order. "
                "CDLI gives 32 × 30 × 13 mm in that order, the same as its Artefacts.14 entry.")),
            dict(kind="date_review", detail=(
                "The study compares the same months in Šulgi 47–48 on P109950. CDLI gives "
                "Amar-Suen 8, month 4 here. The comparison does not fix a date independently.")),
        ])
        links.append(dict(kind="hand_copy", face="obverse", locator="p. 201, fig. 8"))
        locator = "pp. 200–202, CUL BS Artefacts.15"
    links.extend([dict(kind="transliteration", locator=locator),
                  dict(kind="translation", language="en", locator=locator)])
    return compact(dict(
        source_id=p_number(pid), source="europe_cambridge", status="confirmed", url=ARTICLE,
        basis="Exact shelfmark and matching primary publication pages", object=obj, details=details,
        resources=[dict(link, url=ARTICLE, credit=AUTHORS, rights=RIGHTS) for link in links],
        publications=[dict(PUB, type="edition", reference=f"pp. {pages}, {museum}")], issues=issues,
        relations=[] if first else [dict(kind="textual_parallel", target="P109950",
                                         evidence="Robson and Zólyomi, p. 200, HLC 54 + 72. "
                                                  "A comparison between two distinct physical objects.")],
    ))


def cited_row(pid):
    ref = PARALLELS[pid]
    labour = pid == 109950
    locator = "p. 200 and n. 13" if labour else "p. 200 n. 12"
    return dict(
        source_id=p_number(pid), source="europe_cambridge_citations", status="confirmed", url=ARTICLE,
        basis="Explicit printed P number and matching publication reference",
        details=dict(retrieved=OBSERVED, cdli_publication_id=ref.work,
                     comparison="Parallel labour account" if labour else "Attestation of Lu-Ninĝirsu",
                     compared_with="P480086" if labour else "P480085"),
        publications=[dict(PUB, type="discussion", reference=locator, cited_as=ref.cited_as)],
    )


def build(records):
    editions, citations = [], []
    for row in records:
        pid = row["id"]
        if pid in EDITIONS:
            inventory, reference = EDITIONS[pid]
            check(row, inventory, 216171, reference)
            editions.append(edition_row(pid))
        if pid in PARALLELS:
            ref = PARALLELS[pid]
            check(row, ref.museum_no, ref.work, ref.reference)
            citations.append(cited_row(pid))
    for group, expected in ((editions, EDITIONS), (citations, PARALLELS)):
        group.sort(key=lambda r: r["source_id"])
        if [r["source_id"] for r in group] != sorted(map(p_number, expected)):
            raise ValueError("Missing or repeated Cambridge evidence")
    return editions, citations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    for group in build(read(args.cdli)):
        name = group[0]["source"]
        print(write(args.output_dir / f"{name}.jsonl.gz", group), name)


if __name__ == "__main__":
    main()
