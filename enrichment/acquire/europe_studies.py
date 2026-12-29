"""Tablet-level references for Moscow, St Petersburg and Oxford collections.

Only factual observations and locators, checked against the CDLI snapshot.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

from ..common import ROOT, p_number, read, write

OBSERVED = "2026-12-26"
PERLOV = ("https://cuneiform.pushkinmuseum.art/science/publications/"
          "perlov_saveliev_cuneiform_texts/5732_file_1.pdf")
PUSHKIN = "https://cuneiform.pushkinmuseum.art/data/cuneiforms/i2b_38/index.php?lang=ru"
BIBLIOGRAPHY = "https://cuneiform.pushkinmuseum.art/reference/bibliography/index.php?lang=en"
ARTICLE = "https://www.hermitagemuseum.org/uploads/files/i8fyr5h23t7r51ruy238rj16.pdf#page=6"
AUTHOR_COPY = "https://www.academia.edu/126580215/"
# The paper lists eight numbers, repeating 173620.
CITED = ("000217", "173620", "020942", "031644", "031817", "031820", "043939", "173620")
EXPECTED = {
    "000217": 108538, "031644": 110486, "031817": 110778, "031820": 110782,
    "020942": 114375, "043939": 132761, "173620": 388788,
}


def perlov(row):
    """I 2 b 38 on printed p. 77 and the museum's inventory and bibliography."""
    refs = [p for p in row["publications"] if p["publication_id"] == 52957]
    if (row["id"] != 200609 or row["museum_no"] != "GMII 1.2.b.0038"
            or {c["collection_id"] for c in row["collections"]} != {284}
            or len(refs) != 1 or refs[0]["publication"]["id"] != 52957
            or refs[0]["publication_type"] != "primary"
            or refs[0]["publication"]["year"] != "1988"):
        raise ValueError("Check Perlov concordance")
    resource = dict(credit="Boris Perlov", rights="Edition and translation remain with the rights holders. Link only.")
    return dict(
        source="europe_perlov", source_id="P200609", url=PERLOV + "#page=1", status="confirmed",
        basis="Pushkin Museum tablet I 2 b 38 named on p. 77 and the CDLI primary article locator",
        object=dict(
            museum_no="I 2 b 38", collection="Pushkin State Museum of Fine Arts, Moscow",
            material="unfired clay", dimensions="8.6 × 4.3 cm", preservation="Well preserved in Perlov's account",
            acquisition="Transferred to the museum with the Nicolai Likhachev collection in 1924, according to Perlov",
        ),
        resources=[
            dict(kind="transliteration", url=PERLOV + "#page=1", locator="pp. 77–78", **resource),
            dict(kind="translation", language="en", url=PERLOV + "#page=2", locator="pp. 78–79", **resource),
        ],
        publications=[dict(
            key="cdli:52957", designation="Mesopotamia 8", title="The Families of the Ensi’s Urbau and Gudea and their Funerary Cult",
            year="1980", authors="Boris Perlov", type="edition", reference="pp. 77–81", url=PERLOV + "#page=1",
            booktitle="Death in Mesopotamia", editor="Bendt Alster",
        )],
        issues=[
            dict(kind="dimensions_review", detail=(
                "Perlov reports 8.6 × 4.3 cm. The museum reports 8.6 × 4.4 cm."), url=PUSHKIN),
            dict(kind="bibliography_review", detail=(
                "CDLI publication 52957 gives 1988. The volume imprint and the museum bibliography give 1980."),
                 url=BIBLIOGRAPHY),
        ],
        details=dict(
            retrieved=OBSERVED, source_sha256="ebfb3b876893515205991e9610c4966c7458bb48a47f1f1e8c8e802b4c6b02ed",
            lines_per_side=15, ruling="All lines ruled", locator="p. 77",
            absent_plate="The first page cites plate I. The linked six-page scan omits this plate.",
        ),
    )


def sologubova(bdtns, pid):
    """A name comparison does not imply ownership of a given seal."""
    return dict(
        source="europe_sologubova", source_id=p_number(pid), url=ARTICLE, status="confirmed",
        basis=f"BDTNS {bdtns} explicitly cited in the study, unique matching CDLI cross-reference",
        identifiers=[dict(scheme="bdtns", value=bdtns)],
        publications=[dict(
            key="hermitage:SGE82-5", designation="Сообщения Государственного Эрмитажа LXXXII",
            title="К вопросу об атрибуции цилиндрической печати ДВ-15724", authors="М. В. Сологубова",
            year="2024", type="discussion", reference=f"p. 6, BDTNS {bdtns}", url=ARTICLE,
            isbn="978-5-907653-68-9",
        )],
        issues=[dict(kind="repeated_reference", detail=(
            "The list of eight references repeats BDTNS 173620. Seven distinct keys are identifiable."))],
        details=dict(
            retrieved=OBSERVED, alternate_copy=AUTHOR_COPY,
            citation_scope="Comparison of occurrences of the name Ur-Bau, son of Ur-Igalim.",
            distinction="The author rejects identifying the seal user in BDTNS 173620 with the owner of the Hermitage seal.",
        ),
    )


def reid(row):
    """Reid's §2.3 links the printed number to this P in the article heading."""
    if row["id"] != 550474 or row["museum_no"] != "Ashm 2010-0050":
        raise ValueError("Check AN 2010-50 in CDLB 2024:4, §2.3")
    url = "https://cdli.earth/articles/cdlb/2024-4"
    page = url + ".pdf#page=4"
    work = "bdtns:B007493"
    credit = "J. Nicholas Reid, CDLB 2024:4, p. 4"
    return dict(
        source="europe_reid", source_id="P550474", status="confirmed", url=url,
        basis="Direct P link on AN 2010-50 in §2.3 and corresponding Ashmolean number",
        object=dict(museum_no="AN 2010-50", collection="Ashmolean Museum",
                    dimensions="3.5x4.5x1 cm", period="Ur III",
                    provenience="Girsu? (Tello)", is_provenience_uncertain=True,
                    provenience_remarks="Reid §2.3.1.1 suggests Girsu from the month name."),
        publications=[
            dict(key=work, type="edition", designation="CDLB 2024:4", reference="§2.3",
                 page=4, pdf_page=4, url=page, lines_discussed="obv. 1–7 and rev. 1"),
            dict(key=work, type="commentary", designation="CDLB 2024:4", reference="§2.3.1.1",
                 page=4, pdf_page=4, url=page)],
        resources=[dict(kind=k, credit=credit, rights="Link only. See CDLI terms of use.",
                        reference="CDLB 2024:4, §2.3", printed_page=4, url=page,
                        work=work, coverage=part, verification="inspected printed page")
                   for k, part in (("transliteration", "obv. 1–7 and rev. 1"),
                                   ("translation", "English, obv. 1–2 and rev. 1 only"))],
        details=dict(date="XX X/viii/—", accessed="2026-12-28",
                     heading_link="https://cdli.mpiwg-berlin.mpg.de/P550474",
                     html_sha256="36a77a093e7bde5c39861ddb879db30d9c652a465c39b639e1fce18675213128",
                     pdf_sha256="d6203debb78e4aa13dce1d68d9e6aac3f14e4f4fa2a62e6204a88f4b07e40616"))


def build(records):
    keys = defaultdict(list)
    moscow = []
    oxford = []
    for row in records:
        if row["id"] == 200609:
            moscow.append(perlov(row))
        if row["id"] == 550474:
            oxford.append(reid(row))
        for ref in row.get("external_resources", ()):
            key = ref.get("external_resource_key")
            if key not in CITED or ref.get("external_resource_id") != 1:
                continue
            if ref["artifact_id"] != row["id"] or ref["external_resource"]["abbrev"] != "BDTNS":
                raise ValueError(f"Check BDTNS cross-reference for {key}")
            keys[key].append(row["id"])
    if keys != {key: [pid] for key, pid in EXPECTED.items()} or len(moscow) != 1:
        raise ValueError("Missing or ambiguous source matching")
    results = [sologubova(key, ids[0]) for key, ids in keys.items()]
    return moscow, sorted(results, key=lambda row: row["source_id"]), oxford


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    moscow, petersburg, oxford = build(read(args.cdli))
    print(write(args.output_dir / "europe_perlov.jsonl.gz", moscow), "Moscow edition")
    print(write(args.output_dir / "europe_sologubova.jsonl.gz", petersburg), "St Petersburg citations")
    print(write(args.output_dir / "europe_reid.jsonl.gz", oxford), "Oxford edition")


if __name__ == "__main__":
    main()
