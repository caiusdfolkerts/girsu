"""Printed Catalogue of the Babylonian Tablets in the British Museum (CBT).

Retain object numbers, edition facts, physical classifications and page
locators only. Page matches use the numbered entries, never the indices.
"""
import collections
import gzip
import hashlib
import re
import subprocess
import time

import requests

TITLE = "Catalogue of the Babylonian Tablets in the British Museum"
PDF = "https://etana.org/sites/default/files/coretexts/"
SCANS = {
    1: (PDF + "20268.pdf", "0a2665ee70a16d91460b5e05a7f11d6760ce67361f40dd5723e31307178b97c5"),
    2: (PDF + "20240.pdf", "34b15121d3d6dd2a7c03c85ede849ef1f057c3569392ab77123f0f866d9c2a8e"),
}
EDITION = {
    1: ("1961", "H. H. Figulla", "8328"),
    2: ("1996", "M. Sigrist, H. H. Figulla and C. B. F. Walker", "1067"),
    3: ("2006", "M. Sigrist, R. Zadok and C. B. F. Walker", "8330"),
}
THIRD = ("https://www.scriptbooks.co.uk/product/56863/"
         "catalogue-of-the-babylonian-tablets-in-the-british-museum")
DATE = re.compile(r"[.]?(9\d)-+(\d{1,2})-+[. ]*(\d{1,2})")
FIRST = re.compile(r"^\s{0,3}(1[2-5]\d{3}[aAbB]?)\.(?:\s|$)")
SECOND = re.compile(r"^\s*(\d{1,4}[A-Za-z]?)\s+([12]\d{4}[abAB]?)(?:\s|$)")


def pages(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for volume, (url, digest) in SCANS.items():
        path = cache / f"cbt{volume}.txt.gz"
        if not path.exists():
            response = requests.get(url, timeout=150)
            response.raise_for_status()
            if hashlib.sha256(response.content).hexdigest() != digest:
                raise ValueError(f"Unexpected CBT {volume} scan")
            data = subprocess.check_output(
                ["pdftotext", "-layout", "-", "-"], input=response.content)
            path.write_bytes(gzip.compress(data, mtime=0))
            time.sleep(11)
        with gzip.open(path, "rt", encoding="utf-8") as f:
            yield volume, f.read().split("\f")


def accession(value):
    """Single exact registration with a full date, sequence and optional suffix."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2}), 0*(\d+)([a-zA-Z]?)", value)
    if m:
        y, month, day, seq, suffix = m.groups()
        return f"{y},{month}{day}.{seq}" + (f".{suffix}" if suffix else "")


def entries(volume, page, text):
    day = None
    if volume == 1 and 13 <= page <= 284:
        for line in text.splitlines():
            if (m := FIRST.match(line)) and 12230 <= int(m[1][:5]) <= 15230:
                unopened = bool(re.search(r"Complete case,? with tablet, unopened", line, re.I))
                yield m[1].lower(), (volume, page, None, unopened)
    if volume == 2 and 17 <= page <= 287:
        for line in text.splitlines():
            if m := DATE.fullmatch(line.strip()):
                day = "18%s,%02d%02d" % (m[1], int(m[2]), int(m[3]))
                continue
            if (m := SECOND.match(line)) and 15231 <= int(m[2][:5]) <= 23618 and day:
                reg = day + "." + re.sub(r"([a-zA-Z])$", r".\1", m[1])
                yield m[2].lower(), (volume, page, reg, False)


def index(cache):
    result = collections.defaultdict(set)
    for volume, scan in pages(cache):
        for i, page in enumerate(scan, 1):
            for number, item in entries(volume, i, page):
                result[number].add(item)
    return result


# Both objects bore the number printed by Figulla. In the 2014 graph
# its unsuffixed inventory and registration identify SNAT 177 instead.
# See Molina's reports of Walker's correction, BDTNS 033668 and 173109.
REUSED = ("13002", "1896,0328.93", "WCT173854")
CORRECTED = ("13002,a", "1896,0328.93.a", "WCT174176")
WALKER = ("CBT I p. 70 prints 13002 [96-3-28, 93]. The barley receipt in an unopened "
          "case agrees with WCT174176, BM 13002A, reassigned by C. B. F. Walker in "
          "February 2009 (M. Molina, BDTNS 033668 and 173109). BM 13002, WCT173854, "
          "is the sheep receipt SNAT 177.")
OMISSIONS = {
    ("12260", "1894,1019.31", "WCT174897"): (15, "171520"),
    ("13506", "1896,0328.597", "WCT175343"): (130, "171521"),
}


def museum_pair(record):
    obj = record.get("object", {})
    key = next((i["value"] for i in record.get("identifiers", ()) if i["scheme"] == "bm_rdf"), None)
    return obj.get("museum_no"), obj.get("accession_no"), key


def heading(number, record):
    """The sole corrected heading requires both museum identifiers and the RDF subject."""
    if number == "13002":
        return None
    if (number == "13002a" and record and record.get("source_id") == "P413868"
            and museum_pair(record) == CORRECTED):
        return "13002"
    return number


def locate(book, number, reg, record=None):
    # Volume I is organised by inventory. Volume II also prints the sequence
    # and batch. Require both in volume II, even when OCR misses a heading.
    printed = heading(number, record)
    if not printed:
        return
    matches = [item for item in book.get(printed, ())
               if item[0] == 1 or item[2] == reg]
    if printed != number and (reg != CORRECTED[1] or matches != [(1, 82, None, True)]):
        return
    return matches[0] if len(matches) == 1 else None


def add_edition(rec, found=None):
    """Resolve the three short BM labels and add independent entry pages."""
    pubs = rec.get("publications", [])
    pair = museum_pair(rec)
    for pub in pubs:
        if pub.get("key") == "bm:bibliography:8328":
            if pair == REUSED:
                pub.update(status="candidate", basis=WALKER)
            elif pair in OMISSIONS:
                page, bid = OMISSIONS[pair]
                pub.update(status="candidate", basis=f"Number skipped in CBT I on p. {page-12}. "
                           f"See M. Molina, BDTNS {bid}.")
        if pub.get("key") == "bm:bibliography:8330" and pub["designation"] == "Sigrist M et al 2006a":
            year, authors, _ = EDITION[3]
            pub.update(title=TITLE, year=year, authors=authors, volume="3",
                       isbn="9780714111605", edition_url=THIRD)
    if not found or pair == REUSED or pair in OMISSIONS:
        return
    if pair == CORRECTED and (rec.get("source_id") != "P413868" or found != (1, 82, None, True)):
        raise ValueError("Recheck the corrected CBT I heading on BM 13002A")
    volume, page, reg, unopened = found
    year, authors, bib = EDITION[volume]
    printed = page - (12 if volume == 1 else 16)
    url = SCANS[volume][0] + "#page=" + str(page)
    number = "13002" if pair == CORRECTED else rec["object"]["museum_no"]
    key = "bm:bibliography:" + bib
    pub = next((p for p in pubs if p.get("key") == key), None)
    if pub is None:
        pub = {"key":key, "designation":f"CBT {volume}", "type":"catalogue"}
        rec.setdefault("publications", []).append(pub)
    elif pub.get("url"):
        pub["bibliography_uri"] = pub["url"]
    pub.update(title=TITLE, year=year, authors=authors, volume=str(volume),
               reference=f"p. {printed}, BM {number}", pdf_page=page, url=url,
               basis="numbered heading" if volume == 1 else "inventory and registration in entry")
    if pair == CORRECTED:
        pub.update(basis=WALKER, printed_registration="96-3-28, 93", corrected_inventory="BM 13002A")
    elif pair in {("12360", "1894,1224.73", "WCT72310"), ("13553", "1896,0328.644", "WCT173504")}:
        pub["basis"] = ("Numbered heading, dimensions and subject agree with the museum object. "
                        "The printed registration year differs.")
    if unopened:
        rec["details"]["cbt1_unopened_case_with_tablet"] = True


def printed_only(rec, row, book):
    """Recover a missing RDF object only from two exact CDLI identifiers."""
    number, raw = row[2], row[5]
    if len(number) != 1 or "?" in row[1] or not (reg := accession(raw)):
        return
    found = locate(book, number[0], reg)
    if not found or found[0] != 2:
        return
    rec.update(status="confirmed", basis="CBT 2 entry matches CDLI inventory and accession",
               url=SCANS[2][0] + "#page=" + str(found[1]),
               object={"museum_no":number[0],"accession_no":reg,"collection":"British Museum"})
    rec["details"].update(edition="CBT 2 (1996)",cdli_accession_no=raw,credit="Source: British Museum")
    rec["issues"] = [{"kind":"bm_rdf_missing","detail":"CBT 2 match without a 2014 RDF record."}]
    add_edition(rec, found)
