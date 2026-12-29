"""Cross-check the residual Istanbul edition references and separate conflicting numbers."""
from __future__ import annotations

import argparse
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, write
from .istanbul import publications

# Work key, expected BDTNS identifier, number of edition links.
WORKS = {
    9059: ("B000421", 4), 9088: ("B000489", 1), 24972: ("B000686", 2),
    117701: ("B000678", 5), 34617: ("B000022", 3), 34975: ("B000152", 4),
    111260: ("B000453", 4), 52942: ("B000332", 1),
}
# Only the Istanbul items in this subset of the printed works.
EXCEPTIONS = {200602: 138845, 499938: 17906, 274317: 18242, 274435: 18567, 429435: 18567}
PRIMARY = {
    9059: {101712, 101713, 101714, 101715}, 9088: {101739},
    34975: {127718, 127723, 127724, 127725}, 111260: {141835, 141872, 141873, 141912},
    52942: {200633},
}
MISSING = {"Ist —", "Ist PD —"}


def select(records):
    chosen = {}
    check = {}
    for r in records:
        pid = r["id"]
        if pid in {110984, 133108}:
            check[pid] = r
        if not any(c["collection_id"] == 326 for c in r.get("collections", ())):
            continue
        keys = {k for k in set(publications(r)) & set(WORKS) if k not in PRIMARY or pid in PRIMARY[k]}
        if pid in EXCEPTIONS:
            keys.add(EXCEPTIONS[pid])
        if not keys:
            continue
        key, = keys
        ref, = publications(r)[key]
        chosen[pid] = r, key, ref
    for key, (_, count) in WORKS.items():
        if sum(k == key for _, k, _ in chosen.values()) != count:
            raise ValueError(f"Check work coverage for {key}")
    if len(chosen) != 29:
        raise ValueError("Check catalogue subset")
    return chosen, check


def locator(key, ref):
    if key in (9059, 9088):
        page, number = re.fullmatch(r"(?:p\. )?(\d+),? (\d+)", ref).groups()
        return f"p. {int(page)} no. {number}"
    if key in (24972, 117701):
        return ref.zfill(4)
    if key == 34617:
        return {"067": "p. 5 Vd 67", "144": "p. 3 Vd 144", "314": "p. 4 Th 314"}[ref]
    if key == 34975:
        return "p. 44 MIO " + ref.split()[-1].zfill(5)
    if key == 111260:
        return "no. " + ref
    return ref


def comparison(pid, row, key, ref, bdt, ora, details, issues):
    link, = [x for x in bdt["publications"] if x.get("key") == "bdtns:" + WORKS[key][0]]
    if (bdt["status"] != "confirmed" or link["reference"] != locator(key, ref) or
            link["designation"] not in ora["details"]["designation"].split(" = ")):
        raise ValueError(f"Check published reference {pid}")
    museum = row["museum_no"]
    expected = None if museum in MISSING else museum.removeprefix("Ist ")
    if bdt["object"].get("museum_no") != expected:
        raise ValueError(f"Check Istanbul inventory {pid}")
    details.update(bdtns_url=bdt["url"], bdtns_reference=link["reference"],
                   bdtns_museum_no=expected, bdtns_provenience=bdt["object"]["provenience"],
                   oracc_provenience=ora["object"]["provenience"])
    if pid in (126173, 126634):
        # Leave the comparison to concordance, which checks current fields.
        details.update(cdli_provenience=row["provenience"]["provenience"],
                       cdli_provenience_uncertain=bool(row.get("is_provenience_uncertain")))
    if pid in (127271, 117890):
        issues.append(dict(kind="provenience_uncertain", detail="BDTNS queries the Girsu attribution."))
    if pid == 126302:
        other, = [x for x in row["publications"] if x["publication_id"] == 1655667]
        details["secondary_reference"] = other["publication"]["designation"]
        issues.append(dict(kind="reference_number_difference",
                           detail="The RlA reference cites PDT 2 946. Both catalogues give 947."))
    if key == 34617:
        details["year_note"] = "The BDTNS citation queries 1912. CDLI gives 1900."
        details["catalogue_label"] = link["reference"].split(" ", 2)[2]
    if key == 111260:
        other, = [x for x in bdt["publications"] if x.get("key") == "bdtns:B000143"]
        if other["reference"] != expected.split()[-1] or ora["object"]["museum_no"] != expected.replace("L ", "L. "):
            raise ValueError(f"Check ITT 5 reference {pid}")
        details["itt5_reference"] = other["designation"]
    return link


def build(records, folder):
    chosen, check = select(records)
    data = {n: {int(x["source_id"][1:]): x for x in read(folder / f"{n}.jsonl.gz")
                if int(x["source_id"][1:]) in chosen} for n in ("bdtns", "oracc", "literature_pages")}
    for pid, (row, key, ref) in sorted(chosen.items()):
        ora = data["oracc"][pid]
        work, = [x["publication"] for x in row["publications"] if x["publication_id"] == key]
        details = dict(
            cdli_publication_id=key, cdli_reference=ref, cdli_museum_no=row["museum_no"],
            oracc_designation=ora["details"]["designation"], oracc_url=ora["url"],
        )
        issues = []
        publication = dict(key=f"cdli:{key}", designation=work["designation"], title=work["title"],
                           year=work["year"], type="edition", reference=ref, url=ora["url"])
        if key in WORKS:
            link = comparison(pid, row, key, ref, data["bdtns"][pid], ora, details, issues)
            publication.update(designation=link["abbreviation"], reference=link["reference"],
                               authors=link["authors"], url=link["url"], formats=link["formats"],
                               format_source="BDTNS")
            if key == 34617:
                publication.pop("year")
                details["cdli_year"] = work["year"]
        elif pid == 200602:
            if ora["object"]["museum_no"] != "A. 762" or row["museum_no"] != "Ist A 00762":
                raise ValueError("Check Istanbul A number")
            publication.update(doi="10.21825/akkadica.100206", url="https://doi.org/10.21825/akkadica.100206")
            details["doi_source"] = "bibliography_review, B000707"
            details["oracc_museum_no"] = ora["object"]["museum_no"]
        elif pid == 499938:
            if row["museum_no"] != "Ist L 03912bis" or ref != "3912":
                raise ValueError("Check the illustrated seal")
            header = row["inscription"]["atf"].splitlines()[0].strip()
            if header != "&P499938 = ITT 2, 03959":
                raise ValueError("Check the ATF heading")
            seals = {n: obj["seals"][0]["seal_no"] for n, obj in {**check, pid: row}.items()}
            if len(set(seals.values())) != 3:
                raise ValueError("Check the separate seal numbers")
            details.update(cdli_atf_header=header, separate_seals={p_number(k): v for k, v in seals.items()})
            publication.update(reference="pl. II, label 3912", url=data["literature_pages"][pid]["url"],
                               status="candidate", type="historical_catalogue")
            issues.append(dict(
                kind="inventory_difference",
                detail="The ATF heading cites 3959. The catalogue gives 3912bis. The unsuffixed 3912 "
                       "and 3959 records have separate seals and different texts.",
            ))
        else:
            if row.get("inscription", {}).get("atf"):
                raise ValueError(f"Check text availability at {pid}")
            details["cdli_atf"] = "absent"
            publication["type"] = "historical_catalogue"
            if pid == 274435:
                bdt = data["bdtns"][pid]
                link, = [x for x in bdt["publications"] if x.get("key") == "bdtns:B000143"]
                if link["type"] != "photo" or link["reference"] != "10065, pl. I":
                    raise ValueError("Check ITT 5 plate I")
                details["bdtns_url"] = bdt["url"]
                publication.update(reference=link["reference"], url=link["url"], formats=["photo"],
                                   format_source="BDTNS")
            elif pid == 429435:
                if "only catalogue" not in ora["details"]["designation"] or "26,064" not in row["cdli_comments"]:
                    raise ValueError("Check the L 9195 catalogue comment")
                details["scope"] = "Catalogue only. CDLI records an interpretation of the labour total in a comment."
                details["cdli_comment_date"] = "2012-02-11"
            if pid in (274317, 274435):
                if {x["seal_no"] for x in row["seals"]} != {"S999999"}:
                    raise ValueError(f"Check seal placeholder for {pid}")
                details["seal_scope"] = "S999999 is the unidentified seal placeholder."
        yield compact(dict(
            source_id=p_number(pid), source="istanbul_remaining", status="asserted",
            basis="CDLI edition reference and inventory compared with the available catalogue designations.",
            url=publication["url"], publications=[publication], details=compact(details), issues=issues,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_remaining.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
