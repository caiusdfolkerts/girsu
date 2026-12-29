"""Firth 2012, ATR 54. Recheck the reviewed print index before adding line references."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path

from ..common import ROOT, compact, read, write
from ..publications import citation_key

PDF = "https://tidsskrift.dk/atr/article/download/167190/208187"
TITLE = "túg |NÍG.SAG.LAL.SAL|: A headband written using a logogram"
CITATION = f"Firth, Richard, “{TITLE}”, Archaeological Textiles Review 54 (2012), 57–61"
WORK = dict(key=citation_key(CITATION), designation="Firth, ATR 54", authors="Richard Firth",
            title=TITLE, year="2012", journal="Archaeological Textiles Review", volume="54",
            pages="57–61", entry_type="article", work_url=PDF, citation=CITATION)

# Placements in the article. Its note on the qualifying word also cites
# MVN 5, 155, which is not an example of the headband in the table.
NOTES = {
    "P109033": "Firth interprets the textile as a headband. Compare P112793 in the next row.",
    "P112793": "Firth prints the textile determinative as in DAS 311 (P109033). The registered line has szu.",
    "P109962": "Firth marks the reading of the final sign as uncertain.",
    "P127979": "The table gives RA 65, 207. The discussion on p. 61 separates p. 20 and no. 7.",
    "P114375": "Firth cites the textile qualifier níg-PI-eb. This is a comparator in the note only.",
    "P111563": "On p. 59 Firth discusses two readings of the numeral in ii 5 and their implications for labour time.",
    "P141864": "Firth proposes siki in place of dara₄ in i 7, i 11 and ii 6 (Table 1, n. 2).",
    "P141847": "Firth numbers the line 4. The registered line is 4′.",
    "P201245": "Firth supplies the initial NÍG sign. The registered line has sag-la2 MUNUS.",
    "P128457": "Firth supplies the initial NÍG sign. The registered line has sag-la2-sal.",
}


def observation(item):
    pid = item["source_id"]
    label = item["label"]
    details = dict(registered_lines=item["registered_lines"], registered_sha256=item["registered_sha256"],
                   atf_offsets=[int(n) for n in item["atf_offsets"].split(",")],
                   cdli_key="cdli:" + item["edition"], cdli_reference=item["reference"],
                   summary=NOTES.get(pid), inspected="2026-12-29")
    pubs, resources = [], []

    def cite(n, loc, *, excerpt=None, **extra):
        url = PDF + "#page=" + str(n - 56)
        ref = f"p. {n}, {loc}"
        pubs.append(dict(**WORK, type="discussion", page=n, pdf_page=n-56, reference=ref,
                         url=url, status="asserted", **extra))
        if excerpt:
            resources.append(dict(kind="transliteration_excerpt", key=WORK["key"], url=url,
                                  reference=ref, coverage=excerpt, printed_page=n,
                                  credit=WORK["authors"], rights="Link only. See the journal for terms."))

    if pid != "P114375":
        cite(int(item["page"]), "Table 1, " + label, table="1", excerpt="Cited textile expression",
             cited_as="RA 65, 207" if pid == "P127979" else label)
    if pid in ("P141864", "P111434"):
        cite(57, "textile length" if pid == "P141864" else "textile weight")
    if pid in ("P135702", "P141847", "P114375", "P135699"):
        cite(59, "Table 1, n. 1, " + label.partition(" (")[0], table="1", footnote="1")
        if pid == "P135699":
            details["qualifier_locus"] = "obv. iii 10"
            details["qualifier_atf_offset"] = 63
    if pid == "P141864":
        cite(59, "Table 1, n. 2, UNT 34 i 7, i 11, ii 6", table="1", footnote="2")
    if pid == "P111563":
        cite(59, "ITT 5, 6855 ii 4–6", excerpt="Obv. ii 4–6 and variant reading of ii 5")
    if pid in ("P114899", "P111434", "P127979", "P115249", "P128457"):
        cite(61, "textile quality, " + label.partition(" (")[0])
    return compact(dict(source="headbands", source_id=pid, url=pubs[0]["url"], status="asserted",
                        basis="Printed citation checked against the edition number and registered ATF",
                        details=details, publications=pubs, resources=resources))


def checked(items, cdli, originals):
    """A match requires the whole edition number and the exact inspected witness."""
    expected = {("cdli:" + s["edition"], s["reference"]): s for s in items}
    if len(expected) != len(items) or len({s["source_id"] for s in items}) != len(items):
        raise ValueError("Repeated entry in ATR 54")
    found = defaultdict(list)
    for row in cdli:
        for pub in row.get("publications", ()):
            key = pub.get("key"), pub.get("reference")
            if key in expected:
                found[key].append((row, pub))
    digests = {r["source_id"]:r["details"].get("registered_sha256") for r in originals}
    for key, item in sorted(expected.items(), key=lambda pair: pair[1]["source_id"]):
        pid = item["source_id"]
        if len(found[key]) != 1 or digests.get(pid) != item["registered_sha256"]:
            raise ValueError(f"Recheck ATR 54 citation or registered lines at {pid}")
        row, pub = found[key][0]
        if (row["source_id"] != pid or row["status"] != "confirmed" or pub["type"] != "primary"
                or pub.get("status", "asserted") not in ("asserted", "confirmed")):
            raise ValueError(f"Recheck ATR 54 edition at {pid}")
        yield observation(item)


def rows(folder):
    with Path(__file__).with_suffix(".tsv").open(encoding="utf-8", newline="") as stream:
        items = list(csv.DictReader(stream, delimiter="\t"))
    yield from checked(items, read(folder/"cdli.jsonl.gz"), read(folder/"girsu.jsonl.gz"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, default=ROOT/"evidence")
    parser.add_argument("--output", type=Path, default=ROOT/"evidence/headbands.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, rows(args.evidence_dir)), "records")
