"""Recheck the citation table against the public Leiden dissertation.

Optional step. Requires the reviewed PDF and Poppler pdftotext -layout.
Only factual locators are retained. The regular builder uses jagersma.tsv.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import hashlib
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).parent
PDF_SHA256 = "2e14f1fa214d1360fba205bd7cb0eb85bb9b4b594a16635c5188edf03fa0cc36"
HEADINGS = ("page", "section", "example", "place", "century", "citation")
# The source uses L for Lagash, 21 for the Ur III period. Supplementary
# citations with other tags were selected by edition and record, never
# reclassified. NG 2:215 is NG II 215, not NG 2 line 215.
EXTRA = {
    (66, "NG 208 9"), (216, "NG 209 95"), (348, "MVN 9:5 7-8"),
    (375, "NG 209 89"), (405, "NG 52 16-17"), (440, "TCS 1:254 3-4"),
    (525, "NG 209 18-21"), (555, "MVN 5:201 5-6"), (569, "TCS 1:255 6-8"),
    (587, "NG 209 23"), (604, "NG 11 13-14"), (611, "NG 44 9"),
    (641, "NG 103 4"), (685, "NG 199 3:6'"), (707, "NG 209 56-58"),
}
TAG = re.compile(r";\s*([A-Z?][a-z]?\??)\s*;\s*(\d{1,2})\s*\)")
SECTION = re.compile(r"^(\d+\.\d+(?:\.\d+)*)\.[ \t]+\S", re.M)
NUMBER = re.compile(r"^\((\d{1,3}[a-z]?)\)[ \t]", re.M)
# The numbered example begins on the preceding page. The locator still
# belongs to the page on which the publication and cited lines appear.
CROSS_PAGE = {
    (95, "45"), (105, "11"), (139, "4"), (141, "15"), (172, "164"),
    (183, "210"), (201, "316"), (262, "97"), (277, "42"), (319, "32"),
    (355, "66"), (357, "78"), (366, "29"), (375, "70"), (378, "88"),
    (464, "116"), (531, "62a"), (557, "35"), (563, "73"), (569, "108"),
    (572, "127"), (585, "6"), (591, "27"), (619, "156"), (620, "159"),
    (621, "164"), (622, "169"), (640, "57"), (641, "61"), (651, "120"),
    (679, "5"), (700, "134"), (704, "158"),
}


def extract_text(pdf):
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError("Unexpected source edition. Use the reviewed Leiden PDF.")
    process = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True,
                             stdout=subprocess.PIPE)
    pages = process.stdout.decode("utf-8").split("\f")
    if len(pages) != 778 or not pages[27].startswith("1. INTRODUCTION"):
        raise ValueError("Unexpected pagination.")
    text, offsets = "", []
    for page, block in enumerate(pages[27:754], 1):
        header, _, body = block.partition("\n")
        if re.match(r"^\d+\. ", header):
            body = block  # a chapter opening, without a running head
        elif header.strip() and str(page) not in header.split():
            raise ValueError(f"Unverified printed page {page}")
        offsets.append(len(text))
        text += body + "\n"
    return text, offsets


def citation(value):
    value = " ".join(value.split())
    value = re.sub(r"^.*e\.g\.,? |^Similarly, ", "", value)
    value = value.replace("Cour- tesy", "Courtesy").replace("Am- herst", "Amherst")
    value = re.sub(r"(\d[’']?-)( )(?=\d)", r"\1", value)
    # Only the bibliographic portion, without an editorial reading,
    # an extraneous Ur citation or a credit for an unpublished reading.
    value = value.replace(" [read á-mi-a, collated]", "")
    value = value.replace(" [unpublished, courtesy Marcel Sigrist]", "")
    value = re.sub(r"^Courtesy (?:Marcel )?Sigrist, ", "", value)
    return value.removeprefix("UET 3:898 10; Ur; 21; and probably also in ")


def example(context, number):
    part = re.findall(r"^\(([b-f])\)[ \t]+", context, re.M)
    if part:
        suffix = part[-1]
        local = context[context.rfind(f"({suffix})"):]
        if len(local) < 510 and number.endswith("a"):
            return number[:-1] + suffix
    lines = [line for line in context.split("\n")[1:] if line.strip()]
    return number if len(lines) > 1 and all(line.startswith("   ") for line in lines) else ""


def extract(pdf):
    text, offsets = extract_text(pdf)
    sections = [(m.start(), m[1]) for m in SECTION.finditer(text)]
    numbers = [(m.start(), m[1]) for m in NUMBER.finditer(text)]
    records, extra, cross_page = [], set(), set()
    for tag in TAG.finditer(text):
        position = text.rfind("(", 0, tag.start())
        page = bisect.bisect_right(offsets, position)
        ref = citation(text[position+1:tag.start()])
        if tag.groups() != ("L", "21"):
            if (page, ref) not in EXTRA:
                continue
            extra.add((page, ref))
        section = sections[bisect.bisect_right(sections, (position, "z"))-1][1]
        start, number = numbers[bisect.bisect_right(numbers, (position, "z"))-1]
        ex = example(text[start:position], number)
        if page == 272 and ref == "MVN 7:318 obv. 2":
            section, ex = "", ""  # footnote 1 below the start of example 19
        if ex:
            if ex[-1] in "bc":
                start = text.rfind(f"({ex[-1]})", start, position)
            if bisect.bisect_right(offsets, start) == page - 1:
                cross_page.add((page, ex))
            elif bisect.bisect_right(offsets, start) != page:
                raise ValueError(f"Check the example on p. {page}.")
        records.append((position, (str(page), section, ex, tag[1], tag[2], ref)))
    # These are explicit in prose and lack a parenthesized reference.
    for ref in ("TCS 1:87 line 3", "TCS 1:243 line 2"):
        position = text.index(ref)
        if bisect.bisect_right(offsets, position) != 405:
            raise ValueError(f"Check the page for {ref}.")
        section = sections[bisect.bisect_right(sections, (position, "z"))-1][1]
        records.append((position, ("405", section, "", "Lagash", "", ref)))
    if extra != EXTRA or len(records) != 673 or cross_page != CROSS_PAGE:
        raise ValueError(f"Review extraction: {len(records)} locators including {len(extra)} extra tags.")
    return [row for position, row in sorted(records)]


def load(path=HERE / "jagersma.tsv"):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t")
        if tuple(next(reader)) != HEADINGS:
            raise ValueError(f"Unexpected columns in {path}")
        return [tuple(line) for line in reader]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--output", type=Path, help="write locators here instead of verifying")
    args = parser.parse_args()
    extracted = extract(args.pdf)
    if args.output:
        with args.output.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
            writer.writerow(HEADINGS)
            writer.writerows(extracted)
    elif extracted != load():
        raise ValueError("Extraction differs from the reviewed table. Inspect a fresh --output.")
    print(len(extracted), "Jagersma citation locators")


if __name__ == "__main__":
    main()
