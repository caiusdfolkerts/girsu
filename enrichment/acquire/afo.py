"""Find discussions of particular texts and passages in the Vienna AfO-Register.

A citation may be a comment on a passage rather than an edition. Keep its
wording and the register's own volume and page. No page-number-only matches.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import quote, urlencode

from ..common import ROOT, compact, encode, read, write
from ..publications import citation_key
from .afo_passages import passages
from .ebl_index import Reader
from .ebl import LANDING, ROOT as SITE

# Collect literal text numbers only for series taking a textual enumeration.
# Do not convert a plate or an article's starting page into a text number.
SERIES = set("""TCTI ITT PPAC MVN SAT Nisaba BPOA SVS CUSAS CTPSM NG TCS CM
    TLB Hermitage SANTAG BCT YOS AUCT TIM PDT TCL VS BE FAOS WAS AAICAB
    HSS STH OIP YNER QNAR WAW""".split())
BOOKS = set("""DAS TUT HLC SNAT OTR RTC UDT AAS TÉL UNT TSU Amherst Berens
    Comptabilité STA ENES SET YRBC DCS ABTR NYPL AGGT DoCu NATN CTNMC DAA
    SAKF""".split()) | {"BM Messenger", "Yale Messenger", "Rendre la justice"}
ABBREVIATIONS = {"STH 2 = HSS 4": ("HSS 4", "STH 2"), "Waetzoldt, UNT": ("UNT",),
    "Limet, TSU": ("TSU",), "Rendre la justice (pp. 35-68)": ("Rendre la justice",),
    "DTBM = Nisaba 8": ("Nisaba 8",)}
MUSEUMS = {"BM", "VAT", "AO", "NBC", "YBC", "MLC", "LB", "AOTc", "HS", "CBS", "PUL", "SM"}
ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V"}
BATCH = 750


def articles():
    """Article metadata from independent sources, including unresolved variants."""
    for row in read(ROOT / "inputs/afo_articles.jsonl"):
        if not row.get("key"):
            # Local citation grouping, never presented as an authority number.
            row["key"] = citation_key(row["citation"])
        yield row


def headings():
    with Path(__file__).with_name("afo_works.tsv").open(encoding="utf-8") as file:
        rules = list(csv.DictReader(file, delimiter="\t"))
    rules.extend(dict(heading=r["abbreviation"], key=r["key"], pages=r.get("pages", ""))
                 for r in articles())
    return rules


def discussions(entry, text, url, rules, issues):
    """Split only at a separately identified heading, never inside a note."""
    whole = entry["discussedBy"]
    parts = whole.split("; ")
    if (len(parts) == 2 and parts[0].count("(") == parts[0].count(")")
            and all(any(part.startswith(rule["heading"] + sep)
                        for rule in rules for sep in (" ", ",")) for part in parts)):
        for i, part in enumerate(parts, 1):
            pub = discussion(dict(entry, discussedBy=part), text, url, rules, issues)
            yield dict(pub, combined_citation=whole, component=i)
    else:
        yield discussion(entry, text, url, rules, issues)


def discussion(entry, text, url, rules, issues):
    """Keep the original register locator. Only map reviewed work headings."""
    citation = entry["discussedBy"]
    record = compact({"type": "discussion", "citation": citation, "designation": citation,
        "lines_discussed": entry.get("linesDiscussed"), "notes": entry.get("discussedByNotes"),
        "indexed_text": text, "via": entry["afoNumber"], "via_page": entry["page"], "url": url})
    for rule in rules:
        heading = rule["heading"]
        if not citation.startswith(heading):
            continue
        suffix = citation[len(heading):]
        if suffix and suffix[0] not in " .,(":
            continue
        locator = suffix.lstrip(" ,")
        if rule["pages"]:
            first = re.match(r"(\d+)(f{1,2})?(?=[., (^′⁰¹²³⁴⁵⁶⁷⁸⁹]|$)", locator)
            lo, hi = map(int, rule["pages"].split("-"))
            if not first or not lo <= int(first[1]) <= hi - bool(first[2]):
                continue
            record["page"] = first[1]
            # A bare number following a reviewed journal article heading
            # and contained in its extent is a page, not a text number.
            if re.fullmatch(r"\d+\.?", locator):
                record["cited_as"] = locator
                locator = "p. " + first[1]
            elif first[2] == "f":
                record["end_page"] = str(int(first[1]) + 1)
        if "NABU " in heading:
            locator = heading.split("NABU ")[1]
        record.update(key=rule["key"], reference=locator, key_status="asserted",
                      key_basis="Reviewed AfO-Register heading and publication locator")
        if heading == "Maekawa, Mesopotamia 8/)":
            record.update(key_status="candidate", key_basis="Volume number damaged. Compare 8/9.")
            issues.append(dict(kind="afo_volume_conflict", value=citation,
                               detail="The register has 8/). Maekawa's article is in 8/9."))
        break
    if citation == "Friberg, CDLJ 2009, (Disk.)" and text == "YOS 1, 24":
        record.update(key="cdli:1777010", key_status="asserted",
                      key_basis="Same tablet, author, journal and year as CDLI’s explicit CDLJ 2009/3 citation.")
    if citation == "Sallaberger, OBO 160/1, 288ff." and text == "HSS 4, 4":
        record.update(key="cdli:1660553", reference="288ff.", key_status="candidate",
                      key_basis="CDLI cites OBO 160/3 pp. 288–290 on this tablet.")
        issues.append(dict(kind="afo_volume_conflict", value=citation,
                           detail="AfO and CDLI give different parts of OBO 160."))
    if citation == "Vermaak, JSem 17, 561" and text == "MVN 7, 420":
        article, = (r for r in rules if r["heading"] == "Vermaak, JSem 17")
        record.update(key=article["key"], key_status="asserted", reference="p. 561",
                      reference_status="candidate", locator_status="outside article",
                      key_basis="The article explicitly discusses MVN 7 420 = ITT 4 8024 on p. 462.")
        issues.append(dict(kind="afo_page_conflict", value=citation,
                           detail="Article pp. 454–471. The edition is on p. 462. AfO reports p. 561."))
    if citation == "Radner, AION Suppl. 80 Nr. 32." and text == "AAS 171":
        record.update(key="bdtns:B000787", reference="Nr. 32", key_status="candidate",
                      key_basis="AAS 171 is Kennelmen no. 32 in CDLI and BDTNS. Check author.")
        issues.append({"kind":"afo_author_conflict", "value":citation,
                       "detail":"AION supplement 80 is by P. Mander. The register gives Radner."})
    return record


def numbers(heading, locator):
    """Emit possible search strings, never claims. Each must be returned literally."""
    ref = re.fullmatch(r'(?:no\. +|HLC +)?0*([1-9]\d*[A-Za-z]?)(?: +\((?:pl\.|BM) +[^()]+\))?',
                       (locator or "").strip())
    if not ref:
        return
    num = ref[1]
    for name in ABBREVIATIONS.get(heading, (heading,)):
        if name in BOOKS:
            yield f"{name} {num}"
        elif (m := re.fullmatch(r'(\w+) (\d+(?:/\d+)?)', name)) and m[1] in SERIES:
            yield f"{name}, {num}"
            yield f"{name} {num}"
            if m[1] in {"ITT", "NG", "TCTI"} and m[2].isdigit() and int(m[2]) in ROMAN:
                yield f"{m[1]} {ROMAN[int(m[2])]} {num}"
                yield f"{m[1]} {ROMAN[int(m[2])]}, {num}"


def queries(rows):
    by_text = defaultdict(dict)
    linked = defaultdict(set)
    for row in rows:
        pid = row["source_id"]
        for item in row.get("identifiers", []):
            if item["scheme"] == "ebl" and item.get("status", "asserted") not in {"unresolved", "candidate"}:
                linked[item["value"]].add(pid)
        for pub in row.get("publications", []):
            title = pub.get("designation", "")
            ref = pub.get("reference")
            for key in numbers(title, ref):
                by_text[key][pid] = {"work": pub["key"], "designation": title, "reference": ref}
        obj = row.get("object", {})
        inv = obj.get("museum_no")
        museum = re.fullmatch(r'([A-Za-z]+) 0*([1-9]\d*[A-Za-z]?)', inv or "")
        if museum and museum[1] in MUSEUMS and not obj.get("museum_no_status"):
            by_text[" ".join(museum.groups())][pid] = {"museum_no": inv}
    return by_text, linked


def name(record):
    return record["text"] + " " + record["textNumber"]


def batches(folder):
    for path in sorted(folder.glob("*.jsonl.gz")):
        receipt, *rows = read(path)
        yield receipt, rows


def retrieve(folder, todo, stage, client):
    folder.mkdir(exist_ok=True, parents=True)
    for receipt, rows in batches(folder):
        todo.difference_update(receipt["queries"])
    remaining = sorted(todo)
    for i in range(0, len(remaining), BATCH):
        terms = remaining[i:i+BATCH]
        # The published service limits searches to 1000 strings and at most
        # 10000 possible divisions between the series and the text number.
        if len(terms) > 1000 or sum(len(s.split()) - 1 for s in terms) > 10000:
            raise ValueError("AfO-Register batch exceeds the candidate budget")
        route = "afo-register/texts-numbers"
        body = terms
        if stage == "fragments":
            route = "fragments/query-by-traditional-references"
            body = {"traditionalReferences": terms}
        response = client.request(route, body=body, allow_404=stage == "citations")
        if response.status_code == 404:
            if "No AfO registry entries matching" not in response.text:
                response.raise_for_status()
            rows = []
        else:
            result = response.json()
            rows = result["items"] if stage == "fragments" else result
        receipt = {"url": response.url, "sha256": hashlib.sha256(response.content).hexdigest(),
                   "queries": terms, "date": response.headers.get("Date"), "http": response.status_code}
        batch = hashlib.sha256(encode(terms)).hexdigest()[:20]
        write(folder / (batch + ".jsonl.gz"), [receipt, *rows])
        print(stage, i + len(terms), len(remaining), len(rows), flush=True)


def fetch(cache, by_text):
    reader = Reader()
    retrieve(cache/"citations", set(by_text), "citations", reader)
    cited = {name(r) for _, rows in batches(cache/"citations") for r in rows}
    retrieve(cache/"fragments", cited, "fragments", reader)


def register_entry(entry, text, url, registers, issues):
    """Keep the supplied volume spelling. The locator is a page in the register."""
    volume = entry["afoNumber"]
    key = "afo:register:" + volume
    pub = {"key":key, "type":"register_entry", "designation":volume,
           "abbreviation":volume, "indexed_text":text, "url":url}
    page = entry.get("page")
    if page:
        pub.update(reference="p. " + page if page.isdecimal() else page, cited_as=page)
    if register := registers.get(key):
        if register["abbreviation"] != volume:
            pub["series"] = register["abbreviation"]
        span = register.get("pages") or register["details"].get("combined_pages")
        if page and page.isdecimal() and span:
            lo, hi = map(int, span.split("-"))
            if not lo <= int(page) <= hi:
                pub["reference_status"] = "candidate"
                issues.append(dict(kind="register_page_outside_range", value=page, key=key,
                                   detail=f"The eBL register page is outside {volume}, pp. {span}."))
    return pub


def collect(cache, by_text, linked):
    rules = headings()
    registers = {r["key"]: r for r in read(ROOT / "inputs/afo_registers.jsonl")}
    receipts, attempted, articles = [], set(), {}
    fragments = defaultdict(set)
    for stage in ("citations", "fragments"):
        for receipt, rows in batches(cache/stage):
            terms = receipt.pop("queries")
            if stage == "citations":
                attempted.update(terms)
                for record in rows:
                    articles[encode(record)] = record
            else:
                for record in rows:
                    fragments[record["traditionalReference"]].update(record["fragmentNumbers"])
            receipts.append({**receipt, "count": len(terms), "queries_sha256":
                hashlib.sha256(encode(terms)).hexdigest(), "returned": len(rows)})
    evidence = []
    unassigned = Counter()
    for key, entry in sorted(articles.items()):
        text = name(entry)
        objects = sorted(fragments.get(text, ()))
        ids = sorted(by_text.get(text, {}))
        if not ids:
            unassigned[text] += 1
        for pid in ids:
            locator = by_text[text][pid]
            url = SITE + "tools/afo-register?" + urlencode(
                {"text": entry["text"], "textNumber": '"' + entry["textNumber"] + '"'})
            issues = []
            status = "asserted"
            if len(ids) != 1:
                status = "candidate"
                issues.append({"kind": "shared_afo_locator", "detail": text, "records": ids})
            if any(num in linked and pid not in linked[num] for num in objects):
                issues.append({"kind": "afo_fragment_conflict", "detail": text, "ebl": objects})
                status = "candidate"
            aliases = [{"scheme": "ebl", "value": num, "url": LANDING + quote(num, safe=""),
                        "status": "asserted" if pid in linked.get(num, ()) else "candidate"}
                       for num in objects]
            pubs = [register_entry(entry, text, url, registers, issues)]
            if entry.get("discussedBy"):
                pubs.extend(discussions(entry, text, url, rules, issues))
            evidence.append(compact({"source_id": pid, "source": "afo", "status": status, "url": url,
                "basis": "AfO-Register text and number matched to CDLI " +
                         ("inventory" if "museum_no" in locator else "publication reference"),
                "identifiers": aliases, "publications": pubs, "issues": issues,
                "details": compact({"cdli_locator": locator, "indexed_text": text,
                    "lines_discussed": entry.get("linesDiscussed"), "notes": entry.get("discussedByNotes"),
                    "fragments": objects})}))
    report = {"receipts": receipts, "searched": len(attempted), "requested": len(by_text),
              "pending": len(set(by_text) - attempted), "unique_entries": len(articles),
              "unassigned": dict(unassigned), "assignments": len(evidence),
              "tablets": len({r["source_id"] for r in evidence}),
              "discussion_keys": sum(p.get("key_status") == "asserted" for r in evidence
                                      for p in r["publications"] if p["type"] == "discussion")}
    return sorted(evidence, key=lambda x: (x["source_id"], encode(x))), report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT/"evidence")
    args = parser.parse_args()
    by_text, linked = queries(read(args.out/"cdli.jsonl.gz"))
    if args.fetch:
        fetch(args.cache, by_text)
    data, report = collect(args.cache, by_text, linked)
    print({k:v for k,v in report.items() if k not in ("receipts", "unassigned")})
    if report["receipts"]:
        write(args.out/"afo.jsonl.gz", data)
        checked = list(passages(read(args.out/"cdli.jsonl.gz"), articles()))
        write(args.out/"afo_passages.jsonl.gz", checked)
        used = {p["key"] for r in data for p in r["publications"] if "key" in p}
        used.update(p["key"] for r in checked for p in r["publications"])
        works = [*articles(), *read(ROOT / "inputs/afo_registers.jsonl")]
        write(args.out/"afo_articles.jsonl.gz", (a for a in works if a["key"] in used))
        (args.out/"afo.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
