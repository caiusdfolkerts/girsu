"""Index selected Ur III comparanda in Eva-Maria Huber's Girsu study."""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import subprocess

from ..common import ROOT, compact, p_number, read, sha, write
from .istanbul import publications

PDF = ("https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/"
       "a463ff06-c5be-4697-a786-8a9859927453/content")
DIGEST = "58a1a689b700f5d13d8c6085cf1849be3e7d5a0a3f3d703804f197cb7b0671c7"
DOI = "10.25358/openscience-7775"
BOOK = dict(
    key="doi:" + DOI, doi=DOI, title="Girsu-Texte der Akkade-Zeit im Louvre",
    authors="Eva-Maria Huber", year="2022", designation="Huber 2022",
    institution="Johannes Gutenberg-Universität Mainz", type="citation",
    rights="CC BY 4.0", rights_url="https://creativecommons.org/licenses/by/4.0/",
)

# Short subject descriptions of the passages in Huber's commentary.
TOPICS = {
    111: "Personnel list and the notation for an overseer.",
    125: "Tentative comparison of divine names. The sign reading is uncertain.",
    137: "Distribution of the personal name Lu-bi.",
    152: "Possible restoration of a personal name.",
    155: "Deities and institutions served by land surveyors.",
    158: "A personal name with the element hu-ru.",
    165: "Occurrences of the name E-kur-im-ma-si.",
    180: "Personal name and scribal title.",
    190: "Personal name and a possible connection to Nippur.",
    191: "A title for a worker or supervisor in a group of ten.",
    258: "Numeral impressions on the left edge. Huber cites Ouyang’s analysis of BM 19027.",
    271: "Evidence for interpreting ab.ki as a designation of people.",
    272: "The case for interpreting ab.ki as an occupational title.",
    285: "Silver and the hiring of oxen.",
    289: "Meaning of a term for a marine fish.",
    337: "Wool weighed against a stone standard.",
    339: "Occurrences of a textile term at Girsu.",
    352: "Personal name or name followed by an occupation.",
    357: "Variant spelling of a personal name.",
    374: "A possible field name involving a watercourse and vines.",
    375: "Field name in later documents.",
    376: "A compound used for fields at Girsu.",
    377: "Field names and place names.",
    378: "Field names. Huber treats the proposed identification of the field at III 18 as uncertain.",
    380: "Field name and the reading of a sign for a well or pool.",
    382: "A field and its association with the Ebabbar institution.",
    383: "Personal names in field designations.",
    391: "The use of a plant determinative in a designation for seed.",
    423: "A negative verb form in a letter.",
}

# These comparisons concern the cited locus, not the identity of the edition.
# Where the article names one line and CDLI uses another, preserve both.
CAUTIONS = {
    117121: "The cited divine name occurs at reverse II 20 in CDLI. Huber gives II 63 and notes difficulty reading the sign.",
    132866: "CDLI reads a different name at obverse 3. The other two references on p. 137 do support the Lu-bi reading.",
    131450: "The third line of the CDLI seal transcription gives a patronymic different from the comparison in Huber.",
    109989: "CDLI places the title at obverse 1, where Huber cites line 2.",
    108785: "The name Ur-E-ninnu appears in CDLI reverse I 7 and 11. The reading ab.ki is not evident in that transcription.",
    110120: "The CDLI transcription does not show the cited ab.ki form on line 13.",
    113319: "CDLI obverse II 11 has a different reading. The WMAH number is corroborated by BDTNS.",
    105733: "The field name on CDLI obverse II 7 uses a different reading from Huber's. The analogy at II 13 agrees.",
    113477: "The cited name occurs at reverse 11 in the CDLI transcription. Huber gives reverse 17.",
    102533: "CDLI places the surviving instances at obverse I 10 and III 18 and reverse I 11. Huber lists four loci.",
    135587: "CDLI obverse II 13′ has a different field name from the one cited. Compare obverse IV 5′, where the name is damaged.",
    132644: "CDLI puts the place name at reverse 4, where Huber cites reverse 9.",
    116705: "The cited field name occurs at reverse 1 in CDLI. Huber cites reverse 9.",
    102263: "CDLI puts the field name at obverse II 7′. Huber cites II 6′.",
    115788: "The field name appears at reverse 6 in CDLI with a variant reading. Huber cites reverse 14.",
    116106: "CDLI gives the field name at reverse 7, where Huber cites reverse 22.",
    116081: "CDLI gives the field name at reverse 4, where Huber cites reverse 14.",
    135753: "CDLI gives the field name at reverse 2, where Huber cites reverse 3.",
    142180: "Huber cites lines 6–9. CDLI numbers the reverse separately, placing the passage at reverse 2–5.",
}
ALIASES = {
    113319: "WMAH 020", 113436: "WMAH 137", 113477: "WMAH 178",
    109904: "HLC 1 026 (pl. 22)", 109989: "HLC 2 112 (pl. 95)",
    109991: "HLC 2 114 (pl. 96)", 110120: "HLC 1 246 (pl. 30)",
    112956: "Mesopotamia 5-6, p. 300", 118619: "MVN 15 354",
}
# Repeated headings in lists have been supplied in the locator table.
CONTINUATIONS = {
    155: ("ITT 5, 6879; 10020; 10051", "TCTI 2, 2554; 3989; 4214"),
    378: ("TCTI 2, 3234, 2; 3419, 4; 3432, 5",),
}


def references():
    with Path(__file__).with_suffix(".tsv").open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def audit_pdf(path, refs):
    if sha(path) != DIGEST:
        raise ValueError("Check the Huber PDF version")
    raw = subprocess.check_output(["pdftotext", "-layout", str(path), "-"]).decode()
    pages = raw.replace("\xad", "").replace("ﬁ", "fi").replace("ﬂ", "fl").split("\f")
    for row in refs:
        page = int(row["page"])
        text = " ".join(pages[page + 6].split()).replace("CT- NMC", "CT-NMC")
        cited = row["cited"]
        if not text.startswith(f"Texte {page} "):
            raise ValueError(f"Check PDF pagination at {page}")
        if row["source_id"] == "P118619" and "(ŠS 2) Dokument MVN 15, 354 ad 2 aus Umma" not in text:
            raise ValueError("Check Huber's MVN 15, 354 comparison")
        if cited in text:
            continue
        if not any(group in text and cited.split(", ", 1)[1] in group
                   for group in CONTINUATIONS.get(page, ())):
            raise ValueError(f"Check Huber p. {page} for {cited}")


def alternate_labels(path):
    checked = {}
    for row in read(path):
        pid = int(row["source_id"][1:])
        if pid not in ALIASES:
            continue
        if row["status"] not in ("asserted", "confirmed") or pid in checked:
            raise ValueError(f"Check status and uniqueness of BDTNS link at {pid}")
        if ALIASES[pid] not in {x["designation"] for x in row.get("publications", ())}:
            raise ValueError(f"Check BDTNS alternative label at {pid}")
        checked[pid] = dict(source="bdtns", designation=ALIASES[pid], url=row["url"])
        if pid == 118619:
            obj = row["object"]
            if (row["status"] != "confirmed" or obj.get("museum_no") != "SI 344991 H"
                    or row["details"].get("linked_p_ids") != ["P118619"]
                    or not row["details"].get("date", "").startswith("SS02 - ")):
                raise ValueError("Check the lettered Smithsonian inventory and year for MVN 15, 354")
            checked[pid].update(museum_no=obj["museum_no"], provenience=obj["provenience"])
    if set(checked) != set(ALIASES):
        raise ValueError("Missing BDTNS edition label")
    return checked


def build(records, refs, aliases):
    links = defaultdict(list)
    for row in refs:
        links[int(row["source_id"][1:])].append(row)
    indexes = defaultdict(set)
    checked = {}
    for record in records:
        pid = record["id"]
        refs_by_work = publications(record)
        for key, values in refs_by_work.items():
            for value in values:
                indexes[key, value].add(pid)
        if pid in links:
            if pid in checked:
                raise ValueError(f"Duplicate CDLI entry at {pid}")
            checked[pid] = record
    if set(checked) != set(links):
        raise ValueError("Missing CDLI records")
    for pid in sorted(links):
        record = checked[pid]
        item = record["inscription"]
        digest = sha256(item["atf"].encode()).hexdigest() if "atf" in item else item["profile"]["sha256"]
        result = []
        seen = set()
        for row in links[pid]:
            page = int(row["page"])
            cited = row["cited"]
            key = int(row["cdli_publication_id"])
            ref = row["cdli_reference"]
            if (page, cited) in seen:
                raise ValueError(f"Duplicate citation at {pid}")
            seen.add((page, cited))
            if row["cdli_museum"] != record["museum_no"] or row["cdli_atf_sha256"] != digest:
                raise ValueError(f"Check inventory and inscription at {pid}")
            if ref:
                if indexes[key, ref] != {pid}:
                    raise ValueError(f"Check unique reference at {pid}")
            elif pid != 112956 or key != 20294 or pid not in aliases or not any(
                    x["publication_id"] == key for x in record["publications"]):
                raise ValueError(f"Check page-only match at {pid}")
            result.append(compact(dict(
                **BOOK, reference=f"p. {page} ({cited})", page=page, cited=cited,
                huber_text=row["huber_text"], url=f"{PDF}#page={page + 7}",
                cdli_publication_id=key, cdli_reference=ref, status="asserted",
                annotation=TOPICS[page], passage_status="candidate" if pid in CAUTIONS else None,
            )))
        issues = []
        if pid in CAUTIONS:
            issues.append(dict(kind="passage_difference", detail=CAUTIONS[pid]))
        if pid == 118619:
            # The exact line and year identify the citation. Provenience and
            # the conversion of the month name remain separate questions.
            if (pid not in aliases or not record["dates_referenced"].startswith("Šū-Suen.02.")
                    or record["provenience"]["provenience"] != "Girsu (mod. Tello)"):
                raise ValueError("Check the CDLI context for MVN 15, 354")
            issues.append(dict(kind="provenience_difference",
                               detail="Huber assigns MVN 15, 354 to Umma on p. 285. CDLI gives Girsu. "
                                      "The passage about silver and oxen matches obverse 2."))
        if pid == 114743:
            issues.append(dict(kind="conditional_comparison",
                               detail="Huber considers a possible alternative field name if the earlier description of ITT 4 7309 is mistaken."))
        yield compact(dict(
            source="istanbul_huber", source_id=p_number(pid), status=result[0]["status"],
            basis="Cited edition checked against CDLI, with BDTNS for alternative labels.",
            url=result[0]["url"], publications=result, issues=issues,
            details=compact(dict(
                scope="comparative_citation", cdli_museum_no=record["museum_no"],
                cdli_inscription_sha256=digest, supporting=aliases.get(pid),
            )),
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_huber.jsonl.gz")
    parser.add_argument("--pdf", type=Path)
    args = parser.parse_args()
    refs = references()
    if args.pdf:
        audit_pdf(args.pdf, refs)
    aliases = alternate_labels(args.evidence_dir / "bdtns.jsonl.gz")
    print(write(args.output, build(read(args.cdli), refs, aliases)), "records")


if __name__ == "__main__":
    main()
