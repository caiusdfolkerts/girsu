"""Reviewed page references in CDLI artifact comments, outside the publication list."""
from __future__ import annotations

import re


def comment_references(row):
    """Keep the original CDLI evidence and index each reviewed passage once."""
    note = row.get("details", {}).get("cdli_comments")
    if not note or row["source"] != "cdli" or row["status"] != "confirmed":
        return
    pid = row["source_id"]
    mark = row.get("object", {}).get("museum_no")
    native = row.get("publications", ())
    fields = {}
    if (pid, mark) == ("P110611", "Ist L 00742"):
        # Englund identifies the very lines cited. His further "s." pointer
        # to ASJ 19 n. 22 need not mean that paper also cites this tablet.
        excerpt = "Maekawa ASJ 14, 221"
        if not note.startswith(f"20120211 englund: obv. 1 7-10 cited {excerpt} "):
            return
        key, label, page = "cdli:10070", "ASJ 14, p.173-243", 221
        fields.update(lines_discussed="obv. 1 7-10", annotation="Englund, 2012-02-11",
                      locator_basis="Maekawa, ASJ 14 (1992), pp. 173–243")
    elif (pid, mark) == ("P102266", "BM 020091 + BM 020433"):
        excerpt = "Maekawa, ASJ 11, 115"
        key, label, page = "cdli:9969", "ASJ 11, p.113-144", 115
        if note not in (excerpt, excerpt * 2) or not any(
                p.get("key") == key and p.get("reference") == "p. 134 62" for p in native):
            return
        fields.update(locator_basis="Maekawa, ASJ 11 (1989), pp. 113–144. "
                      "The separate edition of this text is no. 62 on p. 134.")
    elif (pid, mark) == ("P205236", "BM 015892"):
        excerpt = "CatBM 2, p. 339"
        if note != ("20150501 firth: Altavilla's reading excludes ARAD2-zu, "
                    "although it is included in " + excerpt):
            return
        key, label, page = "cdli:1660995", "CBT 2", 339
        # The printed index is separate from the numbered inventory on p. 20.
        fields.update(role="index_entry", section="Ur III and OB seal inscriptions", pdf_page=355,
                      url="https://etana.org/sites/default/files/coretexts/20240.pdf#page=355",
                      locator_basis="BM 15892 appears under Šu-Sin and Ba-ba-ti in the seal index.")
    elif (pid, mark) == ("P207853", "BM 029916 + BM 029916A + BM 029962"):
        excerpt = "CatBM 3 p. 238"
        if note not in (excerpt, excerpt * 2):
            return
        key, label, page = "cdli:1660857", "CBT 3", 238
        fields.update(reference_scope="CDLI record, individual fragment unspecified")
    elif (pid, mark) == ("P381162", "BM 085102"):
        excerpt = "CatBM 3 (p. 245)"
        if not note.startswith(f"firth20150711: Altavilla & {excerpt} give "):
            return
        key, label, page = "cdli:1660857", "CBT 3", 245
    else:
        return
    if any(p.get("key") == key and re.match(rf"(?:p\.\s*)?0*{page}\b", p.get("reference") or "")
           for p in native):
        return
    yield dict(type="reported_reference", status="asserted", key=key, designation=label,
               reference=f"p. {page}", locator_source=excerpt, source_field="details.cdli_comments",
               source_url=row["url"], **fields)
