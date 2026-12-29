"""Conservative candidate generation and review of external publication metadata."""
import collections
import gzip
import json
import re
import xml.etree.ElementTree as ET
from html import unescape

from literature import folded


def normalize(title):
    title = unescape(re.sub(r"<[^>]*>", "", title or ""))
    return "".join(c for c in folded(title) if c.isalnum())


def isbn(value):
    clean = re.sub(r"[\s-]", "", value).upper()
    if re.fullmatch(r"[0-9]{9}[0-9X]", clean):
        checksum = sum((10 - i) * (10 if x == "X" else int(x)) for i, x in enumerate(clean))
        return clean if checksum % 11 == 0 else None
    if re.fullmatch(r"97[89][0-9]{10}", clean):
        checksum = sum((1, 3)[i % 2] * int(x) for i, x in enumerate(clean))
        return clean if checksum % 10 == 0 else None
    return None


def fields(record):
    data = collections.defaultdict(list)
    for field in record.findall("{*}datafield"):
        values = collections.defaultdict(list)
        for sub in field:
            if sub.text:
                values[sub.get("code")].append(sub.text.strip())
        data[field.get("tag")].append(values)
    return data


def pick(field, codes):
    return " ".join(x for code in codes for x in field.get(code, ()))


def national_catalogue(body, source):
    for record in ET.fromstring(body.encode()).findall(".//{*}recordData"):
        if not len(record):
            continue
        row = record[0]
        data = fields(row)
        if source == "bnf":
            if not data["200"] or not (data["210"] or data["214"]):
                continue
            title = pick(data["200"][0], "aehi")
            publication = " ".join(pick(f, "d") for f in data["210"] + data["214"])
            publisher = pick((data["210"] or data["214"])[0], "c")
            author = [pick(f, "ba") for tag in ("700", "701", "702") for f in data[tag]]
            isbns = [pick(f, "a") for f in data["010"]]
            url = "https://catalogue.bnf.fr/" + row.get("id")
        else:
            if not data["245"]:
                continue
            title = pick(data["245"][0], "abnp")
            publication = pick((data["264"] or data["260"] or [{}])[0], "c")
            publisher = pick((data["264"] or data["260"] or [{}])[0], "b")
            author = [pick(f, "a") for tag in ("100", "700") for f in data[tag]]
            isbns = [pick(f, "a") for f in data["020"]]
            number = row.findtext('{*}controlfield[@tag="001"]')
            url = "https://d-nb.info/" + number
        year = re.search(r"\b[12][0-9]{3}\b", publication)
        yield {"title": title, "year": year.group() if year else "", "publisher": publisher,
               "authors": "; ".join(author), "url": url,
               "isbn": [isbn(v) for v in isbns if isbn(v)]}


def crossref(body):
    for item in json.loads(body)["message"]["items"]:
        dates = item.get("published", {}).get("date-parts", [[]])[0]
        authors = [" ".join(x.get(k, "") for k in ("given", "family")).strip()
                   or x.get("name", "") for x in item.get("author", [])]
        yield {"title": unescape(re.sub(r"<[^>]*>", "", " ".join(item.get("title", [])))),
               "year": str(dates[0]) if dates else "", "publisher": item.get("publisher"),
               "authors": "; ".join(authors), "url": "https://doi.org/" + item["DOI"],
               "doi": item["DOI"], "type": item.get("type"), "volume": item.get("volume"),
               "pages": item.get("page"), "journal": "; ".join(item.get("container-title", [])),
               "issn": item.get("ISSN"), "isbn": [isbn(v) for v in item.get("ISBN", []) if isbn(v)]}


def archive(body):
    for item in json.loads(body)["response"]["docs"]:
        if item.get("access-restricted-item") == "true":
            continue
        authors = item.get("creator", "")
        yield {"title": item.get("title"), "year": item.get("date", "")[:4],
               "publisher": item.get("publisher"),
               "authors": "; ".join(authors) if isinstance(authors, list) else authors,
               "url": "https://archive.org/details/" + item["identifier"],
               "volume": item.get("volume"), "contributor": item.get("contributor")}


def candidates(cache, publication_id):
    for source in ("crossref", "bnf", "dnb", "archive"):
        path = cache / f"{source}-{publication_id}.json.gz"
        if path.exists():
            with gzip.open(path) as fh:
                record = json.load(fh)
            parse = {"crossref": crossref, "archive": archive}.get(source)
            matches = parse(record["body"]) if parse else national_catalogue(record["body"], source)
            for match in matches:
                yield source, {k: v for k, v in match.items() if v}
