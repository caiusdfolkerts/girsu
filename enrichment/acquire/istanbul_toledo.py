"""Transcribe factual object fields from the three indexed Toledo catalogue records."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write
from .istanbul import publications

TOLEDO = "Toledo Museum of Art"
HOST = "https://emuseum.toledomuseum.org/objects/"
RA = 1645338
# CDLI inventory, public record, accession, BDTNS, CDLI RA reference,
# museum RA pages, date, and dimensions exactly as displayed.
ENTRIES = {
    104756: ("TMA 08.089", "68868/sumerican-clay-tablet-recording-barley-delivery",
             "1908.89", "003738", "31 24", "18, 29, 33, repr. 31", "about 2052 BCE",
             "2 × 1 9/16 in. (5.1 × 3.9 cm)"),
    128047: ("TMA 30.197", "68886/sumerian-clay-tablet-with-cylinder-seal-impression",
             "1930.197", "028725", "032 25", "18, 33, repr. 32", "2046 BCE",
             "H: 2 1/16 in. (5.2 cm); W: 1 11/16 in. (4.3 cm); Depth: 7/8 in. (2.2 cm)"),
    128049: ("TMA 08.091", "68866/sumerian-clay-tablet-recording-a-receipt-of-silver",
             "1908.91", "028727", "032  27", "18", "about 2042 BCE",
             "1 9/16 × 1 5/16 × 1/2 in. (3.9 × 3.4 × 1.2 cm)"),
}


def crosscheck(record, row, bdt):
    museum, path, accession, bdtns, ref, pages, date, dimensions = row
    if (record["museum_no"] != museum or publications(record).get(RA) != [ref] or
            {item["collection_id"] for item in record["collections"]} != {236} or
            {item["external_resource_key"] for item in record["external_resources"]
             if item["external_resource_id"] == 1} != {bdtns}):
        raise ValueError(f"Check Toledo record {record['id']}")
    if bdt["status"] != "confirmed" or bdt["object"]["collection"] != "Toledo Museum of Art, Toledo, OH, USA":
        raise ValueError(f"Check BDTNS collection {record['id']}")
    page, number = map(int, ref.split())
    link, = [x for x in bdt["publications"] if x.get("key") == "bdtns:B000637"]
    if link["reference"] != f"p. {page} no. {number}":
        raise ValueError(f"Check RA number {record['id']}")
    if museum != f"TMA {accession[2:4]}.{int(accession[5:]):03d}":
        raise ValueError(f"Check Toledo accession {record['id']}")
    return link["reference"]


def build(records, folder):
    scope = {r["id"]: r for r in records if any(c["collection_id"] == 236 for c in r.get("collections", ()))}
    if set(scope) != set(ENTRIES):
        raise ValueError("Check Toledo coverage")
    bdt = {r["source_id"]: r for r in read(folder / "bdtns.jsonl.gz") if int(r["source_id"][1:]) in scope}
    for pid, row in sorted(ENTRIES.items()):
        museum, path, accession, bdtns, ref, pages, date, dimensions = row
        record = scope[pid]
        p = p_number(pid)
        reference = crosscheck(record, row, bdt[p])
        url = HOST + path
        links = [dict(
            key=f"cdli:{RA}", designation="RA 79", type="edition", reference=reference,
            authors="Marc Van De Mieroop and Tremper Longman III", year="1985", volume="79",
            title="Cuneiform Tablets from the Toledo Museum of Art",
            journal="Revue d’Assyriologie et d’Archéologie Orientale",
            museum_citation_pages=pages, museum_cited_author="Marc Van De Mieroop",
            authorship_source="https://www.jstor.org/stable/i23280950",
        )]
        if pid == 104756:
            links += [
                dict(key="cdli:1643628", designation="Nelson pisan-dub-ba", type="study",
                     reference="pp. 308–309", authors="Richard Carroll Nelson", year="1976",
                     title="Pisan-dub-ba Texts from the Sumerian Ur III Dynasty",
                     institution="University of Minnesota", microfilm="76-27,824"),
                dict(key="cdli:12289", designation="Babyloniaca 7", type="edition",
                     reference="pp. 68–70 no. 7", authors="Stephen Langdon", year="1922–1923",
                     title="Miscellanea Assyriaca"),
            ]
        if pid == 128047:
            links.append(dict(
                key="maggs:catalogue:542", designation="Maggs Bros. 542", type="sale_catalogue",
                reference="p. 10 lot 9", authors="Maggs Bros.", year="1930",
                title="The Art of Writing, 2800 B.C. to 1930 A.D.", place="London",
            ))
        details = dict(
            cdli_museum_no=museum, cdli_reference=ref, bdtns=bdtns, bdtns_url=bdt[p]["url"],
            museum_date=date, date_scope="Museum dating of the object",
            cdli_dates_referenced=record["dates_referenced"], checked="2026-12-27",
            access="Public search index of the Toledo eMuseum entry. Direct HTTP access returned 403.",
            rights="Factual catalogue fields only. Museum and image rights apply.",
            credit=TOLEDO, display="Not on View", classification="Utilitarian Objects",
        )
        if pid == 104756:
            details["date_scope"] += ". The CDLI dates are years cited inside the label."
        yield compact(dict(
            source_id=p, source="istanbul_toledo", status="confirmed", url=url,
            basis="The museum cites the P and BDTNS numbers. The collection, accession and RA locator agree.",
            identifiers=[dict(scheme="toledo_emuseum", value=path.split("/")[0], url=url)],
            object=dict(collection=TOLEDO, museum_no=accession, dimensions=dimensions,
                        material="Clay", acquisition="Museum Purchase", provenience="Girsu (Tello), Iraq"),
            publications=links, details=details,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_toledo.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
