"""Printed batch acquisition and tablet evidence from CBT I and II.

Read the private CBT text caches through bm_catalogues.pages. Output only
bibliographic locators, identifiers, descriptive facts and discrepancies.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import gzip
import json
from pathlib import Path
import re

if __package__:
    from . import bm, bm_catalogues, british_tables
else:
    import bm
    import bm_catalogues
    import british_tables

SOURCE = "british"
CREDIT = "The Trustees of the British Museum"
FIRST_HEADER = re.compile(r"(?m)^[ \t]*(1[2-5]\d{3})[ \t]*([A-Ba-b]?)\.")
SECOND_HEADER = re.compile(r"(?m)^[ \t]*(\d{1,4}[A-Za-z]?)\s+([12]\d{4}[abAB]?)(?:\s|$)")
BROKEN_HEADER = re.compile(r"(?m)^[ \t]*[A-Za-z0-9' ]{1,8}\s+[12]\d{4}[a-z]?[.:]?\s+Ur\s*I")
REGISTRATION = re.compile(r"\[(9\d-\d{1,2}-\d{1,2}),\s*(\d{1,4}[AaBb]?)\]")
UNOPENED = re.compile(r"\b(?:case\s+unopened|unopened\s+case|case,?\s+with tablet,?\s+unopened)\b", re.I)


def day(raw):
    year, month, date = map(int, raw.split("-"))
    return f"18{year:02d},{month:02d}{date:02d}"


def registration(batch, sequence):
    return batch + "." + re.sub(r"([A-Za-z])$", r".\1", sequence).lower()


def parse_mark(value):
    m = re.fullmatch(r"(\d+)([a-z]?)", value.lower())
    if m:
        return int(m[1]), m[2]


def contains(span, value):
    start, _, stop = span.partition("-")
    current = parse_mark(value)
    return current and parse_mark(start) <= current <= parse_mark(stop or start)


def batch_index():
    by_date = defaultdict(list)
    for line in british_tables.BATCHES.strip().splitlines():
        page, date, seqs, inventories, party = line.split("|")
        by_date[day(date)].append((int(page), seqs, inventories, party))
    return by_date


def find_batch(batches, inventory, reg):
    """Test both closed intervals independently. Never derive one ID from another."""
    date, _, seq = reg.partition(".")
    for page, sequences, numbers, party in batches.get(date, []):
        if contains(numbers, inventory) and contains(sequences, seq.replace(".", "")):
            return {
                "method": "purchase", "from": [party], "scope": "printed acquisition batch",
                "registration_date": date, "sequence_range": sequences,
                "inventory_range": numbers, "url": page_url(2, page),
                "reference": "CBT II, foreword, p. " + {9: "ix", 10: "x"}[page],
            }


def page_url(volume, page):
    return bm_catalogues.SCANS[volume][0] + "#page=" + str(page)


@dataclass
class Entry:
    volume: int
    page: int
    number: str
    registration: str
    text: str
    image_checked: bool = False
    dimensions: tuple = ()
    counts: tuple = ()

    def publication(self):
        year, authors, bib = bm_catalogues.EDITION[self.volume]
        printed = self.page - (12 if self.volume == 1 else 16)
        return {
            "key": "bm:bibliography:" + bib, "designation": f"CBT {self.volume}",
            "title": bm_catalogues.TITLE, "authors": authors, "year": year,
            "volume": str(self.volume), "type": "catalogue", "pdf_page": self.page,
            "reference": f"p. {printed}, BM {self.number}", "url": page_url(self.volume, self.page),
        }


def first_entries(page, text):
    # A new subentry can use a dash in place of the repeated number. Stop
    # before it, even where the OCR lost the dash. Never inherit a registration.
    headings = list(FIRST_HEADER.finditer(text))
    for n, match in enumerate(headings):
        number = "".join(match.groups())
        end = headings[n+1].start() if n+1 < len(headings) else len(text)
        block = re.split(r"(?m)^[ \t]*[-—~_. \t]*[A-B]\.", text[match.end():end])[0]
        regs = REGISTRATION.findall(block)
        reg = registration(day(regs[0][0]), regs[0][1]) if len(regs) == 1 else ""
        yield Entry(1, page, number, reg, block)


def second_entries(page, text):
    batch = None
    headings = list(SECOND_HEADER.finditer(text))
    start = 0
    for i, match in enumerate(headings):
        for line in text[start:match.start()].splitlines():
            if header := bm_catalogues.DATE.fullmatch(line.strip()):
                batch = day("-".join(header.groups()))
        start = match.end()
        if not batch:
            continue
        sequence, number = match.groups()
        end = headings[i+1].start() if i+1 < len(headings) else len(text)
        block = BROKEN_HEADER.split(text[start:end])[0]
        yield Entry(2, page, number, registration(batch, sequence), block)


def image_entries(volume, pages):
    readings = british_tables.FIRST if volume == 1 else british_tables.SECOND
    for line in readings.strip().splitlines():
        number, raw_page, raw_reg, *measurements = line.split("|")
        page = int(raw_page)
        batch, sequence = raw_reg.split(", ")
        if number[:5] not in pages[page-1] and number not in ("13730", "19511a"):
            raise ValueError(f"Unexpected image reading {number} on page {page}")
        dims = tuple(measurements[:2])
        counts = tuple(map(int, measurements[2].split())) if measurements else ()
        yield Entry(volume, page, number, registration(day(batch), sequence), "",
                    image_checked=True, dimensions=dims, counts=counts)


def index(cache):
    books = defaultdict(list)
    for volume, pages in bm_catalogues.pages(cache):
        upper = 284 if volume == 1 else 287
        parse = first_entries if volume == 1 else second_entries
        for page in range(13 if volume == 1 else 17, upper+1):
            for entry in parse(page, pages[page-1]):
                books[entry.number.lower()].append(entry)
        for entry in image_entries(volume, pages):
            key = entry.number.lower()
            books[key] = [e for e in books[key] if e.page != entry.page]
            books[key].append(entry)
    return books


def line_counts(entry):
    if entry.counts:
        return list(entry.counts)
    # OCR reads the abbreviation ll. as 11, occasionally without a
    # separating space. Accept only a sequence of sums between semicolons.
    header = entry.text.partition("Ur III:")[0]
    match = re.search(r";\s*(\d{1,2}(?:\s*\+\s*\d{1,2}){1,3})\s*(?:11|ll)\.;", header)
    if match:
        return [int(n) for n in re.findall(r"\d+", match[1])]


def physical_facts(entry):
    facts = {}
    if entry.image_checked:
        key = entry.number.lower()
        if key in british_tables.CASES:
            facts["case_state"] = british_tables.CASES[key]
        if key in british_tables.LABELS:
            facts["catalogue_label"] = british_tables.LABELS[key]
        if key in british_tables.SEAL_MENTIONS:
            facts["seal_mentioned"] = True
    if entry.dimensions:
        facts["dimensions"] = dict(zip(("height", "width"), (s + " in" for s in entry.dimensions)))
    if entry.volume == 1:
        if counts := line_counts(entry):
            facts["line_counts_as_printed"] = counts
    text = " ".join(entry.text.split())
    if UNOPENED.search(text):
        facts["case_state"] = "case unopened"
    elif re.search(r"\btablet in case\b", text, re.I):
        facts["case_state"] = "tablet in case"
    elif re.search(r"\bfragment(?:ary)? (?:of (?:a )?)?case\b", text, re.I):
        facts["case_state"] = "case fragment"
    elif re.search(r"\bcase of (?:tablet )?\d{5}\b", text, re.I):
        facts["case_state"] = "case of numbered tablet"
    if re.search(r"\b(?:seal:|sealed\b|seal of\b)", text, re.I):
        facts["seal_mentioned"] = True
    if entry.volume == 2:
        if re.search(r"\bcaravan text\b(?!\s*\?)", text, re.I):
            facts["catalogue_label"] = "caravan text"
        if re.search(r"\bmessenger text\b", text, re.I):
            facts["catalogue_label"] = "messenger text"
    return facts


def historical_context(record, number, reg):
    """Context explicitly tied to a printed batch or duplicated inventory."""
    details = record["details"]
    if number == "23157":
        details["numbering_history"] = {
            "url": page_url(2, 13), "reference": "CBT II, foreword, p. xiii",
            "other_inventory": "E23157", "other_registration": "1895,0518.7",
            "scope": "Number also used for an object transferred from Egyptian Antiquities.",
        }
    if reg.startswith("1897,0513.") and 23103 <= int(number[:5]) <= 23286:
        # The author's note cites exactly this catalogue section. Keep the
        # three counts at batch level and the 1896 correspondence distinct
        # from the 1897 payment. No per-object price or findspot follows.
        doi = "10.5334/bha-667"
        article = "https://reference-global.com/download/article/" + doi + ".pdf"
        details["sale_context"] = {
            "scope": "batch", "doi": doi, "author": "Nadia Ait Said-Ghanem",
            "year": "2022", "journal": "Bulletin of the History of Archaeology",
            "reference": "32(1), article 2, pp. 9–10, nn. 60 and 65",
            "url": article + "#page=10", "ur_iii_count_reference": article + "#page=9",
            "correspondence_year": "1896", "reported_purchase_month": "1897-05",
            "reported_purchase_price": "GBP 32", "tablets_in_dealer_account": 186,
            "tablets_in_trustees_report": 188, "tablets_in_cbt": 184, "ur_iii_in_cbt": 20,
        }


def record(p, bm_row, entry, batch):
    obj = bm_row["object"]
    details = {"credit": CREDIT, "bm_inventory": obj["museum_no"],
               "bm_registration": obj["accession_no"]}
    if bm_row["details"].get("scope") == "component":
        details["scope"] = "component"
    if batch:
        details["batch_reference"] = batch["url"]
        if not obj.get("acquisition", {}).get("from"):
            details["supplier_missing_in_2014"] = True
    record = {
        "source": SOURCE, "source_id": p, "status": bm_row["status"],
        "url": entry.publication()["url"] if entry else batch["url"],
        "details": details,
        "object": {"collection": "British Museum"},
    }
    if batch:
        record["object"]["acquisition"] = batch
    historical_context(record, bm.inventory(obj["museum_no"]), obj["accession_no"])
    if not entry:
        record["basis"] = "BM inventory and registration both within printed purchase ranges"
        details["scope"] = "acquisition batch"
        return record
    publication = entry.publication()
    details["reference"] = publication["reference"]
    details["volume"] = publication["volume"]
    details["pdf_page"] = entry.page
    if not any(p.get("url") == record["url"] for p in bm_row.get("publications", [])):
        record["publications"] = [publication]
    details["reading"] = "scan" if entry.image_checked else "PDF text layer"
    physical = physical_facts(entry)
    if "dimensions" in physical:
        record["object"]["dimensions"] = physical.pop("dimensions")
    if physical:
        details["printed_facts"] = physical
    corrected = bm_catalogues.museum_pair(bm_row) == bm_catalogues.CORRECTED
    if not corrected:
        record["object"]["museum_no"] = entry.number
        if entry.registration:
            record["object"]["accession_no"] = entry.registration
    if corrected:
        # Both printed identifiers now resolve to the other object. Keep
        # their historical forms out of present-day inventory lookups.
        if (p, entry.volume, entry.page, entry.number, entry.registration) != (
                "P413868", 1, 82, "13002", "1896,0328.93"):
            raise ValueError(f"Recheck the corrected CBT I heading on {p}")
        record["basis"] = bm_catalogues.WALKER
        details.update(reading="scan", printed_inventory=entry.number, printed_registration="96-3-28, 93",
                       corrected_inventory="BM 13002A", carrier_note=bm_catalogues.WALKER,
                       date_as_published="—/[amar-a-a-]si/47 Šulgi(?)", dating_status="candidate",
                       document_description="60 royal gur of barley from Ba-zi to Ur-Nanše, son of Ur-é-an-na")
    elif not entry.registration:
        record["basis"] = "Exact numbered heading in CBT I and both printed purchase ranges"
    elif entry.registration == obj["accession_no"]:
        record["basis"] = "Printed inventory and registration agree with BM evidence"
    else:
        record["basis"] = "Printed inventory agrees, registration differs"
        record["status"] = "candidate"
        record["issues"] = [{
            "kind": "cbt_registration_conflict", "printed": entry.registration,
            "bm": obj["accession_no"],
            "detail": "The printed entry and BM evidence give different registrations.",
        }]
        if batch:
            details["registration_range_basis"] = "2014 BM registration, independent of printed entry"
        details["registration_image_checked"] = entry.image_checked or entry.number in {"12360", "13553"}
    if not batch:
        record.setdefault("issues", []).append({
            "kind": "cbt_purchase_range_conflict", "registration": obj["accession_no"],
            "detail": "The registration falls outside the corresponding range in the CBT II foreword.",
            "url": page_url(2, 10 if entry.volume == 1 else 9),
        })
    return record


def records(bm_path, books):
    batches = batch_index()
    with gzip.open(bm_path) as f:
        for line in f:
            row = json.loads(line)
            if row["status"] == "unresolved":
                continue
            obj = row["object"]
            number = bm.inventory(obj["museum_no"])
            if not number or not 12230 <= int(number[:5]) <= 23618 or len(number.rstrip("ab")) != 5:
                continue
            reg = obj["accession_no"]
            batch = find_batch(batches, number, reg)
            choices = books.get(bm_catalogues.heading(number, row), [])
            if len(choices) > 1:
                choices = [e for e in choices if e.registration == reg]
            entry = choices[0] if len(choices) == 1 else None
            if entry or batch:
                yield record(row["source_id"], row, entry, batch)


def save(path, rows):
    counts = Counter()
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".part")
    with partial.open("wb") as stream, gzip.GzipFile(fileobj=stream, filename="", mode="wb", mtime=0) as out:
        for row in rows:
            counts[row["status"]] += 1
            out.write(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode() + b"\n")
    partial.replace(path)
    print(dict(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bm", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    save(args.output, records(args.bm, index(args.cache)))


if __name__ == "__main__":
    main()
