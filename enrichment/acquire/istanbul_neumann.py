"""Reviewed citations in Neumann (1987), including two Istanbul witnesses."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write
from .istanbul import publications

DOI = "10.11588/propylaeumdok.00000599"
SCAN = "https://d-nb.info/1227949146/34"
TITLE = "Bemerkungen zu Ehe, Konkubinat und Bigamie in neusumerischer Zeit"

# Checked P number, museum inventory, CDLI edition and exact reference,
# printed reference used by Neumann, page, note, brief subject.
CASES = (
    (101742, "BM 014821", 9102, "435 BM 14821", "AOAT 25 pp. 435–436 no. 1, lines 22–26", 132, 4,
     "Divorce in a record of several judgments."),
    (101744, "BM 015350", 9102, "437 BM 15350", "AOAT 25 pp. 437–438 no. 2, lines 11–17", 132, 4,
     "Judicial documentation of a marriage in a record of several judgments."),
    (101747, "BM 019360", 9102, "438 BM 19360", "AOAT 25 pp. 440–441 no. 5", 133, 17,
     "Award of a house to the son after his widowed mother remarried. Neumann qualifies his reconstruction of the claim."),
    (110828, "Ist L 00958", 52942, "17", "NG II no. 17", 133, 13,
     "A payment of one mina of silver following breach of a marriage agreement."),
    (111353, "Ist L 06544", 52942, "178", "NG II no. 178, line 15", 136, 35,
     "A comparison for the use of the verb dim in a formula of manumission. The CDLI reading has restorations."),
    (111358, "Ist L 06550", 52942, "6", "NG II no. 6", 136, 37,
     "An illness as grounds for a second marriage. Neumann compares Hammurapi §148."),
    (111412, "Ist L 06609", 52942, "74", "NG II no. 74, line 5", 136, 35,
     "A comparison for the use of the verb dim in a formula of manumission."),
    (111940, "SM 1904.06.013", 19323, "078 43", "JCS 16 p. 78, HSM 3662", 132, 4,
     "A court record connected with a marriage agreement."),
    (142537, "Ist L 11063", 49508, "p. 052 01", "ZA 53 p. 53 no. 1", 132, 4,
     "Judicial documentation of a marriage."),
    (142552, "Ist L 11004", 49508, "p. 075 17", "L 11004", 132, 9,
     "A private marriage contract. Neumann names the duplicate L 11067."),
    (142562, "VAT 12823", 49533, "p. 093", "ZA 53 p. 95", 132, 4,
     "A court decision about a gift from a husband to his wife."),
    (145690, "MAH 16644", 39028, "158", "TCS I no. 158", 136, 38,
     "Neumann cautiously reads this letter as evidence of a free man marrying an enslaved woman."),
    (200598, "Ist L 00235", 52942, "75", "NG II no. 75, line 8", 136, 35,
     "A comparison for the use of the verb dim in a formula of manumission."),
    (500221, "Ist L 11067", 49508, "p. 075 17b", "L 11067", 132, 9,
     "Neumann identifies this as the duplicate of a private marriage contract, L 11004."),
)
# The AOAT article has inconsistent pagination across catalogues. Verify
# each number and page, distinguishing no. 2 from the other p. 437 record.
BDTNS = {
    101742: ("bdtns:B000498", "AOAT 25, p. 435 no. 1"),
    101744: ("bdtns:B000498", "AOAT 25, p. 437 no. 2"),
    101747: ("bdtns:B000498", "AOAT 25, p. 440 no. 5"),
    111940: ("bdtns:B000371", "JCS 16, p. 78 HSM 3662"),
    142537: ("bdtns:B000350", "ZA 53, p. 52 no. 1"),
    142552: ("bdtns:B000350", "ZA 53, p. 75 no. 17a"),
    142562: ("bdtns:B000353", "ZA 53, p. 93"),
}
ORACC = {
    142552: "ZA 53, p. 75 no. 17a = L. 11004",
    500221: "ZA 53, p. 75 no. 17b = L. 11067",
}
WITNESS = {142552: 500221, 500221: 142552}
PAGES = {
    101747: "The study and BDTNS give AOAT 25 p. 440 no. 5. CDLI gives p. 438 with BM 19360.",
    142537: "The study gives p. 53. CDLI and BDTNS locate no. 1 at p. 52.",
    142562: "The study refers to p. 95 within Kienast’s article, ZA 53 pp. 93–96. CDLI indexes p. 93.",
}


def check_authorities(folder):
    result = {}
    for name, labels in (("oracc", ORACC), ("bdtns", BDTNS)):
        required = {p_number(i): i for i in labels}
        for row in read(folder / f"{name}.jsonl.gz"):
            number = required.get(row["source_id"])
            if number is None:
                continue
            if name == "oracc":
                found = (row["status"] in ("asserted", "confirmed")
                         and row.get("details", {}).get("designation") == labels[number])
                label = labels[number]
            else:
                found = row["status"] == "confirmed" and labels[number] in {
                    (p.get("key"), p.get("designation")) for p in row.get("publications", ())
                    if p.get("key_status") in ("confirmed", "asserted")
                }
                label = labels[number][1]
            if not found or (number, name) in result:
                raise ValueError(f"Check {name} reference for {row['source_id']}")
            result[number, name] = dict(source=name, designation=label, url=row["url"])
    if len(result) != len(BDTNS) + len(ORACC):
        raise ValueError("Missing supporting catalogue reference")
    return result


def page_url(page):
    return SCAN + "#page=" + str(page - 130)


def link(page, note, cited, topic, status):
    return dict(
        key="doi:" + DOI, doi=DOI, title=TITLE, year="1987", authors="Hans Neumann", type="citation",
        designation="Neumann 1987", abbreviation="Neumann 1987", status=status,
        reference=f"p. {page}, n. {note} ({cited})", cited=cited, page=page, footnote=note,
        location="note" if note in (4, 18, 38) else "main text with note",
        annotation=topic, url=page_url(page),
    )


def build(records, authorities):
    wanted = {r[0] for r in CASES}
    artifacts = {}
    for row in records:
        i = row["id"]
        if i in wanted:
            if i in artifacts:
                raise ValueError(f"Repeated record {i}")
            artifacts[i] = row["museum_no"], publications(row)
    if set(artifacts) != wanted:
        raise ValueError("Missing cited artifact")
    for number, museum, pub, ref, cited, page, note, topic in CASES:
        if artifacts[number][0] != museum or ref not in artifacts[number][1].get(pub, ()):
            raise ValueError(f"Check reference for {number}")
        supporting = [authorities[number, k] for k, table in (("bdtns", BDTNS), ("oracc", ORACC))
                      if number in table]
        status = "confirmed" if number in WITNESS else "asserted"
        items = [link(page, note, cited, topic, status)]
        issues = [dict(kind="page_difference", detail=PAGES[number])] if number in PAGES else []
        relations = []
        if number in WITNESS:
            items.append(link(134, 18, cited,
                              "Cited again in the discussion of written and oral marriage agreements.", status))
            relations.append(dict(
                kind="textual_duplicate", target=p_number(WITNESS[number]), status="asserted",
                scope="separate textual witnesses",
                evidence="Neumann identifies L 11067 as a duplicate of L 11004.",
                reference="Neumann 1987, p. 132 with n. 9 and p. 134 n. 18", url=page_url(132),
            ))
            issues.append(dict(
                kind="variant_witnesses",
                detail="The archived CDLI readings differ in the witness lists and line divisions. "
                       "The records remain distinct. CDLI has 17 and 17b where ORACC has 17a and 17b.",
            ))
        yield compact(dict(
            source="istanbul_neumann", source_id=p_number(number), status=status, url=page_url(page),
            basis=("Both inventories named in the study and checked against CDLI and ORACC."
                   if number in WITNESS else "Reviewed edition and locator checked against CDLI."),
            publications=items, issues=issues, relations=relations,
            details=compact(dict(scope="scholarly_citation", cdli_museum_no=museum,
                                 cdli_publication_id=pub, cdli_reference=ref, supporting=supporting)),
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_neumann.jsonl.gz")
    args = parser.parse_args()
    rows = build(read(args.cdli), check_authorities(args.evidence_dir))
    print(write(args.output, rows), "records cited by Neumann")


if __name__ == "__main__":
    main()
