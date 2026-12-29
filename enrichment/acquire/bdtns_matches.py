"""Narrow work identifications for BDTNS citations with independent evidence."""
from __future__ import annotations

from collections import defaultdict
import csv
from functools import lru_cache
import hashlib
from pathlib import Path
import re

from ..common import ROOT, read


TABLE = Path(__file__).with_suffix(".tsv")
EVIDENCE = ROOT / "evidence"
PAGE_RANGES = {
    "bdtns:B005858": (269, 291), "bdtns:B006748": (148, 171),
    "bdtns:B000647": (85, 120), "bdtns:B006391": (136, 142),
}


@lru_cache(maxsize=1)
def authorities():
    """Only apply a reviewed rule to the exact bibliography and external record."""
    path = EVIDENCE / "bibliography.jsonl.gz"
    if not path.exists():
        return {}
    with TABLE.open(encoding="utf-8") as src:
        rules = {r["work"]: r for r in csv.DictReader(src, delimiter="\t")}
    result = {}
    for work in read(path):
        key = work["key"]
        rule = rules.get(key)
        if not rule or work["status"] != "confirmed":
            continue
        if hashlib.sha256(work["citation"].encode()).hexdigest() != rule["sha256"]:
            continue
        for record in work["details"]["records"]:
            if record["ref"] == rule["authority"] and record["scope"] == "work":
                result[key] = dict(rule, url=record["url"], citation=work["citation"])
    return result


@lru_cache(maxsize=1)
def crosswalk():
    """Index the small set of reviewed CDLI works and their item locators."""
    keys = {r["cdli"] for r in authorities().values() if r["cdli"]}
    paths = [EVIDENCE / (label + ".jsonl.gz") for label in ("work_links", "cdli_works", "cdli")]
    if not all(p.is_file() for p in paths):
        return {}, {}, {}
    links = {(r["key"], r["target"]):r["relation"] for r in read(paths[0])
             if r["key"] in keys and r["status"] in ("asserted", "confirmed")}
    works = {r["key"]: r for r in read(paths[1]) if r["key"] in keys and r["status"] == "confirmed"}
    items = defaultdict(list)
    for row in read(paths[2]):
        for pub in row.get("publications", ()):
            if pub.get("key") in keys and pub.get("status", "asserted") in ("confirmed", "asserted"):
                items[row["source_id"], pub["key"]].append((row, pub))
    return links, works, items


def agrees(rule, reference, pub, museum):
    """Compare each locator within its own bibliographic convention."""
    mode = rule["match"]
    value = pub.get("reference") or ""
    if mode == "item":
        return reference.isdecimal() and value.isdecimal() and int(reference) == int(value)
    if mode == "numbered":
        m = re.fullmatch(r"p\. (\d+) no\. (\d+)", reference)
        return bool(m and value.isdecimal() and int(m[2]) == int(value)
                    and (rule["work"] != "bdtns:B005762" or 11 <= int(m[1]) <= 19))
    if mode == "museum":
        m = re.fullmatch(r"p\. (12[789]) (BM 0*[1-9]\d*)", reference)
        return bool(m and museum == m[2] and value in (m[1], reference))
    if mode == "pages":
        return (bool(re.fullmatch(r"p\. \d+(?:, \d+)*", reference))
                and reference == value.replace(", p. ", ", "))
    if mode == "note":
        return reference == "8" and pub["designation"] == "NABU 1997:8"
    if mode == "page_item":
        m = re.fullmatch(r"p\. (\d+) no\. (\d+)", reference)
        return bool(m and value == f"{m[1]}, {m[2]}")
    if mode == "page_label":
        return reference == "p. 172" and pub["designation"] == "CRRAI 40, 172"
    return False


def corroboration(row, rule, reference):
    pid, key = row["source_id"], rule["cdli"]
    links, works, items = crosswalk()
    relation = links.get((key, rule["work"]))
    expected = "part_of" if rule["work"] in ("bdtns:B000903", "bdtns:B000841") else "same_work"
    if key not in works or not relation or not relation.startswith(expected):
        return
    matches = items.get((pid, key), ())
    if len(matches) != 1:
        return
    cdli, pub = matches[0]
    bid = next((i["value"] for i in row.get("identifiers", ()) if i["scheme"] == "bdtns"), None)
    if not bid:
        return
    proof = dict(source_id=pid, link_id=pub["link_id"], cdli_key=key,
                 cdli_url=works[key]["url"], cdli_designation=pub["designation"])
    if pub.get("reference"):
        proof["cdli_reference"] = pub["reference"]
    if row["basis"] == "reciprocal catalogue links":
        if not any(i["scheme"] == "bdtns" and i["value"] == bid for i in cdli.get("identifiers", ())):
            return
    elif (key == "cdli:35297" and "matching inventory number (verified CDLI redirect" in row["basis"]
          and pid in row["details"].get("redirected_p_ids", {}).values()):
        proof["redirected_p_ids"] = row["details"]["redirected_p_ids"]
    else:
        return
    if agrees(rule, reference, pub, cdli.get("object", {}).get("museum_no")):
        return proof


def same_entry(row, pub, mode):
    """Allow a work to be identified without attesting the remark's page."""
    label = pub["designation"]
    for direct in row.get("publications", ()):
        if (direct.get("key") != pub["key"] or direct.get("key_status") != "confirmed"
                or direct.get("status", "confirmed") != "confirmed"):
            continue
        if (mode == "volume" and pub.get("authors") in (None, "H. de Genouillac")
                and re.fullmatch(r"ITT (?:2|II)(?:/1)?, (?:p|pl)\. (?:[0-9]+|[IVX]+)", label)
                and re.match(r"ITT 2(?:/1)? ", direct["designation"])):
            return direct["designation"]
        if (mode == "same_item" and re.fullmatch(r"TCTI 1 \d+", label)
                and label == direct["designation"].partition(",")[0]):
            return direct["designation"]


def match(row, pub, *, remark=False):
    """Return a new citation only on a full match. Preserve source discrepancies."""
    if (row.get("status") != "confirmed" or pub.get("key_status") != "candidate"
            or pub.get("status") in ("candidate", "unresolved") or pub.get("key_scope")):
        return pub
    rule = authorities().get(pub.get("key"))
    if (not rule or pub.get("citation") != rule["citation"] or
            ", ".join(sorted(pub.get("key_issues", ()))) != rule["handled"]):
        return pub
    mode = rule["match"]
    proof = dict(key=rule["authority"], url=rule["url"], note=rule["note"], scope="work")
    if mode in ("volume", "same_item"):
        if not remark or not (direct := same_entry(row, pub, mode)):
            return pub
        proof.update(direct_designation=direct, source_id=row["source_id"])
    else:
        if pub.get("authors", "") != rule["author"] or pub.get("year", "") != rule["year"]:
            return pub
        if remark:
            if mode != "remark" or pub["designation"] not in rule["label"].split("|"):
                return pub
        elif pub.get("abbreviation") != rule["label"]:
            return pub
        elif rule["cdli"]:
            if not (anchor := corroboration(row, rule, pub.get("reference", ""))):
                return pub
            proof.update(anchor)
        elif mode == "range":
            low, high = PAGE_RANGES[pub["key"]]
            ref = pub.get("reference", "")
            if pub["key"] == "bdtns:B000647":
                ref = ref.removesuffix(" (as 18060!)")
            m = re.fullmatch(r"p\. (\d+(?:, \d+)*)(?: n\. \d+)?", ref)
            if not m or not all(low <= int(x) <= high for x in m[1].split(", ")):
                return pub
            proof["checked_page_range"] = [low, high]
        elif mode != "section" or pub.get("reference") not in ("§3.15", "§2.6"):
            return pub
    if "key_issues" in pub:
        proof["source_differences"] = pub["key_issues"]
    result = dict(pub, key_status="asserted", key_evidence=proof,
                  key_basis="Reviewed bibliography and " + ("CDLI locator on the same tablet"
                             if "link_id" in proof else "work identification only"))
    result.pop("key_issues", None)
    if pub["key"] == "bdtns:B000903":
        # The CDLI record names Capitani's part, while the B number covers
        # both contributions. Keep the two works independently searchable.
        work = crosswalk()[1][rule["cdli"]]
        result["container"] = {k: pub[k] for k in ("key", "key_status", "citation", "url", "key_basis")}
        result.pop("citation")
        result.update(key=work["key"], url=work["url"], title=work["title"], key_scope="part")
    return result
