"""Reconcile the Louvre collection in the CDLI snapshot with Louvre object JSON."""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.request import HTTPRedirectHandler, Request, build_opener

if __package__:
    from .robots import parse_robots
else:
    from robots import parse_robots

BASE = "https://collections.louvre.fr/ark:/53355/"
TERMS = "https://collections.louvre.fr/en/page/cgu"
SOURCE = "Musée du Louvre, Collections"
DEPARTMENT = "Département des Antiquités orientales"
RIGHTS = "Photograph subject to Musée du Louvre terms §4.1.1.2. See " + TERMS
INPUTS = Path(__file__).with_name("louvre_arks.txt")
AGENT = "GirsuResearch/1.0 (academic catalogue reconciliation)"
ROBOTS = "https://collections.louvre.fr/robots.txt"
INTERVAL = 3


def inventory(value):
    """Preserve suffixes and ambiguity, strip padding in simple inventory numbers."""
    match = re.fullmatch(r"(AO|MNB|Sb)\s+0*(\d+)\s*([a-zA-Z]?)", value.strip())
    if match:
        return f"{match[1]} {match[2]}{match[3].lower()}"
    return value.strip()


def load_cdli(path):
    records = defaultdict(list)
    with gzip.open(path, "rt", encoding="utf-8") as file:
        for line in file:
            item = json.loads(line)
            if any(c["collection_id"] == 647 for c in item["collections"]):
                records[inventory(item["museum_no"])].append(item)
    return records


def compact(data):
    return {k: v for k, v in data.items() if v not in (None, "", [], {})}


def publication(ref, ark, index):
    locator = ref.get("bibliographyDetail")
    result = {
        "key": f"louvre:{ark}:bibliography:{index}",
        "type": "comparison" if ref.get("comparison") else "bibliography",
        "citation": ref.get("bibliographyRef"),
        "reference": locator,
        "year": ref.get("bibliographyDate"),
    }
    if locator and re.fullmatch(r"DAS \d+", locator):
        result["designation"] = locator
        result["type"] = "edition"
    return compact(result)


def photograph(image):
    label = image.get("type") or ""
    words = set(re.findall(r"\w+", label.casefold()))
    faces = {side for word, side in (("avers", "obverse"), ("recto", "obverse"),
                                    ("verso", "reverse"), ("revers", "reverse")) if word in words}
    face = faces.pop() if len(faces) == 1 else None
    return compact({
        "kind": "photo", "url": image["urlImage"], "credit": image.get("copyright"),
        "rights": RIGHTS, "position": image.get("position"), "label": label, "face": face,
    })


RULERS = {"Ur-Namma": "Ur-Namma", "Šulgi": "Shulgi", "Amar-Suen": "Amar-sin",
          "Šū-Suen": "Shu-Sin", "Ibbi-Suen": "Ibbi-Sin"}


def attribution_review(item, labels):
    """Compare explicit catalogue attributions without inferring dates from year ranges."""
    date = item.get("dates_referenced") or ""
    ruler = RULERS.get(date.partition(".")[0])
    named = set(RULERS.values()) | {"Ur-Bau", "Gudea"}
    different_ruler = (ruler and not any(ruler in text for text in labels)
                        and any(name in text for text in labels for name in named))
    period = (item.get("period") or {}).get("name")
    different_period = period == "Ur III" and labels and all(
        text.startswith(("Dynastique archaïque", "Larsa :", "Akkad", "1ère dynastie de Babylone"))
        for text in labels)
    if different_ruler or different_period:
        return {"kind": "louvre_attribution_difference",
                "detail": f"CDLI {date or period} and Louvre {' / '.join(labels)}. "
                          "The attribution requires separate review from the inventory."}


def drehem_concordance(item, data, labels):
    """Check the three tablets with matching publication and ruler but a competing findspot."""
    mark = inventory(item["museum_no"])
    ruler = RULERS.get((item.get("dates_referenced") or "").partition(".")[0])
    links = {r["external_resource_key"] for r in item.get("external_resources", ())
             if r.get("external_resource_id") == 259}
    if (not ruler or "Ur III : " + ruler not in labels or links - {data["arkId"]}
            or (item.get("artifact_type") or {}).get("artifact_type") != "tablet"
            or data.get("title") not in {"tablette", "tablette ; scellement"}):
        return
    designation = item.get("designation")
    refs = {r.get("bibliographyDetail") for r in data["bibliography"] if not r.get("comparison")}
    if (mark == "AO 3636" and links and designation == "RA 008, 087, AO 3636"
            and "p. 87 note 1, RA 8, 87, note 1" in refs):
        return "CDLI Louvre key, RA 8 p. 87"
    catalogue = {n["value"] for n in data["objectNumber"] if n["type"] == "Numéro catalogue"}
    plate = {"AO 5497": "TCL 2, pl.10", "AO 5511": "TCL 2, pl.22"}.get(mark)
    if (plate and plate in refs and designation == "TCL 02, " + mark[3:]
            and "TCL 2," + mark[3:] in catalogue):
        return "TCL 2 " + mark[3:]


def evidence(item, data, digest, component=False, joined=False, alternate=False, uncertain=False):
    ark = data["arkId"]
    url = BASE + ark
    if data["url"] != url or data["collection"] != DEPARTMENT:
        raise ValueError(f"Unexpected Louvre source {ark}")
    numbers = data["objectNumber"]
    primary = [n["value"] for n in numbers if n["type"] == "Numéro principal"]
    museum_no = inventory(item["museum_no"])
    expected = inventory(primary[0]) if len(primary) == 1 else None
    if component and expected and re.fullmatch(r"AO \d+[ab]", expected):
        expected = expected[:-1]
    if joined:
        parts = [inventory(s) for s in re.split(r"\s*[+&]\s*", museum_no)]
        if expected not in parts:
            raise ValueError(f"Wrong component {ark}")
        expected = museum_no
    if alternate:
        other = [inventory(n["value"]) for n in numbers if n["type"] == "Autre numéro d'inventaire"]
        if museum_no in other:
            expected = museum_no
    if uncertain:
        expected = museum_no
    if museum_no != expected:
        raise ValueError(f"Inventory mismatch {ark}")
    excavation = [n["value"] for n in numbers if n["type"] == "N° de fouille"]
    description = data.get("description") or ""
    condition = re.search(r"(?mi)^[éE]tat de l['’](?:oe|œ)uvre\s*:\s*([^\r\n]+)", description)
    obj = compact({
        "museum_no": primary[0], "excavation_no": "; ".join(excavation),
        "collection": "Musée du Louvre", "department": data["collection"],
        "dimensions": data.get("dimension"), "material": data.get("materialsAndTechniques"),
        "provenience": data.get("placeOfDiscovery"), "acquisition": data.get("acquisitionDetails"),
        "description": description, "type": data.get("title"),
        "preservation": condition[1].strip() if condition else None,
        "current_location": data.get("currentLocation"),
        "owner": data.get("ownedBy"), "held_by": data.get("heldBy"),
        "previous_owner": data.get("previousOwner"), "inscriptions": data.get("inscriptions"),
        "date_created": data.get("dateCreated"), "date_discovered": data.get("dateOfDiscovery"),
        "place_created": data.get("placeOfCreation"), "provenance": data.get("provenance"),
        "history": data.get("objectHistory"), "shape": data.get("shape"),
    })
    refs = data.get("bibliography", [])
    basis = "Principal inventory in Louvre and CDLI collection 647"
    if joined:
        basis = "Louvre principal inventory named in CDLI composite inventory"
    elif alternate:
        basis = "Louvre alternate inventory in CDLI collection 647"
    elif component:
        basis += " (lettered component)"
    issues = []
    designation = re.fullmatch(r"DAS (\d+)", item.get("designation") or "")
    das = {int(designation[1])} if designation else set()
    for ref in item.get("publications", []):
        locator = ref.get("exact_reference")
        if (ref.get("publication") or {}).get("designation") == "DAS" and str(locator).isdigit():
            das.add(int(locator))
    if component and not das:
        raise ValueError(f"Component without DAS cross-check {ark}")
    if das:
        codes = [int(m[1]) for ref in refs
                 if (m := re.fullmatch(r"DAS (\d+)", ref.get("bibliographyDetail") or ""))]
        if das.intersection(codes):
            basis += " + matching DAS locator"
        elif component:
            raise ValueError(f"Missing component locator {ark}")
        elif codes:
            issues.append({"kind": "edition_disagreement", "detail": "CDLI DAS " + ", ".join(map(str, sorted(das))) +
                           " vs Louvre DAS " + ", ".join(map(str, codes))})
    if component and item["artifact_type"]["artifact_type"] != "tablet & envelope":
        issues.append({"kind": "component_scope", "detail": item["museum_no"] + " lacks component suffix"})
    if joined and any(part not in {inventory(n["value"]) for n in numbers} for part in parts):
        issues.append({"kind": "component_scope", "detail": "Component of " + item["museum_no"]})
    uncertain_part = uncertain and museum_no != "AO 02436bis ?"
    if uncertain:
        basis = "Partial inventory and matching publication"
        kind = "component_scope" if uncertain_part else "inventory_suffix"
        issues.append({"kind": kind, "detail": "CDLI " + item["museum_no"] + " vs Louvre " + primary[0]})
    status = "candidate" if issues else "confirmed"
    place = data.get("placeOfDiscovery") or ""
    labels = [d["text"] for d in obj.get("date_created", ()) if d.get("text")]
    if place and not re.search(r"Tello|Girsu", place, re.I):
        issues.append({"kind": "findspot_review", "detail": "CDLI Girsu vs Louvre " + place})
    if re.search(r"Drehem|Nippur|Uruk|Umma|Adab|Babylone|Suse", place, re.I):
        locator = (place == "Drehem" and not (alternate or component or joined or uncertain)
                   and drehem_concordance(item, data, labels))
        if locator:
            basis += f" + {locator} and matching ruler. Findspot disputed."
            obj["provenience_status"] = "candidate"
        else:
            status = "candidate"
    if issue := attribution_review(item, labels):
        issues.append(issue)
    if "probablement double emploi" in (data.get("description") or ""):
        # A note about a secondary number on this object is not a
        # rejection of the principal inventory or the whole record.
        for n in numbers:
            if (n["type"] == "Autre numéro d'inventaire" and len(primary) == 1
                    and f"{primary[0]} et {n['value']} inscrits par erreur" in data["description"]):
                issues.append(dict(kind="possible_duplicate_mark", value=n["value"],
                    detail=f"The Louvre records {primary[0]} and {n['value']} on one tablet and "
                           "considers the second number a probable duplicate entered in error."))
    details = compact({
        "scope": "component" if component or joined or uncertain_part else None,
        "attribution": SOURCE, "updated": data.get("modified ") or data.get("modified"),
        "license": "Etalab Open Licence (entry text only)", "terms": TERMS,
        "metadata_url": url + ".json", "sha256": digest, "numbers": numbers,
        "index": data.get("index"), "related_work": data.get("relatedWork"),
        "historical_context": data.get("historicalContext"), "exhibitions": data.get("exhibition"),
        "onomastics": data.get("onomastics"), "names_and_titles": data.get("namesAndTitles"),
    })
    return compact({
        "source_id": f"P{item['id']:06d}", "source": "louvre", "url": url,
        "status": status, "basis": basis,
        "identifiers": [{"scheme": "louvre", "value": ark, "url": url}],
        "object": obj, "resources": [photograph(image) for image in data.get("image", [])],
        "publications": [publication(ref, ark, i) for i, ref in enumerate(refs)],
        "issues": issues, "details": details,
    })


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PermissionError(f"Unexpected redirect from {req.full_url} ({code})")


def download_bytes(url):
    req = Request(url, headers={"User-Agent": AGENT})
    with build_opener(NoRedirect()).open(req, timeout=40) as response:
        if response.status != 200 or response.geturl() != url:
            raise PermissionError(f"Unexpected Louvre response at {url}")
        return response.read()


def policy():
    body = download_bytes(ROBOTS)
    if b"<html" in body.lower() or not body.strip():
        raise PermissionError(f"Check Louvre access policy at {ROBOTS}")
    return parse_robots(body)


def check_access(rules, url):
    if not re.fullmatch(re.escape(BASE) + r"cl\d{9}\.json", url):
        raise ValueError(f"Expected a Louvre entry JSON URL, got {url}")
    for agent in ("*", AGENT, "GPTBot", "ChatGPT-User", "OAI-SearchBot"):
        rate = rules.request_rate(agent)
        if (not rules.can_fetch(agent, url) or (rules.crawl_delay(agent) or 0) > INTERVAL
                or rate and rate.seconds > INTERVAL * rate.requests):
            raise PermissionError(f"Check access and request interval at {url}")


def fetch(url, path, rules=None):
    check_access(rules if rules is not None else policy(), url)
    time.sleep(INTERVAL)
    payload = download_bytes(url)
    if json.loads(payload)["url"] + ".json" != url:
        raise ValueError(f"Wrong catalogue entry at {url}")
    path.write_bytes(payload)


def partial_matches(records, key, data, digest):
    """Keep ambiguous crosswalks as candidates with an independent locator."""
    refs = {r.get("bibliographyDetail") for r in data["bibliography"]}
    if key == "AO 2436" and "DAS 287" in refs:
        targets = ["AO 02436bis ?"]
    elif key == "AO 13003" and "FT 2, pl.XLV" in refs:
        targets = ["AO 13003a", "AO 13003b"]
    elif key in {"AO 3298a", "AO 3298b"} and "E3/2.1.4.13" in refs:
        targets = ["AO 03298a/b"]
        if key == "AO 3298a":
            targets.append("AO 03298a/g")
    else:
        return []
    return [evidence(records[target][0], data, digest, uncertain=True)
            for target in targets if len(records.get(target, [])) == 1]


def review_components(item, rows):
    """Confirm a named part only with the checked inventory and edition together."""
    rows = sorted(rows, key=lambda row: row["object"]["museum_no"])
    for row in rows:
        issues = {i["kind"] for i in row.get("issues", ())}
        if row["object"].get("provenience") == "Irak = Mésopotamie":
            issues.discard("findspot_review")  # Broad museum location, retained for review.
        if (row["status"] != "candidate" or row["details"].get("scope") != "component"
                or issues != {"component_scope"}):
            return
    labels = [(r["object"]["museum_no"], r["object"].get("type")) for r in rows]
    refs = [{p.get("reference") for p in r.get("publications", ()) if p["type"] != "comparison"}
            for r in rows]
    fields = [r["object"].get("excavation_no") for r in rows]
    mark = item["museum_no"], item.get("designation"), item.get("accession_no")
    if (mark == ("AO 00447+ AO 00448", "DAS 013", "AOTc 013")
            and labels == [("AO 447", "cachet"), ("AO 448", "scellement ; tablette")]
            and fields == ["AOTc 13", "AOTc 13"] and all("DAS 13" in group for group in refs)):
        basis = "CDLI names both inventories. Both museum entries give DAS 13 and AOTc 13."
    elif (mark == ("AO 27549", "DAS 363", "AOTc 363")
          and labels == [("AO 27549 A", "enveloppe de tablette"), ("AO 27549 B", "tablette")]
          and fields[0] == "AOTc 363" and all({"DAS 363", "T. 198"} <= group for group in refs)):
        basis = ("Louvre A and B share DAS 363 and T. 198. The envelope gives the AOTc 363 "
                 "number of the unsuffixed CDLI record.")
    elif (mark == ("AO 27907 & AO 27910", "RIME 3/2.01.02.011, ex. 04a-b", None)
          and labels == [("AO 27907", "figurine de fondation"), ("AO 27910", "tablette de fondation")]
          and {"E3/2.1.2.11", "NBW Šulgi 15 B"} <= refs[0]
          and {"E3/2.1.2.11", "NBW Šulgi 15 A"} <= refs[1]):
        basis = ("CDLI names both inventories in RIME 3/2.01.02.011 ex. 04a-b. Both cite "
                 "E3/2.1.2.11 and have distinct entries at NBW Šulgi 15.")
    elif (mark == ("AO 00036 + Ist EŞEM 00438", "RIME 3/2.01.02.055, ex. 01", None)
          and labels == [("AO 36", "statue")] and {"E3/2.1.2.55", "p. 222, n. 354"} <= refs[0]):
        basis = ("The Louvre entry for AO 36 cites E3/2.1.2.55 and Parrot p. 222 n. 354. "
                 "Only the AO component of CDLI's joined inventory is identified here.")
    else:
        return
    for row in rows:
        row.update(status="confirmed", basis=basis)


def build(records, arks, cache, download=False):
    matches = defaultdict(list)
    parts = defaultdict(list)
    rules = None
    for key in records:
        if "+" in key or "&" in key:
            for part in re.split(r"\s*[+&]\s*", key):
                parts[inventory(part)].append(key)
    for ark in arks:
        if not re.fullmatch(r"cl\d{9}", ark):
            raise ValueError(f"Invalid ARK {ark}")
        path = cache / f"{ark}.json"
        if not path.exists() and download:
            if rules is None:
                rules = policy()
            fetch(BASE + ark + ".json", path, rules)
        payload = path.read_bytes()
        data = json.loads(payload)
        if data["arkId"] != ark:
            raise ValueError(f"Wrong cached ARK {ark}")
        for num in data["objectNumber"]:
            number = inventory(num["value"])
            if num["type"] == "Numéro principal":
                matches[number].append((data, hashlib.sha256(payload).hexdigest(), False))
            elif num["type"] == "Autre numéro d'inventaire" and number in records:
                matches[number].append((data, hashlib.sha256(payload).hexdigest(), True))
    results = []
    for key, sources in matches.items():
        component = bool(re.fullmatch(r"AO \d+[ab]", key) and key not in records and key[:-1] in records)
        target = key[:-1] if component else key
        joined = key not in records and len(parts[key]) == 1
        if joined:
            target = parts[key][0]
        if target not in records:
            if len(sources) == 1:
                data, digest, _ = sources[0]
                results.extend(partial_matches(records, key, data, digest))
            continue
        if len(sources) == 1 and len(records[target]) == 1:
            data, digest, alternate = sources[0]
            results.append(evidence(records[target][0], data, digest, component=component,
                                    joined=joined, alternate=alternate))
        else:
            print("Ambiguous", key, [d["arkId"] for d, _, _ in sources])
    candidates = defaultdict(list)
    for row in results:
        if row["details"].get("scope") == "component":
            candidates[row["source_id"]].append(row)
    for group in records.values():
        for item in group:
            if rows := candidates.get(f"P{item['id']:06d}"):
                review_components(item, rows)
    return sorted(results, key=lambda row: (row["source_id"], row["url"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--download", action="store_true", help="Download missing entry JSON only")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    rows = build(load_cdli(args.cdli), INPUTS.read_text().split(), args.cache, args.download)
    with args.output.open("wb") as file, gzip.GzipFile(fileobj=file, mode="wb", filename="", mtime=0) as archive:
        for row in rows:
            archive.write((json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode())
    print(len(rows), "entries")


if __name__ == "__main__":
    main()
