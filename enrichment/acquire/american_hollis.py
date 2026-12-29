"""Validate a curated CDLI publication → HOLLIS catalogue crosswalk."""
import argparse
import json
from pathlib import Path
if __package__:
    from .american import public_get
else:
    from american import public_get


# Matches reviewed against titles, editions, parts, contributors and series.
# One catalogue record can describe a set of volumes.
LINKS = {
    "990003121700203941": ['23330'],  # MVN 11
    "990003766320203941": ['1660995', '1741846', '1660857'],  # CBT 2, CBT 1, CBT 3
    "990005180920203941": ['16269'],  # DAS
    "990006833130203941": ['111260'],  # Waetzoldt, UNT
    "990007884680203941": ['21277'],  # MVN 4
    "990008198970203941": ['21545'],  # MVN 5
    "990010312910203941": ['22961'],  # MVN 9
    "990013704860203941": ['1658786'],  # SVS 1/1
    "990016144150203941": ['11774'],  # AUCT 3
    "990017741420203941": ['1648732'],  # RTC
    "990019487350203941": ['39028'],  # TCS 1
    "990022888420203941": ['25571'],  # MVN 15
    "990028868920203941": ['24972'],  # MVN 14
    "990035019030203941": ['52942', '1649633'],  # NG 2, NG 1
    "990035165590203941": ['42566'],  # TUT
    "990037359510203941": ['38258'],  # SAT 1
    "990038602570203941": ['8213'],  # Amherst
    "990039057340203941": ['7574'],  # ABTR
    "990048078750203941": ['22257', '21834'],  # MVN 7, MVN 6
    "990052118330203941": ['17304'],  # HLC
    "990054103980203941": ['62024', '18242', '17906', '18567', '57991'],  # ITT 4, ITT 3, ITT 2, ITT 5, ITT 1
    "990055000250203941": ['36573'],  # SET
    "990058758640203941": ['42899'],  # UCP 9/2
    "990061795840203941": ['43123'],  # UDT
    "990063205030203941": ['20360'],  # MVN 1
    "990063215400203941": ['9059'],  # AnOr 45
    "990063216370203941": ['13235'],  # Berens
    "990070959930203941": ['53197'],  # Kennelmen
    "990075474040203941": ['1645537'],  # RIME 3/2
    "990083376240203941": ['49586', '51578'],  # SAT 2, SAT 3
    "990088566200203941": ['1660500'],  # CBCY 3
    "990095488290203941": ['100007'],  # CM 26
    "990098519150203941": ['111214'],  # Nisaba 10
    "990098530470203941": ['54456'],  # Nisaba 7
    "990114282310203941": ['153172'],  # Nisaba 17
    "990122480380203941": ['19883'],  # Michalowski Letters
    "990123603340203941": ['137939'],  # Nisaba 18
    "990143526960203941": ['100317'],  # BPOA 6
    "990143526970203941": ['101321'],  # BPOA 7
    "99153732800403941": ['30383'],  # OTR
    "99155270947203941": ['17696'],  # STH 2 = HSS 4
    "99156175574403941": ['234847'],  # Nisaba 33
}


def first(value):
    return value[0] if isinstance(value, list) else value


def string(value):
    value = first(value)
    return (value.get("#text", "") if isinstance(value, dict) else str(value or "")).strip()


def entry(key, item):
    identifier = item["recordInfo"]["recordIdentifier"]
    if identifier.get("@source") != "MH:ALMA" or identifier.get("#text") != key:
        raise ValueError(f"Unexpected LibraryCloud identifier for {key}")
    url = f"https://id.lib.harvard.edu/alma/{key}/catalog"
    if url not in str(item.get("relatedItem")):
        raise ValueError(f"Missing HOLLIS permalink for {key}")
    title = first(item["titleInfo"])
    parts = [string(title.get(k)) for k in ("nonSort", "title", "partNumber", "partName", "subTitle")]
    return {"kind": "library_catalogue", "url": url, "title": " ".join(filter(None, parts))}


def build(cache):
    cache.mkdir(parents=True, exist_ok=True)
    links = {}
    for key, ids in LINKS.items():
        p = cache / f"{key}.json"
        if not p.exists():
            result = public_get(f"https://api.lib.harvard.edu/v2/items/{key}.json", delay=2)
            item = result.json()
            entry(key, item)
            p.write_text(json.dumps(item, ensure_ascii=False), encoding="utf-8")
        item = json.loads(p.read_text(encoding="utf-8"))
        for pub_id in ids:
            links.setdefault(pub_id, []).append(entry(key, item))
    return links


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(build(args.cache / "alma"), ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
