"""Reconcile Girsu CDLI records with selected institutional catalogues."""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin, urlsplit

import requests

if __package__:
    from .robots import parse_robots
else:
    from robots import parse_robots

USER_AGENT = "Girsu-catalogue-reconciliation/1.0 (noncommercial research)"
RULES = {}


def records(path):
    if isinstance(path, list):
        yield from path
        return
    with gzip.open(path) as file:
        for record in map(json.loads, file):
            yield f"P{record['id']:06d}", record


def inputs(path):
    # One pass over the corpus. Retain the fields used for matching, without
    # inscriptions, nested bibliographies, contributors or image metadata.
    result = []
    collections = {6, 17, 32, 202, 221, 366, 383, 506, 516, 1166, 1185}
    publications = {8213, 15952, 15969, 16084, 17304, 17906, 19190, 19204, 42566, 110576, 234847, 1654421}
    for p, r in records(path):
        oi = [v for v in r.get("external_resources", []) if v["external_resource"]["abbrev"] == "OI"]
        if not (oi or r.get("museum_no") == "BM 093831"
                or any(c["collection_id"] in collections for c in r["collections"])
                or any(v["publication_id"] in publications for v in r["publications"])):
            continue
        row = {k: r[k] for k in ("id", "museum_no", "accession_no", "height", "width",
                                 "thickness", "dates_referenced") if k in r}
        row["collections"] = [{"collection_id": c["collection_id"]} for c in r["collections"]]
        row["publications"] = [{k: v[k] for k in ("publication_id", "exact_reference") if k in v}
                               for v in r["publications"]]
        row["external_resources"] = oi + [v for v in r.get("external_resources", [])
                                           if v.get("external_resource_id") == 92]
        row["seals"] = [{"seal_no": v["seal_no"]} for v in r.get("seals", []) if "seal_no" in v]
        if p == "P362379" or (p.startswith(("P517", "P518")) and pub_refs(r, 234847)):
            row.update({field: r[field] for field in ("designation", "inscription")})
        result.append((p, row))
    return result


def serialize(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def write(path, rows):
    with path.open("wb") as file, gzip.GzipFile(filename="", fileobj=file, mode="wb", mtime=0) as out:
        for p in sorted(rows):
            out.write((serialize({"source_id": p, **rows[p]}) + "\n").encode())
    print(path, len(rows), Counter(r["status"] for r in rows.values()))


def public_get(url, delay=1.5):
    """Check each destination before requesting a public catalogue record."""
    headers = {"User-Agent": USER_AGENT}
    for _ in range(4):
        address = urlsplit(url)
        if address.scheme != "https" or not address.hostname or address.username:
            raise ValueError(f"Unexpected catalogue address {url}")
        host = f"https://{address.netloc}"
        if host not in RULES:
            result = requests.get(host + "/robots.txt", timeout=45, headers=headers,
                                  allow_redirects=False)
            if result.status_code not in (200, 404, 410):
                raise ValueError(f"Cannot check {host} crawler policy ({result.status_code})")
            RULES[host] = parse_robots(result.content if result.status_code == 200 else "")
        rules = RULES[host]
        if not rules.can_fetch(USER_AGENT, url):
            raise ValueError(f"Disallowed catalogue address {url}")
        time.sleep(max(delay, rules.crawl_delay(USER_AGENT) or 0))
        result = requests.get(url, timeout=45, headers=headers, allow_redirects=False)
        if result.is_redirect:
            url = urljoin(url, result.headers["Location"])
            continue
        result.raise_for_status()
        return result
    raise ValueError("Too many catalogue redirects")


def fetch(url, path, extract, delay=1.5):
    if not path.exists():
        r = public_get(url, delay)
        if url.startswith(ISAC) and r.url == "https://isac-idb.uchicago.edu/index.php":
            result = {"redirect": r.url}
        else:
            result = extract(r.content)
        path.parent.mkdir(exist_ok=True, parents=True)
        path.with_suffix(".tmp").write_text(serialize(result), encoding="utf-8")
        path.with_suffix(".tmp").replace(path)
    return json.loads(path.read_text(encoding="utf-8"))


ISAC = "https://isac-idb.uchicago.edu/id/"
FIELDS = """AdmGUIDValue RegistrationNumber irn DimDimensions AccAccessionNumberLocal
ProMaterials InsScript InscMarkType DatDynasty ProSiteLevel1 ProCountry DatPeriod
ColClassification SitSiteName ProRegion InscMarkLanguage HasMultimedia
ResearchArchiveIrn RefPageFigurePlate MulMultiMediaRef MulMimeFormat
MulAdmPublishWebNoPassword MultimediaFileType""".split()


def isac_facts(content):
    result = json.JSONDecoder().raw_decode(content.decode().split("var SolrResult = ", 1)[1])[0]["response"]
    if result["numFound"] != 1:
        raise ValueError(f"Expected one ISAC object, got {result['numFound']}")
    doc, = result["docs"]
    facts = {k: doc[k] for k in FIELDS if doc.get(k)}
    for note in doc.get("NteNotes0", []):
        if not note.startswith("Collection:"):
            continue
        for key in ["Sealed", "Acquisition", "Period", "Reign", "Regnal Year", "Month", "Day", "City", "Provenience"]:
            m = re.search(rf", {key}: ([^,]{{1,32}}),", note)
            if m:
                facts.setdefault("old_register", {})[key] = m[1]
    return facts


def isac_keys(path):
    for p, r in records(path):
        for link in r.get("external_resources", []):
            if link["external_resource"]["abbrev"] == "OI":
                guid = link["external_resource_key"]
                if not re.fullmatch("[a-f0-9-]{36}", guid):
                    raise ValueError(guid)
                yield p, r, guid


def compact(d):
    return {k: v for k, v in d.items() if v not in (None, "", [], {})}


def one(values):
    return values[0] if values and len(values) == 1 else values


def issue(kind, detail):
    return {"kind": kind, "detail": detail}


def isac_number(value):
    m = re.fullmatch(r"A0*([0-9]+[A-Z]?)", value.upper())
    return m[1] if m else None


def isac_row(record, guid, doc):
    url = ISAC + guid
    if "redirect" in doc:
        return {"source": "american_isac", "status": "unresolved", "url": url,
                "basis": "CDLI OI link redirected to search home",
                "issues": [issue("redirect", doc["redirect"])]}
    if doc["AdmGUIDValue"] != [guid]:
        raise ValueError(f"Unexpected ISAC ID for {guid}")
    raw = record.get("museum_no", "")
    values = re.findall(r"\bOIM (A[0-9]+[a-zA-Z]?)\b", raw)
    candidates = {isac_number(v) for v in values}
    registration = doc.get("RegistrationNumber", [])
    issues = []
    basis = "CDLI OI UUID"
    status = "asserted"
    if candidates.intersection(map(isac_number, registration)):
        basis += " and matching ISAC registration"
        status = "confirmed"
    elif candidates and registration:
        status = "candidate"
        issues.append(issue("registration_disagreement", raw))
    else:
        issues.append(issue("registration_unchecked", raw or "CDLI museum number absent"))
    if "+" in raw or "&" in raw:
        issues.append(issue("component_scope", "ISAC metadata may apply to only part of " + raw))
    legacy = doc.get("old_register", {})
    place = doc.get("ProSiteLevel1") or doc.get("SitSiteName")
    if place and not set(place) <= {"Telloh", "Tello", "Girsu"}:
        issues.append(issue("provenience_difference", "Compare ISAC site with CDLI Girsu"))
    old_place = legacy.get("Provenience")
    if old_place and old_place.strip(" ?").lower() not in ("girsu", "telloh", "tello", "unknown", "damaged"):
        issues.append(issue("legacy_provenience_difference", old_place))
    if any(v.upper() != "UR III" for v in doc.get("DatPeriod", [])):
        issues.append(issue("period_difference", "Compare ISAC dating with CDLI Ur III"))
    dimensions = one(doc.get("DimDimensions"))
    axes = [record.get(k) for k in ("height", "width", "thickness")]
    if all(axes) and isinstance(dimensions, str) and "+" not in raw:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*mm",
                         dimensions, re.I)
        if m and sorted(map(float, m.groups())) != sorted(map(float, axes)):
            issues.append(issue("dimensions_difference", "CDLI height, width, thickness (mm) " + ", ".join(map(str, axes))))
    resources = []
    if doc.get("HasMultimedia") == ["Yes"] and "Images" in doc.get("MultimediaFileType", []):
        resources.append({"kind": "image", "url": url, "credit": "ISAC, University of Chicago",
                          "rights": "https://isac.uchicago.edu/terms-of-use",
                          "access": "catalogue link only", "media_ids": doc.get("MulMultiMediaRef", [])})
    details = compact({
        "period": doc.get("DatPeriod"), "dynasty": doc.get("DatDynasty"),
        "script": doc.get("InsScript"), "language": doc.get("InscMarkLanguage"),
        "classification": doc.get("ColClassification"), "inscription_type": doc.get("InscMarkType"),
        "legacy_tablet_register": legacy, "region": doc.get("ProRegion"),
        "country": doc.get("ProCountry"), "research_archives_irn": doc.get("ResearchArchiveIrn"),
        "reference_locators": doc.get("RefPageFigurePlate")
    })
    return compact({
        "source": "american_isac", "url": url, "basis": basis, "status": status,
        "identifiers": [{"scheme": "isac_uuid", "value": guid, "url": url},
                        {"scheme": "isac_irn", "value": str(doc["irn"])}],
        "object": compact({"collection": "ISAC Museum, University of Chicago",
                           "museum_no": one(registration), "dimensions": dimensions,
                           "accession_no": one(doc.get("AccAccessionNumberLocal")),
                           "material": one(doc.get("ProMaterials")), "provenience": one(place)}),
        "details": details, "resources": resources, "issues": issues
    })


def isac(path, cache):
    groups = defaultdict(dict)
    occurrences = Counter()
    attached = defaultdict(set)
    for p, r, guid in isac_keys(path):
        occurrences[p, guid] += 1
        attached[guid].add(p)
        if guid not in groups[p]:
            data = fetch(ISAC + guid, cache / "isac" / (guid + ".json"), isac_facts)
            groups[p][guid] = isac_row(r, guid, data)
    rows = {}
    for p, objects in groups.items():
        components = list(objects.values())
        for guid, row in objects.items():
            peers = attached[guid] - {p}
            if peers:
                row.setdefault("issues", []).append(issue("shared_isac_uuid",
                    f"{guid} also linked to " + ", ".join(sorted(peers))))
            if occurrences[p, guid] > 1:
                row.setdefault("issues", []).append(issue("repeated_cdli_link", guid))
        if len(components) == 1:
            rows[p] = components[0]
            continue
        # A joined CDLI text can point at multiple museum records. Keep
        # dimensions, accessions, legacy notes and issues scoped to each.
        rows[p] = compact({
            "source": "american_isac", "status": "confirmed" if all(
                v["status"] == "confirmed" for v in components) else "candidate",
            "url": components[0]["url"], "basis": "Multiple component registrations under one CDLI number",
            "identifiers": [i for v in components for i in v.get("identifiers", [])],
            "resources": [i for v in components for i in v.get("resources", [])],
            "issues": [i for v in components for i in v.get("issues", [])],
            "details": {"components": [
                {k: v for k, v in component.items() if k not in {"source", "resources"}}
                for component in components
            ]}
        })
    return rows


MET = "https://collectionapi.metmuseum.org/public/collection/v1/objects/"
MET_OBJECTS = {"41.160.236": 323827, "11.217.20": 322464, "86.11.244": 321820}


def met_row(accession, data):
    if data["accessionNumber"] != accession or MET_OBJECTS[accession] != data["objectID"]:
        raise ValueError("Unexpected Met accession or ID")
    url = data["objectURL"]
    identifiers = [{"scheme": "met_object", "value": str(data["objectID"]), "url": url}]
    if data.get("objectWikidata_URL"):
        wd = data["objectWikidata_URL"]
        identifiers.append({"scheme": "wikidata", "value": wd.split("/")[-1], "url": wd})
    photos = [data["primaryImage"]] + data["additionalImages"]
    return compact({
        "source": "american_met", "status": "confirmed",
        "basis": "Met accession equals CDLI collection 506 museum number after removing MMA prefix",
        "url": url, "identifiers": identifiers,
        "object": compact({"museum_no": accession, "collection": "The Metropolitan Museum of Art",
                           "department": data["department"], "acquisition": data["creditLine"],
                           "material": data["medium"], "dimensions": data["dimensions"],
                           "provenience": data["subregion"]}),
        "resources": [{"kind": "photo", "url": img, "credit": "The Metropolitan Museum of Art, " + data["creditLine"],
                       "rights": "https://creativecommons.org/publicdomain/zero/1.0/"} for img in photos if img and data["isPublicDomain"]],
        "details": compact({key: data.get(key) for key in ["period", "objectDate", "title", "culture", "region", "metadataDate"]}),
        "issues": [issue("provenience_difference", "Compare Met subregion with CDLI Girsu")] if data["subregion"] and "Girsu" not in data["subregion"] else []
    })


def met(path, cache):
    rows = {}
    for p, r in records(path):
        if 506 not in [c["collection_id"] for c in r["collections"]]:
            continue
        number = r["museum_no"].removeprefix("MMA ")
        key = str(MET_OBJECTS[number])
        data = fetch(MET + key, cache / "met" / (key + ".json"), json.loads)
        rows[p] = met_row(number, data)
    return rows


def has_collection(record, key):
    return any(c["collection_id"] == key for c in record["collections"])


def harvard(path):
    rows = {}
    inverse = defaultdict(set)
    for p, r in records(path):
        if not has_collection(r, 17):
            continue
        identifiers = []
        raw = r.get("accession_no", "")
        for component in raw.split(" & "):
            m = re.fullmatch(r"(?:(\d+[a-z]?|—) )?\(?(?:SM catalogue: |smcat:)(\d+)\)", component)
            if not m:
                continue
            if m[1] and m[1] != "—":
                identifiers.append({"scheme": "sm_accession", "value": m[1]})
            identifiers.append({"scheme": "sm_catalogue", "value": m[2]})
        if not identifiers:
            continue
        for item in identifiers:
            inverse[item["scheme"], item["value"]].add(p)
        rows[p] = {
            "source": "american_harvard", "status": "asserted",
            "basis": "Explicit SM catalogue notation in CDLI accession field, collection 17",
            "url": f"https://cdli.earth/artifacts/{r['id']}",
            "identifiers": identifiers, "details": {"accession_field": raw}
        }
    for p, row in rows.items():
        for item in row["identifiers"]:
            others = inverse[item["scheme"], item["value"]] - {p}
            if others:
                item["status"] = "candidate"
                row.setdefault("issues", []).append(issue("shared_identifier",
                    f"{item['scheme']} {item['value']} also on {', '.join(sorted(others))}"))
    return rows


def article(cache, label):
    from lxml import html
    metadata = json.loads((cache / (label + ".json")).read_text(encoding="utf-8"))
    data = gzip.decompress((cache / (label + ".gz")).read_bytes())
    if hashlib.sha256(data).hexdigest() != metadata["sha256"]:
        raise ValueError(f"Bad cache digest {label}")
    return metadata["url"], html.fromstring(data.decode("utf-8"))


def clean(element):
    return " ".join(element.text_content().split())


def publication(key, designation, authors, title, year, url, ref):
    return {"key": "cdli:" + str(key), "designation": designation, "authors": authors,
            "title": title, "year": year, "reference": ref, "url": url}


def pub_refs(record, pub_id):
    return [str(v.get("exact_reference", "")) for v in record["publications"] if v["publication_id"] == pub_id]


def inscription_digest(inscription):
    if "atf" in inscription:
        return hashlib.sha256(inscription["atf"].encode()).hexdigest()
    return inscription["profile"]["sha256"]


def nisaba_heading(p, record, ref, details, issues):
    if __package__:
        from .american_catalogues import NISABA_31_HEADERS
    else:
        from american_catalogues import NISABA_31_HEADERS
    if p not in NISABA_31_HEADERS:
        return
    # The portable CDLI extract intentionally excludes ATF bodies. Check
    # the complete original or the corresponding precomputed digest.
    inscription = record["inscription"]
    expected = (inscription["id"], ref, inscription_digest(inscription))
    heading = "Nisaba 31, " + ref.zfill(4)
    if (expected != NISABA_31_HEADERS[p] or
            ("atf" in inscription and inscription["atf"].splitlines()[0].split("=", 1)[-1].strip() != heading)):
        raise ValueError(f"Check revised ATF heading for {p}")
    details["cdli_atf_check"] = {
        "inscription_id": inscription["id"], "sha256": expected[2], "publication_in_header": heading,
        "cdli_designation": record["designation"],
    }
    issues.append(issue("atf_volume_difference",
                        f"CDLI inscription heading {heading} has the same item number as Nisaba 33, {ref}"))


def princeton_rdf(p, designation, inventory):
    # Snapshot facts from enrichment/evidence/cdli_targets.json. This
    # historical comparison can be rebuilt without further web requests.
    return {
        "id": p, "observed": "2026-12-26", "url": "https://cdli.network/entity/" + p,
        "designation": "Nisaba 33, " + designation, "museum_no": "PUL Ex " + inventory,
    }


def princeton_ex252(ref, concordance, details, issues):
    if not (concordance["815"][:2] == ("PUL Ex 252", "P361857")
            and concordance["825"][:2] == ("PUL Ex 262", "P518000")):
        raise ValueError("Check revised Princeton Ex252 / Ex262 concordance")
    details["competing_records"] = {
        "article": "Földi and Molina 2023 §4 gives no. 815 as Ex252 with link P361857 "
                   "and no. 825 as Ex262 with link P518000.",
        "cdli_rdf": princeton_rdf("P361857", "815", "0262"),
        "oracc_catalogue_timestamp": "2023-01-19T23:12:39",
        "oracc_catalogue": [
            {"id": "P361847", "museum_no": "PUL Ex 0252", "designation": "PUL Ex 0252",
             "primary_publication": "unpublished unassigned ?", "publication_history": "remove: published in Nisaba 33",
             "url": "https://oracc.museum.upenn.edu/epsd2/catalogue/P361847"},
            {"id": "P361857", "museum_no": "PUL Ex 0252", "designation": "Nisaba 33 0815 = PUL Ex 0252",
             "bdtns": "204703", "date": "SH47 - 00 - 00", "provenience": "Girsu",
             "url": "https://oracc.museum.upenn.edu/epsd2/catalogue/P361857"},
            {"id": "P518000", "museum_no": "PUL Ex 0262", "designation": "Nisaba 33 0825 = PUL Ex 0262",
             "bdtns": "204713", "date": "SH46+ - 08 - 00", "provenience": "Girsu",
             "url": "https://oracc.museum.upenn.edu/epsd2/catalogue/P518000"},
        ],
    }
    issues.append(issue("inventory_collision",
                        "CDLI RDF P361857 combines the designation for item 815 with the inventory of item 825. "
                        + ("The article's P-link matches the 2023 ePSD2 entry." if ref == "815" else
                           "The article, ePSD2 and in-corpus CDLI record agree on P518000 and Ex262.")))


def nisaba(path, cache):
    url, root = article(cache, "cdlb-2023-3")
    concordance = {}
    for tr in root.xpath("//table")[1].xpath(".//tr")[1:]:
        first, note = tr.xpath("./td")
        match = re.match(r"Nisaba 33, (.*?) \[([^\]]+)\]", clean(first))
        if not match:
            continue
        ref, collection = match.groups()
        links = first.xpath(".//a/@href")
        if ref in concordance:
            raise ValueError(f"Repeated Nisaba entry {ref}")
        concordance[ref] = (collection, links[0].split("/")[-1] if links else "", clean(note))
    rows = {}
    for p, r in records(path):
        refs = pub_refs(r, 234847)
        if not refs:
            continue
        ref, = refs
        ref = ref.lstrip("0").replace(" & ", " and ")
        inventory, article_link, note = concordance[ref]
        museum_no = r.get("museum_no", "").strip()
        main_no = inventory.split(" (")[0]
        base = re.sub(r"^PUL Ex 0+(?=\d)", "PUL Ex ", museum_no)
        match = base == main_no.removesuffix("A+B")
        issues = []
        status = "confirmed" if match else "asserted"
        basis = "Nisaba 33 edition number and " + ("inventory" if match else "article P-link")
        if article_link != p:
            if not match:
                raise ValueError(f"Both references differ for {p}")
            status = "candidate"
            issues.append(issue("article_link_difference", f"§4 row {ref} points to {article_link}"))
        if not match:
            issues.append(issue("inventory_not_confirmed", "CDLI " + museum_no))
        identifiers = []
        if main_no.startswith("PUL Ex ") and match:
            identifiers.append({"scheme": "pul_ex", "value": main_no.removeprefix("PUL Ex ")})
        if main_no.startswith("Schrijver "):
            identifiers.append({"scheme": "schrijver", "value": main_no.split()[1]})
            old = re.search(r"=A\. de la Fuÿe (\d+)", inventory)
            if old:
                identifiers.append({"scheme": "de_la_fuye", "value": old[1]})
        details = compact({"article_link": article_link, "inventory_as_printed": inventory,
                           "reference_note": note, "nisaba_33": ref})
        nisaba_heading(p, r, ref, details, issues)
        if ref in {"815", "825"}:
            princeton_ex252(ref, concordance, details, issues)
        if ref == "829 and 830":
            details["case"] = "830 is the fragmentary case of 829 (n. 30)"
        if ref in {"862", "863"}:
            details["exclusion"] = "Ex 299a in Sauren's manuscript (863) does not belong to envelope Ex 299 (862), n. 32"
        if ref == "585" and concordance["584"][1] == p:
            issues.append(issue("competing_article_link", "§4 row 584 links here but identifies " + concordance["584"][0]))
            details["alternative_entry"] = {
                "status": "candidate", "nisaba_33": "584", "inventory_as_printed": concordance["584"][0],
                "article_link": p, "locator": "Földi and Molina 2023 §4, Nisaba 33, 584",
                "basis": "The article links this row to the CDLI P-number, but its inventory differs",
            }
        if ref == "362":
            status = "candidate"
        rows[p] = compact({
            "source": "american_nisaba", "status": status, "basis": basis, "url": url,
            "identifiers": identifiers, "issues": issues, "details": details,
            "publications": [publication(1776079, "CDLB 2023/3", "Zsombor J. Földi and Manuel Molina",
                "Identification of the Cuneiform Tablets Published in Nisaba 33", "2023", url,
                "§4, Nisaba 33, " + ref)]
        })
    case = concordance["862"][1]
    tablet = concordance["863"][1]
    if case in rows and tablet in rows:
        rows[case]["relations"] = [{
            "kind": "excluded_association", "status": "asserted", "target": tablet, "identity_merge": False,
            "evidence": "Földi and Molina 2023 §4 n. 32 explicitly exclude Sauren’s Ex 299a (Nisaba 33, 863) "
                        "as the tablet for envelope Ex 299 (Nisaba 33, 862).", "url": url,
        }]
    return rows


CC_BY = "https://creativecommons.org/licenses/by/4.0/"


def newark(path, cache):
    url, root = article(cache, "cdlb-2021-5")
    table = {}
    for tr in root.xpath("//table")[0].xpath(".//tr")[1:]:
        number, museum, date, seal, topic = map(clean, tr.xpath("./td"))
        table[number] = (museum, date, seal, topic)
    rows = {}
    for p, r in records(path):
        if not has_collection(r, 221):
            continue
        ref, = pub_refs(r, 117178)
        no, date, seal, topic = table[ref]
        if no != r["museum_no"] or not root.xpath(f'//p[contains(., "{p}") and contains(., "{no}")]'):
            raise ValueError(f"Check Newark identification {p}")
        authors = "Marcel Sigrist and Ozaki Tohru"
        locator = f"§2 no. {ref}, §4.{ref}"
        rows[p] = compact({
            "source": "american_newark", "status": "confirmed", "url": url,
            "basis": "NPL inventory, edition number and P-number",
            "object": {"museum_no": no, "collection": "Newark Public Library"},
            "details": {"date_and_provenience": date, "seal_mark": seal, "subject": topic},
            "publications": [publication(117178, "CDLB 2021/5", authors,
                "Neo-Sumerian Texts in the Newark Public Library", "2022", url, locator)],
            "resources": [{"kind": "transliteration", "url": url, "credit": authors, "rights": CC_BY, "locator": locator}],
            "issues": [issue("provenience_unknown", "Edition leaves provenience open")] if "unknown" in date else []
        })
    return rows


def kalamazoo(path, cache):
    url, root = article(cache, "cdlj-2007-1")
    table = {}
    for tr in root.xpath("//table")[0].xpath(".//tr")[1:]:
        number, date, subject, place, size, museum = map(clean, tr.xpath("./td"))
        if number:
            sizes = [size + " cm"]
            table[number] = ("KVM " + museum, date, subject, place, sizes)
        else:
            sizes.append(size + " cm")
    rows = {}
    for p, r in records(path):
        if not has_collection(r, 202):
            continue
        ref, = pub_refs(r, 350)
        number = ref.removeprefix("§3.")
        museum, date, subject, place, sizes = table[number]
        section, = [t for t in root.xpath("//p") if clean(t).startswith(ref + ". " + museum)]
        if museum != r["museum_no"] or "/" + p not in section.xpath(".//a/@href"):
            raise ValueError(f"Check Kalamazoo identification {p}")
        text = clean(section)
        plate = re.search(r"\((plates? [0-9-]+)\)", text)
        former = re.search(r"Ex ([\w-]+) Collection", text)
        acquisition = {"donor": "Family of Albert M. Todd", "gift_date": "1932-03-12",
                       "scope": "collection", "reference": "§1.2"}
        # §1.3 distinguishes named auction lots from inferred Spink purchases.
        if number in {"10", "14", "15", "25"}:
            acquisition["earlier_purchase"] = "Albert M. Todd, Sotheby’s sale, 1–2 November 1922 (§1.3)"
        elif number in {"18", "19", "24", "29", "34", "39"}:
            acquisition["earlier_purchase"] = "Albert M. Todd, Sotheby’s sale, June 1923 (§1.3)"
        elif number == "12":
            acquisition["possible_earlier_purchase"] = "Spink & Son, 1921 (inferred in §1.3)"
        if former:
            acquisition["previous_collection"] = former[1]
        preservation = next((term for term in ["unopened envelope", "tablet and envelope", "fragmentary"] if term in text), None)
        rows[p] = compact({
            "source": "american_kalamazoo", "status": "confirmed", "url": url,
            "basis": "KVM number, section and P-link in Seri",
            "object": compact({"museum_no": museum, "collection": "Kalamazoo Valley Museum",
                               "dimensions": one(sizes), "preservation": preservation,
                               "provenience": place, "acquisition": acquisition}),
            "details": compact({"date": date, "subject": subject, "plate": plate[1] if plate else None,
                                "seal_recorded": True if "Sealed on" in text else None}),
            "publications": [publication(350, "CDLJ 2007/1", "Andrea Seri",
                "The Mesopotamian Collection in the Kalamazoo Valley Museum", "2007", url, ref)],
            "resources": [{"kind": "transliteration", "url": url, "credit": "Andrea Seri",
                           "rights": CC_BY, "locator": ref}],
            "issues": [issue("provenience_uncertain", place)] if place != "Girsu" else []
        })
    return rows


def princeton_dispute(r, url, condition, size, subject):
    """Keep the two records on Chiera p. 76 separate and leave the physical attribution open."""
    inscription = r["inscription"]
    digest = inscription_digest(inscription)
    if not (inscription["id"] == 2361650 and r["designation"] == "Nisaba 33, 584"
            and pub_refs(r, 234847) == ["585"] and r["dates_referenced"] == "Šulgi.47.06.00 (us2 year)"
            and digest == "65b4e89a7261f72c83790c27c34ce4e9ed6a0d7b55614e0589d88304cb837ccc"):
        raise ValueError("Check revised Princeton Ex929 / Ex930 witnesses")
    pub = publication("princeton1921", "Chiera 1921", "Edward Chiera",
                      "Catalogue of the Babylonian Cuneiform Tablets in the Princeton University Library",
                      "1921", url, "p. 76, compare Ex929 and Ex930")
    pub["key"] = "ia:cataloguebabylo00chiegoog"
    return {
        "source": "american_princeton", "status": "candidate", "url": url,
        "basis": "CDLI inventory, publication and inscription favor Ex930. The designation and date favor Ex929",
        "publications": [pub], "issues": [issue(
            "inventory_difference",
            "Nisaba 33, 584 and 585 are distinct entries. Their P-number assignments differ between sources. "
            "No size assigned."
        )],
        "details": {
            "catalogue_year": "1921",
            "cdli_atf_check": {
                "inscription_id": inscription["id"], "sha256": digest, "publication_in_header": "Nisaba 33, 0585",
                "lines": {"obverse": 7, "reverse": 12},
                "comparison": "Flock offerings, month and year formula (reverse 11–12) and 19 lines in all "
                              "agree with Ex930. Chiera counts the last two lines separately.",
            },
            "cdli_designation": r["designation"], "cdli_date": r["dates_referenced"],
            "concordance": "Földi and Molina, CDLB 2023/3 §4, nos. 584 and 585",
            "concordance_url": "https://cdli.earth/articles/cdlb/2023-3",
            "oracc_catalogue_timestamp": "2023-01-19T23:12:39",
            "adjacent_cdli_records": [
                {**princeton_rdf("P362378", "583", "0929"), "article_inventory_for_designation": "PUL Ex 928",
                 "oracc_designation": "Nisaba 33 0584 = PUL Ex 0929",
                 "oracc_url": "https://oracc.museum.upenn.edu/epsd2/catalogue/P362378"},
                {**princeton_rdf("P362380", "585", "0931"), "article_inventory_for_designation": "PUL Ex 930",
                 "oracc_designation": "Nisaba 33 0586 = PUL Ex 0931",
                 "oracc_url": "https://oracc.museum.upenn.edu/epsd2/catalogue/P362380"},
            ],
            "assignment_note": "For P362378–P362380 the inventories agree with the 2023 ePSD2 entries. "
                               "Each CDLI designation is one item lower and agrees with the article’s P-link.",
            "inventory_review": {
                "ex929": {
                    "status": "candidate", "description": "baked tablet", "dimensions": "40 × 32 × 17 mm",
                    "subject": "barley account", "lines": {"obverse": 6, "reverse": 3},
                    "historical_date": "festival month and following-year formula, names lost",
                    "nisaba_33": "584", "article_link": "P362379", "bdtns_index": "204473",
                    "oracc": {"id": "P362378", "url": "https://oracc.museum.upenn.edu/epsd2/catalogue/P362378",
                              "date": "SH47 - 06 - 00", "provenience": "Girsu", "bdtns": "204473"},
                },
                "ex930": {
                    "status": "candidate", "description": condition, "dimensions": size, "subject": subject,
                    "lines": {"obverse": 7, "reverse": 10, "upper_edge": 2},
                    "historical_date": "Ezen-me-ki-gál, year after the land wall was built, Dungi 35+x",
                    "nisaba_33": "585", "article_link": "P362380",
                    "oracc": {"id": "P362379", "url": "https://oracc.museum.upenn.edu/epsd2/catalogue/P362379",
                              "date": "SH38 - 11 - 00", "provenience": "Puzriš-Dagan", "bdtns": "204474"},
                },
            },
        },
    }


def princeton_layout(code):
    """Read Chiera's layout without assigning a lost or omitted surface zero lines."""
    if not code:
        return {}
    if "/" not in code:
        return {"columns_preserved" if code.endswith("cs") else "columns": int(code.rstrip("cs"))}
    obverse, reverse, *edges = code.split("/")
    layout = {}
    for face, count in (("obverse", obverse), ("reverse", reverse)):
        if count == "-":
            continue
        if count.endswith("c"):
            layout[face + "_columns"] = int(count[:-1]) if count[:-1].isdigit() else count[:-1]
        elif "+" in count[:-1]:
            layout[face + "_lines_by_column"] = list(map(int, count.split("+")))
        else:
            layout[face + "_lines"] = int(count) if count.isdigit() else count
    for edge in edges:
        name = {"u": "upper", "b": "lower", "l": "left"}[edge[0]]
        layout[name + "_edge_lines"] = int(edge[1:])
    return layout


def princeton_dating(date, record, issues):
    # A year described as x+ cannot be compared numerically. A different
    # regnal attribution can still be recorded for an unambiguous reading.
    match = re.fullmatch(r"(Dungi|Amar-Sin|SHU-Sin|Ibi-Sin) (\d+)(\+x)?", date)
    if not match:
        return
    ruler, year, plus = match.groups()
    names = {"Dungi": "Šulgi", "Amar-Sin": "Amar-Suen", "SHU-Sin": "Šū-Suen", "Ibi-Sin": "Ibbi-Suen"}
    dates = record.get("dates_referenced") or ""
    if not any(n + "." in dates for n in names.values()):
        return
    if names[ruler] + "." not in dates or (not plus and names[ruler] + "." + year.zfill(2) + "." not in dates):
        issues.append(issue("historical_date_difference", f"Chiera 1921 gives {date}. CDLI gives {dates}"))


def princeton_seals(rows, keys, seals, nies):
    # Compare named owners only when a specific seal number supports the
    # reading. The same personal name alone does not establish identity.
    comparisons = (
        (226, 317, "Lu-KAL-KAL", "S003124"), (232, 320, "Ku-li, son of Ki-ag-mu", "S002644"),
        (240, 247, "Ur-mes", "S004550"), (244, 292, "Ur-shag-ga", "S004658"),
        (246, 311, "Lu-shir-pur-la", "S002960"), (246, 341, "Lu-shir-pur-la", "S002960"),
        (311, 341, "Lu-shir-pur-la", "S002960"), (278, 473, "Lu-Ningirsu", "S003154"),
        (297, 307, "Lu-ga-mu", "S002747"), (326, 343, "Ur-Lama", "S005008"),
        (340, 349, "Ma-ni", "S003781"), (342, 353, "Ur-Bau", "S005382"),
    )
    for first, second, name, seal in comparisons:
        if first not in keys or second not in keys:
            continue
        if seal not in seals[first] & seals[second]:
            raise ValueError(f"Check revised seal {seal} on Ex{first}, Ex{second}")
        source, target = rows[keys[first]], rows[keys[second]]
        locators = " and ".join(x["publications"][0]["reference"] for x in (source, target))
        source.setdefault("relations", []).append({
            "kind": "same_seal_owner", "status": "asserted", "target": keys[second], "identity_merge": False,
            "url": source["url"], "target_url": target["url"],
            "evidence": f"Chiera 1921 {locators} names {name} on both. CDLI links both to {seal}.",
        })
    for number, seal, note in (
        (313, "S002960", "Chiera p. 20 reads Lugal-shir-pur-la here but Lu-shir-pur-la for Ex311 on that page."),
        (362, "S002747", "Compare Chiera’s Lu-shag-mu here with Lu-ga-mu on Ex297 and Ex307, pp. 18–19."),
    ):
        if number in keys and seal in seals[number]:
            rows[keys[number]].setdefault("issues", []).append(issue("seal_reading_difference", seal + ". " + note))
    for ex, udt, anchor, seal, status, note in (
        (287, 15, 40, "S005741", "asserted",
         "Chiera p. 17 reads Utu-mu. Nies p. 40, no. 15, reads Utumu, superintendent of oxen, son of Urdun."),
        (317, 2, 37, "S003124", "candidate",
         "Chiera p. 20 reads Lu-KAL-KAL, scribe, son of Ur-Lama. Nies p. 37, no. 2, "
         "reads Lukalkal, scribe, son of Urkal. The patronymic readings differ."),
    ):
        if ex not in keys or udt not in nies:
            continue
        target, target_seals = nies[udt]
        if seal not in seals[ex] & target_seals:
            raise ValueError(f"Check revised seal {seal} on Ex{ex}, UDT {udt}")
        source = rows[keys[ex]]
        source.setdefault("relations", []).append({
            "kind": "same_seal_owner", "status": status, "target": target, "identity_merge": False,
            "url": source["url"], "target_url": nies_url(anchor),
            "evidence": f"{note} CDLI links both to {seal}.",
        })


def princeton(path, _cache):
    if __package__:
        from .american_catalogues import PRINCETON, PRINCETON_CONTINUED, PRINCETON_READINGS
    else:
        from american_catalogues import PRINCETON, PRINCETON_CONTINUED, PRINCETON_READINGS
    rows, seen, seals, nies = {}, {}, {}, {}
    for p, r in records(path):
        if has_collection(r, 516):
            for ref in pub_refs(r, 43123):
                if ref in {"002", "015"}:
                    if int(ref) in nies:
                        raise ValueError(f"Repeated UDT reference {ref}")
                    nies[int(ref)] = (p, {v["seal_no"] for v in r.get("seals", []) if "seal_no" in v})
        if not has_collection(r, 366):
            continue
        m = re.fullmatch(r"PUL Ex (\d+)", r.get("museum_no", ""))
        if not m:
            continue
        key = int(m[1])
        if key in seen:
            raise ValueError(f"Repeated Princeton Ex {key}")
        seen[key] = p
        seals[key] = {v["seal_no"] for v in r.get("seals", []) if "seal_no" in v}
        page, condition, size, subject = PRINCETON[key]
        url = f"https://archive.org/details/cataloguebabylo00chiegoog/page/n{page + 10}/mode/1up"
        if p == "P362379":
            if key != 930:
                raise ValueError("Check revised CDLI inventory for P362379")
            rows[p] = princeton_dispute(r, url, condition, size, subject)
            continue
        layout, date, observation, seal = PRINCETON_READINGS[key]
        details = compact({
            "historical_subject": subject, "catalogue_year": "1921", "historical_layout": princeton_layout(layout),
            "historical_date": date, "historical_observation": observation, "historical_seal": seal,
        })
        issues = []
        princeton_dating(date, r, issues)
        if key == 188:
            issues.append(issue("unusual_dimension", "Third measurement 127 mm as printed"))
        if "?" in size:
            issues.append(issue("scan_clipping", "Final measurement clipped at page edge"))
        if key == 299:
            unassigned, size = size.split(", ")
            condition = "baked case, fragmentary"
            details["unassigned_component"] = {
                "status": "unresolved", "dimensions": unassigned,
                "scope": "Tablet in Chiera’s entry, relationship to case unverified",
            }
            issues.append(issue("component_scope",
                                "Földi and Molina 2023 n. 32 exclude Sauren’s Ex 299a from the envelope Ex 299. "
                                "Only the case size is assigned."))
        locator = (f"pp. {page}–{page+1}" if key in PRINCETON_CONTINUED else f"p. {page}") + f", Ex{key}"
        rows[p] = compact({
            "source": "american_princeton", "status": "confirmed",
            "basis": "Princeton University Library and unique Ex inventory number", "url": url,
            "object": {"collection": "Princeton University Library", "museum_no": "Ex" + str(key),
                       "dimensions": size, "preservation": condition},
            "details": details,
            "issues": issues, "publications": [publication("princeton1921", "Chiera 1921",
                "Edward Chiera", "Catalogue of the Babylonian Cuneiform Tablets in the Princeton University Library",
                "1921", url, locator) | {"key": "ia:cataloguebabylo00chiegoog"}],
        })
    princeton_seals(rows, seen, seals, nies)
    return rows


def sta_url(scan):
    return f"https://archive.org/details/selectedtempleac00chie/page/n{scan}/mode/1up"


def sta_four(path, details, issues, pubs):
    # The catalogue line is at odds with the plate. Keep each claim and its
    # scope, and do not assign either inventory to the CDLI object.
    if __package__:
        from .american_catalogues import PRINCETON
    else:
        from american_catalogues import PRINCETON
    marked, = [p for p, r in records(path) if has_collection(r, 366) and r.get("museum_no") == "PUL Ex 0183"]
    prior = "https://archive.org/details/cataloguebabylo00chiegoog/page/n14/mode/1up"
    bdtns = "https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=006138"
    thesis = "https://digibug.ugr.es/handle/10481/58701"
    issues.append(issue("inventory_difference",
                        f"STA no. 4 prints catalogue 183. M. Molina rejects the number in BDTNS 006138. "
                        f"CDLI has an unnumbered Ex mark and separately assigns Ex183 to {marked}."))
    details["inventory_review"] = {
        "bdtns_remarks": bdtns, "source": "Chiera 1921 p. 4, Ex182 and Ex183", "url": prior,
        "ex183": {"dimensions": PRINCETON[183][2], "layout": "originally six columns",
                  "cdli_assignment": marked, "historical_date": "Dungi 44+x"},
        "ex182": {"status": "candidate", "dimensions": "163 × 134 × 31 mm", "layout": "eight columns",
                  "historical_date": "Amar-Sin 1", "preservation": "right edge lost",
                  "basis": "Proposed here. The year, damaged edge, payroll subject and eight columns "
                           "agree with the CDLI date and the tablet on STA plates 7–8. "
                           "The printed entry for no. 4 gives a different date, size and number."},
        "hand_copy": [sta_url(58), sta_url(59)],
    }
    pubs.append({
        "key": "ia:cataloguebabylo00chiegoog", "designation": "Chiera 1921", "type": "catalogue",
        "authors": "Edward Chiera", "year": "1921", "status": "candidate", "url": prior,
        "title": "Catalogue of the Babylonian Cuneiform Tablets in the Princeton University Library",
        "reference": "p. 4, Ex182, proposed correspondence with STA 4, compare adjacent Ex183",
    })
    pubs.append({
        "key": "isbn:9788413064062", "type": "citation", "designation": "Sánchez Muñoz 2020",
        "authors": "Daniel Sánchez Muñoz", "year": "2020", "url": thesis,
        "title": "Analysis of two terms related with music in ancient Mesopotamia: Nam-Nar an Narutu(m)",
        "reference": "p. 63 n. 460, STA 4 = BDTNS 006138, retains the disputed Ex183", "status": "asserted",
    })


def sta(path, _cache):
    if __package__:
        from .american_catalogues import STA, PRINCETON
    else:
        from american_catalogues import STA, PRINCETON
    rows, seen = {}, set()
    for p, r in records(path):
        refs = pub_refs(r, 37507)
        if not refs or not has_collection(r, 366):
            continue
        ref, = refs
        number = int(ref)
        pages, mark, mm, condition, place, date, subject = STA[number]
        if number in seen:
            raise ValueError(f"Duplicated STA reference {ref}")
        seen.add(number)
        url = sta_url(int(pages.split("–")[0]) + 9)
        locator = ("pp. " if "–" in pages else "p. ") + pages
        issues = []
        if place == "Drehem":
            issues.append(issue("provenience_difference", "STA register assigns this tablet to Drehem"))
        elif place == "Telloh (?)":
            issues.append(issue("provenience_uncertain", "STA questions the Telloh origin"))
        cdli_date = r.get("dates_referenced", "")
        if date.startswith("Dungi") and cdli_date and "Šulgi" not in cdli_date:
            issues.append(issue("historical_date_difference", f"STA {date} vs CDLI {cdli_date}"))
        size = mm + " mm"
        if size != PRINCETON[mark][2].replace("+", ""):
            issues.append(issue("dimensions_difference",
                                f"STA {size} vs Chiera 1921 Ex{mark} {PRINCETON[mark][2]}"))
        title = "Selected Temple Accounts from Telloh, Yokha and Drehem"
        pubs = [publication(37507, "STA", "Edward Chiera", title, "1922", url,
                            f"Description of Tablets, {locator}, no. {number}, catalogue {mark}")]
        details = {"historical_date": date, "historical_subject": subject, "catalogue_number": str(mark)}
        if number == 4:
            if r.get("museum_no") != "PUL Ex —":
                raise ValueError("Recheck STA 4 catalogue conflict")
            details["printed_entry"] = {"dimensions": size, "preservation": condition, "provenience": place}
            sta_four(path, details, issues, pubs)
            status = "candidate"
            basis = "Exact STA citation. Printed inventory label and dimensions disputed, see inventory review"
            obj = {}
        else:
            if r.get("museum_no") != f"PUL Ex {mark:04d}":
                raise ValueError(f"Recheck STA {ref} inventory {mark}")
            status = "confirmed"
            basis = "STA text number and Princeton catalogue mark agree"
            obj = compact({"collection": "Princeton University Library", "museum_no": f"Ex{mark}",
                           "dimensions": size, "preservation": condition, "provenience": place})
        rows[p] = compact({
            "source": "american_sta", "status": status, "basis": basis, "url": url,
            "object": obj, "details": details, "issues": issues, "publications": pubs,
        })
    if set(STA) != seen:
        raise ValueError("Missing STA citations")
    return rows


# R. J. Lau 1897, Journal of the American Oriental Society 18, pp. 363–365.
# JSTOR EJC PDF https://archive.org/download/jstor-592306/592306.pdf
# SHA-256 3b62cd7156f971be03482a27e71b829731f2f00d609ef1e53075988cf09ab2fe
def jaos(path, _cache):
    rows = {}
    url = "https://www.jstor.org/stable/592306"
    for p, r in records(path):
        refs = pub_refs(r, 1654421)
        if not refs:
            continue
        ref, = refs
        number = {")364 1": 1, ") 365 2": 2}[ref]
        day = {1: "10", 2: "12"}[number]
        otr = str(number + 247)
        if not (has_collection(r, 32) and pub_refs(r, 30383) == [otr]
                and r.get("dates_referenced", "").endswith(".06." + day)):
            raise ValueError(f"Check JAOS 18 crosswalk for {p}")
        page = number + 363
        copies = f"https://archive.org/details/jstor-592306/page/n{number + 1}/mode/1up"
        pub = publication(1654421, "JAOS 18", "Robert Julius Lau",
                          "Two Old-Babylonian Tablets: Edited, with a Note", "1897", url,
                          f"pp. 363–365, description p. 363 and hand copy p. {page}, no. {number}")
        pub.update({"type": "edition", "doi": "10.2307/592306", "journal": "Journal of the American Oriental Society"})
        issues = [issue("collection_history_difference",
                        "Lau 1897 p. 363 gives an 1895 Columbia acquisition. Lau 1906 p. 1 gives 1896 for the purchase.")]
        details = {
            "cdli_reference": ref, "otr_reference": otr, "date_as_read": "Isin-Dumuzi " + day,
            "historical_subject": "temple payroll", "collection_history_scope": "Columbia group, p. 363",
        }
        if number == 1:
            obj = {"material": "baked gray clay", "dimensions": "64 × 101 mm"}
            issues.append(issue("dimensions_difference",
                                "Lau 1897 p. 363 gives 64 × 101 mm. Lau 1906 p. 83 no. 248 gives 6.4 × 8 cm."))
        else:
            obj = {"preservation": "damaged"}
        rows[p] = {
            "source": "american_jaos", "status": "confirmed", "url": url,
            "basis": "JAOS number and page, Columbia OTR cross-reference and separate day of issue agree",
            "details": details, "object": obj, "issues": issues, "publications": [pub],
            "resources": [{
                "kind": "hand_copy", "url": copies, "locator": f"p. {page}, no. {number}",
                "faces": ["obverse", "reverse"], "credit": "R. J. Lau, JAOS 18 (1897), JSTOR Early Journal Content",
                "rights": "Public domain in the US. Link to JSTOR digitization via Internet Archive.",
            }],
        }
        if len(rows) != len({x["details"]["otr_reference"] for x in rows.values()}):
            raise ValueError("Duplicated JAOS 18 reference")
    by_otr = {row["details"]["otr_reference"]: p for p, row in rows.items()}
    rows[by_otr["249"]]["relations"] = [{
        "kind": "textual_parallel", "target": by_otr["248"], "status": "confirmed", "identity_merge": False,
        "evidence": "Lau 1897 p. 363 compares the two payrolls column by column. They are dated two days apart. "
                    "See also Lau 1906 p. 84, nos. 248 and 249.", "url": url,
    }]
    rows.update(jaos_later(path))
    return rows


# JSTOR EJC PDFs (the first scan is the EJC cover).
# 592814.pdf 1303b45d7be5f6ae8a9297b901e97feb9eaa865c3480251578c0cec5bda64fe0
# 592928.pdf a9d123280a05726524281ce6c923b06dc38b30a06b520f78cda730358985ba47
def jaos_later(path):
    prince = {
        "024 1": (1, "24–26", "11/9", "Simânu", "signs legible", "food for messengers"),
        "026 2": (2, "26–28", "13/9", "Airu", "finger pressure nearly erased one sign, gap before date",
                  "wine for messengers"),
        "028 3": (3, "28–30", "9/12", "Kisilimu", "date on left edge", "provisions and labour"),
    }
    refs = numbered_targets(path, {(19190, k) for k in prince} | {(19204, "")})
    rows = {}
    rights = "Public domain in the US. Link to JSTOR digitization via Internet Archive."
    for ref, (number, pages, lines, month, note, subject) in prince.items():
        p = refs[19190, ref]
        url = "https://www.jstor.org/stable/592814"
        authors = "Frederick A. Vanderburgh"
        locator = f"No. {number}, pp. {pages}"
        pub = publication(19190, "JAOS 33", authors,
                          "Three Babylonian Tablets, Prince Collection, Columbia University", "1913", url,
                          locator + ", measurements p. 24, discussion pp. 31–32")
        pub.update({"type": "edition", "doi": "10.2307/592814", "journal": "Journal of the American Oriental Society"})
        resource = {"locator": locator, "credit": authors + ", JAOS 33 (1913), JSTOR Early Journal Content",
                    "rights": rights, "url": f"https://archive.org/details/jstor-592814/page/n{2*number-1}/mode/1up"}
        rows[p] = {
            "source": "american_jaos", "status": "asserted", "url": url,
            "basis": "CDLI reference gives both opening page and Prince Collection text number",
            "details": {"historical_collection": "Prince Collection, Columbia University",
                        "historical_obverse_reverse_lines": lines, "historical_month": month,
                        "historical_subject": subject, "measurement_scope": "same values given for each on p. 24"},
            "object": {"material": "light dull-red baked clay", "dimensions": "5.25 × 3.5 × 2 cm",
                       "preservation": "rounded corners and edges, " + note},
            "publications": [pub], "resources": [dict(resource, kind="transliteration"),
                                                 dict(resource, kind="translation", language="English")],
        }
    url = "https://www.jstor.org/stable/592928"
    photo = "https://archive.org/details/jstor-592928/page/n3/mode/1up"
    pub = publication(19204, "JAOS 37", "James B. Nies", "The Reading of GIŠ-ÚḪki", "1917", url,
                      "pp. 255–256, description and translation p. 256, unnumbered plate after p. 256, upper panel")
    pub.update({"type": "edition", "doi": "10.2307/592928", "journal": "Journal of the American Oriental Society"})
    source = {"credit": "James B. Nies, JAOS 37 (1917), JSTOR Early Journal Content", "rights": rights}
    rows[refs[19204, ""]] = {
        "source": "american_jaos", "status": "asserted", "url": url,
        "basis": "CDLI article link to the single Nies tablet. No registration mark in article",
        "details": {"historical_collection": "James B. Nies", "historical_subject": "three grain consignments"},
        "object": {"material": "unbaked light-brown clay", "preservation": "left edge of obverse worn",
                   "provenience": "Drehem (caption)"},
        "issues": [issue("provenience_difference", "The plate caption gives Drehem. Umma is discussed in the text.")],
        "publications": [pub],
        "resources": [
            dict(source, kind="translation", language="English", locator="p. 256",
                 url="https://archive.org/details/jstor-592928/page/n2/mode/1up"),
            *[dict(source, kind=kind, face=face, url=photo, locator="plate after p. 256, upper panel")
              for kind in ("photo", "hand_copy") for face in ("obverse", "reverse")],
        ],
    }
    return rows


def arnold_url(scan):
    return f"https://archive.org/details/IA41555011_0010/page/n{scan}/mode/1up"


def arnold(path, _cache):
    if __package__:
        from .american_catalogues import ARNOLD
    else:
        from american_catalogues import ARNOLD
    rows, seen = {}, set()
    for p, r in records(path):
        refs = pub_refs(r, 7574)
        if not refs or not has_collection(r, 32):
            continue
        ref, = refs
        number = int(ref)
        if number in seen:
            raise ValueError(f"Duplicated ABTR no. {number}")
        seen.add(number)
        page, size, colour, condition = ARNOLD[number]
        url = arnold_url(page + 9)
        issues = [issue("collection_history_difference",
                        "Arnold gives summer 1895 for the purchase from Daniel Z. Noorian. Lau 1906 reports 1896.")]
        obj = {"collection": "Columbia University Library", "material": colour + " clay",
               "provenience": "Tello (attributed by Arnold)", "preservation": condition}
        details = {
            "abtr_reference": ref, "ruling": "ruled (introductory group description, p. iv)",
            "collection_history": {"scope": "Columbia group", "date": "summer 1895",
                                   "seller": "Daniel Z. Noorian, New York", "consignment_from": "Bagdad",
                                   "url": arnold_url(4), "excavation_verified": False},
            "historical_subject": "possible gifts" if 3 <= number <= 7 else "possible temple accounts",
        }
        if "?" in size:
            issues.append(issue("scan_uncertain", "Faint dimensions in the scanned heading"))
        if number == 7:
            details["case_tablet_dimensions"] = size + " cm"
            issues.append(issue("component_scope", "One measurement for a case-tablet with a broken case"))
        else:
            obj["dimensions"] = size + " cm"
        resources = []
        credit = "William R. Arnold (1896), Internet Archive"
        rights = "Public domain in the US. Link to digitization only."
        # Nos. 2 and 3 share pages 4–5. No. 8 begins the larger format with
        # two original–transcription pairs for the two faces.
        for pair in range(2 if number >= 8 else 1):
            face = ["obverse", "reverse"][pair] if number >= 8 else None
            for offset, kind in [(0, "hand_copy"), (1, "transcription")]:
                idx = page + 2 * pair + offset
                resources.append(compact({
                    "kind": kind, "url": arnold_url(idx + 9), "locator": f"p. {idx}, no. {number}",
                    "face": face, "faces": None if face else ["obverse", "reverse"],
                    "script": "Neo-Assyrian" if offset else None, "credit": credit, "rights": rights,
                }))
        if number in {2, 14}:
            resources.append({"kind": "translation", "language": "English", "url": arnold_url(6),
                              "locator": f"p. v, no. {number} (selected lines)", "credit": credit, "rights": rights})
        end = page + (3 if number >= 8 else 1)
        locator = f"No. {number}, pp. {page}–{end}, introduction pp. iii–iv"
        if number in {2, 14}:
            locator += ", translation p. v"
        pub = publication(7574, "ABTR", "William R. Arnold",
                          "Ancient-Babylonian Temple Records in the Columbia University Library",
                          "1896", url, locator)
        pub["type"] = "edition"
        rows[p] = {
            "source": "american_arnold", "status": "asserted", "url": url,
            "basis": "Unique CDLI ABTR text reference within the Columbia collection",
            "details": details, "object": obj, "issues": issues, "publications": [pub], "resources": resources,
        }
    if seen != set(ARNOLD):
        raise ValueError("Incomplete ABTR crosswalk")
    return rows


def lutz_url(page):
    return f"https://archive.org/details/sumeriantemplere00lutz/page/n{page - 115}/mode/1up"


def lutz(path, _cache):
    if __package__:
        from .american_catalogues import LUTZ, LUTZ_COPIES, LUTZ_EDITIONS
    else:
        from american_catalogues import LUTZ, LUTZ_COPIES, LUTZ_EDITIONS
    rows, seen = {}, set()
    credit = "Henry Frederick Lutz (1928), Princeton Theological Seminary Library, Internet Archive"
    rights = "Public domain in the US. Link to digitization only."
    for p, r in records(path):
        refs = pub_refs(r, 42899)
        if not refs or not has_collection(r, 1166):
            continue
        ref, = refs
        part, text = re.fullmatch(r"Part (I|II), (\d+)", ref).groups()
        number = int(text)
        key = (part, number)
        if key in seen:
            raise ValueError(f"Duplicated UCP 9/2 reference {ref}")
        seen.add(key)
        page, inventory, date, subject = LUTZ[key]
        url = lutz_url(page)
        obj = {"collection": "University of California Babylonian Collection", "museum_no": "UCBC " + inventory}
        details = {"part": part, "text_number": number, "cdli_mark": r["museum_no"],
                   "historical_date": date, "historical_subject": subject}
        issues, resources = [], []
        copy = LUTZ_COPIES[key]
        split = key == ("I", 97)
        copies = f"pp. {copy}–{copy+1}" if split else f"p. {copy}"
        locator = f"{ref}, catalogue p. {page}, copy {copies}"
        for offset in range(2 if split else 1):
            resources.append(compact({
                "kind": "hand_copy", "url": lutz_url(copy + offset),
                "locator": f"{ref}, p. {copy + offset}", "credit": credit, "rights": rights,
                "face": ["obverse", "reverse"][offset] if split else None,
                "faces": ["obverse", "reverse"] if key in {("I", 87), ("I", 98)} else None,
            }))
        if part == "I" and number in LUTZ_EDITIONS:
            edition, pages = LUTZ_EDITIONS[number]
            loc = f"Part I, edition {edition}, tablet {number}, " + ("pp. " if "–" in pages else "p. ") + pages
            locator += ", " + loc
            for kind in ("transliteration", "translation"):
                resources.append(compact({
                    "kind": kind, "url": lutz_url(int(pages.split("–")[0])), "locator": loc,
                    "language": "English" if kind == "translation" else None, "credit": credit, "rights": rights,
                }))
        if part == "I" and number in {2, 45, 67, 87}:
            seal = 117 if number == 2 else 118
            locator += f", seal legend p. {seal}"
            resources.append({
                "kind": "transliteration", "part": "seal legend", "url": lutz_url(seal),
                "locator": f"Part I, p. {seal}, TN {number}", "credit": credit, "rights": rights,
                "scope": "Reconstruction from multiple impressions, see introduction p. 117",
            })
        if part == "I" and number in {1, 2, 3, 14, 28, 34, 35, 37, 58, 65, 67, 87}:
            locator += ", date list p. 158"
        if key == ("I", 35):
            obj["provenience"] = "Lagash (attributed by Lutz from mention of the Ningirsu temple, p. 154)"
        if key == ("I", 58):
            issues.append(issue("historical_date_difference",
                                "Bur-Sin 7 on pp. 156 and 158. CDLI gives " + r["dates_referenced"]))
        pub = publication(42899, "UCP 9/2", "Henry Frederick Lutz",
                          "Sumerian Temple Records of the Late Ur Dynasty", "1928", url, locator)
        pub.update({"type": "edition", "series": "University of California Publications in Semitic Philology"})
        rows[p] = compact({
            "source": "american_lutz", "status": "asserted", "url": url,
            "basis": "Distinct CDLI part and text number within Berkeley. The UCBC number comes from the register",
            "identifiers": [{"scheme": "ucbc", "value": inventory}], "object": obj, "details": details,
            "publications": [pub], "resources": resources, "issues": issues,
        })
    if seen != set(LUTZ) or seen != set(LUTZ_COPIES):
        raise ValueError("Incomplete UCP 9/2 crosswalk")
    return rows


def columbia(path, _cache):
    if __package__:
        from .american_catalogues import COLUMBIA, COLUMBIA_CONTINUED, COLUMBIA_INTRO, COLUMBIA_OBSERVATIONS
    else:
        from american_catalogues import COLUMBIA, COLUMBIA_CONTINUED, COLUMBIA_INTRO, COLUMBIA_OBSERVATIONS
    rows, seen, by_number = {}, set(), {}
    for p, r in records(path):
        if not has_collection(r, 32):
            continue
        refs = pub_refs(r, 30383)
        if not refs:
            continue
        ref, = refs
        if not re.fullmatch(r"\d+(?: & \d+)?", ref):
            raise ValueError(f"Unrecognized OTR reference {ref}")
        items, pubs, issues, resources = [], [], [], []
        for number in ref.split(" & "):
            key = int(number)
            if key in seen:
                raise ValueError(f"Repeated OTR {number}")
            seen.add(key)
            page, condition, size, lines, subject = COLUMBIA[key]
            url = f"https://archive.org/details/oldbabyloniantem00laur/page/n{page + 15}/mode/1up"
            by_number[key] = p
            locator = f"pp. {page}–{page+1}" if key in COLUMBIA_CONTINUED else f"p. {page}"
            for span, numbers in COLUMBIA_INTRO.items():
                if key not in numbers:
                    continue
                start = int(span.split("–")[0])
                ref_pages = ("pp. " if "–" in span else "p. ") + span
                locator += f", introduction {ref_pages}"
                resources.append({
                    "kind": "annotated_edition", "language": "English",
                    "url": f"https://archive.org/details/oldbabyloniantem00laur/page/n{start + 15}/mode/1up",
                    "locator": f"Introduction {ref_pages}, no. {key}, transcription and translation",
                    "scope": "selected lines or complete text",
                    "credit": "Robert Julius Lau (1906), scan from Robarts Library, University of Toronto",
                    "rights": "Public domain in the US. Link to digitization only.",
                })
            pubs.append(publication(30383, "OTR", "Robert Julius Lau", "Old Babylonian Temple Records",
                                    "1906", url, f"{locator}, no. {key}"))
            items.append(compact({"number": number, "url": url, "preservation": condition,
                                  "dimensions": size, "historical_obverse_reverse_lines": lines,
                                  "historical_subject": subject,
                                  "historical_observation": COLUMBIA_OBSERVATIONS.get(key)}))
        obj = {"collection": "Columbia University Libraries", "material": "clay"}
        details = {"otr_reference": ref, "catalogue_year": "1906"}
        if len(items) == 1:
            for field in ("preservation", "dimensions"):
                if field in items[0]:
                    obj[field] = items[0][field]
            details.update({k: v for k, v in items[0].items() if k.startswith("historical_")})
        else:
            details["components"] = items
            issues.append(issue("component_scope", "Separate tablet and case entries grouped by CDLI"))
            if ref == "223 & 237":
                issues.append(issue("line_count_difference", "No. 223 gives inner tablet obverse 7, no. 237 gives 6"))
        rows[p] = compact({
            "source": "american_columbia", "status": "asserted", "url": pubs[0]["url"],
            "basis": "CDLI OTR reference and Columbia collection",
            "object": obj, "details": details, "issues": issues, "publications": pubs, "resources": resources,
        })
    rows[by_number[207]]["relations"] = [{
        "kind": "same_seal_owner", "target": by_number[220], "status": "asserted", "identity_merge": False,
        "evidence": "Lau 1906 pp. 75 and 78 reads Lu-Ningirsu, scribe, son of Bazi, on both seal legends.",
        "url": rows[by_number[207]]["url"],
    }]
    return rows


def hussey_url(page):
    if not 1 <= page <= 22:
        raise ValueError(f"Unverified HSS 4 page {page}")
    return f"https://archive.org/details/pt2sumeriantable00hussuoft/page/n{page + 11}/mode/1up"


def hussey_details(number, synopsis, r, obj, issues):
    pages, subject, date = synopsis
    start = int(pages.split("–")[0])
    details = compact({"pages": pages, "url": hussey_url(start), "historical_subject": subject,
                       "historical_date": date})
    # Compare historical ruler names only where there is a specific reading.
    # No conversion from Hussey's X+ chronology to modern Šulgi years.
    cdli = r.get("dates_referenced", "")
    if cdli and date and date != "undated":
        ruler, _, rest = date.partition(" ")
        target = {"Dungi": "Šulgi", "Bur-En-zu": "Amar-Suen", "Gimil-En-zu": "Šū-Suen"}[ruler]
        target += "." if ruler == "Dungi" else f".{int(rest):02d}."
        if target not in cdli and re.search(r"[A-Za-z].*?\.\d\d\.", cdli):
            issues.append(issue("historical_date_difference", f"Hussey {date} vs CDLI {cdli}"))
    if number in {99, 111, 125, 130, 134, 140}:
        details["form"] = "tablet basket label"
    if number in {99, 111}:
        details["perforation"] = "hole for attachment cord"
    if number in {1, 2, 47, 137}:
        obj["preservation"] = {
            1: "broken", 2: "substantial breakage affecting the summary",
            47: "opening line and subscription lost", 137: "obverse broken away",
        }[number]
    if number == 13:
        details["surface"] = "erasure at the start of the obverse"
    if number == 14:
        issues.append(issue("scan_gap", "Plate 18 absent between plates 17 and 19 in this scan"))
    if number in {129, 154, 155, 156, 157, 158}:
        count, scope = {
            129: (4, "tablet"), 154: (6, "tablet"), 155: (6, "case"),
            156: (11, "case"), 157: (8, "case"), 158: (8, "unopened case"),
        }[number]
        seal = {"impressions": count, "scope": scope}
        if number in {129, 158}:
            seal.update({"legend_owner": "Lu-Utu, scribe, son of Ba-zi", "condition": "indistinct"})
        details["seal"] = seal
    if number in {131, 146}:
        details["seal"] = {"condition": "illegible impression"}
    if number == 133:
        details["seal"] = {"observation": "no impression on tablet despite textual mention of sealing"}
    if number == 158:
        obj["preservation"] = "unbroken case tablet"
    return details


def hussey_parallels(rows, refs, seals):
    # Explicit comparisons in Hussey. No relation implies an identity or join.
    pairs = [
        (10, 7, "Hussey p. 7 compares barley payments and names three gardens common to both texts"),
        (15, 11, "Hussey p. 8 compares the layout of barley and wool allowances"),
        (36, 35, "Hussey p. 10 compares the flock reports"),
        (38, 35, "Hussey p. 10 compares the flock reports"),
        (44, 43, "Hussey p. 11 compares the livestock feed allocations"),
        (46, 43, "Hussey p. 11 compares the livestock feed allocations"),
        (53, 51, "Hussey p. 12 compares the issues to Ur-su-ri-ib-ku"),
    ]
    for n, other, basis in pairs:
        row = rows[refs[n]]
        status = "candidate" if "candidate" in (row["status"], rows[refs[other]]["status"]) else "asserted"
        row.setdefault("relations", []).append({
            "kind": "compared_with", "target": refs[other], "evidence": basis,
            "url": row["details"]["synopsis"]["url"], "status": status, "identity_merge": False,
        })
    if set.intersection(seals[129], seals[158]) != {"S003311"}:
        raise ValueError("Check seal concordance for HSS 4 nos. 129 and 158")
    rows[refs[129]]["relations"] = [{
        "kind": "same_seal_owner", "target": refs[158],
        "evidence": "Hussey pp. 16–17 reads Lu-Utu, scribe, son of Ba-zi, on both. CDLI links both to S003311.",
        "status": "confirmed", "identity_merge": False, "url": hussey_url(16),
    }]


def hss4(path, _cache):
    if __package__:
        from .american_catalogues import HSS4, HSS4_SYNOPSIS
    else:
        from american_catalogues import HSS4, HSS4_SYNOPSIS
    rows, seen = {}, set()
    by_text, seals = {}, {}
    editorial = "https://archive.org/details/pt2sumeriantable00hussuoft/page/n8/mode/1up"
    batches = ((1313, 1346, 1895), (1379, 1868, 1899), (3575, 3584, 1903), (3624, 3717, 1904))
    for p, r in records(path):
        if not has_collection(r, 17):
            continue
        refs = pub_refs(r, 17696)
        if not refs:
            continue
        ref, = refs
        if ref in seen:
            raise ValueError(f"Repeated HSS 4 reference {ref}")
        seen.add(ref)
        page, museum, size = HSS4[ref]
        url = hussey_url(page)
        number = int(ref)
        by_text[number] = p
        seals[number] = {v["seal_no"] for v in r.get("seals", [])}
        numbers = [ref, ref + "A"] if ref + "A" in HSS4 else [ref]
        register = [{"text": n, "museum_number": HSS4[n][1], "size": HSS4[n][2]} for n in numbers]
        issues = []
        obj = {"collection": "Harvard Semitic Museum"}
        raw = r.get("accession_no", "")
        matched = raw.upper().lstrip("0") in {entry["museum_number"] for entry in register}
        if not matched:
            issues.append(issue("registration_disagreement", f"Register {museum} vs CDLI {raw}"))
        if ref == "43":
            issues.append(issue("shared_identifier", "Register 1454 also found as CDLI accession 01454 on P405865"))
        if len(numbers) > 1:
            issues.append(issue("component_scope", "Separate case and inner tablet entries, see synopsis p. 17"))
        if ref == "56":
            issues.append(issue("unusual_dimension", "First measurement 1.2 as printed"))
        for low, high, year in batches:
            if low <= int(museum) <= high:
                obj["acquisition"] = {"method": "purchase", "year": str(year), "from": "dealers in New York",
                                      "scope": f"published museum nos. {low}–{high}", "url": editorial}
                break
        else:
            issues.append(issue("acquisition_range", "Museum number outside editorial note ranges"))
        if len(numbers) > 1:
            for part in register:
                part["component"] = "inner tablet" if part["text"].endswith("A") else "case"
        synopsis = hussey_details(number, HSS4_SYNOPSIS[number], r, obj, issues)
        synopsis_pages = ("pp. " if "–" in synopsis["pages"] else "p. ") + synopsis["pages"]
        rows[p] = compact({
            "source": "american_hss4", "status": "confirmed" if matched else "candidate", "url": url,
            "basis": "HSS 4 text and historical museum number" if matched else "HSS 4 text only, check accession",
            "object": obj, "issues": issues, "details": {
                "synopsis": synopsis, "register": register, "unit_note": "Probably cm, column unlabeled", "cdli_accession": raw
            },
            "publications": [publication(17696, "STH 2 = HSS 4", "Mary Inda Hussey",
                "Sumerian Tablets in the Harvard Semitic Museum, Part II", "1915", url,
                f"Text {ref}, synopsis {synopsis_pages}, register p. {page}, editorial note")],
        })
    hussey_parallels(rows, by_text, seals)
    return rows


# References in Hussey's synopsis and footnotes checked against the exact
# CDLI work and number. The last tuple identifies the HSS 4 context.
HUSSEY_CITATIONS = {
    # publication ID, exact text: (Hussey page, locator, HSS 4 context)
    (15969, "pl. 16, BM 017765"): [(2, "§13 and n. 3, CT VII 17765 II 22–23 and I 14", 3)],
    (17906, "630"): [(14, "n. 5, canal name", 103)],
    (17906, "694"): [(6, "nn. 18 and 20, obv. 2 and rev. 2", 5)],
    (17906, "696"): [(7, "n. 3, textile terminology", 6)],
    (17906, "702"): [(14, "n. 5, canal name", 103)],
    (17906, "703"): [(7, "n. 3, textile terminology", 6)],
    (17906, "845"): [(17, "n. 1, term compared with tur-gud-gur", 147)],
    (17906, "892"): [(7, "n. 2, wooden implements", 6)],
    (17906, "935"): [(14, "n. 5, canal name", 103)],
    (17906, "1012"): [(5, "n. 1, clothing terminology", 5)],
    (42566, "003"): [(2, "n. 4, TUT 3 II 12", 3)],
    (42566, "124"): [(6, "n. 14, TUT 124 IX 10", 5)],
    (42566, "126"): [
        (3, "inventory arrangement", 5), (5, "n. 2, classification of objects", 5),
        (6, "nn. 11 and 14, stone and copper", 5), (12, "n. 6, TUT 126 VII 8", 59)],
    (42566, "139"): [(8, "compare TUT 139 I 1–IV 6 with HSS 4 no. 14 obv. I 1–rev. I 18", 14)],
    (42566, "149"): [(8, "mill personnel", 14)],
    (42566, "154"): [(2, "n. 4, TUT 154 II 5", 3)],
    (42566, "159"): [(15, "n. 2, TUT 159 XII 31", 117), (16, "n. 1, TUT 159 XII 22", 125)],
}


def numbered_targets(path, wanted):
    found = {}
    for p, r in records(path):
        for v in r["publications"]:
            pair = (v["publication_id"], v.get("exact_reference", ""))
            if pair not in wanted:
                continue
            if pair in found and found[pair] != p:
                raise ValueError(f"Ambiguous publication reference {pair}")
            found[pair] = p
    if missing := wanted - set(found):
        raise ValueError(f"Missing publication references {missing}")
    return found


def hussey_refs(path, _cache):
    """Distinguish a citation in a discussion from an edition of the cited object."""
    contexts = {(17696, str(n)) for entries in HUSSEY_CITATIONS.values() for _, _, n in entries}
    refs = numbered_targets(path, set(HUSSEY_CITATIONS) | contexts)
    rows = {}
    for key, entries in HUSSEY_CITATIONS.items():
        p = refs[key]
        if p in rows:
            raise ValueError(f"Multiple Hussey cross-references for {p}")
        volume = {15969: "CT 7", 17906: "ITT 2", 42566: "TUT"}[key[0]]
        locator = f"{volume} {key[1]}"
        url = hussey_url(entries[0][0])
        citations = []
        links = []
        for page, note, number in entries:
            text = f"p. {page}, no. {number}, {note}"
            citations.append(text)
            links.append({"kind": "compared_with", "target": refs[17696, str(number)],
                          "evidence": "Hussey 1915, " + text, "status": "asserted",
                          "identity_merge": False, "url": hussey_url(page)})
        pub = publication(17696, "STH 2 = HSS 4", "Mary Inda Hussey",
                          "Sumerian Tablets in the Harvard Semitic Museum, Part II", "1915", url,
                          locator + ", cited " + " / ".join(citations))
        pub["type"] = "citation"
        rows[p] = {
            "source": "american_hussey_refs", "status": "asserted", "url": url,
            "basis": "Unique CDLI citation for the numbered work cited in Hussey's synopsis",
            "details": {"cited_text": locator, "cited_work": f"cdli:{key[0]}"},
            "publications": [pub], "relations": links,
        }
    return rows


def nies_url(page):
    return f"https://archive.org/details/urdynastytablets00niesuoft/page/n{page + 11}/mode/1up"


def nies_notes(key, r, issues, data):
    colour, firing, local_condition, motif = data.NIES_DESCRIPTION[key]
    pages, = [pages for pages, numbers in data.NIES_SUMMARIES.items() if key in map(str, numbers)]
    start = int(pages.split("–")[0])
    edition = ("pp. " if "–" in pages else "p. ") + pages
    locator = f"Translations and Summaries, {edition}, no. {key.upper()}"
    credit = "James Buchanan Nies (1920), scan from Robarts Library, University of Toronto"
    rights = "Public domain in the US. Link to digitization only."
    resources = [{
        "kind": "annotated_edition", "language": "English", "url": nies_url(start),
        "locator": locator, "credit": credit, "rights": rights,
    }]
    for page, numbers in data.NIES_SEAL_PAGES.items():
        if key in map(str, numbers):
            resources.append({
                "kind": "drawing", "part": "seal impression", "url": nies_url(page),
                "locator": f"p. {page}, no. {key}, reconstruction from impressions (method on pp. 2–3)",
                "credit": "Wm. Max Müller in " + credit, "rights": rights,
            })
    dates = [date for date, numbers in data.NIES_YEARS.items() if key in map(str, numbers)]
    if len(dates) > 1:
        raise ValueError(f"Conflicting UDT year transcriptions for no. {key}")
    if dates:
        cdli = r.get("dates_referenced", "")
        year = re.fullmatch(r"Bur-Sin (\d+)", dates[0])
        if year and re.search(r"[A-Za-z].*?\.\d\d\.", cdli) and f"Amar-Suen.{int(year[1]):02d}." not in cdli:
            issues.append(issue("historical_date_difference", f"Nies {dates[0]} vs CDLI {cdli}"))
    corrections = []
    for page, numbers in data.NIES_CORRECTIONS.items():
        if key in map(str, numbers):
            corrections.append({"page": str(page), "url": nies_url(page), "section":
                "Catalogue" if page == 188 and key in {"5", "60"} else "Translations"})
    if key.isdigit() and (int(key) in data.NIES_COPY_CORRECTIONS or key == "89"):
        corrections.append(compact({"page": "194", "url": nies_url(194), "section": "Corrections in the Texts",
                                    "lines": data.NIES_COPY_CORRECTIONS.get(int(key))}))
    if key == "34":
        issues.append(issue("historical_date_difference",
                            "UDT catalogue p. 16 gives month 10, translation p. 44 month 5"))
    if key == "60":
        issues.append(issue("citation_variant",
                            "Compare OBI 248 and 249 on p. 20 with OBTR 248 and 249 and JAOS 18 on p. 188"))
    descriptions = {
        "7": "Nies assigns the seal to the recipient’s brother (p. 38)",
        "19": "Nies compares the reading of a sign on the seals of nos. 19 and 22 (p. 40)",
        "20": "Nies assigns different seal legends to obverse and reverse (p. 41)",
        "27": "Nies reports that the case remained unopened to preserve its seal design (p. 42)",
        "28": "Nies suggests that the seal may have been borrowed (p. 43)",
        "35": "Nies interprets the pair of holes as attachment points for a label on a box (p. 44)",
        "54": "Nies describes traces of earlier writing under the accounts (p. 49)",
        "59": "Nies discusses an erased payroll with a surviving colophon (pp. 1–2 and 52–54)",
        "89": "Nies mentions a possible erasure in line 4 (p. 66)",
        "162a": "Nies reports sealing by Sheshkalla and an uncertain date (p. 77)",
    }
    details = compact({
        "historical_colour": colour, "firing": firing, "local_condition": local_condition,
        "impression_note": motif, "editorial_observation": descriptions.get(key),
        "historical_date": dates[0] if dates else None, "corrections": corrections,
        "provenience_basis": {"scope": "Tello group as assigned by Nies in the introduction, p. 1",
                              "url": nies_url(1), "excavation_verified": False},
    })
    return details, resources, edition


def nies_comparisons(rows, refs, seals):
    # Nies is comparing designs, texts or legends. A shared personal name
    # does not by itself identify a seal, much less an entire tablet.
    for n, other, page, basis in [
        ("18", "9", 12, "Nies compares the combat motifs"),
        ("17", "25", 12, "Nies compares the impression designs"),
        ("23", "6", 13, "Nies compares the two-figure scene"),
        ("59", "58", 52, "Nies compares two lists prepared for the official paying the temple personnel"),
        ("71", "69", 22, "Nies compares the livestock accounts"),
        ("76", "73", 64, "Nies compares two sheep-shearing accounts"),
        ("78", "75", 23, "Nies compares two flock reports"),
    ]:
        rows[refs[n]].setdefault("relations", []).append({
            "kind": "compared_with", "target": refs[other], "evidence": f"UDT p. {page}. {basis}",
            "status": "asserted", "identity_merge": False, "url": nies_url(page),
        })
    for n, other, page, expected, status, basis in [
        ("14", "2", 40, "S003124", "confirmed",
         "Nies pp. 37 and 39–40 names Lukalkal, son of Urkal. He distinguishes the seated figures in the designs."),
        ("22", "19", 41, "S004682", "confirmed",
         "Nies pp. 40–41 names Ursagubki, son of Ili, and compares the legends."),
        ("24", "16", 42, "S005011", "candidate",
         "Nies pp. 40–42 gives Urkal and Urkalshesh respectively for the scribe, son of Urbau, in nos. 16 and 24. "
         "See the qualification on p. 42."),
    ]:
        if seals[n] & seals[other] != {expected}:
            raise ValueError(f"Review UDT seal concordance for {n} and {other}")
        rows[refs[n]].setdefault("relations", []).append({
            "kind": "same_seal_owner", "target": refs[other], "status": status, "identity_merge": False,
            "evidence": f"{basis} CDLI links both to {expected}.", "url": nies_url(page),
        })


def nies(path, _cache):
    if __package__:
        from . import american_catalogues as data
    else:
        import american_catalogues as data
    rows, by_text, seals = {}, {}, {}
    for p, r in records(path):
        if not has_collection(r, 516):
            continue
        refs = pub_refs(r, 43123)
        if not refs:
            continue
        ref, = refs
        key = ref.lstrip("0")
        if key in by_text:
            raise ValueError(f"Repeated UDT reference {key}")
        by_text[key] = p
        seals[key] = {v["seal_no"] for v in r.get("seals", [])}
        page, condition, size, subject = data.NIES[key]
        url = nies_url(page)
        issues = []
        if "?" in size:
            issues.append(issue("scan_uncertain", "Blurred measurement, check question-marked values before use"))
        if key == "85":
            issues.append(issue("period_uncertain", "Nies questions attribution to the Ur dynasty"))
        details, resources, edition = nies_notes(key, r, issues, data)
        details.update({"historical_subject": subject, "catalogue_year": "1920", "udt_reference": ref})
        publication_ref = f"No. {key.upper()}, register p. {page}, Translations and Summaries {edition}"
        if corrections := details.get("corrections"):
            publication_ref += ", errata " + ", ".join("p. " + c["page"] for c in corrections)
        rows[p] = compact({
            "source": "american_nies", "status": "asserted", "url": url,
            "basis": "CDLI UDT text reference and Nies collection",
            "object": {"collection": "Nies Babylonian Collection", "preservation": condition,
                       "material": details["firing"] + " clay", "dimensions": size, "provenience": "Tello"},
            "details": details, "resources": resources, "issues": issues,
            "publications": [publication(43123, "UDT", "James Buchanan Nies",
                "Ur Dynasty Tablets", "1920", url, publication_ref)],
        })
    nies_comparisons(rows, by_text, seals)
    return rows


# These citations refer to the outside tablet in the context of a UDT
# discussion. They are additional publication references, never editions of
# those tablets. The JAOS keys retain the punctuation of the CDLI snapshot.
NIES_CITATIONS = {
    # publication ID, exact reference: (Nies page, UDT no., scope)
    (8213, "064"): [(2, 59, "erasure and colophon"), (51, 58, "interpretation of numerals")],
    (15952, "36-37, BM 017751"): [(59, 66, "CT V pl. 36, III 4–5, granary name")],
    (15969, "pl. 47, BM 017775"): [(46, 41, "assignment of personnel")],
    (16084, "pl. 26-27, BM 014315"): [(54, 60, "CT X pl. 26, personnel list")],
    (16084, "pl. 32, BM 021355"): [(54, 60, "CT X pl. 32, personnel list")],
    (42566, "016"): [(49, 54, "TUT 16 VII 23, title of Bazi")],
    (42566, "017"): [(49, 55, "TUT 17 I 9, comparison with UDT 55 line 13")],
    (42566, "113"): [(50, 56, "TUT 113 IV 7–8, place name")],
    (42566, "124"): [(188, 1, "errata for p. 37 line 11, implements")],
    (42566, "139"): [(54, 60, "personnel list, discussion continues on p. 55")],
    (42566, "152"): [(52, 59, "personnel list and numerals")],
    (42566, "160"): [(39, 9, "TUT 160 VI 20, place name"), (50, 56, "TUT 160 VIII 7–9, place name")],
    (42566, "164-13"): [(65, 82, "TUT 164 no. 13, oil measures")],
    (42566, "280"): [(188, 1, "errata for p. 37 line 11, implements")],
    (1654421, ")364 1"): [(54, 60, "JAOS 18 p. 364 no. 1, personnel list, also UDT errata p. 188")],
    (1654421, ") 365 2"): [(54, 60, "JAOS 18 p. 365 no. 2, personnel list, also UDT errata p. 188")],
}


def nies_refs(path, _cache):
    contexts = {(43123, f"{n:03d}") for entries in NIES_CITATIONS.values() for _, n, _ in entries}
    refs = numbered_targets(path, set(NIES_CITATIONS) | contexts)
    rows = {}
    for key, entries in NIES_CITATIONS.items():
        p = refs[key]
        if p in rows:
            raise ValueError(f"Multiple Nies entries for {p}")
        volume = {8213: "Amherst", 15952: "CT 5", 15969: "CT 7", 16084: "CT 10",
                  42566: "TUT", 1654421: "JAOS 18"}[key[0]]
        locator = volume + " " + {")364 1": "p. 364 no. 1", ") 365 2": "p. 365 no. 2"}.get(key[1], key[1])
        url = nies_url(entries[0][0])
        citations = []
        links = []
        for page, number, note in entries:
            text = f"p. {page}, no. {number}, {note}"
            citations.append(text)
            evidence = "Nies 1920, " + text
            parallel = number == 60
            if parallel:
                evidence += ". Nies lists six similar texts with variations and distinct dates."
            links.append({"kind": "textual_parallel" if parallel else "compared_with",
                          "target": refs[43123, f"{number:03d}"], "evidence": evidence, "status": "asserted",
                          "identity_merge": False, "url": nies_url(page)})
        pub = publication(43123, "UDT", "James Buchanan Nies", "Ur Dynasty Tablets", "1920", url,
                          locator + ", cited " + " / ".join(citations))
        pub["type"] = "citation"
        rows[p] = {
            "source": "american_nies_refs", "status": "asserted", "url": url,
            "basis": "Unique CDLI citation for the numbered work cited by Nies",
            "details": {"cited_text": locator, "cited_work": f"cdli:{key[0]}"},
            "publications": [pub], "relations": links,
        }
    return rows


def haverford_comparisons(rows, keys):
    """Only explicit cross-references in the register, including 'the preceding'."""
    for pairs, note in (
        ([(n, 12) for n in (11, 16, 42, 43, 44, 45, 64, 65)] +
         [(n, 45) for n in (47, 64, 65)], "comparison of possible or intact case tablets"),
        ([(n, 231) for n in (234, 301, 305, 311, 332)] + [(235, 234)], "comparison of palimpsests"),
        ([(10, 81)], "note 2 compares the Dagon year formula with the reading in part 1, p. 21"),
        ([(49, 48)], "same historical month and year, with two possible rulers"),
        ([(79, 78)], "comparison of the shape of the two sealed objects"),
        ([(399, 29)], "possible wool account compared with no. 29 on plates 23 and 24"),
    ):
        for n, other in pairs:
            if str(n) not in keys or str(other) not in keys:
                continue
            row, target = rows[keys[str(n)]], keys[str(other)]
            locator = row["publications"][0]["reference"]
            row.setdefault("relations", []).append({
                "kind": "compared_with", "status": "asserted", "target": target,
                "identity_merge": False, "url": row["url"], "target_url": rows[target]["url"],
                "evidence": f"Barton, HLC {locator}, refers to no. {other} ({note}).",
            })


def haverford_date(date, record, issues):
    # Compare only single, explicit regnal numbers. The old month numbers
    # and interpretations of year names are retained without conversion.
    m = re.fullmatch(r"(Dungi|Bur-Sin|Gimil-Sin) (\d+)(?:,.*)?", date)
    if not m or " or " in date:
        return
    names = {"Dungi": "Šulgi", "Bur-Sin": "Amar-Suen", "Gimil-Sin": "Šū-Suen"}
    dated = record.get("dates_referenced") or ""
    years = re.findall(r"(Šulgi|Amar-Suen|Šū-Suen|Ibbi-Suen)\.(\d{2})\.", dated)
    if any(int(year) for _, year in years) and (names[m[1]], m[2].zfill(2)) not in years:
        issues.append(issue("historical_date_difference",
                            f"Barton gives {m[1]} {m[2]}. CDLI gives {dated}"))


def haverford_plate_review(key, p, ref, details, issues):
    # 143 occurs once as the HLC tablet number and once as the plate number
    # of a different text. These are separately identifiable objects.
    if key == "143":
        if (p, ref) != ("P110019", "HLC 143 (pl. 018)"):
            raise ValueError(f"Check revised HLC no. 143 reference {ref}")
        details["plate_review"] = {
            "url": "https://archive.org/details/haverfordlibrary01bartuoft/page/n72/mode/1up",
            "location": "part 1, pl. 18, third copy, labelled 143",
            "observation": "Six obverse lines with groups of numerals on alternate lines. "
                           "The register identifies grain storage.",
            "other_reference": "Part 3, pl. 143, lower copy is no. 381 (P110250).",
        }
        issues.append(issue("edition_content_difference",
                            "The 22-line legal edition in ORACC epsd2/admin/ur3/P110019 conflicts with the "
                            "copy and register for no. 143. Compare no. 381 on plate 143."))
    if key == "381":
        if (p, ref) != ("P110250", "HLC 381 (pl. 143)"):
            raise ValueError(f"Check revised HLC no. 381 reference {ref}")
        details["plate_review"] = {
            "url": "https://archive.org/details/haverfordlibrary03bartuoft/page/n152/mode/1up",
            "location": "part 3, pl. 143, lower copy, labelled 381",
            "observation": "Fragment with long obverse and three lines at the bottom of the reverse. "
                           "Part 3, pp. 18 and 20 index Ur-Utu, Ur-Bau and Ur-Dumuzi at i 2, i 9 and i 16.",
            "other_reference": "No. 143 (P110019) is on part 1, pl. 18.",
        }


def haverford(path, _cache):
    if __package__:
        from .american_catalogues import HAVERFORD, HAVERFORD_READINGS
    else:
        from american_catalogues import HAVERFORD, HAVERFORD_READINGS
    if HAVERFORD.keys() != HAVERFORD_READINGS.keys():
        raise ValueError("Check HLC register entries")
    rows, keys = {}, {}
    for p, r in records(path):
        refs = pub_refs(r, 17304)
        if not refs:
            continue
        ref, = refs
        m = re.fullmatch(r"HLC\s+(.+?)\s*\(pl\.\s*(.*?)\)", ref)
        if not m:
            raise ValueError(f"Unknown HLC reference {ref}")
        key = m[1].lstrip("0")
        if key == "58":  # Plate 70, absent from the registers of measurements.
            continue
        numbers = {"54 frags.": ["54"], "72 + 054 frags": ["72", "54"],
                   "299+357": ["299+357", "357+299"]}.get(key, [key])
        if key in keys:
            raise ValueError(f"Duplicate HLC identifier {key}")
        keys[key] = p
        entries, pubs, issues = [], [], []
        for number in numbers:
            for part in (1, 2, 3):
                if (part, number) not in HAVERFORD:
                    continue
                page, size, note = HAVERFORD[part, number]
                plates, date, subject, physical = HAVERFORD_READINGS[part, number]
                scan = page + {1: 9, 2: 3, 3: 5}[part]
                url = f"https://archive.org/details/haverfordlibrary0{part}bartuoft/page/n{scan}/mode/1up"
                entries.append(compact({"part": part, "number": number, "page": page,
                                        "dimensions": size, "physical_notes": physical or note,
                                        "plates_as_printed": [int(v) for v in plates.split(", ")],
                                        "historical_date": date, "historical_subject": subject}))
                pubs.append(publication(17304, "HLC", "George A. Barton (ed.)",
                    "Haverford Library Collection of Cuneiform Tablets or Documents from the Temple Archives of Telloh",
                    "1918", url, f"part {part}, p. {page}, no. {number}, register cites pl. {plates}"))
                if part == 1 and number in ("12", "379"):
                    revised = {"12": "Gimil-Sin, year after consecration of ship Antelope of the Deep",
                               "379": "Bur-Sin 9, appointment of high priest of Nannar KAR-ZI-DA"}[number]
                    correction = "https://archive.org/details/haverfordlibrary02bartuoft/page/n30/mode/1up"
                    entries[-1]["date_correction"] = {
                        "reading": revised, "reference": "part 2, p. 27", "url": correction,
                    }
                    pubs.append({**pubs[-1], "url": correction,
                                 "reference": f"part 2, p. 27, correction to part 1, p. {page}, no. {number}"})
                    date = revised
                haverford_date(date, r, issues)
                if "?" in size:
                    issues.append(issue("scan_uncertain", "Blurred figure, check question-marked measurement"))
        if set(numbers) != {e["number"] for e in entries}:
            raise ValueError(f"Missing register entry for {ref}")
        cited = set(map(int, re.findall(r"\d+", m[2])))
        printed = {n for e in entries for n in e["plates_as_printed"]}
        candidate = not cited or not cited.issubset(printed)
        if candidate:
            plate = ", ".join(map(str, sorted(printed)))
            issues.append(issue("plate_difference", f"Register cites plate {plate}, CDLI cites {m[2]}"))
        if key == "98":
            issues.append(issue("printed_month", "Part 2 p. 33 prints month 17 for Tammuz, elsewhere month 7"))
        if "54" in numbers:
            issues.append(issue("component_scope", "No. 54 fragments occur in both P109932 and P109950 references"))
        sizes = list(dict.fromkeys(e["dimensions"] for e in entries if "dimensions" in e))
        if len(sizes) > 1:
            issues.append(issue("dimensions_difference", "Different thicknesses in parts 1 and 3"))
        details = {"hlc_reference": ref, "register": entries}
        haverford_plate_review(key, p, ref, details, issues)
        rows[p] = compact({
            "source": "american_haverford", "status": "candidate" if candidate else "asserted",
            "url": pubs[0]["url"], "basis": "CDLI HLC reference to historical tablet number",
            "object": compact({"dimensions": one(sizes) if len(numbers) == 1 and len(sizes) == 1 else None,
                               "preservation": entries[0].get("physical_notes") if len(entries) == 1 else None}),
            "details": details,
            "issues": issues, "publications": pubs,
        })
    haverford_comparisons(rows, keys)
    return rows


def congress(path, _cache):
    # African and Middle Eastern Division, Cuneiform Tablet Collection.
    # Item pages, including image-sequence counts, manually checked 2026-12-26.
    facts = {
        "LoC 014": ("2020741383", "19 cm wide × 18 cm high", (3, 2, 10),
                    "Accounting tablet", "2200–1900 BCE", "Rations for temple dependents",
                    "Six columns per side, some incomplete"),
        "LoC 034": ("2020741403", "3 3/4 × 4 cm", (6, 2, 2),
                    "Bill of sale", "Shulgi 44 (2050 BCE)", "Livestock receipt, interpretation incomplete",
                    "Cylinder seal impression over text, illegible"),
    }
    rows = {}
    for p, r in records(path):
        mark = r.get("museum_no")
        if not has_collection(r, 383) or mark not in facts:
            continue
        lccn, size, counts, title, date, subject, condition = facts[mark]
        number = int(mark.split()[1])
        url = f"https://www.loc.gov/item/{lccn}/"
        issues = [issue("geographic_heading_difference",
                        "LoC topic and location headings name Drehem, CDLI assigns Girsu. A subject heading is not a findspot.")]
        if number == 34:
            issues.append(issue("dimensions_difference", "37.5 mm in LoC versus 37 mm in CDLI, possible rounding"))
        rows[p] = {
            "source": "american_congress", "status": "confirmed", "url": url,
            "basis": "Library of Congress collection and tablet number, compatible dimensions",
            "identifiers": [{"scheme": "lccn", "value": lccn, "url": f"https://lccn.loc.gov/{lccn}"},
                            {"scheme": "loc_call_number", "value": f"PJ3719 .M56 no. {number}", "url": url}],
            "object": {"material": "clay", "dimensions": size, "preservation": condition,
                       "acquisition": {"year": "1929", "from": "Kirkor Minassian"}},
            "details": {"catalogue_title": title, "catalogue_date": date, "subject": subject,
                        "location_heading": "Drehem", "language": "Sumerian"},
            "resources": [{"kind": kind, "url": url, "sequence_images": n, "access": "item page",
                           "credit": "Library of Congress, African and Middle Eastern Division, Cuneiform Tablet Collection",
                           "rights": "Public domain per Library of Congress"}
                          for kind, n in zip(("photo", "drawing", "transcription"), counts)],
            "issues": issues,
        }
    return rows


def compare_measurements(issues, size, record):
    dimensions = zip(("height", "width", "thickness"), size.split("×"))
    delta = [f"{axis} {value} vs CDLI {record[axis]}" for axis, value in dimensions
             if value.isdigit() and record.get(axis) and float(record[axis]) != int(value)]
    if delta:
        issues.append(issue("dimensions_difference", "Printed order compared in mm, " + ", ".join(delta)))


def notizia(path, _cache):
    if __package__:
        from .american_catalogues import NOTIZIA
    else:
        from american_catalogues import NOTIZIA
    url = ("https://www.academia.edu/432544/I_testi_dei_messaggeri_da_"
           "%C4%9Cirsu_Laga%C5%A1_della_Terza_Dinastia_di_Ur")
    rows = {}
    seen = set()
    for p, r in records(path):
        refs = [int(x) for x in pub_refs(r, 110576) if x.isdigit()]
        if not refs:
            continue
        key, = refs
        if key in seen:
            raise ValueError(f"Duplicate Nisaba 22 text {key}")
        seen.add(key)
        prefix, mark, accession, size, maximum, date, page, concordance = NOTIZIA[key]
        expected = "SM " + accession if prefix == "HSM" else "BM " + mark
        normalized = re.sub(r"\b0+(\d)", r"\1", r.get("museum_no", ""))
        match = has_collection(r, 17 if prefix == "HSM" else 868) and expected == normalized
        if prefix == "HSM":
            match = match and bool(re.match(r"0*" + mark + r"\b", r.get("accession_no", "")))
        issues = []
        status = "confirmed" if match else "candidate"
        registration = None
        if (p == "P381655" and key == 20 and expected == "BM 85427 A"
                and normalized == "BM 85427" and has_collection(r, 868)
                and [v["external_resource_key"] for v in r.get("external_resources", [])
                     if v.get("external_resource_id") == 92] == ["W_1899-0415-234-a"]):
            registration = "W_1899-0415-234-a"
            status = "asserted"
            issues.append(issue("inventory_suffix_difference",
                "Both tables give BM 85427 A. CDLI omits the letter on the inventory "
                "but links the registration ending in -a. See the separate museum evidence."))
        elif not match:
            issues.append(issue("inventory_difference", "Check publication inventory against " + r.get("museum_no", "")))
        if key == 76:
            issues.append(issue("duplicate_text_number",
                "Catalogue also labels BM 23446 as 76. Concordance and both CDLI marks support HSM 1345."))
        compare_measurements(issues, size, r)
        dossier = {152: "šuku ensi", 164: "šuku ensi", 159: "kennelmen", 163: "kennelmen"}.get(key)
        rows[p] = compact({
            "source": "american_notizia", "status": status, "url": url,
            "basis": "Nisaba 22 text number, catalogue and concordance checked against collection and inventory",
            "object": compact({"museum_no": f"{prefix} {mark}", "accession_no": accession,
                               "dimensions": size.replace("×", " × ") + (" mm (maximum)" if maximum else " mm")}),
            "details": compact({"text_number": str(key), "source_date": date, "dossier_note_299": dossier,
                                "cdli_bm_registration": registration}),
            "issues": issues, "publications": [publication(110576, "Nisaba 22", "Palmiro Notizia",
                "I testi dei messaggeri da Ĝirsu-Lagaš della Terza Dinastia di Ur", "2009", url,
                f"§8 no. {key}, catalogue p. {page}, concordance p. {concordance}")],
        })
    return rows


def kelsey(path, _cache):
    url = "https://www.academia.edu/2765868/Messenger_Texts_in_the_Kelsey_Museum"
    # Brisch's catalogue, article page 8. Inventory, no., mm, date, subject.
    catalogue = {
        "KM 89013": (1, "38×27×17", "AS?.--.10.18", "Rations including Ur-Enlil"),
        "KM 89019": (2, "39×29×?", "?", ""),
        "KM 89022": (3, "28×22×13", "AS.08.04.00", "Messenger rations"),
        "KM 89031": (4, "39×25×19", "--.--.09.00", "Ansan and Simaski routes"),
        "KM 89034": (5, "37×29×14", "--.--.05.00", "Boat cargo?"),
        "KM 89045": (6, "27×23×16", "--.--.12.25", "Pursuit of absentees"),
        "KM 89052": (7, "44×30×16", "--.--.04.00", "Nippur and Ansan"),
        "KM 89054": (8, "43×28×19", "--.--.04.24", "Grain, fish and fowl"),
        "KM 89068": (9, "40×30×17", "--.--.04.02", "Messengers"),
        "KM 89069": (10, "45×27×18", "date broken", "Susa and possibly Adamdun"),
        "KM 89070": (11, "47×29×18", "--.--.04.23", "Riverbank and Susa"),
        "KM 89081": (12, "29×31×13", "AS.08.03.00", "Two messengers"),
        "KM 89534": (None, "", "Amar-Suen 1", "Two-month balanced account"),
    }
    rows = {}
    for p, r in records(path):
        mark = r.get("museum_no")
        if not has_collection(r, 1185) or mark not in catalogue:
            continue
        number, size, date, subject = catalogue[mark]
        issues = []
        compare_measurements(issues, size, r)
        if number in (2, 7):
            issues.append(issue("provenience_uncertain", "Brisch questions Girsu attribution"))
        if number == 2:
            issues.append(issue("missing_object", "Reported missing at publication in 2008"))
        if number == 8:
            issues.append(issue("date_difference", "Catalogue month 04 versus CDLI month 03"))
        ref = f"catalogue no. {number}" if number else "discussion of KM 89534"
        rows[p] = compact({
            "source": "american_kelsey", "status": "confirmed", "url": url,
            "basis": "Kelsey Museum inventory number in Brisch",
            "object": compact({"museum_no": mark, "provenience": "Girsu?" if number in (2, 7) else "Girsu",
                               "dimensions": size.replace("×", " × ") + " mm" if size else None}),
            "details": compact({"source_date": date, "subject": subject}),
            "issues": issues, "publications": [publication(78504, "Fs Sigrist pp. 25–34", "Nicole Brisch",
                "Messenger Texts in the Kelsey Museum of Archaeology at the University of Michigan", "2008", url, ref)],
        })
    return rows


def harvard_lot(path, _cache):
    """Lot context from a contemporary study of HSM 6485, scoped to the lot."""
    doi = "10.5615/jcunestud.63.0035"
    url = "https://doi.org/" + doi
    rows = {}
    seen = set()
    for p, r in records(path):
        if not has_collection(r, 17):
            continue
        mark = r.get("museum_no", "")
        m = re.fullmatch(r"SM 1909\.05\.(\d{3})", mark)
        if not m:
            continue
        number = m[1]
        if number in seen:
            raise ValueError(f"Repeated Harvard mark {mark}")
        seen.add(number)
        named = number == "321"
        if named and not (re.match(r"0*6485\b", r.get("accession_no", "")) and pub_refs(r, 177038)):
            raise ValueError(f"Check HSM 6485 identification {p}")
        # Studevent-Hickman explicitly decodes the museum's number into
        # year, lot and item. Only no. 321 has direct acquisition evidence.
        context = {
            "scope": "lot", "mark": mark, "year": "1909", "lot": "05", "item": number,
            "lot_reference": "Studevent-Hickman 2011, p. 35 on HSM 6485 (1909.5.321)",
            "lot_url": url, "reported_vendor": "Daniel Z. Noorian, New York",
            "source_names_this_item": named,
        }
        row = {
            "source": "american_harvard_lot", "status": "asserted",
            "url": f"https://cdli.earth/artifacts/{r['id']}",
            "basis": "CDLI Harvard mark in the same 1909.05 lot as HSM 6485",
            "details": context,
        }
        if named:
            row.update({
                "url": url, "status": "confirmed",
                "basis": "Studevent-Hickman gives both Harvard numbers, CDLI also cites the article",
                "object": {"museum_no": "HSM 6485", "accession_no": "1909.5.321",
                           "dimensions": "11.70 × 7.66 × 3.10 cm",
                           "preservation": "Break between obverse and reverse, about 5–8 lines lost per face",
                           "acquisition": {"method": "purchase", "year": "1909",
                                           "from": context["reported_vendor"]}},
                "publications": [publication(177038, "JCS 63, 35–49", "Benjamin Studevent-Hickman",
                    "New Grounds for the Ù", "2011", url, "p. 35") | {"doi": doi}],
                "issues": [
                    issue("dimensions_difference", "Width 76.6 mm vs Mander and Notizia p. 241, 77 mm, possible rounding"),
                    issue("publication_priority", "The first-publication claim on p. 35 conflicts with the earlier edition by Mander and Notizia (2009)."),
                ],
            })
        rows[p] = row
    if rows and "321" not in seen:
        raise ValueError("Missing HSM 6485, the control item for Harvard lot 1909.05")
    return rows


def saporetti(path, _cache):
    url = ("https://www.academia.edu/432539/Testi_relativi_all_agricoltura_e_a_lavori_di_"
           "manutenzione_fluviale_dallo_Harvard_Semitic_Museum")
    authors = "Pietro Mander and Palmiro Notizia"
    rights = "Rights retained by authors and publisher. Article link only."
    # HSM inventory, article locator, dimensions in mm, photo and translation pages.
    entries = {
        "6374": ("introduction, p. 233", "", None, None),
        "6455": ("§1.a, p. 234", "73×50×25", 247, "234"),
        "6462": ("§1.b, p. 235", "83×49×25", 248, "235"),
        "6485": ("§2.b, pp. 241–244", "117×77×31", 249, "245–246"),
        "BM 93831": ("§2.b, pp. 241–244, Maekawa 1997 no. 127", "", None, None),
    }
    matches = {}
    for p, r in records(path):
        if has_collection(r, 17):
            m = re.match(r"0*(\d+)\b", r.get("accession_no", ""))
            if not m or m[1] not in entries:
                continue
            key = m[1]
        elif has_collection(r, 868) and r.get("museum_no") == "BM 093831" and "p. 142 127" in pub_refs(r, 10211):
            key = "BM 93831"
        else:
            continue
        if key in matches:
            raise ValueError(f"Ambiguous match to {key} in Mander and Notizia")
        matches[key] = (p, r)
    if set(matches) != set(entries):
        raise ValueError(f"Missing inventory in Mander and Notizia: {set(entries) - set(matches)}")
    rows = {}
    for key, (p, r) in matches.items():
        ref, size, photo, translation = entries[key]
        is_bm = key == "BM 93831"
        mark = key if is_bm else "HSM " + key
        pub = {
            "key": "academia:432539", "designation": "Studi Saporetti, pp. 233–251", "authors": authors,
            "title": "Testi relativi all’agricoltura e a lavori di manutenzione fluviale dallo Harvard Semitic Museum",
            "book_title": "Dallo Stirone al Tigri, dal Tevere all’Eufrate. Studi in onore di Claudio Saporetti",
            "editors": "Paola Negri Scafa and Salvatore Viaggio", "publisher": "Aracne",
            "address": "Roma", "year": "2009", "reference": ref, "url": url,
            "type": "discussion" if key == "6374" else "edition",
        }
        # CDLI records the two field texts under different publication IDs.
        partial_id = {"6455": 167407, "6462": 167408}.get(key)
        if partial_id and pub_refs(r, partial_id):
            pub["key"] = f"cdli:{partial_id}"
        issues, resources, relations = [], [], []
        details = {"subject": "Canal maintenance" if is_bm or key == "6485" else "Field measurement"}
        if key == "6374":
            if "71 HSM 6374" not in pub_refs(r, 20200):
                raise ValueError(f"Check Fish 1958 no. 71 on {p}")
            details["earlier_reference"] = "Fish 1958 no. 71, cited on p. 233 n. 2"
        else:
            details["section_author"] = "Palmiro Notizia" if is_bm or key == "6485" else "Pietro Mander"
        if key == "6462":
            details["source_date"] = "AS 7"
        if key == "6485" or is_bm:
            details["column_count"] = 6 if is_bm else 4
            if is_bm:
                details["blank_column"] = 5
            else:
                relations.append({
                    "kind": "proposed_draft_of", "target": matches["BM 93831"][0],
                    "evidence": "Notizia, §2.a pp. 240–241, reversed order of the two sections, missing date and subtotals",
                    "status": "candidate", "identity_merge": False, "url": url,
                })
        if size:
            compare_measurements(issues, size, r)
        if key != "6374":
            resources.append({"kind": "transliteration", "url": url, "credit": details["section_author"],
                              "rights": rights, "locator": ref})
        if translation:
            resources.append({"kind": "translation", "url": url, "credit": details["section_author"], "language": "Italian",
                              "rights": rights, "locator": f"p. {translation}" if "–" not in translation else f"pp. {translation}"})
        if photo:
            resources.extend({"kind": "photo", "url": url, "credit": "Palmiro Notizia, Harvard Semitic Museum",
                              "rights": rights, "face": face, "locator": f"p. {photo}"}
                             for face in ("obverse", "reverse"))
        rows[p] = compact({
            "source": "american_saporetti", "status": "confirmed", "url": url,
            "basis": "Maekawa 1997 text 127 and British Museum number in CDLI" if is_bm else "Unique HSM inventory in Harvard collection",
            "object": compact({"museum_no": None if is_bm else mark,
                               "preservation": "fragment" if key == "6485" else None,
                               "dimensions": size.replace("×", " × ") + " mm" if size else None}),
            "details": details, "issues": issues, "relations": relations,
            "publications": [pub], "resources": resources,
        })
    return rows


# Hugo Radau, Early Babylonian History (1900). Inspected Toronto scan
# earlybabylonianh00rada.pdf SHA-256 ed6ea3701353c276f2a9824a787309da6b6f0f68ea81a72e9ede33e062631206.
# A table number in this historical chronology is not a regnal year.
EAH_FORMULAS = (
    (1, 3, 263, "47a"), (4, 5, 264, "48"), (6, 8, 265, "49"), (9, 17, 265, "50a"),
    (18, 24, 265, "50b"), (104, 104, 265, "51"), (27, 32, 266, "1"),
    (33, 34, 266, "2"), (35, 54, 266, "3a"), (55, 67, 267, "4"),
    (68, 73, 267, "5"), (74, 77, 268, "6"), (78, 86, 268, "7"),
    (89, 89, 269, "11"), (91, 91, 275, "1"), (95, 95, 259, "33"),
    (99, 100, 261, "41"), (101, 101, 261, "42"), (107, 107, 279, "3"),
)
# Retain Radau's historical names, without equating his sequence to modern
# month numbers. Include only the numbers in the Girsu snapshot.
EAH_MONTHS = (
    (287, "ŠE-IL-LA", (76,)),
    (287, "GAN-MAŠ", (82, 145, 146)),
    (287, "GUD-DU-NE-SAR-SAR", (144,)),
    (287, "EZEN (dingir) NE-ŠÙ", (27, 57, 143, 151)),
    (288, "ŠU-KUL", (107, 140, 142, 150)),
    (288, "ŠU-KUL-LI", (61,)),
    (288, "ZIB-KÚ", (75, 77, 81, 139)),
    (288, "EZEN (dingir) DUMU-ZI", (12, 17, 66, 95, 152)),
    (288, "EZEN (dingir) DUN-GI", (68, 78, 84, 149)),
    (288, "EZEN (dingir) BA-U", (141, 148)),
    (289, "MU-ŠU-UL", (92, 117)),
    (289, "AMAR-A-A-SI", (7, 59, 99, 149)),
    (289, "ŠE-KIN-KUD", (2, 3, 4, 5, 6, 8, 11, 70, 71, 72, 85, 147)),
    (289, "DIR ŠE-KIN-KUD", (67,)),
)
# EAH inventory number: first page of copy, number of facing-page pairs,
# historical subject. For EAH 102 the copy and reading share one page.
EAH_EDITIONS = {
    14: (354, 1, "sheep"), 19: (356, 1, "sheep"), 35: (358, 1, "sheep"),
    37: (360, 1, "sheep"), 104: (362, 2, "sheep and goats"),
    33: (372, 2, "equids and cattle"), 34: (376, 2, "equids and cattle"),
    121: (380, 2, "equids and cattle"), 47: (386, 1, "wool"), 48: (388, 1, "wool"),
    49: (390, 1, "wool"), 122: (392, 1, "wool"), 50: (394, 1, "textiles or wool"),
    51: (396, 1, "textiles or wool"), 52: (398, 1, "textiles or wool"),
    56: (400, 2, "livestock and wool"), 107: (404, 2, "skins"), 152: (408, 1, "fodder"),
    27: (424, 1, "flour"), 54: (426, 1, "grain"), 100: (430, 1, "grain"), 102: (432, 0, "grain"),
}
EAH_REMARKS = {
    1: (323, "grain"), 3: (323, "grain"), 4: (323, "seal of a scribe"),
    5: (323, "damaged case tablet"), 7: (324, "grain expenses"), 9: (324, "possible expenses"),
    11: (324, "silver and grain"), 18: (324, "two dates"), 60: (325, "dates (fruit)"),
    61: (243, "case tablet with seal impression of Ur-Galalim"),
    63: (325, "bitumen"), 70: (325, "oil"), 72: (325, "butter"),
    91: (326, "deliveries to gods, people and institutions"), 92: (327, "receipt of dates (fruit)"),
    95: (325, "receipt of grain products"), 101: (325, "receipt of grain"), 103: (325, "two dates"),
}


def ebh_url(page):
    # The scan contains two further leaves between the date lists and the appendix.
    if not (243 <= page <= 291 or 321 <= page <= 432):
        raise ValueError(f"Unchecked EBH page offset for {page}")
    n = page + (27 if page <= 291 else 29)
    return f"https://archive.org/details/earlybabylonianh00rada/page/n{n}/mode/1up"


def ebh_resources(number, page, pairs):
    resources = []
    for side in range(pairs or 1):
        for kind in ("hand_copy", "transliteration", "translation"):
            printed = page + 2 * side + int(kind != "hand_copy" and pairs > 0)
            face = ("obverse", "reverse")[side] if pairs > 1 else None
            resources.append(compact({
                "kind": kind, "url": ebh_url(printed), "face": face,
                "language": "English" if kind == "translation" else None,
                "locator": f"p. {printed}, E. A. H. {number}",
                "credit": "Hugo Radau (1900), Robarts Library, University of Toronto",
                "rights": "Public-domain book in the United States. Link to scan only.",
            }))
    return resources


def hoffman(path, _cache):
    rows = {}
    seen = set()
    for p, r in records(path):
        mark = r.get("museum_no", "")
        if not (has_collection(r, 6) and mark.startswith("EAH ")):
            continue
        if not re.fullmatch(r"EAH \d+[a-z]?(?: \(\+\) EAH \d+)?", mark):
            raise ValueError(f"Review EAH mark {mark}")
        numbers = [int(x) for x in re.findall(r"EAH (\d+)", mark)]
        number = numbers[0]
        if seen.intersection(numbers):
            raise ValueError(f"Repeated EAH inventory in {mark}")
        seen.update(numbers)
        # Historical inventory groups, p. 322.
        if 1 <= number <= 25 or 94 <= number <= 104:
            group = "Dungi III"
        elif 26 <= number <= 90:
            group = "Bur-Sin II"
        elif 91 <= number <= 93:
            group = "Gimil-Sin"
        elif 105 <= number <= 109:
            group = "ruler uncertain"
        elif 116 <= number <= 157:
            group = "palaeographic assignment"
        elif all(158 <= n <= 173 for n in numbers):
            group = "fragments"
        else:
            raise ValueError(f"Unchecked EAH inventory range {mark}")
        details = {
            "cdli_mark": mark, "historical_group": group, "group_locator": ebh_url(322),
            "collection_history": {
                "scope": "collection", "url": ebh_url(321),
                "historical_repository": "General Theological Seminary, New York",
                "purchases": ["1896, E. A. Hoffman from Noorian", "1898, six additional objects"],
            },
        }
        issues, resources, obj = [], [], {}
        locator = ["pp. 321–322 (collection and groups)"]
        start = 322
        status = "asserted"
        basis = "CDLI Hoffman mark within Radau’s inventory ranges"
        if number == 89:
            issues.append(issue("inventory_difference",
                "CDLI museum mark EAH 89 vs RA 76 p. 69 reference EAH 98. Compare EBH pp. 269 and 260."))
            status = "candidate"
        if mark.endswith("a"):
            issues.append(issue("component_scope", "Radau lists EAH 86 in a range without CDLI suffix a"))
            status = "candidate"
        if len(numbers) > 1:
            issues.append(issue("component_scope", "Both numbers occur in the fragment range, which does not establish a join"))
        if number in {80, 84, 85}:
            issues.append(issue("historical_ruler_difference", "Radau groups with Bur-Sin II, CDLI dates to Šulgi"))
        for low, high, page, item in EAH_FORMULAS:
            if low <= number <= high:
                start = page
                details["date_table"] = {"page": page, "item": item, "url": ebh_url(page)}
                locator.append(f"date list p. {page} no. {item}")
                break
        for page, month, group_numbers in EAH_MONTHS:
            if number in group_numbers:
                details.setdefault("month_table", []).append({
                    "page": page, "name": month, "url": ebh_url(page)})
                locator.append(f"month list p. {page}")
                if start == 322:
                    start = page
        if number == 149:
            issues.append(issue("multiple_months", "Radau lists EAH 149 under two different months"))
        if number == 143:
            locator.append("p. 291 (different month names)")
        if number in EAH_REMARKS:
            start, details["historical_subject"] = EAH_REMARKS[number]
            locator.append(f"p. {start}")
        elif 13 <= number <= 16 or 19 <= number <= 24 or 28 <= number <= 31 or 35 <= number <= 46:
            start = 333
            details["historical_subject"] = "livestock"
            locator.append("p. 333")
        elif 139 <= number <= 153:
            start = 328
            details["historical_subject"] = "grouped as expenditure lists"
            locator.append("p. 328")
        if number == 5:
            obj["preservation"] = "damaged case tablet"
        if number == 61:
            locator.append("seal, pp. 251–252")
            details["seal"] = {"name_as_read": "Ur-Galalim", "url": ebh_url(251)}
            for kind in ("hand_copy", "transliteration", "translation"):
                resources.append(compact({
                    "kind": kind, "part": "seal impression", "url": ebh_url(251),
                    "language": "English" if kind == "translation" else None,
                    "locator": "p. 251" if kind == "hand_copy" else "pp. 251–252",
                    "credit": "Hugo Radau (1900), Robarts Library, University of Toronto",
                    "rights": "Public-domain book in the United States. Link to scan only.",
                }))
        if number == 91:
            locator[-1] = "pp. 326–327"
            obj.update({"dimensions": "280 × 270 × 45 mm", "preservation": "obverse largely lost"})
            details["reverse"] = {"columns": 9, "approximate_lines_per_column": 50}
            issues.append(issue("historical_date_difference", "Radau p. 275 gives an accession formula, CDLI Šū-Suen 7"))
        if 158 <= number <= 173:
            obj["preservation"] = "fragment" if len(numbers) == 1 else "fragments"
        refs = pub_refs(r, 1652058)
        if number in EAH_EDITIONS:
            start, pairs, details["historical_subject"] = EAH_EDITIONS[number]
            ref, = refs
            reference = re.fullmatch(r"p\.\s*(\d+):\s*EAH (\d+)", ref)
            listed_number = {121: 111, 122: 112}.get(number, number)
            if not reference or tuple(map(int, reference.groups())) != (start, listed_number):
                raise ValueError(f"EBH plate and inventory disagree for {p}: {ref}")
            end = start + 2 * pairs - 1
            edition = f"pp. {start}–{end}" if pairs else f"p. {start}"
            locator.insert(0, edition + " (edition)")
            resources = ebh_resources(number, start, pairs)
            status = "confirmed"
            basis = "Hoffman inventory and explicit CDLI EBH page agree with Radau’s hand copy"
            if listed_number != number:
                status = "candidate"
                issues.append(issue("inventory_difference",
                    f"CDLI EBH reference {ref} gives the MVN 9 text number {listed_number}. "
                    f"Radau’s hand copy and the CDLI museum number both give EAH {number}."))
        elif refs:
            raise ValueError(f"Unchecked EBH citation {refs} on {p}")
        url = ebh_url(start)
        pub = publication(1652058, "EBH", "Hugo Radau",
            "Early Babylonian History Down to the End of the Fourth Dynasty of Ur",
            "1900", url, mark + ", " + ", ".join(locator))
        pub["type"] = "edition" if resources else "discussion" if start != 322 else "catalogue_range"
        rows[p] = compact({
            "source": "american_hoffman", "status": status, "url": url, "basis": basis,
            "object": obj, "details": details, "issues": issues, "publications": [pub], "resources": resources,
        })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", required=True, type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--articles", type=Path, help="Cache directory populated by cdli_api.py")
    parser.add_argument("--output", required=True, type=Path, help="Evidence directory")
    sources = {"hussey_refs": hussey_refs, "harvard_lot": harvard_lot, "saporetti": saporetti, "hoffman": hoffman,
               "notizia": notizia, "kelsey": kelsey,
               "sta": sta, "jaos": jaos, "arnold": arnold, "lutz": lutz,
               "congress": congress, "haverford": haverford, "nies": nies, "nies_refs": nies_refs,
               "hss4": hss4, "columbia": columbia, "princeton": princeton, "isac": isac, "met": met, "harvard": lambda path, _: harvard(path),
               "nisaba": nisaba, "newark": newark, "kalamazoo": kalamazoo}
    parser.add_argument("--only", choices=sources, nargs="+")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    data = inputs(args.cdli)
    for name in args.only or sources:
        cache = args.articles if name in {"nisaba", "newark", "kalamazoo"} else args.cache
        if not cache:
            parser.error("--articles is required for article extraction")
        rows = sources[name](data, cache)
        write(args.output / ("american_" + name + ".jsonl.gz"), rows)


if __name__ == "__main__":
    main()
