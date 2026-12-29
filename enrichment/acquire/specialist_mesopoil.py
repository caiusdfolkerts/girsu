"""Public i3.MesopOil metadata, dossier links and text editions for Girsu."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from lxml import html

BASE = "https://www.i3-mesop-oil.gwi.uni-muenchen.de/"
INDEX = BASE + "wp-admin/admin-ajax.php?action=st-ajax-endpoint"
TITLE = "Vegetable Oils and Animal Fats in Early Urban Societies of Syro-Mesopotamia"
PROJECT = "i3.MesopOil"
SOURCE = "specialist_mesopoil"


def cdli_index(path):
    ids = set()
    oil = defaultdict(set)
    bdtns = defaultdict(set)
    with gzip.open(path) as stream:
        for record in map(json.loads, stream):
            p = f"P{record['id']:06d}"
            ids.add(p)
            for ext in record.get("external_resources", []):
                scheme = ext["external_resource"]["abbrev"]
                value = ext["external_resource_key"].strip()
                if scheme == PROJECT and value.isdigit():
                    oil[int(value)].add(p)
                if scheme == "BDTNS" and value.isdigit():
                    bdtns[p].add(value.zfill(6))
    return ids, oil, bdtns


def get(path, url, robots, download):
    for status in ("404", "500"):
        if path.with_suffix("." + status).exists():
            return None
    if not path.exists() and download:
        if not robots.can_fetch("*", url):
            raise ValueError(f"Restricted URL: {url}")
        partial = path.with_suffix(".part")
        code = subprocess.check_output(["curl", "-sSL", "--max-time", "45", "--max-filesize",
                                        "12000000", "-w", "%{http_code}", "-o", str(partial), url])
        if code in (b"404", b"500") and path.name.startswith("oil-"):
            path.with_suffix("." + code.decode()).write_text(url)
            time.sleep(2.5)
            return None
        if code != b"200":
            raise ValueError(f"{url}: HTTP status {code.decode()}")
        partial.replace(path)
        time.sleep(2.5)
    return path.read_bytes()


def text(node):
    return " ".join(node.text_content().split())


def page_evidence(raw, number, item, ids, oil, bdtns):
    root = html.fromstring(raw)
    articles = root.xpath("//article")
    if len(articles) != 1 or f"post-{number}" not in articles[0].get("class", "").split():
        raise ValueError(f"Wrong or missing article: {number}")
    article = articles[0]
    url = root.xpath('//link[@rel="canonical"]/@href')[0]
    if not url.startswith(BASE + "single_text/"):
        raise ValueError(url)
    name = text(article.xpath("./header/h1")[0]).removesuffix(" (Reference)")
    author = article.xpath("./header/div[@id='authors']")
    credit = text(author[0]).removeprefix("by ") if author else "i3.MesopOil, ed. Walther Sallaberger"
    cards = article.xpath('.//div[@id="A-content"]/p')
    fields = {text(p.xpath("./b")[0]).rstrip(":"): text(p).split(":", 1)[-1].strip()
              for p in cards if p.xpath("./b")}
    found = set(re.findall(r"\bP[0-9]{6}\b", fields.get("CDLI Number", "") + " " + name))
    proposed = oil.get(number, set())
    for p in sorted((found | proposed) & ids):
        conflict = bool(found and proposed and found != proposed)
        status = "candidate" if conflict else "confirmed" if p in found and p in proposed else "asserted"
        basis = "CDLI identifier in MesopOil" if p in found else "CDLI i3.MesopOil key"
        if p in found and p in proposed:
            basis = "reciprocal CDLI and MesopOil links"
        row = {"source_id": p, "source": SOURCE, "url": url, "status": status, "basis": basis,
               "identifiers": [{"scheme": "i3_mesopoil", "value": str(number), "url": url}],
               "details": {"designation": name, "project": PROJECT,
                           "credit": credit, "rights": "CC BY-SA 4.0", "doi": "10.5282/mesopoil"}}
        if conflict:
            row["issues"] = [{"kind": "cdli_difference",
                              "detail": f"MesopOil {sorted(found)} | CDLI {sorted(proposed)}"}]
        for key in ("genre", "century", "date_original", "date_bce", "provenance_entry", "complete_text"):
            if item.get(key):
                row["details"][key] = item[key]
        if item.get("lines"):
            row["details"]["lines"] = item["lines"]
        external = fields.get("BDTNS Number")
        if external and re.fullmatch(r"[0-9]{1,6}", external):
            key = external.zfill(6)
            link = {"scheme": "bdtns", "value": key}
            if bdtns.get(p) and key not in bdtns[p]:
                link["status"] = "candidate"
                row.setdefault("issues", []).append({"kind": "bdtns_difference",
                    "detail": f"MesopOil {key} | CDLI {', '.join(sorted(bdtns[p]))}"})
            row["identifiers"].append(link)
        related = {}
        for link in article.xpath(".//a[@href]"):
            href = link.get("href").replace("http://", "https://", 1)
            if not href.startswith(BASE):
                continue
            path = urlsplit(href).path
            if "/dossier/" in path or "post_type=dossier" in href:
                kind = "dossier"
            elif "/topic/" in path:
                kind = "topic"
            elif "/archive/" in path:
                kind = "archive"
            else:
                continue
            related[href] = {"kind": kind, "url": href, "label": text(link)}
        if related:
            row["details"]["related"] = [related[key] for key in sorted(related)]
        tables = article.xpath('.//table[contains(concat(" ", normalize-space(@class), " "), " line-table ")]')
        if tables:
            headings = [text(x) for x in tables[0].xpath(".//th")]
            ref = {"url": url, "credit": credit, "rights": "CC BY-SA 4.0"}
            if item.get("complete_text") == "lines" or item.get("lines"):
                ref.update(scope="excerpt", lines=item.get("lines") or name)
            resources = []
            if "Text original" in headings:
                resources.append(dict(ref, kind="transliteration"))
            if "Text translated" in headings:
                resources.append(dict(ref, kind="translation", language="en"))
            if resources:
                row["resources"] = resources
                row["publications"] = [{"key": f"mesopoil:{number}", "designation": name,
                    "title": TITLE, "authors": credit, "type": "edition", "url": url, "doi": "10.5282/mesopoil"}]
        yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    robots = RobotFileParser()
    if args.download:
        body = subprocess.check_output(["curl", "-fsS", BASE + "robots.txt"]).decode()
        robots.parse(body.splitlines())
    index = json.loads(get(args.cache / "text-index.json", INDEX, robots, args.download))
    records = {row["ID"]: row for row in index["data"]}
    ids, oil, bdtns = cdli_index(args.cdli)
    targets = {i for i, row in records.items() if "girsu" in row["provenance_entry"].casefold()}
    targets.update(oil)
    rows = []
    unavailable = defaultdict(list)
    for i in sorted(targets):
        item = records.get(i, {})
        url = item.get("st_link", BASE + f"?p={i}")
        if not url.startswith(BASE):
            raise ValueError(url)
        raw = get(args.cache / f"oil-{i}.html", url, robots, args.download)
        if raw is None:
            for p in oil.get(i, []):
                status = "404" if (args.cache / f"oil-{i}.404").exists() else "500"
                unavailable[p].append((i, status))
            continue
        rows.extend(page_evidence(raw, i, item, ids, oil, bdtns))
    for row in rows:
        for i, status in unavailable.get(row["source_id"], []):
            row.setdefault("issues", []).append({"kind": "obsolete_project_link",
                "detail": f"CDLI MesopOil key {i} returned HTTP {status}"})
    with args.output.open("wb") as stream, gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as out:
        for row in sorted(rows, key=lambda x: (x["source_id"], x["url"])):
            out.write(json.dumps(row, sort_keys=True, ensure_ascii=False,
                                 separators=(",", ":")).encode() + b"\n")
    print(len(targets), "pages,", len(rows), "CDLI links")


if __name__ == "__main__":
    main()
