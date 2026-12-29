"""Cross-reference Jagersma's examples with the Girsu corpus.

Run python3 -m enrichment.acquire.jagersma from the repository root.
No book text or CDLI inscription is required for the offline build.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, write
from .jagersma_source import CROSS_PAGE, load

LEIDEN = "https://hdl.handle.net/1887/16107"
PDF = ("https://scholarlypublications.universiteitleiden.nl/download/1887/16107/2"
       "?col=81522199220002711&col=81522199240002711")
BIB_KEY = "bdtns:B006242"

# Abbreviations, pp. xviii–xxv. Only editions attested in the locator table.
# No digit-only matching without the edition identity.
SERIES = {
    "Amherst": 8213, "BCT 2": 12762, "Berens": 13235, "BPOA 1": 110425,
    "CTNMC": 16206, "DAS": 16269, "DTCR": 35297, "HSS 4": 17696,
    "ITT 2": 17906, "ITT 2/1": 17906, "ITT 3": 18242, "ITT 5": 18567,
    "MTBM": 14388, "MVN 1": 20360, "MVN 2": 20625, "MVN 5": 21545,
    "MVN 6": 21834, "MVN 7": 22257, "MVN 9": 22961, "MVN 10": 23176,
    "MVN 11": 23330, "MVN 12": 23579, "MVN 13": 24089,
    "MVN 17": 26934, "MVN 19": 27408, "MVN 22": 28140,
    "NG": 52942, "Nisaba 10": 111214, "Nisaba 13": 137799, "PDT 2": 117701,
    "RTC": 1648732, "SAT 1": 38258, "SNAT": 36935, "STA": 37507,
    "STH 2": 17696, "TCS 1": 39028, "TCTI 1": 1648545, "TCTI 2": 39298,
    "TLB 3": 110387, "TuT": 42566, "UDT": 43123,
}
SIMPLE = re.compile(
    r"(" + "|".join(re.escape(s) for s in SERIES) +
    r")(?: |:(?:L\.\s*)?)(\d+(?:-\d+)?)(?= |: |$)"
)
# Page and entry locators collated with the CDLI exact references. Includes
# spelling and pagination variants in the thesis. Strings are literal.
ARTICLES = {
    "ASJ 2 p.7:10": (9458, "p. 7 10"),
    "ASJ 4 p.113:15": (9702, "p. 113 15"),
    "ASJ 9 p.125:56": (9813, "p. 125 56"),
    "ASJ 9 p. 329": (9928, "p. 329 6"),
    "ASJ 9 p. 334:9": (9928, "p. 334 9"),
    "ASJ 9 p.334:9": (9928, "p. 334 9"),
    "ASJ 10 p. 88:2": (9947, "p. 88 2"),
    "ASJ 15 p. 123f": (10102, "p. 123 94"),
    "ASJ 17 p. 215f 109": (10142, "p. 215 109"),
    "AuOr 17-18 p. 224:26": (51936, "p. 224 26"),
    "AuOr 17-18 p.221:13": (51936, "p. 221 13"),
    "AuOr 17-18,218 1": (51936, "p. 218 1"),
    "AuOr 17-18,228:40": (51936, "p. 228 40"),
    "AuOr 17/18 p. 218:1": (51936, "p. 218 1"),
    "AuOr 17/18 p. 219:5": (51936, "p. 219 5"),
    "AuOr 17/18 p. 222:15": (51936, "p. 222 15"),
    "AuOr 17/18 p. 228:40": (51936, "p. 228 40"),
    "JCS 40 p.237:5": (19630, "237 5"),
    "HLC 1:32-33 HLb 81": (17304, "HLC 081 (pl. 032)"),
    "HLC I 32-33 HLb 81": (17304, "HLC 081 (pl. 032)"),
    "NG 1 6": (52942, "1 (= UM 26)"),
    "RA 62 p. 4:3": (35159, "p. 4 3"),
    "RA 73 p.26:2": (35195, "p. 26 2"),
    "RA 80 p. 14:12": (35251, "015 12"),
    "RA 84 [1990] p. 169:2": (1657629, "169 2"),
    "RA 84 p.169:2": (1657629, "169 2"),
    "Studies Veenhof p. 324 7": (52982, "p. 319 7"),
    "UNT p. 187f:16": (111260, "16"),
    "UNT p. 250:59": (111260, "59"),
    "UNT p.250:59": (111260, "59"),
    "UNT p. 261:88": (111260, "88"),
    "ZA 53 p. 68:9": (49508, "p. 068 09"),
    "ZA 55 p.68": (49534, ""),
    "ZA 55 p.68:ITT 5:9594": (49534, ""),
    "MVN 22:230": (28140, "230+A"),
    "MCS 6 p. 65 AO 8091": (20200, "65 AO 8091"),
}

# A short subject index, by chapter, independent of the cited inscriptions.
TOPICS = dict(enumerate((
    "orthography", "phonology", "word classes", "noun phrases", "nouns", "case",
    "pronouns", "numerals", "adjectives", "verbal clauses", "verb stems",
    "person marking by final prefixes", "person suffixes", "aspect",
    "initial person and dimensional prefixes", "indirect objects", "oblique objects",
    "da, ta and ši", "local prefixes", "middle marking", "ventive",
    "nga", "vocalic prefixes", "mood and negation", "ši and non-negative na",
    "complex sentences", "non-finite verbs", "the copula", "nominal clauses", "nominalization",
), 2))

# Split combined citations without treating the equals sign as a join.
# Preserve the complete locator alongside the relevant portion in each case.
PARALLELS = {
    "BM 12364 rev 2 = ZA 60 p. 74 = MVN 17:129 & RA 62 p. 4:3 3 & TuT 128 rev 3:19":
        ("BM 12364 rev 2 = ZA 60 p. 74 = MVN 17:129", "RA 62 p. 4:3 3", "TuT 128 rev 3:19"),
    "MVN 10:149 =TLB 3:145 =TLB 3:146 obv 1:4":
        ("MVN 10:149", "TLB 3:145", "TLB 3:146 obv 1:4"),
    "NG 31 10'=NG 102 6=NG 105 8=NG 10 4":
        ("NG 31 10'", "NG 102 6", "NG 105 8", "NG 10 4"),
    "TCS 1:111 6-7=112 8-9": ("TCS 1:111 6-7", "TCS 1:112 8-9"),
    "ITT 3:5113 7 = ITT 5:6915 7 = ITT 5:6924 8 = DAS 18 5":
        ("ITT 3:5113 7", "ITT 5:6915 7", "ITT 5:6924 8", "DAS 18 5"),
    "TCS 1:120 5 & TCS 1:23 4": ("TCS 1:120 5", "TCS 1:23 4"),
}

# Alternative labels reported in ORACC, to be checked against the released
# catalogue. The cast label does not identify any single surviving exemplar.
ORACC = {
    "MVN 1:164": ("P121373", "MVN 01 164 (Schollmeyer 217)"),
    "SEL 3 pp. 37f. MusVat 22953": ("P129410", "MV 22953"),
    "Civil FI p.201:A.3354": ("P109458", "OIM A 03354"),
}
BM_PARTS = {
    "20876a": ("P202279", "BM 020876", "1895-10-17, 0916a", "1895,1017.916.a"),
    "21867a": ("P203292", "BM 021867", "1896-03-30, 0533a", "1896,0330.533.a"),
}
# Reviewed against the archived October CDLI texts. A comparison can raise
# a question or support an edition reference. It is never a search key.
CAUTIONS = {
    "ASJ 9 p. 329": ("page_only", "No text number. The page and line agree with no. 6."),
    "ASJ 15 p. 123f": ("page_only", "No text number. The page and two cited lines agree with no. 94."),
    "RA 80 p. 14:12": ("page_difference", "Text 12 is indexed at p. 15 in CDLI."),
    "Studies Veenhof p. 324 7": (
        "page_and_reading_difference", "No. 7 is indexed at p. 319. The reading on line 4 differs."),
    "MVN 1:164": (
        "cast_scope", "ORACC lists the edition among casts. CDLI differs on the name in line 6."),
}
NOTES = {
    "NG 46 5": "The same clause receives passive and first-person transitive analyses on pp. 375 and 555.",
    "NG 158 5’'": "Unusual double prime preserved as printed.",
    "STA 8 7:24": "Jagersma explicitly qualifies this comparison as probable.",
    "MCS 6 p. 65 AO 8091": "The AO number agrees. CDLI and BDTNS index the text under MCS 8.",
    "Civil FI p.201:A.3354": "The cited form occurs in CDLI line 4, not line 3.",
    "MVN 22:230": "The citation specifies the tablet. CDLI lists 230+A.",
    "TCS 1:69 4": "Comparison following the main citation in example 57a.",
    "SEL 3 pp. 37f. MusVat 22953": "The reference uses pp. 37f. The CDLI designation uses p. 27.",
}


def key(token):
    return str(int(token)) if re.fullmatch(r"[0-9]+", token) else token


def index(records):
    """Deduplicate repeated references to a single P number, not shared labels."""
    relevant = set(SERIES.values()) | {num for num, _ in ARTICLES.values()}
    by_pub, by_bm, objects = defaultdict(dict), defaultdict(dict), {}
    for row in records:
        pid = p_number(row["id"])
        if pid in objects:
            raise ValueError(f"Duplicated record {pid}")
        museum = row.get("museum_no") or ""
        objects[pid] = museum, row.get("accession_no")
        for entry in row.get("publications", ()):
            if entry["publication_id"] not in relevant:
                continue
            num = entry["publication_id"]
            if entry.get("publication", {}).get("id", num) != num:
                raise ValueError(f"Inconsistent publication for {pid}")
            ref = entry.get("exact_reference") or ""
            by_pub[num, key(ref)][pid] = ref
        for part in re.split(r"\s*[+&]\s*", museum):
            if match := re.fullmatch(r"BM 0*([1-9][0-9]*[a-z]?)", part):
                by_bm[match[1]][pid] = part
    return by_pub, by_bm, objects


def authority_files(folder):
    """Museum registrations, explicit ORACC links and checked NSGU displacements."""
    result = {}
    for source, wanted in (("bm", {v[0] for v in BM_PARTS.values()}),
                           ("oracc", {v[0] for v in ORACC.values()})):
        for row in read(folder / f"{source}.jsonl.gz"):
            if row["source_id"] in wanted:
                result[source, row["source_id"]] = row
    for row in read(folder / "edition_nsgu.jsonl.gz"):
        d = row["details"]
        link = d.get("ng2_link")
        if (row["status"] == "confirmed" and link and link["source_id"] != row["source_id"]
                and d.get("index_b") and d.get("cdli_anchor", {}).get("museum_no")):
            result["edition_nsgu", str(d["number"])] = row
    return result


def authority(ref, objects, sources):
    for prefix, (pid, label) in ORACC.items():
        if not ref.startswith(prefix + " "):
            continue
        row = sources.get(("oracc", pid), {})
        labels = row.get("details", {}).get("designation", "").split(" = ")
        if (pid in objects and row.get("status") in ("confirmed", "asserted") and label in labels):
            return pid, dict(source="oracc", label=label, url=row["url"])
    hit = re.search(r"\bBM (\d+a)\b", ref)
    if hit and hit[1] in BM_PARTS:
        pid, museum, accession, registration = BM_PARTS[hit[1]]
        row = sources.get(("bm", pid), {})
        obj = row.get("object", {})
        if (objects.get(pid) == (museum, accession) and row.get("status") == "confirmed"
                and obj.get("accession_no") == registration
                and obj.get("museum_no") == hit[1][:-1] + ",a"
                and row.get("details", {}).get("scope") == "component"):
            return pid, dict(source="bm", label=obj["museum_no"], url=row["url"],
                             accession_no=registration, scope="component")
    return None


def match(ref, idx, sources):
    by_pub, by_bm, objects = idx
    if direct := authority(ref, objects, sources):
        yield direct
        return
    bm = re.search(r"\bBM (\d+[a-z]?)\b", ref)
    if bm:
        hits = by_bm.get(bm[1], {})
        for pid, museum_no in hits.items():
            yield pid, compact(dict(source="cdli", inventory=museum_no,
                                    shared=sorted(set(hits) - {pid})))
        return
    pair = next((v for k, v in ARTICLES.items() if ref == k or ref.startswith(k + " ")), None)
    if pair is None:
        if ref.startswith("LfEM 180="):
            ref = ref.removeprefix("LfEM 180=")
        m = SIMPLE.match(ref)
        if not m:
            return
        pair = SERIES[m[1]], m[2]
    hits = by_pub.get(pair, {})
    if pair[0] == SERIES["NG"] and (printed := sources.get(("edition_nsgu", pair[1]))):
        d = printed["details"]
        pid, earlier = printed["source_id"], d["ng2_link"]["source_id"]
        if earlier in hits and objects.get(pid, (None,))[0] == d["cdli_anchor"]["museum_no"]:
            yield pid, dict(source="edition_nsgu", number=d["number"], url=printed["url"],
                            concordance=d["index_b"], inventory=d["cdli_anchor"]["museum_no"])
            for other, original in hits.items():
                if other != pid:
                    yield other, dict(source="cdli", publication_id=pair[0],
                                      reference=original, disputed_by=pid)
            return
    for pid, original in hits.items():
        if pair == (20200, "65 AO 8091") and objects[pid][0] != "AO 08091":
            continue
        yield pid, compact(dict(source="cdli", publication_id=pair[0],
                                reference=original, shared=sorted(set(hits) - {pid})))


def assertion(entry, ref, via):
    pg, section, example, place, century, full = entry
    problems = []
    if via.get("shared"):
        problems.append(("shared_reference", "The matching reference is not unique."))
    if other := via.get("disputed_by"):
        problems.append(("edition_locator_difference",
                         f"The NSGU II heading and III concordance place this item on {other}."))
    for prefix, caution in CAUTIONS.items():
        if ref == prefix or ref.startswith(prefix + " "):
            problems.append(caution)
    if place not in ("L", "Lagash"):
        problems.append(("place_difference", "Jagersma uses a provenance tag other than Lagash."))
    if century and century != "21":
        problems.append(("period_difference", "The printed century tag differs from 21."))
    if problems:
        status = "candidate"
    elif via["source"] == "bm":
        status = "confirmed"
    else:
        status = "asserted"
    note = next((v for k, v in NOTES.items() if ref == k or ref.startswith(k + " ")), None)
    labels = [f"p. {pg}"]
    if section:
        labels.append("§" + section)
    if example:
        labels.append("ex. " + example)
    if pg == "272":
        labels.append("n. 1")
    reference = ", ".join(labels) + " (" + ref + ")"
    item = compact(dict(
        key=BIB_KEY, type="citation", designation="Jagersma 2010", abbreviation="Jagersma",
        title="A Descriptive Grammar of Sumerian", authors="Abraham Hendrik Jagersma", year="2010",
        reference=reference, status=status, url=PDF + "#page=" + str(int(pg)+27),
        page=int(pg), pdf_page=int(pg)+27, section=section, example=example,
        topic=TOPICS[int(section.split(".")[0])] if section else "adjective spelling",
        cited=ref, combined_citation=full if full != ref else None,
        place_label=place, century_label=century, via=via, note=note,
    ))
    if (int(pg), example) in CROSS_PAGE:
        item["example_start_page"] = int(pg) - 1
        item["example_start_url"] = PDF + "#page=" + str(int(pg)+26)
    return item, [dict(kind=kind, detail=detail, reference=reference) for kind, detail in problems]


def build(records, citations, sources, unmatched=None):
    idx = index(records)
    selected, issues = defaultdict(list), defaultdict(list)
    for entry in citations:
        full = entry[-1]
        for ref in PARALLELS.get(full, (full,)):
            hits = list(match(ref, idx, sources))
            if not hits and unmatched is not None:
                unmatched.append((entry[0], ref))
            for pid, via in hits:
                item, warnings = assertion(entry, ref, via)
                selected[pid].append(item)
                issues[pid].extend(warnings)
    for pid in sorted(selected):
        links = selected[pid]
        status = next(s for s in ("confirmed", "asserted", "candidate") if any(p["status"] == s for p in links))
        yield compact(dict(
            source="jagersma", source_id=pid, url=LEIDEN,
            basis="Edition and reference or explicit inventory. Each locator retains its matching evidence.",
            status=status, publications=links, issues=issues[pid],
            details=compact(dict(scope="linguistic_citation", cdli_museum_no=idx[2][pid][0])),
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/jagersma.jsonl.gz")
    parser.add_argument("--show-unmatched", action="store_true")
    args = parser.parse_args()
    remaining = []
    result = build(read(args.cdli), load(), authority_files(args.evidence_dir), remaining)
    print(write(args.output, result), "Girsu records linked to Jagersma")
    print(len(remaining), "citation parts left unassigned")
    if args.show_unmatched:
        for page, ref in remaining:
            print(page, ref, sep="\t")


if __name__ == "__main__":
    main()
