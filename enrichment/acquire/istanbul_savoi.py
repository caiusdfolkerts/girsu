"""Link the independently identifiable Girsu citations indexed in Marrocchi Savoi’s thesis."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write
from .istanbul import publications

PDF = "https://iris.uniroma1.it/bitstream/11573/1722315/1/Tesi_dottorato_MarrocchiSavoi.pdf"
# The first four are in the table immediately before the text section.
# The other two are the opening of that section and a discussion of a divorce.
CITATIONS = {
    110926: ("Ist L 02789", 17906, "2789", "ITT 2 02789", "L. 02789", 45),
    110964: ("Ist L 03547", 17906, "3547", "ITT 2 03547", "L. 03547", 19),
    111346: ("Ist L 06537", 18242, "6537", "ITT 3 06537", "L. 06537", 45),
    111445: ("Ist L 06724 + 06730", 18567, "6724 + 6730", "ITT 5 06724+06730", "L. 06724 + L. 06730", 45),
    111545: ("Ist L 06837", 18567, "6837 + ?", "ITT 5 06837", "L. 06837", 45),
    128441: ("AO 03013", 1648732, "288", "RTC 288", "AO 03013", 45),
}


def build(records, folder):
    chosen = {r["id"]: r for r in records if r["id"] in CITATIONS}
    data = {n: {int(x["source_id"][1:]): x for x in read(folder / f"{n}.jsonl.gz")
                if int(x["source_id"][1:]) in chosen} for n in ("bdtns", "oracc")}
    for pid, (museum, key, ref, cited, inventory, page) in sorted(CITATIONS.items()):
        r = chosen[pid]
        bdt = data["bdtns"][pid]
        ora = data["oracc"][pid]
        if (r["museum_no"] != museum or publications(r).get(key) != [ref] or
                bdt["status"] != "confirmed" or ora["object"]["museum_no"] != inventory or
                cited not in ora["details"]["designation"].split(" = ") or
                cited not in {x["designation"] for x in bdt["publications"]}):
            raise ValueError(f"Check citation at {pid}")
        url = PDF + f"#page={page}"
        details = dict(
            thesis="https://hdl.handle.net/11573/1722315", checked="2026-12-27",
            access="Publicly indexed PDF excerpt. The repository returned 403 when checking its access policy.",
            rights="All rights reserved. Factual locators only.", cdli_museum_no=museum,
            cdli_publication_id=key, cdli_reference=ref, bdtns_url=bdt["url"], oracc_url=ora["url"],
        )
        issues = []
        if pid == 128441:
            details["scope"] = "Opening of the transliteration and commentary section"
            details["checked_cdli_lines"] = "obv. 1–11"
            if "di til-la" not in r["inscription"]["atf"] or bdt["details"]["date"] != "SH32 - 00 - 00":
                raise ValueError("Check RTC 288")
        elif pid == 110964:
            details["scope"] = "Discussion of Nin-hilisu’s divorce"
            details["checked_cdli_lines"] = "obv. 17–24"
            if "17. 1(disz) nin-hi-li-su3" not in r["inscription"]["atf"]:
                raise ValueError("Check the divorce case within ITT 2 3547")
        else:
            details["scope"] = "Catalogue table preceding the transliterations"
            details["thesis_inventory"] = inventory
            details["thesis_provenience"] = "Girsu"
        if pid == 111545:
            issues.append(dict(
                kind="component_scope",
                detail="CDLI appends + ? to the ITT reference. The thesis and BDTNS cite only L. 06837.",
            ))
        publication = dict(
            key="hdl:11573/1722315", authors="Andrea Rebecca Marrocchi Savoi", year="2024",
            title="Legami d’argilla: famiglia e società durante la Terza dinastia di Ur",
            institution="Sapienza Università di Roma", designation="Marrocchi Savoi 2024",
            type="citation", reference=f"PDF page {page} ({cited})", cited=cited, url=url,
        )
        yield compact(dict(
            source_id=p_number(pid), source="istanbul_savoi", status="asserted",
            basis="Indexed thesis reference checked against CDLI, BDTNS and ORACC.",
            url=url, publications=[publication], details=details, issues=issues,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_savoi.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
