"""Recheck specific discrepant citations against their original witnesses."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import re

from ..common import compact, read, status_of


def locate(rows, anchor):
    """Match exact native fields. A changed or split source needs a new review."""
    matches = []
    for row in rows:
        for pub in row.get("publications", ()):
            if not all(pub.get(k) == v for k, v in anchor["citation"].items()):
                continue
            if status_of(row, pub) != anchor["status"]:
                continue
            issue = anchor.get("issue")
            if issue and issue not in [i["kind"] for i in row.get("issues", ())]:
                continue
            matches.append((row, pub))
    return matches[0] if len(matches) == 1 else None


def comparisons(directory, path=Path(__file__).with_name("publication_reviews.jsonl")):
    """Do not correct a tablet, or let a disputed page qualify a whole volume."""
    cases = list(read(path))
    wanted = defaultdict(set)
    for case in cases:
        for anchor in (case["claim"], case["witness"]):
            wanted[anchor["dataset"]].add(anchor.get("source_id", case["source_id"]))
        if scan := case.get("scan"):
            wanted["literature_pages"].add(scan["source_id"])
        if texts := case.get("numbered_sha256"):
            wanted["girsu"].update(texts)
    by_id = defaultdict(list)
    for dataset, pids in sorted(wanted.items()):
        for row in read(directory / (dataset + ".jsonl.gz")):
            if row["source_id"] in pids:
                by_id[dataset, row["source_id"]].append(row)
    for case in cases:
        pid = case["source_id"]
        a, b = case["claim"], case["witness"]
        subject = locate(by_id[a["dataset"], pid], a)
        evidence = locate(by_id[b["dataset"], b.get("source_id", pid)], b)
        if not by_id[a["dataset"], pid] and not by_id[b["dataset"], pid]:
            continue
        claim = a["citation"]
        details = dict(scope="cross_check", claim=a, witness=b)
        # A comparison of contents also depends on the inscription
        # readings and, where given, the specific printed caption.
        checked = True
        if texts := case.get("numbered_sha256"):
            details["numbered_sha256"] = texts
            checked = all([row.get("details", {}).get("atf", {}).get("numbered_sha256")
                           for row in by_id["girsu", p]] == [digest] for p, digest in texts.items())
        if scan := case.get("scan"):
            details["scan"] = scan
            found = [row for row in by_id["literature_pages", scan["source_id"]]
                     if all(row.get(k) == v for k, v in scan.items())]
            checked = checked and len(found) == 1
        ref = claim.get("reference")
        issue = dict(key=claim["key"], reference=ref or claim["designation"])
        pubs = []
        if subject and evidence and checked:
            headings = set(case.get("headings", ()))
            # The concatenated form also occurs as an alias in other catalogues.
            headings.add(f"{claim['designation']} {ref or ''}".strip())
            references = list(case.get("references", ()))
            if ref:
                references.insert(0, [claim["key"], ref])
            details["qualifications"] = dict(headings=sorted(headings), references=references)
            issue.update(kind="reviewed_locator", detail=case["detail"])
            if b["dataset"] == "american_haverford" and scan and texts:
                # The register and plate caption agree on this item.
                # Do not raise the status of the source's object data.
                pubs.append(dict(b["citation"], type="register_entry", url=evidence[1]["url"],
                                 status="asserted", locator_source=scan["url"]))
        else:
            issue.update(kind="review_evidence_changed",
                         detail="Recheck the citation and its witness before qualifying this locator.")
        url = evidence and (case.get("scan_url") or evidence[1].get("url") or evidence[0].get("url"))
        yield compact(dict(source="reviewed", source_id=pid, url=url, status="asserted",
                           basis="Comparison of the cited work and item locator",
                           details=details, issues=[issue], publications=pubs))


def rosen(directory):
    """Compare YRBC before publication with the numbers cited for Nisaba 34.

    Never apply an offset. Compare explicit references to the same P,
    including CDLI's current YRBC locator and the 2022 catalogue row.
    """
    old = {}
    current = set()
    printed = defaultdict(lambda: defaultdict(set))
    for name in ("history", "cdli", "bdtns", "ebl"):
        path = directory / (name + ".jsonl.gz")
        if not path.exists():
            continue
        for row in read(path):
            pid = row["source_id"]
            for pub in row.get("publications", ()):
                if status_of(row, pub) not in ("confirmed", "asserted"):
                    continue
                key, ref = pub.get("key"), pub.get("reference") or ""
                if name == "history" and pub.get("series") == "YRBC" and ref.isdecimal():
                    old[pid, int(ref)] = row["details"]["csv_record"]
                if name == "cdli" and key == "cdli:220475" and pub.get("designation") == "YRBC" and ref.isdecimal():
                    current.add((pid, int(ref)))
                if (name, key) in (("bdtns","bdtns:B006886"), ("ebl","ebl:Nisaba_34")):
                    if pub.get("type") == "edition" and (m := re.fullmatch(r"(?:no\. )?(\d+)", ref)):
                        printed[pid][int(m[1])].add(name)
    for pid, number in sorted(current.intersection(old)):
        if not printed[pid] or set(printed[pid]) == {number}:
            continue
        readings = [{"number": n, "reported_by": sorted(providers)}
                    for n, providers in sorted(printed[pid].items())]
        alternatives = ", ".join(str(x["number"]) + " (" + ", ".join(x["reported_by"]) + ")" for x in readings)
        yield dict(source="reviewed", source_id=pid, status="asserted",
                   url="https://crievoa.unime.it/sites/cnt12/files/2024-01/Nisaba%2034.pdf#page=4",
                   basis="The same YRBC reference occurs before and after the 2023 publication.",
                   details=dict(scope="cross_check", yrbc=number, csv_record=old[pid, number],
                                nisaba_34=readings, print_check="concordance not in preview",
                                qualifications=dict(headings=[f"Nisaba 34, {number}"])),
                   issues=[dict(kind="prepublication_number", key="cdli:220475", value=number,
                                detail=f"YRBC {number} occurs in the 2022 CDLI catalogue. "
                                       f"Nisaba 34 is cited as {alternatives}. "
                                       "The published concordance on pp. 83–108 remains to be checked.")])


def pinches(directory):
    """Single-tablet article, visually checked against the May 1899 number."""
    pid, bid, work = "P114494", "021060", "bdtns:B000021"
    for row in read(directory / "bdtns.jsonl.gz"):
        if (row["source_id"] == pid and row["status"] == "confirmed"
                and any(i["scheme"] == "bdtns" and i["value"] == bid for i in row["identifiers"])
                and {("bdtns:B000522", "274"), (work, "p. 164")} <= {
                    (p.get("key"), p.get("reference")) for p in row.get("publications", ())}):
            break
    else:
        return
    pdf = "https://archive.org/download/proceedings10englgoog/proceedings10englgoog.pdf"
    credit = "Theophilus G. Pinches, PSBA 21 (1899). Google scan via Internet Archive."
    rights = "Historical edition. See https://archive.org/details/proceedings10englgoog for scan terms."
    pubs, media = [], []

    def passage(leaf, role, ref, **facts):
        url = pdf + "#page=" + str(leaf)
        pubs.append(dict(key=work, type=role, reference=ref, designation="PSBA 21",
                         url=url, pdf_page=leaf, **facts))
        return dict(work=work, url=url, reference=ref, credit=credit, rights=rights)

    for page, leaf, lines in ((164, 208, "1–15"), (165, 209, "16–24")):
        loc = passage(leaf, "edition", f"p. {page}, ll. {lines}", page=page, lines_discussed=lines)
        media.extend([dict(loc, kind="transcription", printed_page=page, coverage="lines " + lines),
                      dict(loc, kind="translation", language="English", printed_page=page,
                           coverage="lines " + lines)])
    discussion = passage(209, "discussion", "pp. 165–167", page=165, end_page=167)
    media.append(dict(discussion, kind="publication_page", url=pdf + "#page=210",
                      reference="p. 166"))
    media.append(dict(passage(211, "hand_copy", "May 1899, pl. II", plate="II"),
                      kind="hand_copy", faces=["edge", "obverse", "edge", "reverse"], plate="II"))
    media.append(dict(passage(213, "correction", "p. 167, l. 1", page=167, line=1,
                              note="Pinches questions his drawing of the penultimate sign and supplies a correction."),
                      kind="publication_page"))
    yield dict(source="edition_pinches", source_id=pid, url=pubs[0]["url"], status="confirmed",
               basis="BDTNS 021060 gives MVN 5, 274 and PSBA 21, p. 164. The article and plate identify the Mockler-Ferryman tablet.",
               publications=pubs, resources=media, object=dict(
                   collection="Major Mockler-Ferryman (1899)", artifact_type="tablet",
                   preservation="Part of the reverse flaked away, damaging the last four lines.",
                   dimensions="Approximate height 3 and a partly legible fraction of an inch, width 1 7/8 in",
                   dimensions_status="candidate",
                   artifact_comments="Pinches counts 15 lines on the obverse and nine on the reverse."),
               details=dict(bdtns=bid, date="1899-05-02", accessed="2026-12-28",
                            scan_sha256="59b1179027306c0b067007fc910a8f43c999cf28b42f3c1762fd338dcc77310d"),
               issues=[dict(kind="indistinct_measurement", detail="The height fraction in the scan is indistinct. No metric conversion supplied.")])


def suter(directory):
    """Table 2 of Suter 2008. S numbers here are local to the article."""
    from ..publications import citation_key
    pdf = "https://urkesh.org/attach/Suter2008a.pdf"
    key = citation_key("Suter, Claudia E., Kaskal, rivista di storia, ambiente e culture del vicino "
                       "oriente antico, 5, Padoue, S.A.R.G.O.N., 2008")
    # Match the inventory, including the envelope suffix, and the reference
    # to the earlier seal publication. Each row concerns a different object.
    cases = {
        "P511465": ("AO 15439", "AO 15439", "cdli:1663095", "129", 53, 33, (12,)),
        "P202260": ("BM 020180", "BM 20180", "cdli:1645075", "157 08 (seal)", 65, 34, (15, 16, 19)),
        "P202238": ("BM 018207", "BM 18207A", "cdli:1645075", "155 4", 76, 35, (16, 19)),
    }
    museum = {r["source_id"]:r for name in ("louvre", "bm") for r in read(directory / f"{name}.jsonl.gz")
              if r["source_id"] in cases and r["status"] == "confirmed"}
    for record in read(directory / "cdli.jsonl.gz"):
        pid = record["source_id"]
        if pid not in cases or record["status"] != "confirmed" or pid not in museum:
            continue
        native, printed, prior, ref, number, page, discussions = cases[pid]
        mark = museum[pid].get("object", {}).get("museum_no")
        if (native != record["object"].get("museum_no") or
                (prior, ref) not in {(p.get("key"), p.get("reference")) for p in record.get("publications", ())}
                or {"AO 15439": "AO 15439", "20180": "BM 20180", "18207,a": "BM 18207A"}.get(mark) != printed):
            continue
        if number == 53 and not any(citation_key(p.get("citation", "")) == key
                                    and p.get("reference") == "p. 33, n° 53"
                                    for p in museum[pid].get("publications", ())):
            continue
        work = dict(key=key, title="Who Are the Women in Mesopotamian Art from ca. 2334-1763 BCE?",
                    authors=["Suter, Claudia E."], year="2008", journal="KASKAL", volume="5", pages="1-55",
                    work_url=pdf, designation="Suter 2008", abbreviation="Suter 2008")
        pubs, media, issues = [], [], []

        def passage(leaf, kind, loc, **extra):
            url = f"{pdf}#page={leaf}"
            pubs.append(dict(work, type=kind, page=leaf, pdf_page=leaf, url=url, reference=loc, **extra))
            if kind != "illustration":
                media.append(dict(kind="publication_page", work=key, url=url, reference=loc,
                                  credit="Claudia E. Suter, KASKAL 5 (2008), via Urkesh.org"))

        table = f"p. {page}, table 2, S {number}"
        passage(page, "catalogue", table, table_number=2, registration_as_cited=printed,
                component={53:"seal", 65:"tablet sealing", 76:"envelope sealing"}[number])
        for p in discussions:
            passage(p, "discussion", f"p. {p}, S {number}")
        if number == 76:
            passage(53, "illustration", "p. 53, fig. 20", figure=20, component="envelope sealing")
            media.append(dict(kind="drawing", work=key, reference="p. 53, fig. 20", scope="envelope sealing",
                              url=pubs[-1]["url"], credit="Claudia E. Suter, KASKAL 5 (2008), after Fischer 1997, no. 4"))
            issues.append(dict(kind="figure_cross_reference", key=key, url=pubs[0]["url"],
                               detail="Table 2 prints fig. 2 for S 76. The caption of fig. 20 on p. 53 identifies S 76. "
                                      "Fig. 2 on p. 48 depicts a statuette."))
            authority = "https://vergil.uni-tuebingen.de/keibi/Record/KEI00002479"
            pubs.append(dict(key="ocb:KEI00002479", type="reported_reference", status="asserted",
                             authors=["Suter, Claudia E."], year="2007", designation="Suter 2007",
                             title="Between Human and Divine: High Priestesses in Images from the Akkad to the Isin-Larsa Period",
                             book_title="Ancient Near Eastern Art in Context", pages="317-361", work_url=authority,
                             reference="pp. 328, 339, fig. 6", reported_by=key, reported_at=table,
                             url=pubs[0]["url"], authority_urls=[authority], citation_url=pubs[0]["url"]))
        yield compact(dict(source="edition_suter", source_id=pid, url=pubs[0]["url"], status="confirmed",
                           basis=f"{printed} and {prior} {ref} agree with Suter 2008, table 2, S {number}.",
                           details=dict(accessed="2026-12-28", printed_inventory=printed,
                                        scan_sha256="03174d99f9a0defd89d3f41995f09ee066cee5a2ec8d5a7e36bf2d5cf958bf7f"),
                           publications=pubs, resources=media, issues=issues))
