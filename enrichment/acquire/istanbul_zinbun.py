"""Reconcile the Girsu text editions in Zinbun 14, 18, 21 and 34/2."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, sha, write
from .istanbul import publications

KYOTO = "https://repository.kulib.kyoto-u.ac.jp/handle/2433/"
ISSUES = {
    49554: ("14", "1977", "1–54", "B000505", "Kazuya Maekawa"),
    49558: ("18", "1982", "95–121", "B000599", "Fatma Yıldız and Kazuya Maekawa"),
    49568: ("21", "1986", "91–157", "B001099", "Kazuya Maekawa"),
    95764: ("34", "2000", "145–166", "B000957", "Kazuya Maekawa"),
}
# CDLI and BDTNS retain different locators for the same items.
LOCATORS = {
    114903: ("p. 42, p. 51-52", "p. 42"),
    142605: ("p. 102 9", "p. 103 no. 9"),
    142607: ("pl. 1-4 37", "pl. 1 no. 37"),
    281692: ("Text 129", "p. 145 no. 129"),
}


def verify_kyoto(path):
    if sha(path) != "1510026372ebba83af62eec84da9fdb892655a75bbb4e744a01d1e78ed9adc78":
        raise ValueError("Check the Kyoto repository response")
    data = json.loads(path.read_bytes())
    indexed = data["_embedded"]["searchResult"]["_embedded"]["objects"]
    entry, = [x["_embedded"]["indexableObject"] for x in indexed
              if x["_embedded"]["indexableObject"]["handle"] == "2433/48783"]
    meta = {k: v[0]["value"] for k, v in entry["metadata"].items()}
    if (meta["dc.date.issued"], meta["dc.identifier.spage"], meta["dc.identifier.epage"],
            meta["dc.identifier.issue"], meta["dcterms.accessRights"]) != (
            "2000-03", "145", "166", "2", "metadata only access"):
        raise ValueError("Check the journal date and access")


def locator(pid, ref, bdt):
    if pid in LOCATORS:
        if LOCATORS[pid] != (ref, bdt):
            raise ValueError(f"Check variant reference {pid}")
    else:
        matched = re.fullmatch(r"(p\.|pl\.) (\d+) (\d+)", ref)
        if not matched or f"{matched[1]} {matched[2]} no. {matched[3]}" != bdt:
            raise ValueError(f"Check Zinbun locator {pid}")


def build(records, folder):
    chosen = {}
    for record in records:
        for key, refs in publications(record).items():
            if key not in ISSUES:
                continue
            pid = record["id"]
            ref, = refs
            # Include numbered editions and the one unnumbered Istanbul edition.
            if pid not in LOCATORS and not re.fullmatch(r"(p\.|pl\.) \d+ \d+", ref):
                continue
            if pid in chosen:
                raise ValueError(f"Duplicate primary edition at {pid}")
            chosen[pid] = key, ref, record
    if len(chosen) != 25:
        raise ValueError("Check Zinbun edition coverage")
    data = {n: {int(x["source_id"][1:]): x for x in read(folder / f"{n}.jsonl.gz")
                if int(x["source_id"][1:]) in chosen} for n in ("bdtns", "oracc")}
    for pid, (key, ref, record) in sorted(chosen.items()):
        volume, year, pages, bdt_id, authors = ISSUES[key]
        bdt = data["bdtns"][pid]
        ora = data["oracc"][pid]
        link, = [x for x in bdt["publications"] if x.get("key") == "bdtns:" + bdt_id]
        locator(pid, ref, link["reference"])
        if bdt["status"] != "confirmed" or link["type"] != "edition":
            raise ValueError(f"Check catalogue link {pid}")
        if pid != 114903 and link["designation"] not in ora["details"]["designation"].split(" = "):
            raise ValueError(f"Check ORACC citation {pid}")
        work, = [x["publication"] for x in record["publications"] if x["publication_id"] == key]
        details = dict(
            cdli_publication_id=key, cdli_reference=ref, cdli_year=work["year"],
            cdli_museum_no=record["museum_no"], oracc_designation=ora["details"]["designation"],
            oracc_url=ora["url"], bdtns_url=bdt["url"], bdtns_reference=link["reference"],
            bdtns_year=link["year"], bdtns_museum_no=bdt["object"]["museum_no"],
        )
        publication = dict(
            key=f"cdli:{key}", designation=f"Zinbun {volume}", type="edition",
            authors=authors, title=work["title"], year=year, volume=volume, pages=pages,
            journal="Zinbun", reference=link["reference"], formats=link["formats"],
            format_source="BDTNS", url=link["url"],
        )
        issues = []
        if key == 49558:
            details["authorship_note"] = "BDTNS credits both authors. CDLI lists Maekawa alone."
            details["volume_index"] = KYOTO + "298992"
        if pid == 142605:
            issues.append(dict(
                kind="page_difference",
                detail="CDLI gives p. 102 for no. 9. Both ORACC and BDTNS give p. 103.",
            ))
        if pid in (114903, 142607):
            details["locator_scope"] = "The BDTNS locator covers part of the range in CDLI."
        if pid == 281692:
            publication.update(year="2000", issue="2", url=KYOTO + "48783")
            details["repository_date"] = "2000-03"
            details["repository_access"] = "Metadata only"
            details["repository_rights"] = "© Institute for Research in Humanities, Kyoto University"
            issues.append(dict(
                kind="publication_year_difference",
                detail="CDLI and BDTNS give 1999. Kyoto’s issue metadata gives March 2000.",
            ))
        yield compact(dict(
            source_id=p_number(pid), source="istanbul_zinbun", status="asserted",
            basis="CDLI publication and BDTNS edition matched by P number, with ORACC designations checked.",
            url=publication["url"], publications=[publication], details=details, issues=issues,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--kyoto", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_zinbun.jsonl.gz")
    args = parser.parse_args()
    if args.kyoto:
        verify_kyoto(args.kyoto)
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
