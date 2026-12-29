"""Passages checked in the original edition after discovery through AfO.

The separate evidence is anchored to CDLI citation links. No AfO typo or
subsequent change to the register can silently change the tablet selected.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from .civil import CHICAGO, SCANS, ETANA
from ..common import compact

AS20, OFFSET, VERSION, DIGEST = SCANS["I.5"]
CHICAGO_SCAN = CHICAGO + AS20 + "?VersionId=" + VERSION
JS17 = "https://www.ancientportsantiques.com/wp-content/uploads/Documents/PLACES/IndOc-Gulf/Lagash-Vermaak2008.pdf"
SOURCE = Path(__file__).with_suffix(".tsv")


def passages(cdli, articles, table=SOURCE):
    with table.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    wanted = {r["P"] for r in rows}
    publications = {r["source_id"]:r.get("publications", ()) for r in cdli if r["source_id"] in wanted}
    works = {a["abbreviation"]:a for a in articles}
    result = defaultdict(list)
    for i, row in enumerate(rows, 2):
        pid = row["P"]
        if pid not in publications:
            continue
        anchor = (row["key"], row["reference"], int(row["link_id"]))
        matches = [(p.get("key"), p.get("reference"), p.get("link_id")) for p in publications[pid]]
        if matches.count(anchor) != 1:
            raise ValueError(f"{table.name}:{i} requires a new CDLI comparison at {pid}")
        article = works[row["article"]]
        page = int(row["page"])
        first, last = map(int, article["pages"].split("-"))
        if not first <= page <= last:
            raise ValueError(f"Page {page} outside {row['article']}")
        result[pid, row["article"]].append((i, row, article))

    for (pid, heading), items in sorted(result.items()):
        pubs, resources, observations, issues = [], [], [], []
        for i, r, work in items:
            page = int(r["page"])
            if heading == "Vermaak, JSem 17":
                if ("cdli:62024", "8024", 276480421) not in {
                        (p.get("key"), p.get("reference"), p.get("link_id")) for p in publications[pid]}:
                    raise ValueError(f"Check second edition at {pid}")
                pdf, scan_page = JS17, page - 452
                credit, rights = "P. S. Vermaak, Journal for Semitics 17/2 (2008)", "Link only. See the journal."
            elif heading in ("Jones, AS 20", "Diakonoff, AS 20"):
                pdf, scan_page = CHICAGO_SCAN, page + OFFSET
                credit = work["authors"][0] + ", Assyriological Studies 20 (1976), University of Chicago"
                rights = "© 1975 University of Chicago. Link only."
            else:
                raise ValueError(f"Missing scan description for {heading}")
            url = f"{pdf}#page={scan_page}"
            status = r["status"]
            pubs.append(compact(dict(key=work["key"], type=r["kind"], status=status, url=url,
                                     designation=heading, reference=r["locator"], page=page, pdf_page=scan_page,
                                     cited_as=r["as_cited"], lines_discussed=r["passage"], note=r["note"])))
            obs = compact(dict(index_line=i, printed=r["as_cited"], work=r["key"],
                               cdli_reference=r["reference"], link_id=int(r["link_id"]), note=r["note"],
                               printed_page=page, pdf_page=scan_page, status=status))
            if r["as_cited"].startswith("CT VII pl. ") and r["as_cited"][-1] in "ab":
                plate = int(r["as_cited"].split()[-1][:-1])
                obs["plate_url"] = ETANA + "#page=" + str(plate+4)
                if plate == 31:
                    issues.append(dict(kind="publication_plate_difference", detail=r["note"],
                                       url=url, plate_url=obs["plate_url"]))
            observations.append(obs)
            kinds = ["edition_scan"] if r["kind"] == "edition" else ["publication_page"]
            if r["kind"] == "edition":
                kinds.append("transliteration")
                if heading == "Diakonoff, AS 20":
                    kinds.append("translation")
            for kind in kinds:
                resources.append(compact(dict(kind=kind, status=status, url=url, work=work["key"],
                    reference=heading + ", " + r["locator"], printed_page=page, coverage=r["passage"],
                    credit=credit, rights=rights, verification="inspected printed page")))
        yield compact(dict(source="afo_passages", source_id=pid, status=items[0][1]["status"],
                           basis="Printed publication locator and checked CDLI citation link",
                           url=pubs[0]["url"], publications=pubs, resources=resources, issues=issues,
                           details=compact(dict(observations=observations, accessed="2026-12-28",
                                                sha256=DIGEST if pdf == CHICAGO_SCAN else None))))
