"""Edition, translation and catalogue links from Administration at Girsu in Gudea's Time."""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

BASE = "https://edizionicafoscari.unive.it/media/pdf/books/978-88-6969-413-4/"
FILES = {
    "catalogue": ("978-88-6969-413-4-ch-01_9ytJXMZ.pdf", "75c5a73b1db08eba06b51462ae9489df58e68af706ea6ceef536d8c9fa35f2e4"),
    "edition": ("978-88-6969-413-4-ch-04_MSLHnY2.pdf", "179fa1cc3c1a857abf11ca38dbc259877ce203cff314ac0ec85bb713e11a47f3"),
}
CREDIT = "Massimo Maiocchi and Giuseppe Visicato"
TITLE = "Administration at Girsu in Gudea’s Time"
DOI = "10.30687/978-88-6969-412-7"
HEADING = re.compile(r"(?m)^[ \t]*(\d{1,3})\.[ \t]+([^\n]+)")


def headings(cache, chapter, download):
    filename, digest = FILES[chapter]
    path = cache / f"{chapter}.pdf"
    if not path.exists() and download:
        subprocess.run(["curl", "-fsS", "--max-filesize", "25000000", "-o", str(path),
                        BASE + filename], check=True)
        time.sleep(2)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unrecognized PDF release: {path}")
    pages = subprocess.check_output(["pdftotext", "-layout", str(path), "-"]).decode().split("\f")
    output = {}
    for page, data in enumerate(pages, 1):
        for number, line in HEADING.findall(data):
            if int(number) in output:
                raise ValueError(f"Repeated heading: {number}")
            output[int(number)] = (page, line)
    if list(output) != list(range(1, 594)):
        raise ValueError("Unexpected heading sequence")
    return output


def inventory(value):
    """Match printed labels within the same inventory series, retaining suffixes."""
    if not value:
        return None
    match = re.fullmatch(r"(?:Ist )?(AO|BM|L)\s*0*(\d+)([a-z]?)", value.strip())
    if not match:
        return None
    series, number, suffix = match.groups()
    return series, int(number), suffix


def cdli_index(path):
    publications = defaultdict(list)
    inventories = defaultdict(list)
    secondary = defaultdict(set)
    with gzip.open(path) as stream:
        for record in map(json.loads, stream):
            p = f"P{record['id']:06d}"
            museum = record.get("museum_no")
            key = inventory(museum)
            if key:
                inventories[key].append((p, museum))
            for publication in record.get("publications", []):
                name = (publication.get("publication") or {}).get("designation")
                reference = publication.get("exact_reference")
                if reference and reference.isdigit():
                    if name == "AGGT":
                        publications[int(reference)].append((p, museum))
                    elif name:
                        secondary[p].add(f"{name}, {int(reference)}")
    return publications, inventories, secondary


def evidence(number, catalogue, texts, publications, inventories, secondary):
    cat_page, line = catalogue[number]
    text_page, heading = texts[number]
    fields = re.split(r"\s{2,}", line)
    label = fields[0]
    matches = inventories.get(inventory(label), [])
    direct = publications.get(number, [])
    # A sole inventory intersection without a second check remains a candidate.
    for p, museum in direct or matches:
        same = inventory(museum) == inventory(label)
        previous = fields[2 if "×" in fields[1] else 1]
        corroborated = previous in secondary[p]
        status = "confirmed" if same and (direct or corroborated) else "candidate"
        basis = "CDLI AGGT reference and inventory" if direct else "inventory only"
        if direct and not same:
            basis = "CDLI AGGT reference with conflicting inventory"
        if not direct and corroborated:
            basis = "inventory and previous publication " + previous
        url = f"{BASE}{FILES['edition'][0]}#page={text_page}"
        cat_url = f"{BASE}{FILES['catalogue'][0]}#page={cat_page}"
        ref = {"url": url, "credit": CREDIT, "rights": "CC BY 4.0", "page": text_page + 52}
        details = {"catalogue_url": cat_url, "catalogue_page": cat_page + 12,
                   "edition_heading": heading, "museum_label": label}
        row = {"source_id": p, "source": "specialist_aggt", "status": status, "basis": basis,
               "url": url, "details": details, "object": {"museum_no": label},
               "publications": [{"key": f"aggt:{number}", "designation": f"AGGT {number}",
                                 "type": "edition", "reference": str(number), "title": TITLE,
                                 "authors": CREDIT, "year": "2020", "url": url, "doi": DOI + "/004"}],
               "resources": [dict(ref, kind="transliteration"), dict(ref, kind="translation", language="en")]}
        if "×" in fields[1]:
            row["object"]["dimensions"] = fields[1]
        if direct and not same:
            row["issues"] = [{"kind": "museum_number_difference",
                              "detail": f"AGGT {number}: {label} | CDLI {museum}"}]
        if direct and matches and (p, museum) not in matches:
            row["issues"].append({"kind": "inventory_points_elsewhere",
                                  "detail": "AGGT inventory also occurs at " + ", ".join(x[0] for x in matches)})
        yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    catalogue = headings(args.cache, "catalogue", args.download)
    texts = headings(args.cache, "edition", args.download)
    publications, inventories, secondary = cdli_index(args.cdli)
    rows = [r for number in catalogue
            for r in evidence(number, catalogue, texts, publications, inventories, secondary)]
    with args.output.open("wb") as stream, gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as out:
        for row in sorted(rows, key=lambda x: x["source_id"]):
            out.write(json.dumps(row, sort_keys=True, ensure_ascii=False,
                                 separators=(",", ":")).encode() + b"\n")
    print(len(rows), "records")


if __name__ == "__main__":
    main()
