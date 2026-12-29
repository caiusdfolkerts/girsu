"""Russian Ministry of Culture open-data concordance for Girsu tablets.

The museum's inventory, the state catalogue registration and the internal
record ID are different identifiers. A production place is not a findspot.
Source image URLs are recorded as supplied, without following them.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

from ..common import ROOT, compact, encode, p_number, read, write

REPO = "infoculture/goscatalogru"
COMMIT = "b5098b2dabda9e5e81b63eed6ba8606294166e1e"
DATA = "https://opendata.mkrf.ru/opendata/7705851331-museum-exhibits"
ARCHIVES = {
    # Git LFS SHA-256, bytes, original lines
    6: ("a6f30963c6ae9c956a39af461213f3a5bd6c7750ff4cb0c969b351b84367be43", 204334818, 2856669),
    13: ("577be4b7f7d91e79bcab1cb90313e5b59752cc180aec3781c3314718efb968e3", 460854670, 2772901),
}
# Keys are (Ministry museum ID, institution code). Numeric agreement
# alone gives many false positives in the other Pushkin series.
HERMITAGE = (95, "110287")
PUSHKIN = (2595, "110111")
OWNERS = {
    HERMITAGE: ("State Hermitage Museum, St. Petersburg", r"ДВ-([0-9]+)"),
    PUSHKIN: ("Pushkin State Museum of Fine Arts, Moscow", r"I\.2\.б ([0-9]+)"),
}
PERIODS = {
    "Новошумерский период (2150-2000 до н.э.)",
    "III династия Ура (2118 - 2007 гг. до н.э.)",
    "Третья династия Ура",
}
OBSERVED = "2026-12-26"
SELECTION_SHA256 = "99d5ef4f54937109af685490ec99ed1fce0907bc0d3a9f3ad4ccaa6693054a9b"
# The export labels many acquisitions with repeated formulae. Use short
# factual values. The separate GIK date is a recording field.
ACQUISITIONS = {
    "Основное собрание": "Main collection",
    "Поступил в 1924 г. Дар П.К. Коковцова": "Gift of P. K. Kokovtsov, 1924",
    "Поступил в 1938 г. Передан музеем Института Истории Академии Наук":
        "Transferred by the Museum of the Academy of Sciences Institute of History, 1938",
    "Поступил в 1938 г. Передан из музея Института Истории Академии Наук":
        "Transferred from the Museum of the Academy of Sciences Institute of History, 1938",
    "Поступил в 1930 г. Передан Государственной академией истории материальной культуры":
        "Transferred by the State Academy for the History of Material Culture, 1930",
    "Поступил в 1923 г. Происходит из коллекции Б.А. Тураева":
        "Former B. A. Turaev collection, received in 1923",
    "Поступил в 1923 г. Приобретена у частного лица. Происходит из коллекции Тураева":
        "Acquired from a private owner in 1923, formerly in the Turaev collection",
}


def source_name(section):
    return f"data/data_{section}.jsonl.gz"


def inventory(record):
    museum = record["museum"]
    owner = museum["id"], museum["code"]
    if owner not in OWNERS:
        return None
    match = re.fullmatch(OWNERS[owner][1], record.get("invNumber") or "")
    if match:
        return owner, int(match[1])


def targets(records):
    """Keep the original CDLI token, including padding and any tablet/envelope split."""
    result = {}
    for row in records:
        pid = p_number(row["id"])
        number = row.get("museum_no") or ""
        owners = {item["collection_id"] for item in row.get("collections", ())}
        members = []
        if 302 in owners and re.fullmatch(r"Erm [0-9]+(?: \+ Erm [0-9]+)*", number):
            members = [(HERMITAGE, int(v[4:]), v) for v in number.split(" + ")]
        elif 284 in owners and (m := re.fullmatch(r"GMII (?:1\.2\.b\.)?([0-9]+)", number)):
            members = [(PUSHKIN, int(m[1]), number)]
        elif pid == "P121373" and "Erm 04119" in number.split(" & "):
            # Also explicitly listed by Firth 2015, Table 1, n. iv. No role assigned.
            members = [(HERMITAGE, 4119, "Erm 04119")]
        for owner, n, token in members:
            if (owner, n) in result:
                raise ValueError(f"Ambiguous CDLI inventory {token}")
            result[owner, n] = pid, token, number
    return result


class DigestReader:
    """Hash the compressed, unmodified Git LFS object as it is consumed."""
    def __init__(self, stream):
        self.stream = stream
        self.sha = hashlib.sha256()
        self.size = 0

    def read(self, size):
        block = self.stream.read(size)
        self.sha.update(block)
        self.size += len(block)
        return block


@contextmanager
def archive(source_dir, section, download):
    """Use a local archive or stream the public Git LFS object without a checkout."""
    name = source_name(section)
    path = source_dir / Path(name).name
    if path.exists() or not download:
        with path.open("rb") as stream:
            yield stream
        return
    import requests
    from .robots import RobotFileParser

    digest, size, _ = ARCHIVES[section]
    pointer = subprocess.check_output([
        "gh", "api", f"repos/{REPO}/contents/{name}?ref={COMMIT}",
        "-H", "Accept: application/vnd.github.raw+json"
    ]).decode("ascii").splitlines()
    if pointer != ["version https://git-lfs.github.com/spec/v1", f"oid sha256:{digest}", f"size {size}"]:
        raise ValueError(f"Unexpected Git LFS pointer for {name}")
    host = "https://media.githubusercontent.com"
    url = f"{host}/media/{REPO}/{COMMIT}/{name}"
    agent = "GirsuResearch/1.0 (academic metadata use)"
    header = {"User-Agent": agent, "Accept-Encoding": "identity"}
    robots = requests.get(f"{host}/robots.txt", headers=header, timeout=30, allow_redirects=False)
    delay = 4
    if robots.status_code not in (404, 410):
        if robots.status_code != 200 or "<html" in robots.text.lower():
            raise PermissionError("Unable to check media host robots policy")
        rules = RobotFileParser()
        rules.parse(robots.text.splitlines())
        for client in (agent, "ChatGPT-User", "OAI-SearchBot", "GPTBot", "*"):
            if not rules.can_fetch(client, url):
                raise PermissionError(url)
            delay = max(delay, rules.crawl_delay(client) or 0)
    time.sleep(delay)
    with requests.get(url, headers=header, timeout=120, stream=True, allow_redirects=False) as response:
        if response.status_code != 200:
            raise OSError(f"{response.status_code} for {url}")
        yield response.raw
    time.sleep(delay)


def selected(stream, section, wanted):
    """Never keep the full input on disk. Check the source before returning any result."""
    raw = DigestReader(stream)
    matches = []
    count = 0
    with gzip.GzipFile(fileobj=raw) as src:
        for count, line in enumerate(src, 1):
            # Literal museum fields of the fixed archives. Check the expected
            # full result set below as well as both archive checksums.
            if b'"museum": {"id": 95,' not in line and b'"museum": {"id": 2595,' not in line:
                continue
            row = json.loads(line)
            if inventory(row) in wanted:
                matches.append(row)
    if (raw.sha.hexdigest(), raw.size, count) != ARCHIVES[section]:
        raise ValueError(f"Failed full source audit of {source_name(section)}")
    return matches


def acquisition(value):
    if not value:
        return None
    match = re.fullmatch(r"Поступил в ([0-9]{4}) г\. Приобретен у частного лица", value)
    if match:
        return "Acquired from a private owner in " + match[1]
    return ACQUISITIONS[value]


def form(record):
    name = record["name"].lower()
    if name in ("конверт", "фрагмент конверта"):
        return "envelope"
    if "клинописн" in name and "табличк" in name:
        return "tablet in envelope" if "в конверте" in name else "tablet"
    raise ValueError(f"Unknown object type in {record['invNumber']}")


def evidence(record, section, target):
    pid, token, full = target
    key = inventory(record)
    if key is None:
        raise ValueError("Invalid source inventory")
    owner, number = key
    title = OWNERS[owner][0]
    if record.get("periodStr") not in PERIODS or record["typology"]["id"] != section:
        raise ValueError(f"Unexpected source context for {token}")
    if record.get("statusId") != 6 or record.get("publicationLimit") or record.get("exportRestricted"):
        raise ValueError("Unexpected restricted source")
    inventory_no = record["invNumber"]
    ids = [{"scheme": scheme, "value": str(record[field])} for scheme, field in (
        ("goskatalog", "regNumber"), ("goskatalog_internal", "id"),
        ("goskatalog_gik", "gikNumber"))]
    urls = []
    for image in record.get("images", ()):
        url = image.get("url") or ""
        if (image.get("deleted") or image.get("location") not in ("public", None) or
                not re.fullmatch(r"https?://goskatalog\.ru/muzfo-imaginator/rest/images/original/[0-9]+", url)):
            raise ValueError(f"Unexpected image locator for {inventory_no}")
        urls.append(dict(kind="image", url=url, status="asserted", credit=title,
                         rights="Image rights retained by the contributing museum.",
                         access="Catalogue image URL from the 2021 export. Availability unchecked.",
                         inventory=inventory_no))
    name = record["name"].lower()
    preservation = "fragment" if name.startswith("фрагмент ") else None
    document = None
    columns = None
    if name.endswith(": хозяйственный документ"):
        document = "economic document"
    elif name.endswith(": правовой документ"):
        document = "legal document"
    if owner == HERMITAGE and number == 14465:
        if not all(token in name for token in ("лицевой стороне пять граф", "обороте четыре строки", "в двух графах")):
            raise ValueError("Review description of ДВ-14465")
        columns = dict(obverse=5, reverse=2, reverse_lines=4)
    if owner == PUSHKIN and number == 1327:
        if not all(token in record["description"] for token in (
                "Заемная расписка", "мука и хлеб", "Лицевая сторона", "попорчена")):
            raise ValueError("Review description of I.2.б 1327")
        preservation = "Obverse damaged"
        document = "loan receipt (flour and bread)"
    material = record.get("technologies") or []
    if len(material) > 1:
        raise ValueError("Check multiple material labels")
    obj = compact(dict(
        collection=title, museum_no=inventory_no, artifact_type=form(record),
        dimensions=record["dimStr"], material=material[0] if material else None,
        acquisition=acquisition(record.get("obtainingSource")), preservation=preservation,
    ))
    issues = []
    place = record["productionPlace"]
    if "Умма" in place:
        issues.append(dict(kind="production_place_review", detail=(
            "The state catalogue gives Umma as the place of production. "
            "CDLI catalogues the record under Girsu. These fields describe different contexts.")))
    if pid == "P121373":
        issues.append(dict(kind="cast_group_member", detail=(
            "Only the Hermitage member is described. Firth 2015, Table 1, n. iv, leaves its role open.")))
    details = compact(dict(
        dataset=DATA, retrieved=OBSERVED, source_sha256=ARCHIVES[section][0],
        record_sha256=hashlib.sha256(encode(record)).hexdigest(),
        source_file=source_name(section), source_museum_id=str(owner[0]), source_museum_code=owner[1],
        cdli_inventory=token, scope="component" if full != token else "object",
        production_place=place, period=record["periodStr"], gik_date=record.get("gikDate"),
        catalogue_registration=record.get("regDate"), ext_exhibit_id=record.get("extExhibitId"),
        columns=columns, catalogue_document_type=document,
    ))
    basis = "Exact inventory number in the museum's cuneiform series, with compatible object type and period"
    if pid == "P121373":
        basis = "Explicit Erm 04119 member of the CDLI and Firth cast group, matching Hermitage inventory"
    return compact(dict(
        source="europe_goskatalog", source_id=pid, status="confirmed", basis=basis,
        url=f"https://github.com/{REPO}/blob/{COMMIT}/{source_name(section)}",
        identifiers=ids, object=obj, resources=urls, details=details, issues=issues,
    ))


def rows_for(wanted, sections):
    used = set()
    rows = []
    for section, records in sections.items():
        for record in records:
            key = inventory(record)
            if key not in wanted:
                continue
            if key in used:
                raise ValueError(f"Duplicate Russian inventory {record['invNumber']}")
            used.add(key)
            rows.append(evidence(record, section, wanted[key]))
    return sorted(rows, key=lambda row: (row["source_id"], row["object"]["museum_no"]))


def verify(rows):
    if len(rows) != 83 or len({r["source_id"] for r in rows}) != 82:
        raise ValueError("Unexpected number of Goskatalog matches")
    if len({r["identifiers"][0]["value"] for r in rows}) != len(rows):
        raise ValueError("Repeated Goskatalog registration")
    if len({r["details"]["record_sha256"] for r in rows}) != len(rows):
        raise ValueError("Repeated Goskatalog record")
    keys = sorted(r["details"]["record_sha256"] for r in rows)
    if hashlib.sha256("".join(keys).encode("ascii")).hexdigest() != SELECTION_SHA256:
        raise ValueError("Changed source selection requires review")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--input-dir", type=Path, default=Path("."), help="Local data_6.jsonl.gz and data_13.jsonl.gz")
    parser.add_argument("--cache", type=Path, help="Local cache directory for selected metadata, outside the repository")
    parser.add_argument("--download", action="store_true", help="Stream missing archives via GitHub LFS")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/europe_goskatalog.jsonl.gz")
    args = parser.parse_args()
    wanted = targets(read(args.cdli))
    path = args.cache / "goskatalog-selection.jsonl.gz" if args.cache else None
    sections = {section: [] for section in ARCHIVES}
    if path and path.exists():
        for record in read(path):
            sections[record["typology"]["id"]].append(record)
    else:
        for section in ARCHIVES:
            with archive(args.input_dir, section, args.download) as stream:
                sections[section] = selected(stream, section, wanted)
    rows = rows_for(wanted, sections)
    verify(rows)
    if path and not path.exists():
        write(path, (row for records in sections.values() for row in records))
    print(write(args.output, rows), "Goskatalog records")


if __name__ == "__main__":
    main()
