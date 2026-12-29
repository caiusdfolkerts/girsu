"""Recheck specific discrepant numbers against the source observations."""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from itertools import chain
import json
import re

from ..common import ROOT, compact, encode, normalize, read, write
from . import bm_catalogues

PIDS = frozenset({
    "P109949", "P109950", "P115793", "P115794", "P123058", "P123085",
    "P135746", "P207832", "P207833", "P286094", "P316704", "P316705",
    "P203410", "P368705", "P374249", "P375009", "P543413",
})
DATASETS = ("cdli", "oracc", "bdtns", "bdtns_index", "bm", "american_isac", "yale",
            "ebl", "ebl_search", "ebl_supplement", "history", "british")


def observations(folder, pids=PIDS, datasets=DATASETS):
    """Keep the original source names, including eBL supplemental records."""
    data = defaultdict(list)
    for name in datasets:
        for row in read(folder / (name + ".jsonl.gz")):
            if row["source_id"] in pids:
                data[row["source_id"], row["source"]].append(row)
    return data


def matches(data, pid, provider, mark, *, accession=None, scheme=None, value=None, status=None):
    """Require the mark, registration and any specified key on the same row."""
    for row in data.get((pid, provider), ()):
        obj = row.get("object", {})
        if obj.get("museum_no") != mark or (accession and obj.get("accession_no") != accession):
            continue
        if status and row["status"] != status:
            continue
        if scheme and not any(i["scheme"] == scheme and i["value"] == value
                              for i in row.get("identifiers", ())):
            continue
        return True
    return False


def disputed_mark(provider, field, value, detail, *other):
    return compact(dict(kind="disputed_mark", provider=provider, field=field,
                        value=value, detail=detail, other_records=list(other)))


def disputed_identifier(scheme, value, detail, *other):
    return compact(dict(kind="disputed_identifier", scheme=scheme, value=value,
                        detail=detail, other_records=list(other)))


# The printed headings reuse the MVN number of a different text. Bind each
# reading to its own page, registered text and eBL witness. AGGT 239 has a
# divergent inventory too, but its text agrees with the registered witness.
AGGT = {
    "P114942": ("479", "5", "7605", "021083", "L.7662.A", "L7662a (MVN 7, 5) — Textiles", 238,
                "e641c6af8fb4191d2b72fc1e397a5317a936eabe96c9e076e709feb32a9af60f",
                "038512037f15618d4bf30e73c5c776aaf910f4647bbc90cb6f2b0ee8eece8105",
                "AGGT 479 (p. 290) prints L7662a with a textile expenditure by Bazizi and a year "
                "formula. The registered MVN 7 no. 5, L 7605, records barley and ends with month "
                "Šu-numun. The repeated MVN reference does not establish identity."),
    "P115258": ("185", "406", "8010", "003004", "L.8013", "L8013 (MVN 7, 406) — Barley", 96,
                "b2ef855dbfe724af2d6573476331871e250279dc063cd0d543dabb947a0307af",
                "4e046158383b3a1e41b4786417a88a8d63ccab9bdcba7104b89abc3e21688315",
                "AGGT 185 (p. 148) prints L8013 with a seven-line barley account ending in an "
                "expenditure by Šuna. The registered MVN 7 no. 406, L 8010, is a fourteen-line "
                "letter. The seven-line account occurs under ITT 4, 8013 on P217908 in the "
                "2022 CDLI release."),
}


def aggt_associations(data):
    for pid, (number, mvn, mark, bid, key, heading, page, digest, fragment, detail) in AGGT.items():
        publication = next((r for r in data[pid, "specialist_aggt"]
                            if r["status"] == "candidate" and r["details"]["edition_heading"] == heading
                            and r["url"].endswith(f"#page={page}")
                            and any(i["key"] == f"aggt:{number}" for i in r["publications"])), None)
        if not (publication and matches(data, pid, "bdtns", "L 0" + mark, scheme="bdtns", value=bid,
                                        status="confirmed")
                and any(r["details"].get("atf", {}).get("numbered_sha256") == digest
                        for r in data[pid, "girsu"])
                and any(r["object"].get("museum_no") == "Ist L 0" + mark and
                        {("cdli:154541", number), ("cdli:22257", mvn), ("cdli:62024", mark)}
                        <= {(p.get("key"), p.get("reference")) for p in r.get("publications", ())}
                        for r in data[pid, "cdli"])):
            continue
        # Qualify the unseparated historical entry as well as the AGGT
        # locator. The independently split ITT and MVN labels stay usable.
        legacy = f"Maiocchi & Visicato, AGGT {number}"
        headings = [f"AGGT {number}", legacy]
        headings.extend(p["designation"] for r in data[pid, "history"] for p in r.get("publications", ())
                        if p.get("designation", "").startswith(legacy + ";"))
        matched = any(r.get("details", {}).get(key, {}).get("fragment_sha256") == fragment
                      and any(i["scheme"] == "ebl" and i["value"] == key for i in r.get("identifiers", ()))
                      for r in data[pid, "ebl"])
        q = dict(headings=headings, references=[["cdli:154541", number]])
        if matched:
            q["identifiers"] = [["ebl", key]]
            detail += f" The eBL description under {key} agrees with the AGGT text."
        yield dict(source="reviewed", source_id=pid, status="asserted", url=publication["url"],
                   basis="Comparison of the AGGT edition with the registered MVN text and inventory",
                   details=compact(dict(scope="cross_check", numbered_sha256=digest, bdtns=bid,
                                        fragment_sha256=fragment if matched else None, qualifications=q)),
                   issues=[dict(kind="reviewed_locator", key="cdli:154541", reference=number, detail=detail)])


def combined_marks(data):
    """A combined inventory can assert a pairing rejected by the object records."""
    pid = "P110780"
    cdli = "Ist L 00910 + Ist L 23903 + Ist L 28665"
    if (matches(data, pid, "cdli", cdli)
            and matches(data, pid, "bdtns", "L 00910 + L 23903 + L 28865",
                        scheme="bdtns", value="031818", status="confirmed")
            and any(p.get("link_id") == 276800295 and p.get("reference") == "910 + L. 23903 + L. 28865"
                    for row in data[pid, "cdli"] for p in row.get("publications", ()))):
        yield dict(source="reviewed", source_id=pid, status="asserted",
                   url="https://cdli.earth/artifacts/110780",
                   basis="CDLI museum number compared with the TCTI 1 reference and BDTNS 031818",
                   details=dict(scope="cross_check", qualifications=dict(marks=[cdli, "Ist L 28665"])),
                   issues=[dict(kind="reviewed_association",
                                detail="The last part reads L 28665 in the CDLI inventory. The TCTI 1 "
                                       "reference and BDTNS give L 28865. Retain the former as a candidate.")])
    pid, other = "P204667", "P524996"
    mark, reg = "BM 029668+A", "1898,1115.54+a"
    if (matches(data, pid, "bdtns", mark, accession=reg, scheme="bdtns", value="056539", status="confirmed")
            and matches(data, pid, "cdli", "BM 029668 + BM 029668b")
            and matches(data, pid, "bm", "29668", accession="1898,1115.54", scheme="bm_rdf",
                        value="WCT183895", status="confirmed")
            and matches(data, pid, "bm", "29668,b", accession="1898,1115.54.b", scheme="bm_rdf",
                        value="WCT183897", status="confirmed")
            and matches(data, other, "bm", "29668,a", accession="1898,1115.54.a", scheme="bm_rdf",
                        value="WCT183896", status="confirmed")
            and matches(data, other, "ebl", "BM.29668.A", scheme="cdli", value=other, status="confirmed")
            and any(rel.get("source_object") == "WCT183897" and rel["kind"] == "case_of"
                    and rel.get("target_bm") == "29668" and rel["target"] == pid
                    for row in data[pid, "bm"] for rel in row.get("relations", ()))):
        detail = ("BDTNS 056539 combines BM 29668 with A. The museum identifies B (WCT183897) as a "
                  "case fragment of 29668, agreeing with CDLI. A (WCT183896) concerns wood and eBL "
                  "BM.29668.A points to P524996. The combined A assignment is disputed.")
        if any(r.get("object", {}).get("museum_no") == "BM 029668.B"
               and r.get("details", {}).get("linked_p_ids") == ["P204714"]
               and any(i["scheme"] == "bdtns" and i["value"] == "056540" for i in r["identifiers"])
               for r in data[other, "bdtns"]):
            detail += " BDTNS 056540 separately gives B and points to P204714."
        yield dict(source="reviewed", source_id=pid, status="asserted",
                   url="http://collection.britishmuseum.org/id/object/WCT183897",
                   basis="Comparison of the BM case reference, registrations and combined inventories",
                   details=dict(scope="cross_check", bdtns="056539",
                                qualifications=dict(marks=[mark, reg], references=[["bdtns:B000958", mark]])),
                   issues=[dict(kind="reviewed_association", other_records=[other], detail=detail)])

    pid, mark, reg = "P315592", "BM 012544+A", "1895,1214.156+a"
    url = "https://etana.org/sites/default/files/coretexts/20268.pdf#page=41"
    if (matches(data, pid, "bdtns", mark, accession=reg, scheme="bdtns", value="063062", status="confirmed")
            and matches(data, pid, "bm", "12544", accession="1895,1214.156", scheme="bm_rdf",
                        value="WCT174079", status="confirmed")
            and any(r["url"] == url and r["details"].get("bm_inventory") == "12544"
                    and r["details"].get("bm_registration") == "1895,1214.156" for r in data[pid, "british"])
            and any(i["kind"] == "ebl_case_reference" and i.get("rejected") and i["value"] == "BM.12544.A"
                    and i.get("tablet_number") == "12544" for r in data[pid, "ebl"] for i in r.get("issues", ()))):
        details = dict(scope="cross_check", bdtns="063062", qualifications=dict(
            marks=[mark, reg], references=[["bdtns:B000365", mark], ["cdli:1741846", "BM 12544+A"]],
            headings=["Figulla, H. H., CBT 1 (1961) BM 012544+A (catalogue)"]))
        if (any(r["details"].get("dates_referenced") == "Šulgi.47.10.00" for r in data[pid, "cdli"])
                and any(r["details"].get("date") == "SH47 - 10 - 00" for r in data[pid, "bdtns"])):
            details["disputed_case_date"] = ["SH47 - 10 - 00", "year 47", "Šulgi.47.10.00"]
        yield dict(source="reviewed", source_id=pid, status="asserted", url=url, details=details,
                   basis="Separate tablet and case entries on CBT I p. 29",
                   issues=[dict(kind="reviewed_association",
                       detail="CBT I p. 29 explicitly excludes the case 12544A from tablet 12544. "
                              "The case is dated Šulgi 47 in print. The tablet is dated Amar-Suen 8 "
                              "there, although WCT174079 associates it with Šulgi. The combined mark "
                              "and the application of the case date to the tablet are disputed.")])


def figulla(data):
    """Qualify citations of volume I only. The physical registrations still stand."""
    for pid in ("P129937", "P412680", "P412681"):
        for row in data[pid, "bm"]:
            if row["status"] != "confirmed":
                continue
            pair = bm_catalogues.museum_pair(row)
            if pair == bm_catalogues.REUSED:
                page, bid = 82, "033668"
                if not any(bm_catalogues.museum_pair(r) == bm_catalogues.CORRECTED
                           and r["status"] == "confirmed" and r["details"].get("cbt1_unopened_case_with_tablet")
                           for r in data["P413868", "bm"]):
                    continue
                if not any(r["status"] == "confirmed" and r["details"]["bdtns"] == "173109"
                           and any(i["kind"] == "remark_inventory_correction" and i.get("reference") == "CBT 1"
                                   and i.get("as_published") == "BM 13002" and i.get("corrected") == "BM 13002A"
                                   for i in r.get("issues", ()))
                           for r in data["P413868", "bdtns_remarks"]):
                    continue
                objection = dict(kind="remark_reused_inventory", inventory="BM 13002",
                                 revised_other_inventory="BM 13002A")
                detail = bm_catalogues.WALKER
            elif pair in bm_catalogues.OMISSIONS:
                page, bid = bm_catalogues.OMISSIONS[pair]
                n = int(pair[0])
                objection = dict(kind="remark_catalogue_omission", reference="CBT 1", authority="Figulla")
                detail = (f"CBT I p. {page-12} passes from BM {n-1} to {n+1}. M. Molina also notes the "
                          f"omission in BDTNS {bid}. The references do not establish a numbered "
                          f"entry for BM {n}.")
            else:
                continue
            if not any(r["status"] == "confirmed" and r["details"]["bdtns"] == bid
                       and any(objection.items() <= i.items() for i in r.get("issues", ()))
                       for r in data[pid, "bdtns_remarks"]):
                continue
            yield dict(source="reviewed", source_id=pid, status="asserted",
                       url=bm_catalogues.SCANS[1][0] + f"#page={page}",
                       basis="CBT I numbered entries compared with BM registrations and BDTNS remarks",
                       details=dict(scope="cross_check", bdtns=bid, bm_rdf=pair[2],
                                    qualifications=dict(works=["bm:bibliography:8328", "bdtns:B000365",
                                                               "ebl:figulla1961catalogue"])),
                       issues=[dict(kind="reviewed_association", detail=detail)])


def associations(directory):
    data = observations(directory, {*AGGT, "P110780", "P204667", "P524996", "P315592",
                                    "P129937", "P413868", "P412680", "P412681"},
                        ("girsu", "cdli", "history", "bdtns", "bm", "bm_components", "british",
                         "specialist_aggt", "ebl", "ebl_supplement", "bdtns_remarks"))
    yield from aggt_associations(data)
    yield from combined_marks(data)
    yield from figulla(data)


def columbia(data):
    """The BDTNS accession fields exchange the two CDLI and ePSD2 numbers."""
    pair = (("P123058", "CULC 066", "01.066", "01.65", "001420"),
            ("P123085", "CULC 065", "01.065", "01.66", "001393"))
    for pid, mark, accession, other, key in pair:
        if not (matches(data, pid, "cdli", mark, accession=accession, status="confirmed")
                and matches(data, pid, "oracc", mark, accession=accession)
                and matches(data, pid, "bdtns", mark, accession=other, scheme="bdtns", value=key)):
            return
    for (pid, mark, accession, other, key), (peer, *_) in zip(pair, reversed(pair)):
        detail = (f"BDTNS {key} gives {other} for {mark}. CDLI and ePSD2 give {accession}. "
                  f"The BDTNS accession numbers are interchanged across this pair.")
        yield pid, disputed_mark("bdtns", "accession_no", other, detail, peer)


def chicago(data):
    """Separate an ISAC registration from the catalogue designation of a fragment."""
    a, b, c = "P109949", "P109950", "P286094"
    uuid = "b56826d2-e323-407e-bca6-0d877441573e"
    other = "ec48adeb-b4fd-49c3-a42b-67e31dd420a7"
    if not (matches(data, a, "cdli", "OIM A31740a", status="confirmed")
            and matches(data, a, "american_isac", "A31740A", scheme="isac_uuid", value=uuid,
                        status="confirmed")):
        return
    if (matches(data, b, "cdli", "OIM A31741 + OIM A31742a + frags.")
            and any(part.get("object", {}).get("museum_no") == "A31741"
                    and part["status"] == "confirmed"
                    for row in data.get((b, "american_isac"), ())
                    for part in row.get("details", {}).get("components", ()))):
        detail = ("CDLI and ISAC give A31740A. The ISAC record for A31741 appears "
                  "among the components of P109950. The catalogue readings remain distinct.")
        for provider in ("bdtns", "bdtns_index", "oracc"):
            if matches(data, a, provider, "OIM A 31741", scheme="bdtns", value="000947"):
                yield a, disputed_mark(provider, "museum_no", "OIM A 31741", detail, b)
    if (matches(data, c, "cdli", "OIM A31740", scheme="oi", value=other)
            and matches(data, c, "american_isac", "A31740B", scheme="isac_uuid", value=other,
                        status="candidate")
            and matches(data, c, "ebl", "ISACM-A.31740.A", scheme="isac", value=uuid)):
        detail = ("eBL reports P286094 for ISACM-A.31740.A. ISAC confirms the associated "
                  "UUID for A31740A on P109949. The different CDLI UUID on P286094 "
                  "leads to A31740B and remains a candidate.")
        yield c, disputed_identifier("isac_uuid", uuid, detail, a)
        yield c, disputed_mark("ebl", "museum_no", "ISACM-A.31740.A", detail, a)
        yield c, disputed_identifier("ebl", "ISACM-A.31740.A", detail, a)


def leiden(data):
    pid, peer = "P368705", "P543413"
    if (matches(data, pid, "cdli", "LB 3511", status="confirmed")
            and matches(data, pid, "oracc", "LB 3511")
            and matches(data, pid, "bdtns", "LB 3511", scheme="bdtns", value="174413")
            and matches(data, pid, "ebl", "LB.2779", accession="LB.3511",
                        scheme="cdli", value=pid)
            and matches(data, peer, "cdli", "LB 2779", status="confirmed")):
        detail = ("CDLI, ePSD2 and BDTNS 174413 give LB 3511. The eBL fragment records "
                  "LB.2779 with accession LB.3511 and reports P368705. CDLI lists LB 2779 "
                  "at P543413.")
        # The public eBL output retains the fragment digest, not a second
        # copy of the descriptive prose. Bind the comparison to both texts.
        comments = (" ".join(r.get("details", {}).get("cdli_comments", "").split())
                    for r in data[peer, "cdli"] if r.get("object", {}).get("museum_no") == "LB 2779")
        fragment = "83dab9020f2fa5ee3dd58aa360b01225e73d8d81a22689335adac770cfcebbab"
        description = "ad4116a89e833180170e7b50a0e3936643448396f419716546c696309d232112"
        issue = disputed_mark("ebl", "museum_no", "LB.2779", detail, peer)
        if (any(r.get("details", {}).get("LB.2779", {}).get("fragment_sha256") == fragment
                for r in data[pid, "ebl"])
                and any(sha256(text.encode()).hexdigest() == description for text in comments)):
            issue["detail"] += (" The eBL description of the contents and damage matches the CDLI "
                                "comments on P543413 apart from spacing. Both give Šulgi 15. "
                                "The physical description and year are uncertain here.")
            issue.update(description_key="LB.2779", description_date=True)
        yield pid, issue


def british(data):
    a, b = "P316704", "P316705"
    if (matches(data, a, "bm", "15428", accession="1896,0410.154", status="confirmed")
            and matches(data, b, "bm", "15428,a", accession="1896,0410.154.a", status="confirmed")
            and matches(data, a, "ebl", "BM.15428", scheme="cdli", value=a)
            and matches(data, b, "ebl", "BM.15428.A", scheme="cdli", value=b)
            and matches(data, b, "bdtns", "BM 015428.A", scheme="bdtns", value="038938")
            and matches(data, b, "bdtns", "BM 015428", accession="1896,0410.154",
                        scheme="bdtns", value="038937")):
        detail = ("BDTNS 038937 gives the unsuffixed inventory and registration. The British "
                  "Museum and eBL distinguish P316704 at BM 15428 from P316705 at BM 15428a. "
                  "BDTNS 038938 gives the lettered form.")
        yield b, disputed_mark("bdtns", "museum_no", "BM 015428", detail, a)
        yield b, disputed_mark("bdtns", "accession_no", "1896,0410.154", detail, a)
        if matches(data, b, "bdtns_index", "BM 015428", scheme="bdtns", value="038937"):
            yield b, disputed_mark("bdtns_index", "museum_no", "BM 015428", detail, a)
        if (matches(data, a, "cdli", "BM 015428", scheme="bdtns", value="038937")
                and matches(data, b, "cdli", "BM 015428a", scheme="bdtns", value="038938")
                and any(row.get("details", {}).get("linked_p_ids") == [b]
                        and any(i["scheme"] == "bdtns" and i["value"] == "038937"
                                for i in row.get("identifiers", ()))
                        for row in data.get((b, "bdtns"), ()))):
            yield b, disputed_identifier("bdtns", "038937", detail +
                " BDTNS names P316705, whereas CDLI cites 038937 for P316704.", a)
    a, b = "P207832", "P207833"
    if (matches(data, a, "cdli", "BM 028057") and matches(data, b, "cdli", "BM 028057A")
            and matches(data, a, "ebl", "BM.28057", accession="1898,1010.64.A",
                        scheme="bm", value="W_1898-1010-64-a")
            and matches(data, b, "bm", "28057,a", accession="1898,1010.64.a", status="confirmed")
            and matches(data, b, "ebl_search", "BM.28057.A", accession="1898,1010.64.A")
            and any(i["kind"] == "bm_link_inventory_conflict" and i["value"] == "W_1898-1010-64-a"
                    for row in data.get((a, "bm"), ()) for i in row.get("issues", ()))):
        detail = ("The eBL fragment BM.28057 repeats the lettered registration of BM.28057.A. "
                  "The British Museum and eBL search attach that registration to P207833. "
                  "The BM link for P207832 is disputed.")
        yield a, disputed_mark("ebl", "accession_no", "1898,1010.64.A", detail, b)


def separate_registrations(data):
    """Two competing readings of a registration. Preserve the combined labels."""
    def other_object(pid, key, mark, accession):
        return any(i["kind"] == "bm_link_inventory_conflict" and any(
            (o["id"], o.get("museum_no"), o.get("accession_no")) == (key, mark, accession)
            for o in i.get("observed", ())) for row in data.get((pid, "bm"), ())
            for i in row.get("issues", ()))

    p = "P203410"
    if (matches(data, p, "bm", "21229,a", accession="1895,1111.4.a",
                scheme="bm_rdf", value="WCT60149", status="confirmed")
            and other_object(p, "WCT60148", "21229", "1895,1111.4")
            and matches(data, p, "british", "21229a", accession="1895,1111.4.a", status="confirmed")
            and matches(data, p, "ebl", "BM.21229.A", accession="1895,1111.4.A")
            and matches(data, p, "bdtns", "BM 021229+A", accession="1895,1111.4+a")):
        detail = ("The bare registration is for the separate tablet BM 21229 (WCT60148). "
                  "The case BM 21229,a (WCT60149) has registration 1895,1111.4.a, "
                  "also reported by CBT II and eBL. BDTNS 041876 gives the combined form.")
        for provider, mark in (("cdli", "BM 021229a"), ("history", "BM 021229a"), ("oracc", "BM 021229+A")):
            if matches(data, p, provider, mark, accession="1895-11-11, 0004"):
                yield p, disputed_mark(provider, "accession_no", "1895-11-11, 0004", detail)
    p = "P374249"
    if (matches(data, p, "bm", "94153", accession="1901,0610.332",
                scheme="bm_rdf", value="WCT117196", status="confirmed")
            and other_object(p, "WCT117208", "94153,a", "1901,0610.332.a")
            and matches(data, p, "bdtns", "BM 094153", accession="1901,0610.332", status="confirmed")
            and matches(data, p, "ebl", "BM.94153", accession="1901,0610.332.a",
                        scheme="bm", value="W_1901-0610-332")):
        detail = ("The eBL BM link and BDTNS 066856 give the registration of BM 94153 (WCT117196). "
                  "The lettered accession belongs to BM 94153,a (WCT117208).")
        borrowed = any(r.get("details", {}).get("BM.94153", {}).get("fragment_sha256") ==
                       "cbbca8007cf3a5c3222ce56a39976f1da1e4e11c974e605680e957e27c7ce047"
                       for r in data[p, "ebl"])
        if borrowed:
            detail += (" The eBL description of numerous fragments agrees with WCT117208. "
                       "Its application to the tablet on this record is uncertain.")
        for provider in ("ebl", "ebl_search"):
            if matches(data, p, provider, "BM.94153", accession="1901,0610.332.a"):
                issue = disputed_mark(provider, "accession_no", "1901,0610.332.a", detail)
                if borrowed:
                    issue["description_key"] = "BM.94153"
                yield p, issue


def competing_registration(data):
    pid = "P375009"
    if not (matches(data, pid, "cdli", "BM 094745", scheme="bdtns", value="067050")
            and matches(data, pid, "bm", "94745", accession="1901,1012.398", status="confirmed")
            and matches(data, pid, "bdtns", "BM 094745", accession="1901,1012.398",
                        scheme="bdtns", value="067050")
            and matches(data, pid, "bdtns", "BM 093745", accession="1901,0415.222",
                        scheme="bdtns", value="066562")
            and matches(data, pid, "ebl", "BM.93745", accession="1901,0415.222",
                        scheme="bdtns", value="066562")
            and any(row.get("details", {}).get("BM.93745", {}).get("bdtns_leads") == ["066562"]
                    and not any(i["scheme"] == "cdli" for i in row["identifiers"])
                    for row in data.get((pid, "ebl"), ()))):
        return
    detail = ("CDLI, BDTNS 067050 and the British Museum give BM 94745. BDTNS 066562 "
              "gives BM 93745 and registration 1901,0415.222. The supplementary eBL "
              "record BM.93745 follows 066562 and supplies no P number.")
    if (any(row.get("designation") == "Nisaba 18, 180" for row in data[pid, "cdli"])
            and all(any(pub.get("designation") == "Nisaba 18 180"
                        for row in data.get((pid, source), ())
                        if any(i["scheme"] == "bdtns" and i["value"] == "066562"
                               for i in row.get("identifiers", ()))
                        for pub in row.get("publications", ()))
                    for source in ("bdtns", "oracc"))):
        detail += " BDTNS 066562 and ePSD2 agree with the CDLI designation Nisaba 18 no. 180."
    for provider, value in (("bdtns", "BM 093745"), ("ebl", "BM.93745")):
        yield pid, disputed_mark(provider, "museum_no", value, detail)
        yield pid, disputed_mark(provider, "accession_no", "1901,0415.222", detail)
    if matches(data, pid, "bdtns_index", "BM 093745", scheme="bdtns", value="066562"):
        yield pid, disputed_mark("bdtns_index", "museum_no", "BM 093745", detail)
    yield pid, disputed_identifier("ebl", "BM.93745", detail)
    if matches(data, pid, "ebl", "BM.93745", scheme="bm", value="W_1901-0415-222"):
        yield pid, disputed_identifier("bm", "W_1901-0415-222", detail)


def yale_and_berlin(data):
    pid, peer = "P115793", "P115794"
    if (matches(data, pid, "cdli", "EAH 00166") and matches(data, pid, "oracc", "BC 002811 = EAH 166")
            and matches(data, pid, "bdtns", "EAH 162 = BC 002807 (?)", scheme="bdtns", value="022517")
            and matches(data, peer, "bdtns", "EAH 164 = BC 002809 (+) EAH 166 [EAH 163*] = BC 002811")
            and all(matches(data, p, "yale", "EAH 166", status="candidate") for p in (pid, peer))):
        detail = ("CDLI and ePSD2 give EAH 166. BDTNS 022517 suggests EAH 162 and "
                  "022518 lists EAH 166 under P115794. The Yale photograph review "
                  "leaves both readings open.")
        for provider in ("ebl", "ebl_search"):
            if matches(data, pid, provider, "EAH.162", scheme="ebl", value="EAH.162"):
                yield pid, disputed_mark(provider, "museum_no", "EAH.162", detail, peer)
                if provider == "ebl":
                    yield pid, disputed_identifier("ebl", "EAH.162", detail, peer)
    pid = "P135746"
    if (matches(data, pid, "cdli", "VAT 02486", status="confirmed")
            and matches(data, pid, "ebl", "VAT.2486", scheme="cdli", value=pid)
            and matches(data, pid, "bdtns", "VAT 02486", scheme="bdtns", value="168243")
            and matches(data, pid, "oracc", "VAT 02487bis", scheme="bdtns", value="000523")):
        detail = ("CDLI, eBL and BDTNS 168243 give VAT 2486. BDTNS 000523 and ePSD2 "
                  "give VAT 2487bis. The latter inventory remains a competing reading.")
        for provider in ("bdtns", "bdtns_index", "oracc"):
            if matches(data, pid, provider, "VAT 02487bis", scheme="bdtns", value="000523"):
                yield pid, disputed_mark(provider, "museum_no", "VAT 02487bis", detail)


def bm_number(value):
    """Only a single BM inventory number. Preserve every component suffix."""
    m = re.fullmatch(r"(?:BM[. ])?0*(\d+)(?:[,.]?([a-zA-Z]))?", value or "")
    if m:
        return m[1] + (m[2] or "").lower()


def bm_registration(value):
    """Exclude 'nn', incomplete dates, doubtful readings and joined registrations."""
    from .bm_catalogues import accession
    value = value.strip()
    value = (accession(value) or value).lower()
    if re.fullmatch(r"\d{4},\d{4}\.\d+(\.[a-z])?", value):
        return value


def registration_claims(row):
    if mark := row.get("object", {}).get("accession_no"):
        yield "accession_no", mark
    if row["source"] == "factgrid":
        for value in row.get("details", {}).get("aliases", ()):
            if isinstance(value, str) and value[:4].isdigit():
                yield "factgrid_alias", value


def registrations(folder):
    """Compare only like-numbered objects with one museum registration.

    An accession reported by both the museum and a second catalogue can
    qualify another reading. A conflict at a component suffix alone is not
    sufficient. Repetitions in historical CDLI and ePSD2 are not votes.
    """
    museum, owners = defaultdict(set), defaultdict(set)
    for row in read(folder / "bm.jsonl.gz"):
        obj = row.get("object", {})
        number = bm_number(obj.get("museum_no"))
        reg = bm_registration(obj.get("accession_no") or "")
        if row["status"] == "confirmed" and number and reg:
            pid = row["source_id"]
            museum[pid].add((number, reg))
            owners[reg].add(pid)
    single = {pid: next(iter(items)) for pid, items in museum.items() if len(items) == 1}
    agreement, others = defaultdict(set), defaultdict(set)
    for name in ("cdli", "history", "oracc", "bdtns", "ebl", "ebl_search", "factgrid"):
        for row in read(folder / (name + ".jsonl.gz")):
            pid = row["source_id"]
            if pid not in single or row["status"] not in ("confirmed", "asserted"):
                continue
            number, known = single[pid]
            obj = row.get("object", {})
            if bm_number(obj.get("museum_no")) != number:
                continue
            for field, raw in registration_claims(row):
                reg = bm_registration(raw)
                if reg == known:
                    agreement[pid].add(name)
                elif reg and reg.split(".")[:2] != known.split(".")[:2]:
                    others[pid, reg].add((row["source"], field, raw))
    for (pid, reg), observations in sorted(others.items()):
        if not agreement[pid] & {"bdtns", "ebl_search", "ebl"}:
            continue
        number, known = single[pid]
        peers = sorted(owners[reg] - {pid})
        sources = sorted({s for s, _, _ in observations})
        detail = (f"BM {number} is registered as {known} in the British Museum archive. "
                  f"The reading {reg} differs.")
        if peers:
            detail += " The museum gives that registration to " + ", ".join(peers) + "."
        for provider, field, raw in sorted(observations):
            yield pid, dict(disputed_mark(provider, field, raw, detail, *peers),
                            museum_registration=known, also_reported_by=sorted(agreement[pid]),
                            competing_sources=sources)


def reused_numbers(folder):
    """Compare complete old marks to numbered editions and Leiden inventories.

    An accession can be accurately recorded and still be ambiguous as a
    search term. Include verified headings outside the local population.
    """
    editions, inventories = defaultdict(set), defaultdict(set)

    def index(pid, designation, mark):
        if re.fullmatch(r"(?:Berens|Amherst) \d+", designation or ""):
            editions[normalize(designation)].add(pid)
        if re.fullmatch(r"LB \d+", mark or ""):
            inventories[normalize(mark)].add(pid)

    for row in read(folder / "cdli.jsonl.gz"):
        if row["status"] == "confirmed":
            index(row["source_id"], row.get("designation"), row.get("object", {}).get("museum_no"))
            # A different work can be primary, e.g. BCT 2, 106 = Amherst 109.
            for citation in row.get("publications", ()):
                if (citation.get("key") in ("cdli:8213", "cdli:13235")
                        and citation.get("status") in ("asserted", "confirmed")):
                    heading = f"{citation.get('designation')} {citation.get('reference')}"
                    index(row["source_id"], heading, None)
    outside = folder / "cdli_targets.json"
    if outside.is_file():
        for pid, row in json.loads(outside.read_bytes())["targets"].items():
            if row.get("record_check", {}).get("status", 200) != 200:
                continue
            labels = row.get("identifiers", {})
            if labels.get("cdli") == pid:
                index(pid, labels.get("designation"), labels.get("museum/1"))

    def marks():
        for row in read(folder / "history.jsonl.gz"):
            for item in row.get("identifiers", ()):
                if (item["scheme"] == "historical_inventory" and item["status"] == "asserted"
                        and re.fullmatch(r"Amherst \d+", item["value"])):
                    yield row, item["value"], "historical inventory"
        for row in read(folder / "ebl.jsonl.gz"):
            value = row.get("object", {}).get("accession_no")
            if row["status"] == "confirmed" and re.fullmatch(r"(?:Berens|LB)\.\d+", value or ""):
                yield row, value, "eBL accession"

    for row, value, role in marks():
        pid = row["source_id"]
        if value.startswith("LB."):
            labels, kind = inventories, "museum number"
        else:
            labels, kind = editions, "publication number"
        others = sorted(labels.get(normalize(value), set()) - {pid})
        if others:
            detail = (f"{value} is the {role} here. CDLI also uses the number as a "
                      f"{kind} for {', '.join(others)}. The shared number alone cannot identify the object.")
            yield pid, dict(kind="reused_number", provider=row["source"], value=value, role=role,
                            other_role=kind, other_records=others, detail=detail)
        # A separate, explicit warning in the full fragment. Do not decide
        # which of the two marks the cataloguer meant to correct.
        if (value == "LB.2383" and row.get("object", {}).get("museum_no") == "LB.467"
                and row.get("details", {}).get("LB.467", {}).get("fragment_sha256") ==
                "72ecd800dc74208207652fe035c3d929f0e59889ff5f9d77b41dfba8a436bad9"):
            yield pid, disputed_mark("ebl", "accession_no", value,
                "The description of LB.467 warns of a mistaken number assignment. Its direction is "
                "unclear. Treat the link to the accession LB.2383 as provisional.", *others)


def review(data, additional=()):
    issues = defaultdict(list)
    for check in (columbia, chicago, leiden, british, separate_registrations,
                  competing_registration, yale_and_berlin):
        for pid, issue in check(data):
            issues[pid].append(issue)
    for pid, issue in additional:
        issues[pid].append(issue)
    for pid in sorted(issues):
        yield dict(source="inventory_review", source_id=pid, status="asserted", scope="cross_check",
                   basis="Comparison of specific inventory marks, accessions and external identifiers",
                   issues=sorted(issues[pid], key=encode))


def build(folder):
    return review(observations(folder), chain(registrations(folder), reused_numbers(folder)))


if __name__ == "__main__":
    folder = ROOT / "evidence"
    print(write(folder / "inventory_review.jsonl.gz", build(folder)), "inventory comparisons")
