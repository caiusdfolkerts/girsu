"""Reviewed US collection notices, Michigan image records and an HMANE letter."""
import argparse
import hashlib
from collections import defaultdict
from pathlib import Path
import re

from ..common import ROOT, p_number, read, write

AWOL = ("https://ancientworldonline.blogspot.com/2017/05/"
        "cdli-news-new-semitic-museum-images-of.html")
HMANE = "https://cdli.earth/collections/17"
MICHIGAN = "https://exhibitions.kelsey.lsa.umich.edu/fwk/cuneiform.html"
PTS = "https://ptsem.edu/library/collections/special/art/cuneiform/"
FLP = ("https://notsincenineveh.wordpress.com/"
       "the-john-frederick-lewis-collection-of-cuneiform-tablets/")
CDLB = "https://cdli.earth/articles/cdlb/2012-3"
DPLA = "https://dpla-provider-export.s3.amazonaws.com/2026/12/mi.jsonl/part-00003.gz"
POLICY = "https://www.lib.umich.edu/about-us/policies/copyright-policy"
# Ordered by image filename, following the Michigan Service Hub export.
IMAGES = {
    "KM 89013": ("0000.08.9013", "TIF", [
        "6dccbf225fca9bef56bd4e3a4f3ca53b", "6e603956621c28b11885792f4a738c6b"]),
    "KM 89075": ("0000.08.9075", "TIFF", [
        "3b38f3c71413187a47df02a0dc0039a4", "b8d47d2e0408587df0f332ae422bfdd6",
        "2755b11ef713cf6153acedd9384d195f"]),
}
EXHIBITS = {"KM 89015": "sealed and inscribed envelope", "KM 89026": "tablet"}
DATE = re.compile(r"[^.]+\.[0-9]{2}\.00\.00 \?")


# Only structural pointers are shared. Check the original ATF or the digest
# carried by the smaller public input before associating the reviewed lines.
DATE_LINES = {
    405904: ("b0708d1bac377143faf92bc0d0221c237e1cff6cc1d62b3db54e0f25e795c936",
             [("reverse", "3", "year")]),
    406556: ("926fcf8acb49736f28234b2f7096deea1515ef8eef7e0063af95b038efba1ea6",
             [("reverse", "2", "month"), ("reverse", "3", "year")]),
    406629: ("64909dfb2e5a6ce72ea6170f74cef70f1527997b89c77d6536532738d27c47aa",
             [("obverse", "4", "year")]),
}


def observation(record, url, basis, status="asserted", **fields):
    return dict(source_id=p_number(record["id"]), source="american_collections",
                status=status, url=url, basis=basis, **fields)


def harvard(record, collection):
    if record["id"] == 116115:
        desc = collection["description"]
        if record["museum_no"] != "SM 1909.05.281" or "/P116115" not in desc or "1909.05.281" not in desc:
            raise ValueError("Check the HMANE collection illustration")
        return observation(record, HMANE, "CDLI collection 17 identifies both the P-number and the museum mark.",
                           details=dict(scope="collection illustration", subject="Account of a trade agent from Tello",
                                        image_credit_scope="Collection digitization by Lance Allred and Michael Heinle."))
    date = record.get("dates_referenced", "")
    if not DATE.fullmatch(date):
        return
    row = observation(record, AWOL, "HMANE Ur III date matches the notation described in the CDLI notice.",
                       issues=[dict(kind="preliminary_date",
                                    detail="CDLI requested fuller dates for this notation. Month and day are unspecified.")],
                       details=dict(scope="date notation", date_as_catalogued=date,
                                    notice_date="2017-05-01", catalogue_context="Richard J. Saley and Adam Aja",
                                    attribution="The notice describes the group, without identifying this tablet."))
    if record["id"] in DATE_LINES:
        digest, lines = DATE_LINES[record["id"]]
        inscription = record["inscription"]
        actual = (hashlib.sha256(inscription["atf"].encode()).hexdigest() if "atf" in inscription
                  else inscription["profile"]["sha256"])
        if actual != digest:
            raise ValueError(f"Check the date lines at {record['id']}")
        row["details"]["date_review"] = [dict(face=face, line=line, formula=formula)
                                         for face, line, formula in lines]
        row["details"]["date_review_url"] = "https://cdli.earth/" + row["source_id"]
    return row


def michigan(record):
    mark = record["museum_no"]
    if mark in EXHIBITS:
        return observation(
            record, MICHIGAN, "Exact KM number in Emma Sachs’s exhibition caption.",
            status="confirmed", object=dict(artifact_type=EXHIBITS[mark], material="clay",
                                            acquisition="Transfer from the University of Michigan Department of Near Eastern Studies. Formerly Banks."),
            details=dict(period="Ur III", country="Iraq", caption_credit="Emma Sachs",
                         described_part="envelope" if mark == "KM 89015" else "tablet"),
            resources=[dict(kind="photo", url=MICHIGAN, locator=mark, credit="Kelsey Museum of Archaeology")])
    if mark not in IMAGES:
        return
    key, extension, ids = IMAGES[mark]
    resources, identifiers = [], []
    for index, dpla in enumerate(ids, 1):
        filename = f"{key.replace('.', '_')}P{index:02d}.{extension}"
        item = f"http://name.umdl.umich.edu/IC-KELSEY-X-{key}%5D{filename}"
        identifiers.append(dict(scheme="dpla", value=dpla, url="https://dp.la/item/" + dpla))
        resources.append(dict(kind="photo", url=item, locator=filename,
                              credit="University of Michigan Libraries, Kelsey Museum of Archaeology",
                              rights=POLICY))
    details = dict(institutional_key=key, source_export=DPLA, description="Cuneiform tablet, ceramic")
    row = observation(record, resources[0]["url"], "Michigan Service Hub image keys match the KM number after reformatting.",
                      identifiers=identifiers, resources=resources, details=details)
    if mark == "KM 89075":
        details.update(catalogue_place="Lagash", catalogue_country="Iraq")
        row["issues"] = [dict(kind="object_type_difference",
                              detail="Michigan describes a tablet. CDLI classifies the object as a tag.")]
    return row


def collect(cdli):
    rows = {}
    for record in read(cdli):
        for entry in record["collections"]:
            cid = entry["collection_id"]
            row = None
            if cid == 17:
                row = harvard(record, entry["collection"])
            elif cid == 1185:
                row = michigan(record)
            elif cid == 666 and record["museum_no"].startswith("PTS "):
                row = observation(record, PTS, "PTS inventory in CDLI collection 666.",
                                  details=dict(scope="collection", repository="Wright Library, Princeton Theological Seminary",
                                               digitization="The Seminary reports a CDLI partnership covering almost the entire collection."))
            elif cid == 874 and record["museum_no"].startswith("FLP "):
                row = observation(record, FLP, "FLP inventory in CDLI collection 874.",
                                  details=dict(scope="collection", repository="Free Library of Philadelphia",
                                               acquisition_history="John Frederick Lewis gave the tablet collection in installments during his lifetime."))
            if row and record["id"] == 117598:
                receipt = ("https://notsincenineveh.wordpress.com/2010/09/30/"
                           "tablet-commemorating-the-building-of-a-temple/")
                if record["museum_no"] != "FLP —" or record["designation"] != "MVN 13, 825 & 826":
                    raise ValueError("Check FLP unnumbered receipt")
                row["resources"] = [dict(kind="photo", status="candidate", url=receipt,
                                         locator="Receipt, unnumbered FLP tablet and envelope",
                                         credit="Free Library of Philadelphia, Rare Book Department")]
                row["issues"] = [dict(kind="unnumbered_exhibit",
                                      detail="The caption describes a Šulgi-period grain interest receipt with an envelope. "
                                             "Compare MVN 13, 825–826. No inventory number links the exhibit to this record.")]
            if row:
                if row["source_id"] in rows:
                    raise ValueError("Review overlapping institutional records")
                rows[row["source_id"]] = row
    return [rows[p] for p in sorted(rows)]


# CDLB 2012:3, §2.1, grouped by the cited passage of the Harvard tablet.
# Exact publication labels include the padded reference when present in CDLI.
CITATIONS = {
    "obv. 1, n. 3": ["TCS 1 48", "TCS 1 49", "AuOr 17-18 p. 226 32", "BM 094502"],
    "obv. 1, n. 4": ["TCS 1 50", "TCS 1 153", "TCS 1 225", "TCS 1 230"],
    "obv. 3, A": ["MVN 6 301 rev. ii 1", "ITT 5 6970 obv. 5", "TLB 3 167 obv. i 18",
                  "HLC 002 (pl. 052) rev. i 4", "SAT 1 418 obv. i 18–20"],
    "obv. 3, B": ["BPOA 1 39 obv. 3", "MVN 22 177 rev. 4", "ASJ 19 p. 290 14 obv. 12",
                  "ASJ 2 p. 12 30 rev. 1"],
    "obv. 3, n. 14": ["ASJ 17 p. 205 100 rev. i 12, 19, ii 15"],
    "obv. 3, C": ["MVN 17 18 obv. 3", "HLC 102 (pl. 021) obv. 10", "HLC 267 (pl. 125) obv. 7′",
                  "Amherst 054 obv. 13", "MVN 7 299 rev. 1", "HSS 04 10 rev. i 31",
                  "ITT 5 6994 obv. 3", "MVN 17 55 rev. ii 5′", "MVN 6 139 rev. 6"],
    "obv. 3, D": ["TCTI 1 766 obv. 4", "TCTI 1 851 obv. 7, 11"],
    "obv. 3, E": ["MVN 9 087 rev. vi 33", "BM 017765 rev. i 5", "ITT 2 833 obv. 7",
                  "HSS 04 54 rev. 6", "MVN 11 131 obv. 4", "BPOA 6 37 obv. 14",
                  "HSS 04 52 rev. 10", "ITT 2 695 rev. 8"],
    "obv. 4": ["MVN 9 066 tablet and envelope obv. 4"],
    "obv. 4, n. 18": ["BM 018933 obv. i 11", "HSS 04 32 obv. 9", "BM 021335 obv. iv 16"],
    "rev. 1, n. 19": ["TCS 1 335 rev. 4", "BM 018568 obv. 5–6", "MVN 13 172 rev. 2",
                       "BM 025455 left edge", "OTR 251 rev. i 14", "BPOA 1 14 obv. ii 8"],
}


def citation_index(cdli):
    index = defaultdict(set)
    main = None
    for record in read(cdli):
        p = p_number(record["id"])
        if p == "P405912":
            main = record
        if record.get("museum_no", "").startswith("BM "):
            index[record["museum_no"]].add(p)
        for ref in record["publications"]:
            title = ref.get("publication", {}).get("designation", "").split(",")[0]
            if ref["publication_id"] == 17696:
                title = "HSS 04"
            number = ref.get("exact_reference", "")
            if title and number:
                index[number if title == "HLC" else f"{title} {number}"].add(p)
    return main, index


def letter(cdli):
    main, index = citation_index(cdli)
    if main["museum_no"] != "SM 1899.02.135" or not any(
            x["publication_id"] == 167342 for x in main["publications"]):
        raise ValueError("Review Harvard letter-order")
    rows = {}
    pub = dict(key="cdli:167342", designation="CDLB 2012/003", year="2012", url=CDLB,
               authors="Palmiro Notizia & Alessandro Di Ludovico",
               title="A New Ur III Letter-Order from the Semitic Museum at Harvard University")
    for section, citations in CITATIONS.items():
        for citation in citations:
            match = re.search(r" (?:obv\.|rev\.|left edge|tablet )", citation)
            key = citation[:match.start()] if match else citation
            if len(index[key]) != 1:
                raise ValueError(f"Check CDLB reference {key}")
            target, = index[key]
            reference = f"§2.1, {section}, {citation}"
            row = rows.setdefault(target, dict(source_id=target, source="american_letter", url=CDLB,
                                               status="asserted", basis="Unique publication reference or BM number.",
                                               publications=[]))
            row["publications"].append(dict(pub, type="discussion", reference=reference))
            if section == "obv. 3, n. 14":
                row["issues"] = [dict(kind="field_identification",
                                      detail="The editor allows that this name refers to a different field.")]
    rows["P405912"] = dict(
        source_id="P405912", source="american_letter", status="confirmed", url=CDLB,
        basis="§1 and n. 1 identify SM 1899.2.135 as P405912.",
        publications=[dict(pub, type="edition", reference="§§1–3, fig. 1")],
        object=dict(dimensions="50 × 40 × 18 mm", preservation="Well preserved", museum_no="SM 1899.2.135"),
        resources=[dict(kind=kind, credit="Palmiro Notizia", url=CDLB, locator="§2")
                   for kind in ("transliteration", "translation")] + [
            dict(kind="hand_copy", locator="§3, fig. 1, seal impression", credit="Alessandro Di Ludovico",
                 url="https://cdli.earth/dl/lineart/P405912_ld.jpg")],
        details=dict(photographed="June 2008", photographer="Palmiro Notizia", ruling="unruled",
                     article_rights="https://creativecommons.org/licenses/by/4.0/",
                     provenance_basis="Girsu-Lagaš inferred from names in §1.",
                     subject="Field assignment to Ayakala, addressed to Bazi.",
                     seal="Multiple impressions on both faces. Presentation scene before a seated goddess. "
                          "The smaller motif remains uncertain.",
                     permission="Publication acknowledged in n. 1. See article for rights."),
        issues=[dict(kind="reading_difference", detail="Compare §2 obv. 4 with the CDLI ATF. The editor questions the final sign.")])
    return [rows[p] for p in sorted(rows)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    for name, rows in (("collections", collect(args.cdli)), ("letter", letter(args.cdli))):
        print(name, write(args.output / f"american_{name}.jsonl.gz", rows))


if __name__ == "__main__":
    main()
