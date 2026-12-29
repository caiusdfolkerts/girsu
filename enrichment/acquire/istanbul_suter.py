"""Checked publication, seal and impression references in Suter (2013)."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write
from .istanbul import issue, publications

DOI = "10.5913/2013116.ch17"
ARTICLE = "https://doi.org/" + DOI
TITLE = "The Divine Gudea on Ur III Seal Images"
SUTER = 1753094

# Table 1, p. 312. The CDLI accession, edition ID and reference provide
# checks on the identification. The last five fields describe Suter's table.
# Do not replace her uncertain assignments with modern catalogue links.
CARRIERS = (
    (131122, "BM 020962", 38258, "12", "SAT 1 12", "BM 20962", "AS 1", "S1", "unpublished"),
    (104976, "BM 012670", 27408, "84", "MVN 19 84", "BM 12670", "ŠS 3", "S2?", "unpublished"),
    (129891, "BM 014730", 36935, "130", "SNAT 130", "BM 14730", "ŠS 3", "S2?", "illegible"),
    (132183, "Ist L 02569", 39298, "2569", "TCTI 2 2569", "L. 2569", "ŠS 3", "S2?", "unpublished"),
    (111018, "Ist L 04321", 39298, "4321", "TCTI 2 4321", "L. 4321", "ŠS 6", "S2?", "unpublished"),
    (114421, "Anonymous 114421", 21545, "201", "MVN 5 201", "Amherst 149", "ŠS 8", "S2?", "sketch"),
    (114422, "MS 1726", 21545, "202", "MVN 5 202", "Amherst 150", "ŠS 8", "S2?", "as for no. 6"),
    (111703, "Ist L 06993", 18567, "6993", "ITT 5 6993, pl. I", "L. 6993", "ŠS 9", "S2", "photo"),
    (202345, "BM 022781", None, None, "Fischer, Gudea, p. 224 n. 55", "BM 22781", "ŠS 9", "S2?", "unpublished"),
    (135190, "MRAH O.0642", 42121, "19", "TSDU 19", "MRAH O.642", "ŠS 9", "S2?", "illegible"),
    (331062, "Ist L 09935", 18567, "9935", "ITT 5 9935, pl. V", "L. 9935", "ND", "S2", "photo"),
    (274369, "Ist L 10018", 18567, "10018", "ITT 5 10018, pl. IV", "L. 10018", "ND", "S2", "photo"),
    (202235, "BM 018122", 1645084, "224 n. 55; 228 fig. 12 (seal)",
     "Fischer, Gudea, p. 224 n. 55", "BM 18122", "IS 1", "S2?", "unpublished"),
    (133068, "Ist L 03872", 39298, "3872", "TCTI 2 3872", "L. 3872", "IS 1", "S2 or 3?", "unpublished"),
    (274291, "Ist L 06475", 18242, "6475", "ITT 3 6475, pl. IV", "L. 6475", "IS 2", "S3", "photo"),
    (129929, "BM 015369", 36935, "169", "SNAT 169", "BM 15369", "IS 2", "S3?", "unpublished"),
    (110781, "Ist L 00911", 1648545, "911", "TCTI 1 911", "L. 911", "IS 3", "S3?", "unpublished"),
    (110813, "Ist L 00943", 1648545, "943", "TCTI 1 943, ITT 2 pl. II", "L. 943", "IS 3", "S3", "photo"),
    (107348, "MLC 01038", 14736, "147", "BRM 3 147", "MLC 1038", "IS 5", "S3?", "unpublished"),
    (274411, "Ist L 10059", 18567, "10059", "ITT 5 10059, pls. I and IV",
     "L. 10059a–b", "ND", "S3", "photos"),
)
# Extra evidence for the numbered records in table 1.
FOLLOWUP = {
    1: ("p. 315 n. 17", "The photograph of BM 20962 supplied the basis of figure 1."),
    2: ("pp. 312–313 n. 11", "A partial impression may account for the shorter legend in the edition."),
    6: ("pp. 312–313 n. 11", "Suter compares Owen's copy, JCS 46 p. 25 no. 14a–b, with Sollberger's sketch."),
    7: ("pp. 312–313 n. 11", "The transcription differs from table 2. Suter groups it with the second legend."),
    13: ("p. 311 n. 10", "Fischer's attribution is reported with a question mark in table 1."),
    19: ("p. 313 n. 12", "A photograph suggests a different scene. Suter questions the reconstruction and owner."),
    20: ("p. 315 n. 18", "For L. 10059b Suter explicitly disputes the attribution to S2 and gives S3."),
}

# P numbers for the three *composites*, verified by figure in CDLI. A
# drawing of one reconstructed seal is not a photograph of each impression.
COMPOSITES = {
    "S1": (455790, "S003080", "316, Fig. 1", "Ur-Lama",
           "An enthroned god on a bull and an eagle above the scene. The drawing uses BM 20962."),
    "S2": (455786, "S003076a", "316, fig. 2", "Mani",
           "Gudea holds a staff. Suter questions the presence of the eagle in an earlier reconstruction."),
    "S3": (455787, "S003076b", "316, Fig. 3", "Mani",
           "Gudea holds a staff. Suter distinguishes S3 from S2 despite their matching legend."),
}

# Individual citations outside table 1. The references to Mani's and
# Lugal-durdu's seals do not identify their matrices with S1, S2 or S3.
OTHER = (
    (274299, "Ist L 06636", 18242, "6636", "ITT 3 6636, pl. I", "p. 310 n. 4", "Ur-Šarura", "asserted",
     "Suter discusses two seals under Šu-Sin. She leaves the identity of the enthroned figure open."),
    (340536, "BM 109134", 123683, "1883", "BM 109134, BPOA 2 1883 ii 6′", "p. 311 n. 10",
     "Lu-Dumuzi", "mention", "The text names the seal of Lu-Dumuzi son of Mani. No impression is established."),
    (388882, "LB 0358", None, None, "LB 358", "p. 314 n. 14", "Mani", "asserted",
     "Suter refers to a photograph in CDLI and to Fischer's composite drawing, fig. 11."),
    (116294, "BM 012960", None, None, "BM 12960", "p. 314 n. 14", "Mani", "candidate", None),
    (102103, "BM 012974", None, None, "BM 12974", "p. 314 n. 14", "Mani", "candidate", None),
    (374210, "BM 093922A", None, None, "BM 93922A", "p. 314 n. 14", "Mani", "candidate", None),
    (355941, "BM 098144", None, None, "BM 98144A", "p. 314 n. 14", "Mani", "candidate", None),
    (112862, "WML 51.63.039", 20200, "55 Liv 51 63 39", "Liv. 51 63 39", "p. 314 n. 14", "Mani", "candidate", None),
    (114860, "Ist L 07494", 62024, "7494", "ITT 4, pl. III no. 7494", "p. 314 n. 14", "Mani", "asserted",
     "The fragmentary first seal may have the same imagery as the others. Both the deity and bird are uncertain."),
    (133076, "Ist L 03880", 39298, "3880", "ITT 2, pl. III no. 3880", "p. 314 n. 15", "Lugal-durdu", "asserted",
     "The ITT plate is cited by Suter. CDLI indexes TCTI 2 for this inventory and links seal S003405."),
    (274278, "Ist L 04790", 18242, "4790", "ITT 3, pl. IV no. 4790", "p. 314 n. 15", "Lugal-durdu", "asserted", None),
    (113560, "MAH 16258", None, None, "P113560", "p. 314 n. 15", "Lugal-durdu", "asserted",
     "Suter cites a photograph of this Geneva tablet by CDLI P number."),
)
ORACC = {
    114421: "MVN 05 201 = JCS 46, p. 25 no. 14a-b = BBVO 18, p. 334 = Anonymous (=Amherst 149)",
    114422: "MVN 05 202 = CUSAS 39 080 = MS 1726 (=Amherst 150)",
    355941: "Nisaba 13 026 = BM 098144A",
}


def check_aliases(folder):
    wanted = {p_number(i): i for i in ORACC}
    checked = {}
    for row in read(folder / "oracc.jsonl.gz"):
        number = wanted.get(row["source_id"])
        if number is None:
            continue
        label = row["details"]["designation"]
        if (row["status"] not in ("confirmed", "asserted") or label != ORACC[number]
                or number in checked):
            raise ValueError(f"Check ORACC designation for {number}")
        checked[number] = dict(source="oracc", designation=label, url=row["url"])
    if set(checked) != set(ORACC):
        raise ValueError("Missing ORACC supporting designation")
    return checked


def check_inputs(records):
    expected = {item[0]: item[1:4] for item in CARRIERS + OTHER}
    figures = {v[0]: v[1:3] for v in COMPOSITES.values()}
    wanted = set(expected) | set(figures)
    checked = {}
    other_inventory = False
    for row in records:
        i = row["id"]
        if i == 274437:
            if (other_inventory or row["museum_no"] != "Ist L 19935" or
                    "19935" not in publications(row).get(18567, ()) or
                    {s["seal_no"] for s in row["seals"]} != {"S003076b"}):
                raise ValueError("Check L 19935 separately from L 9935")
            other_inventory = True
        if i not in wanted:
            continue
        if i in checked:
            raise ValueError(f"Repeated record {i}")
        links = publications(row)
        if i in figures:
            symbol, locator = figures[i]
            if (row["seal_no"] != symbol or row.get("artifact_comments") != "composite"
                    or locator not in links.get(SUTER, ())):
                raise ValueError(f"Check seal composite {i}")
        else:
            museum, pub, ref = expected[i]
            if row["museum_no"] != museum or (pub and ref not in links.get(pub, ())):
                raise ValueError(f"Check inventory or edition {i}")
        checked[i] = row
    if set(checked) != wanted or not other_inventory:
        raise ValueError("Missing seal or carrier record")
    return checked


def citation(ref, **fields):
    return dict(
        key="bdtns:B006406", doi=DOI, cdli_publication_id=SUTER, authors="Claudia E. Suter",
        year="2013", title=TITLE, designation="Suter 2013", abbreviation="Suter 2013",
        type="seal", reference=ref, url=ARTICLE, **fields,
    )


def carrier_relations(row, no, assignment, checked):
    """Retain the double possibility for no. 14, including the uncatalogued alternative."""
    ambiguous = "?" in assignment
    labels = ["S2", "S3"] if assignment == "S2 or 3?" else [assignment.rstrip("?")]
    for label in labels:
        target, symbol = COMPOSITES[label][:2]
        impressions = [x["id"] for x in row["seals"] if x["seal_no"] == symbol and x["seal"]["id"] == target]
        reverse = [x["id"] for x in checked[target]["impressions"] if x["artifact_id"] == row["id"]]
        expected = not (no == 14 and label == "S3")
        if sorted(impressions) != sorted(reverse) or len(impressions) != int(expected):
            raise ValueError(f"Check CDLI impression and composite for table 1 no. {no}")
        yield compact(dict(
            kind="proposed_seal" if ambiguous else "seal_identification", target=p_number(target),
            symbol=symbol, status="candidate" if ambiguous else "asserted",
            evidence=f"Suter gives {assignment} in table 1. CDLI cites her figure {label[1]} for {symbol}.",
            reference=f"Suter 2013, p. 312 table 1 no. {no} and p. 316 fig. {label[1]}",
            url=ARTICLE, cdli_impression_link=impressions[0] if expected else None,
            cdli_impression_present=expected, identity_merge=False,
        ))


def build(records, aliases):
    checked = check_inputs(records)
    citations = {}
    for no, data in enumerate(CARRIERS, 1):
        i, museum, pub, ref, cited, inventory, date, seal, image = data
        links = [citation(f"p. 312 table 1 no. {no}", table=1, number=no, page=312, cited=cited)]
        if no in FOLLOWUP:
            locator, note = FOLLOWUP[no]
            links.append(citation(locator, annotation=note))
        issues = []
        if no == 14:
            issues.append(issue("alternative_seals", "CDLI links S2 alone. Suter also allows S3."))
        if no == 20:
            issues.append(issue("component_scope", "CDLI gives L 10059 without Suter's suffixes a and b."))
        if no == 11:
            issues.append(issue("number_distinction",
                                "Suter names L 9935. L 19935 has a different CDLI seal assignment "
                                "and is outside this table."))
        status = "asserted" if no in (9, 20) else "confirmed"
        citations[i] = dict(
            status=status, publications=links, issues=issues,
            basis=("Printed BM number checked against CDLI." if no == 9 else
                   "Edition and base inventory agree. Component suffixes occur only in Suter." if no == 20 else
                   "Printed inventory and publication checked against CDLI and ORACC." if i in aliases else
                   "Printed inventory and publication checked against CDLI."),
            relations=list(carrier_relations(checked[i], no, seal, checked)),
            details=compact(dict(
                scope="seal_impression", cdli_museum_no=museum, cdli_edition_id=pub, cdli_reference=ref,
                supporting=aliases.get(i), cited_inventory=inventory, date_in_study=date,
                seal_owner="Lu-Dumuzi", study_assignment=seal,
                attribution_status="candidate" if "?" in seal else "asserted",
                seal_image_in_2013_table=image,
            )),
        )
    for i, museum, pub, ref, cited, locator, owner, assignment, annotation in OTHER:
        if owner == "Lugal-durdu":
            if "S003405" not in {x["seal_no"] for x in checked[i]["seals"]}:
                raise ValueError(f"Check Lugal-durdu seal on {i}")
        if assignment == "candidate":
            annotation = "Suter proposes an impression of Mani's seal."
        status = "candidate" if i == 133076 else "asserted"
        issues = []
        if i == 133076:
            issues.append(issue("edition_difference",
                                "The plate is indexed via the L number and TCTI 2. CDLI has no ITT 2 link here."))
        if i == 340536:
            issues.append(issue("mention_vs_impression",
                                "CDLI queries sealing. Suter cites a textual reference in column ii line 6′."))
        citations[i] = dict(
            status=status, publications=[citation(locator, cited=cited, **compact(dict(annotation=annotation)))],
            basis="Study locator checked against CDLI and the supporting designation where present.",
            issues=issues, details=compact(dict(
                scope="seal_mention" if assignment == "mention" else "seal_study",
                cdli_museum_no=museum, cdli_edition_id=pub, cdli_reference=ref, supporting=aliases.get(i),
                name_in_study=owner, attribution_status=assignment if assignment != "mention" else None,
            )),
        )
    for label, (i, symbol, locator, relative, annotation) in COMPOSITES.items():
        fig = int(label[-1])
        citations[i] = dict(
            status="confirmed", basis="CDLI composite, publication ID and figure agree.",
            publications=[
                citation(f"p. 313 table 2, {label}", page=313, table=2, cited=label),
                citation(f"p. 316 fig. {fig}", page=316, figure=fig, cited=label, formats=["drawing"]),
                citation("p. 315 with n. 17" if fig == 1 else "p. 315 and p. 320 n. 37",
                         annotation=annotation),
            ],
            details=dict(scope="seal_composite", cdli_symbol=symbol, cdli_reference=locator,
                         seal_owner="Lu-Dumuzi", study_assignment=label, named_relative=relative,
                         figure_basis="BM 20962 photograph" if fig == 1 else "published photographs, p. 311 n. 9"),
        )
    if set(citations) != set(checked):
        raise ValueError("Coverage mismatch")
    for number, item in sorted(citations.items()):
        yield compact(dict(source="istanbul_suter", source_id=p_number(number), url=ARTICLE, **item))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_suter.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli), check_aliases(args.evidence_dir))), "records cited by Suter")


if __name__ == "__main__":
    main()
