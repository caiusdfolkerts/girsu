"""Durham's six Girsu items in Such-Gutiérrez's 2015 catalogue."""
import argparse
import gzip
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, p_number, read, write
from .europe_checks import matches
from .europe_molina import check

SOURCE = "europe_durham"
URL = "https://cdli.earth/articles/cdlj/2015-3"
DIGEST = "67fffb9b465182b705340bf9d76850c7cc17db8ec9d3f02aff0e1bed5c9774f7"
TITLE = "The Texts from the 3rd Millennium BC at the Oriental Museum, University of Durham (England)"
CREDIT = "Marcos Such-Gutiérrez, Cuneiform Digital Library Journal 2015:3"
RIGHTS = "CC BY 4.0 for the article. Separate terms apply to artifact images."
LICENCE = "https://creativecommons.org/licenses/by/4.0/"
MUSEUM = "Oriental Museum, University of Durham"
NORTH = "Oriental Collection of the Dukes of Northumberland"


class Entry(NamedTuple):
    section: str
    inventory: str
    accession: str
    dimensions: str
    edition_date: str
    lines: int


ITEMS = {
    254349: Entry("2.3", "DUROM N 2264", "North. 2264", "14.50 × 7.0 cm",
                  "Old Akkadian / Ur III, Ur-NinMAR.KI, ensi of Lagash", 9),
    361737: Entry("2.22", "DUROM N 2457", "North. 2457", "26.0 × 28.0 × 5.10 cm", "Š 45/i–xii", 673),
    361738: Entry("2.23", "DUROM N 2458", "North. 2458", "19.50 × 21.40 × 4.40 cm", "AS 4?/[?]", 470),
    361739: Entry("2.24", "DUROM N 2459", "North. 2459", "10.20 × 11.40 × 2.80 cm", "[…]/xi–xi²", 85),
    361740: Entry("2.25", "DUROM N 2460", "North. 2460", "4.70 × 3.90 × 2.90 cm", "Š 44/vii", 10),
    114408: Entry("2.36", "DUROM 1986.11.1 & DUROM 1986.11.2", "", "4.36 × 3.32 × 1.80 cm", "ŠS 7", 19),
}


def record(pid):
    entry = ITEMS[pid]
    locator = f"§{entry.section}, {entry.inventory}"
    details = dict(retrieved="2026-12-26", source_credit=CREDIT, rights=RIGHTS,
                   rights_url=LICENCE, source_sha256=DIGEST, publication_date="2015-10-02",
                   edition_date=entry.edition_date, numbered_text_lines=entry.lines,
                   acquisition_reference="§§1.2–1.3", dimensions_reference="§2 and item entry")
    obj = dict(collection=MUSEUM, museum_no=entry.inventory, dimensions=entry.dimensions,
               provenience="Girsu", material="stone" if pid == 254349 else "clay")
    row = dict(
        source=SOURCE, source_id=p_number(pid), url=URL, status="confirmed", details=details, object=obj,
        basis="Direct P link, museum number, article number and section checked against CDLI",
        publications=[dict(key="cdli:1777543", title=TITLE, year="2015", authors="Marcos Such-Gutiérrez",
                           type="edition", designation="CDLJ 2015:3", reference=locator, url=URL)],
        resources=[dict(kind=kind, url=URL, locator=locator, credit=CREDIT, rights=RIGHTS,
                        rights_url=LICENCE, **extra)
                   for kind, extra in (("transliteration", {}), ("translation", {"language": "en"}))],
    )
    if entry.accession:
        obj.update(accession_no=entry.accession, acquisition=f"Purchased with the {NORTH}")
        details.update(historical_collection=NORTH, acquisition_year=1950,
                       collection_purchase="December 1949", collection_received="1950-08-25")
    if pid != 254349:
        row["issues"] = [dict(kind="publication_locator_review", detail=(
            "The ATF heading gives CDLJ 2015/002. The article and CDLI publication 1777543 give 2015:3. "
            "The section numbers agree."))]
    if pid == 254349:
        obj.update(preservation="Half of the macehead survives")
        details.update(form="macehead", diameter_note="Diameter reported for a half-preserved macehead",
                       related_edition="FAOS 9/2, pp. 338–339, Ur-nin-MAR.KI 2")
    elif pid == 114408:
        obj.update(acquisition="Acquired in 1986 from the dispersed Amherst collection",
                   preservation="Envelope opened and reassembled, tablet extracted")
        details.update(
            historical_collection="Lord Amherst of Hackney", acquisition_year=1986,
            dimensions_scope="tablet", envelope_dimensions="5.35 × 4.20 × 2.79 cm",
            form="ruled tablet with envelope", seal=dict(
                cdli_seal="S005293", legend_mm=[10.5, 20.2], scene_and_legend_length_mm=40.4,
                scene="Combat of two people and an animal", impression_sequence="Before writing",
                locations=["obverse", "reverse", "edges"],
            ),
            prior_edition="MVN 5, 188", acquisition_reference="§1.3 item 2.3 and §2.36",
            history="The author places the opening and reassembly at the 1921 sale.",
        )
        row["issues"].append(dict(kind="acquisition_review", detail=(
            "The 1921 sale is the author’s attribution. Everling 2005, pp. 27–28, discusses the "
            "interruption of that sale and the later dispersal. The route to Durham is unclear.")))
    elif pid == 361740:
        obj.update(preservation="Unopened envelope with tablet inside")
        details.update(
            dimensions_scope="envelope", form="unruled clay envelope", edition_scope="envelope and seal",
            seal=dict(cdli_seal="S005011", legend_mm=[10.2, 20.2], scene_and_legend_length_mm=30.5,
                      scene="Introduction to a seated goddess, three figures", impression_sequence="After writing",
                      locations=["obverse", "reverse"]),
            seal_comparison=dict(other_texts=6, possible_additional_text="P136152", status="candidate"),
        )
        for resource in row["resources"]:
            resource["scope"] = "envelope and seal"
    else:
        details["form"] = "ruled clay tablet"
        if pid == 361737:
            obj["preservation"] = "Length and width refer to the surviving portion"
            details.update(edition_columns=dict(obverse=10, reverse=11),
                           date_status="reconstructed", date_basis="Comparison with BM 12231, P108476")
        elif pid == 361738:
            details.update(edition_columns=dict(obverse=7, reverse=7), date_status="candidate",
                           discussion="Cursive sign variants and the annotation before eleven personal names")
        else:
            obj["preservation"] = "Length refers to the surviving portion"
            details.update(edition_columns=dict(obverse=3, reverse=3, left_edge=2),
                           date_status="year unknown", accounting_period="Month XI and its intercalation")
    return row


def verify(path):
    """Check the parent’s cached HTML and count numbered rows with both text columns."""
    from lxml import html

    raw = gzip.decompress(path.read_bytes())
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Check version of the Durham catalogue")
    doc = html.fromstring(raw)
    if (doc.xpath("//meta[@name='citation_issue']/@content") != ["3"]
            or doc.xpath("//meta[@name='citation_title']/@content") != [TITLE]
            or not doc.xpath("//a[@rel='license' and contains(@href,'/by/4.0/')]")):
        raise ValueError("Check Durham article metadata")
    for pid, entry in ITEMS.items():
        anchor, = doc.xpath(f"//p/b/a[@href='/{p_number(pid)}']")
        heading = anchor.getparent().getparent()
        text = " ".join(heading.text_content().split())
        inventory = entry.inventory.replace("& DUROM ", "& ")
        if (not text.startswith(f"§{entry.section}. {inventory}") or entry.accession not in text
                or "Provenience: Girsu" not in text):
            raise ValueError(f"Check catalogue entry {pid}")
        body = heading.getnext().getnext()
        lines = [tr for tr in body.xpath(".//tr[td[5]]")
                 if tr[1].text_content().strip() and tr[3].text_content().strip() != "blank line"]
        if len(lines) != entry.lines or not all(tr[4].text_content().strip() for tr in lines):
            raise ValueError(f"Check text and translation rows {pid}")


def build(records):
    found = set()
    for row in records:
        pid = row["id"]
        if pid not in ITEMS:
            continue
        entry = ITEMS[pid]
        section = "2.03" if pid == 254349 else entry.section
        check(row, 64, entry.inventory, {1777543: f"§{section}"})
        inscription = row["inscription"]
        if "atf" in inscription:
            count = sum(line.startswith("#tr.en") for line in inscription["atf"].splitlines())
        else:
            count = inscription["profile"]["translations"]["en"]
        heading = "DUROM N 2264" if pid == 254349 else f"CDLJ 2015/002 §{section}"
        if pid in found or count != entry.lines or not matches(row, heading):
            raise ValueError(f"Check Durham transcription for {p_number(pid)}")
        found.add(pid)
    if found != ITEMS.keys():
        raise ValueError("Missing Durham references")
    return [record(pid) for pid in sorted(found)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache:
        verify(args.verify_cache / "cdlj-2015-3.gz")
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", build(read(args.cdli))), SOURCE)


if __name__ == "__main__":
    main()
