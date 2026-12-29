"""Public eBL Fragmentarium snapshots, keyed by CDLI external links."""
import argparse
import collections
import datetime
import gzip
import hashlib
import json
import re
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import requests

if __package__:
    from .checkpoint import read_response, save
    from .ebl_dates import described_date
else:
    from checkpoint import read_response, save
    from ebl_dates import described_date

try:
    from orjson import loads
except ImportError:
    from json import loads

ROOT = "https://www.ebl.lmu.de/"
API = ROOT + "api/fragments/"
LANDING = ROOT + "library/"


def inputs(path):
    links = collections.defaultdict(list)
    records = {}
    with gzip.open(path) as source:
        for line in source:
            row = loads(line)
            pid = f"P{row['id']:06}"
            records[pid] = {"museum_no": row.get("museum_no"),
                            "inscription": bool(row.get("inscription")),
                            "external_resources": row["external_resources"]}
            for link in row["external_resources"]:
                if link["external_resource_id"] == 254:
                    links[link["external_resource_key"]].append(pid)
    return links, records


def compact(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def response_path(cache, key):
    return cache / "records" / (hashlib.sha256(key.encode()).hexdigest() + ".json.gz")


def stored(cache):
    """New responses are independently replaceable. Read the older stream as well."""
    for path in sorted(cache.glob("*.json")):
        row = loads(path.read_bytes())
        if "key" in row and "fragment" in row:
            yield row
    legacy = cache / "fragments.jsonl.gz"
    if legacy.exists():
        with gzip.open(legacy) as previous:
            yield from map(loads, previous)
    for path in sorted((cache / "records").glob("*.json.gz")):
        row = read_response(path)
        if path != response_path(cache, row["key"]) or row["status"] not in (200, 404):
            raise ValueError(f"Unexpected eBL response at {path}")
        yield row


def fetch(cache, links, records, limit=None, cutoff=None, priority_prefix=None, priority_only=False,
          *, specific=None):
    # A priority file may supply a lead, never an identity. The offline
    # assembler admits new numbers only after checking their own response.
    links = dict(links)
    session = requests.Session()
    session.headers["User-Agent"] = "Girsu-catalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)"
    cache.mkdir(parents=True, exist_ok=True)
    seen = {row["key"] for row in stored(cache)}
    robots = session.get(ROOT + "robots.txt", timeout=45)
    robots.raise_for_status()
    if "Allow: /" not in robots.text or "Disallow:" in robots.text:
        raise RuntimeError("Review updated robots.txt")
    delay = max(10, int(re.search(r"Crawl-delay:\s*(\d+)", robots.text)[1]))
    def get(path):
        time.sleep(delay)
        response = session.get(API + path, timeout=60)
        if response.status_code != 404:
            response.raise_for_status()
        return response
    inventory = cache / "all"
    if not inventory.exists():
        body = get("all").content
        if not isinstance(loads(body), list):
            raise ValueError("Unexpected eBL inventory")
        save(inventory, body)
    public = set(loads(inventory.read_bytes()))
    explicit = set(links)
    add_candidates(links, records, public)
    priority = {}
    priorities = sorted(cache.glob("priority*.tsv")) if specific is None else ()
    for priority_file in priorities:
        for line in priority_file.read_text().splitlines():
            pid, key = line.split()[:2]
            if pid in records and re.fullmatch(r"[a-zA-Z0-9.,_+-]+", key):
                priority[key] = pid
    for key, pid in priority.items():
        links.setdefault(key, [pid])
    if specific is not None:
        # A narrowly selected concordance check must not drain the ordinary queue.
        links = {k: [pid] for k, pid in specific.items() if pid in records}
    # Check odd, explicitly supplied registrations even when they are absent
    # from /all. Multiple explicit components take precedence over simple keys.
    multi = {pid for pid,r in records.items()
             if sum(l["external_resource_id"] == 254 for l in r["external_resources"]) > 1}
    queue = sorted(links, key=lambda k: (
        not k.startswith(priority_prefix or ""), k not in priority and links[k][0] not in multi,
        k not in explicit and k in public and k.startswith("BM.") and k.count(".") > 1,
        k in public, k.startswith("BM.") and not re.fullmatch(r"BM\.\d+\.[A-Z]", k),
        bool(records[links[k][0]].get("inscription")), k in explicit, k
    ))
    initial = len(seen)
    failures = 0
    for key in queue:
        if (cache / "stop").exists() or (limit is not None and len(seen) - initial >= limit):
            break
        if cutoff is not None and time.time() >= cutoff:
            break
        if key in seen or (priority_only and key not in priority and links[key][0] not in multi):
            continue
        for attempt in range(3):
            try:
                response = get(quote(key, safe=""))
                row = {"key": key, "status": response.status_code, "date": response.headers.get("Date")}
                if response.ok:
                    row["fragment"] = response.json()
                break
            except requests.RequestException as exc:
                if exc.response is not None and exc.response.status_code in (401, 403, 429):
                    raise
                if attempt == 2:
                    print("Deferred", key, exc, flush=True)
                    row = None
                    break
                time.sleep(60 * (attempt + 1))
        if row is None:
            failures += 1
            if failures >= 3:
                raise RuntimeError("Three successive records failed. Resume later.")
            continue
        failures = 0
        save(response_path(cache, key), gzip.compress(compact(row), mtime=0))
        seen.add(key)
        print(len(seen), key, row["status"], flush=True)


ARCHIVE = "https://zenodo.org/records/10018951/files/fragments.json"
ARCHIVE_HASH = "4e970d8713315ca9559fb9dfd79956d5b19b1debb9941c22f8bed0339745d753"
EDITION_LICENSE = "CC BY-NC-SA 4.0 (eBL Library editions)"
MUSEUM_CREDITS = {
    "THE_BRITISH_MUSEUM": ("© The Trustees of the British Museum", "CC BY-NC-SA 4.0"),
    "THE_IRAQ_MUSEUM": ("By Permission of the State Board of Antiquities and Heritage and The Iraq Museum", None),
    "VORDERASIATISCHES_MUSEUM": ("Staatliche Museen zu Berlin, Vorderasiatisches Museum", "CC BY-SA 4.0"),
}
NUMBERS = {
    "cdliNumber": "cdli", "bmIdNumber": "bm", "archibabNumber": "archibab",
    "bdtnsNumber": "bdtns", "rstiNumber": "rsti", "chicagoIsacNumber": "isac",
    "urOnlineNumber": "ur_online", "hilprechtJenaNumber": "hilprecht_jena",
    "hilprechtHeidelbergNumber": "hilprecht_heidelberg", "metropolitanNumber": "met",
    "pierpontMorganNumber": "pierpont_morgan", "yalePeabodyNumber": "yale_peabody",
    "louvreNumber": "louvre", "ontarioNumber": "ontario", "kelseyNumber": "kelsey",
    "harvardHamNumber": "harvard_ham", "sketchfabNumber": "sketchfab",
    "spurlockNumber": "spurlock", "etcsriNumber": "etcsri", "arkNumber": "ark",
    "dublinTcdNumber": "dublin_tcd", "cambridgeMaaNumber": "cambridge_maa",
    "ashmoleanNumber": "ashmolean", "alalahHpmNumber": "alalah_hpm",
    "philadelphiaNumber": "philadelphia", "australianinstituteofarchaeologyNumber": "aia",
    "achemenetNumber": "achemenet", "nabuccoNumber": "nabucco",
    "digitaleKeilschriftBibliothekNumber": "dkb", "mdzNumber": "mdz",
    "deutschesMuseumNumber": "deutsches_museum", "smaekNumber": "smaek",
    "oraccNumbers": "oracc", "sealNumbers": "seal", "babmedNumbers": "babmed",
}


def number(value):
    if isinstance(value, dict):
        return ".".join(value[k] for k in ("prefix", "number", "suffix") if value.get(k))
    return value


def museum_key(value):
    """Convert single, unqualified inventory forms to *search* keys only.

    eBL writes Chicago's OIM A as ISACM-A and the Ashmolean year inside
    the collection code. A form must occur in the public list and be unique
    in the Girsu input. Only the fragment itself can confirm the P number.
    """
    if match := re.fullmatch(r"OIM A0*(\d+)([a-zA-Z]?)", value or ""):
        return "ISACM-A." + match[1] + ("." + match[2].upper() if match[2] else "")
    if match := re.fullmatch(r"Ashm\.? (\d{4})[.-]0*(\d+)", value or ""):
        return "Ashm-" + match[1] + "." + match[2]
    if match := re.fullmatch(r"BM 0*(\d+)([a-zA-Z])", value or ""):
        return "BM." + match[1] + "." + match[2].upper()
    match = re.fullmatch(r"([A-Za-z]+) 0*(\d+)([A-Za-z]?)", value or "")
    if match:
        return ".".join(part for part in match.groups() if part)


def clean(data):
    return {k: v for k, v in data.items() if v not in (None, "", [], {})}


def publication(ref):
    doc = ref.get("document") or {}
    key = ref.get("id")
    authors = [author.get("literal") or " ".join(
        author.get(part, "") for part in ("given", "family")
    ).strip() for author in doc.get("author", [])]
    date = (doc.get("issued") or {}).get("date-parts") or [[]]
    years = [str(part[0]) for part in date if part]
    htr = "Handwritten Text Recognition" in (ref.get("notes") or "")
    return clean({
        "key": "ebl:" + key if key else None, "reference": ref.get("pages"),
        "type": ref.get("type", "").lower(), "designation": doc.get("container-title-short") or doc.get("title-short"),
        "authors": "; ".join(authors), "title": doc.get("title"),
        "year": "–".join(years), "doi": doc.get("DOI"), "htr_notes": htr or None,
        "document_url": doc.get("URL"), "volume": doc.get("volume"),
        "series": doc.get("collection-title"), "series_number": doc.get("collection-number"),
        "publisher": doc.get("publisher"), "publisher_place": doc.get("publisher-place"),
        "container": doc.get("container-title"),
        "url": ROOT + "bibliography/references/" + quote(key, safe="") if key else None,
        "lines_cited": ref.get("linesCited"),
    })


def resources(fragment, key):
    result = []
    landing = LANDING + quote(key, safe="")
    if fragment.get("hasPhoto"):
        credit, rights = MUSEUM_CREDITS.get(fragment.get("museum"), (None, None))
        result.append(clean({"kind": "photo", "url": API + quote(key, safe="") + "/photo",
                             "credit": credit, "rights": rights, "role": "legacy"}))
    for image in fragment.get("cdliImages", []):
        if isinstance(image, str) and image and not image.startswith(("http:", "https:", "//")):
            result.append({"kind": "hand_copy" if image.endswith(("_l.jpg", "_ld.jpg")) else "photo",
                           "url": "https://cdli.earth/" + image.lstrip("/"), "provider": "CDLI",
                           "credit": "CDLI", "rights": "See CDLI terms and individual object credit"})
    for folio in fragment.get("folios", []):
        name, page = folio["name"], folio["number"]
        item = {"kind": "folio", "url": ROOT + "api/folios/" + quote(name, safe="") +
                "/" + quote(page, safe=""), "folio": name, "page": page}
        if name == "VAM":
            item.update(credit="Vorderasiatisches Museum, Staatliche Museen zu Berlin",
                        index_credit="Louisa Grill and Anita Stenke",
                        rights="Creative Commons (specific license unverified)")
        result.append(item)
    model = fragment.get("externalNumbers", {}).get("sketchfabNumber")
    if model and re.fullmatch(r"[a-fA-F0-9]{32}", model):
        result.append({"kind": "model_3d", "url": "https://sketchfab.com/3d-models/" + model})
    if fragment.get("atf"):
        contributors = list(dict.fromkeys(entry["user"] for entry in fragment.get("record", [])
                                      if entry.get("user") and entry.get("type") == "Transliteration"))
        result.append(clean({"kind": "transliteration", "url": landing, "rights": EDITION_LICENSE,
                             "credit": "; ".join(contributors)}))
        if any(line.startswith("#tr.") for line in fragment["atf"].splitlines()):
            result.append({"kind": "translation", "url": landing, "rights": EDITION_LICENSE})
    if (fragment.get("mediaSummary") or {}).get("count"):
        result.append({"kind": "media_gallery", "url": landing})
    return result


def joins(fragment, links):
    owner = number(fragment.get("museumNumber"))
    groups = fragment.get("joins", [])
    # The other P entry sees this edge without the source dossier. Retain
    # both member roles and the check and credit of the originating member.
    source = next((m for group in groups for m in group
                   if number(m.get("museumNumber")) == owner), {})
    result = []
    for group_index, group in enumerate(groups, 1):
        for join in group:
            key = number(join.get("museumNumber"))
            if not key or key == owner:
                continue
            targets = links.get(key, [])
            role = None
            if bool(source.get("isEnvelope")) != bool(join.get("isEnvelope")):
                role = "envelope" if source.get("isEnvelope") else "tablet"
            checked = join.get("isChecked") and source.get("isChecked") is not False
            result.append(clean({"kind": "envelope" if role else "join", "role": role,
                "ebl_number": owner, "source_checked": source.get("isChecked"),
                "source_joined_by": source.get("joinedBy"), "source_join_date": source.get("date"),
                "target": targets[0] if len(targets) == 1 else "ebl:" + key,
                "target_in_fragmentarium": join.get("isInFragmentarium"),
                "evidence": "eBL joins", "target_ebl_number": key, "group": group_index,
                "joined_by": join.get("joinedBy"), "date": join.get("date"),
                "checked": join.get("isChecked"), "status": "asserted" if checked else "candidate"}))
    return result


def check_partner(edge, owner, direct, records, outside):
    """Keep the other member's independent CDLI number and return evidence.

    An eBL join can point beyond this corpus. Its partner is never an
    alternative identifier of the starting tablet.
    """
    other = edge["target_ebl_number"]
    snapshot = direct.get(other)
    if not snapshot:
        return
    partner = snapshot.get("fragment", {})
    check = {"http_status": snapshot["status"], "retrieved": snapshot.get("date"),
             "url": LANDING + quote(other, safe="")}
    edge["partner"] = check
    if not partner:
        return
    if number(partner.get("museumNumber")) != other:
        check["number_mismatch"] = True
        edge["status"] = "candidate"
        return
    check["fragment_sha256"] = hashlib.sha256(compact(partner)).hexdigest()
    check["reciprocal"] = any(number(m.get("museumNumber")) == owner
                              for group in partner.get("joins", []) for m in group)
    numbers = partner.get("externalNumbers", {})
    if bid := numbers.get("bdtnsNumber"):
        check["bdtns"] = bid
    pid = numbers.get("cdliNumber")
    if not pid or not re.fullmatch(r"P\d{6,}", pid):
        return
    check["cdli"] = pid
    if edge["target"] == "ebl:" + other:
        authority = outside.get(pid, {})
        if status := authority.get("record_check", {}).get("status"):
            check["cdli_record_status"] = status
        mark = authority.get("catalogue", {}).get("object", {}).get("museum_no")
        if pid not in records and check["reciprocal"] and museum_key(mark) == other:
            edge["target"] = pid
            check.update(cdli_inventory=mark, cdli_url=authority.get("url"))
    elif edge["target"] != pid:
        edge["status"] = "candidate"


# These are explicit physical descriptions. A number in "case of" names the
# tablet, not the case's inventory. The generic "Clay tablet." heading often
# precedes a more specific description of the case or even a rejected pairing.
_NUMBERED_CASE = re.compile(
    r"(?:^|(?<=[.;] ))(?P<reading>(?:(?:fragment of |reverse of the )?case of |"
    r"clay envelope for tablet |case, not of |not case of tablet )(?P<number>[0-9]+)"
    r"(?:, (?:fragment|in two fragments))?)(?=;|\.(?:\s|$)| \(gur10\);|$)", re.I)


def case_warning(key, obj):
    """Keep the original number even when the expected pairing is rejected."""
    inventory = re.fullmatch(r"BM\.([0-9]+)\.[A-Z]", key)
    if not inventory or not (case := _NUMBERED_CASE.fullmatch(obj.get("object_remarks", ""))):
        return
    rejected = "not " in case["reading"].lower()
    if rejected or case["number"] != inventory[1]:
        return dict(kind="ebl_case_reference", value=key, reading=case["reading"],
                    tablet_number=case["number"], rejected=rejected,
                    detail="The case description rejects the pairing." if rejected else
                           "The case description names a different tablet number.")


def ductus_warning(key, fragment):
    """Keep an explicit description of handwriting distinct from dating."""
    script = fragment.get("script") or {}
    field = script.get("period")
    description = fragment.get("description") or ""
    if script.get("uncertain") or field not in ("Ur III", "Old Babylonian", "Neo-Babylonian", "Lagash II"):
        return
    for term in ("Ur III", "Old Babylonian"):
        if field == term or not re.search(
                rf"\bwritten in the (?:{term} ductus|ductus of the {term} period)\.", description, re.I):
            continue
        return dict(kind="ebl_ductus_difference", value=key, script_period=field,
                    described_ductus=term,
                    detail=f"eBL {key} classifies the script as {field} but describes the ductus as "
                           f"{term}. The description concerns the handwriting.")
    # A standalone period label can concern the physical object. Do not
    # equate this with handwriting or use a queried/alternative reading.
    if field != "Ur III" and (match := re.search(
            r"(?:^|[.;] )(Ur III|Third Dynasty of Ur)\.(?: |$)", description)):
        return dict(kind="ebl_script_context", value=key, script_period=field,
                    description_period=match[1], detail=(
                    f"The eBL {key} script label is {field}. The description gives {match[1]}. "
                    "The object period and the classification of the script can differ."))


# Whole condition clauses only. Free text includes repairs in year names,
# dates broken away, lost commodities and damage to a seal impression.
_CONDITION = {
    "nearly complete", "incomplete", "chipped", "friable", "very friable", "slightly friable",
    "partially repaired", "repaired", "repaired or cracked", "disintegrated", "badly disintegrated",
    "obverse side broken", "reverse side broken", "top broken", "obverse broken", "obverse lost",
    "broken", "broken tablet", "mostly destroyed", "damaged", "gouged", "slightly worn",
    "case abraded", "tablet abraded", "obverse abraded", "abraded", "cracked", "slightly cracked",
    "salt encrustation", "surface encrustation", "slight surface encrustation", "surface encrusted",
    "flaking", "powdery", "loose flakes", "loose flakes broken from object",
    "loose fragments broken from object", "small loose fragments broken from object",
}
_CONDITION_LABEL = {
    "salt encrustion": "salt encrustation", "botttom broken": "bottom broken",
    "case incomplete - corner missing": "case incomplete, corner missing",
    "disintegrated, now effectively a sample": "disintegrated",
    "the seal is extremely worn": "seal extremely worn",
    "sun-disc chipped and partially erased": "sun-disc motif chipped and partly erased",
}


@lru_cache(maxsize=1)
def _reviewed_conditions():
    # Longer descriptions often distinguish several damaged areas, how many
    # pieces were reattached, and whether an explanation is conjectural.
    path = Path(__file__).with_name("ebl_preservation.tsv")
    readings = {}
    for row in path.read_text(encoding="utf-8").splitlines()[1:]:
        key, digest, terms = row.split("\t")
        if key in readings or not re.fullmatch("[0-9a-f]{64}", digest) or not terms:
            raise ValueError(f"Check eBL preservation reading for {key}")
        readings[key] = digest, terms.split("|")
    return readings


def _condition_terms(clauses, key, description):
    for clause in clauses:
        term = clause.removesuffix("?")
        if term in _CONDITION or term in _CONDITION_LABEL:
            label = _CONDITION_LABEL.get(term, term)
            if clause.endswith("?") or term == "repaired or cracked":
                yield dict(value=label + ("?" if clause.endswith("?") else ""), status="candidate")
            else:
                yield label
    if key and (review := _reviewed_conditions().get(key)):
        digest, terms = review
        if hashlib.sha256(description.encode()).hexdigest() == digest:
            yield from terms


_FORM_HEADS = {
    "label or tag in form of a cuneiform tablet": "label or tag in tablet form",
    "clay tablet. label from a tablet basket": "tablet basket label",
    "clay docket with": "docket",
    "clay cone with": "cone", "upper part of a clay cone": "upper part of cone",
    "basket-carrier figurine, foundation figurine": "basket-carrier foundation figurine",
    "fragment of bowl rim": "bowl rim fragment",
    "two clay tablets": "two tablets",
    "top right part of an envelope": "upper right envelope fragment",
    "tablet with fragment from an envelope": "tablet with envelope fragment",
    "part of a clay tablet in part of a case": "part of tablet in part of case",
    "lower part of a clay tablet in case": "lower part of tablet in case",
}
_TABLET_FRAGMENT = re.compile(
    r"(?:(?:badly weathered |numerous clay )?tablet fragments?|"
    r"(?:(?:upper|lower|right|left|hand|portion|corner|large|small|two joining) )*"
    r"fragment (?:of |from |with the upper edge of |from the lower left part of )"
    r"(?:a )?(?:very )?(?:large,? )?(?:(?:multi-|two-|three\(\+\) |10-12 )column )?(?:clay )?tablet)"
    r"\b(?![- ]case|\?)")


def _other_form(text, clauses):
    for head, kind in _FORM_HEADS.items():
        if text.startswith(head) and text[len(head):len(head)+1] in ("", " ", ".", ";"):
            return kind
    if "bulla" in clauses:
        return "bulla"
    if clauses[0] in ("cylinder seal", "dolomite (magnesium limestone) cylinder seal", "cone"):
        return "cone" if clauses[0] == "cone" else "cylinder seal"
    if text.startswith("clay tablet.") and "tag" in clauses:
        return "tablet tag"
    if text.startswith("clay tablet") and "envelope" in clauses:
        return "envelope"
    if any(_TABLET_FRAGMENT.match(c) for c in clauses):
        return "tablet fragments" if text.startswith(("tablet fragments", "numerous clay tablet fragments",
                                                       "two joining fragment")) else "tablet fragment"
    if part := re.search(r"(?:^|; )((?:lower|upper) (?:left |right )?(?:part|half)) "
                         r"of a (?:large |small )?tablet\b(?![- ]case|\?)", text):
        return part[1] + " of tablet"
    if re.search(r"\btablet\b", text):
        return "tablet"


def physical_facts(description, key=None):
    """Extract a specific part or a stated pairing before a generic type."""
    text = description.lower()
    clauses = re.split(r"[.;](?:\s+|$)", text)
    result = {}
    if re.search(r"\bclay\b", text):
        result["material"] = "clay"
    if case := _NUMBERED_CASE.search(description):
        result["object_remarks"] = case["reading"]
        if case["reading"].lower().startswith("not "):
            if text.startswith(("clay tablet.", "tablet.")):
                result["object_type"] = "tablet"
        elif ("fragment" in case["reading"].lower() or case["reading"].lower().startswith("reverse")
              or "fragment" in clauses or "small fragment with only 3 signs" in clauses):
            result["object_type"] = "tablet case fragment"
        else:
            result["object_type"] = "tablet case"
    elif re.match(r"fragment of a (?:tablet )?case\b", text) or "fragment of case" in clauses:
        result["object_type"] = "tablet case fragment"
    elif re.match(r"(?:fragmentary |broken )?envelope (?:written|in |inscribed|of a tablet)", text):
        result["object_type"] = "envelope fragment" if text.startswith("fragmentary") else "envelope"
    elif re.match(r"envelope with (?:clay )?tablet inside\b", text):
        result["object_type"] = "envelope with tablet inside"
    elif re.match(r"(?:unopened |broken )?case\.", text):
        result["object_type"] = text.partition(".")[0]
    elif text.startswith("clay tablet-case, possibly containing tablet"):
        result["object_type"] = "tablet case"
        result["object_remarks"] = "possibly containing tablet"
    elif text.startswith("clay tablet or tablet-case "):
        result.update(object_type="tablet or tablet-case", object_type_status="candidate")
    elif part := re.match(r"(?:clay )?(tablet and (?:fragments? of )?(?:case|envelope fragments?))\b", text):
        result["object_type"] = part[1]
    elif text.startswith("clay tablet") and re.search(r"[.;] case unopened\b", text):
        result["object_type"] = "tablet, case unopened"
    elif part := re.search(r"(?:^|[.;] )(?:clay )?(tablet in (?:unopened |sealed |broken )?case)\b", text):
        result["object_type"] = part[1]
    elif text.startswith("in envelope"):
        result["object_remarks"] = "In envelope"
    elif text.startswith("clay docket or sealing "):
        result.update(object_type="docket or sealing", object_type_status="candidate")
    elif kind := _other_form(text, clauses):
        result["object_type"] = kind
    condition = list(_condition_terms(clauses, key, description))
    if text.startswith("fragment,") or "fragment" in clauses or "fragment 7 col." in clauses:
        condition.append("fragment")
    if any(c.startswith("the case is broken into three fragments,") for c in clauses):
        condition.append("case broken into three fragments")
    if "fragment (perhaps of case)" in clauses:
        condition.append("fragment")
        if result.get("object_type") == "tablet":
            result.update(object_type="fragment, possibly of case", object_type_status="candidate")
    if text.startswith("fragment? of a clay tablet "):
        condition.append(dict(value="fragment?", status="candidate"))
    if "written off" in clauses:
        result.setdefault("object_remarks", "written off")
    elif re.search(r"\bpart of the envelope is (?:attached to the tablet|still stuck)\b", text):
        result.setdefault("object_remarks", "part of envelope attached to tablet")
    elif "text obscured by case" in clauses or "tablet illegible because of case" in clauses:
        result.setdefault("object_remarks", "case obscures text")
    elif re.search(r"(?:^|[,.] )a label(?:[,.]| for |$)", text):
        result.setdefault("object_remarks", "label")
    if condition:
        result["preservation"] = condition
    return result


def line_counts(description):
    count = re.search(r"\bwith ([a-z0-9 ]+) lines of inscription\b", description.lower())
    if not count:
        return None
    words = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
             "fifteen sixteen seventeen eighteen nineteen twenty").split()
    parts = count.group(1).split(" and ")
    if all(part in words or part.isdigit() for part in parts):
        return [int(part) if part.isdigit() else words.index(part) for part in parts]


def extract(fragment, key, links):
    numbers = fragment.get("externalNumbers", {})
    ids = []
    for field, scheme in NUMBERS.items():
        values = numbers.get(field)
        if isinstance(values, str):
            values = [values]
        for value in values or []:
            if value:
                item = {"scheme": scheme, "value": str(value)}
                if scheme not in ("cdli", "ebl"):
                    # The reciprocal P number confirms this fragment. It
                    # does not independently verify every foreign identifier.
                    item["status"] = "asserted"
                ids.append(item)
    archaeology = fragment.get("archaeology") or {}
    dimensions = {name: fragment[name]["value"] for name in ("length", "width", "thickness")
                  if fragment.get(name, {}).get("value") is not None}
    if dimensions:
        dimensions["unit"] = "cm"
    obj = clean({"museum_no": number(fragment.get("museumNumber")),
                 "accession_no": number(fragment.get("accession")),
                 "excavation_no": archaeology.get("excavationNumber"),
                 "collection": fragment.get("museum"),
                 "dimensions": dimensions, "provenience": archaeology.get("site"),
                 "acquisition": [clean({"supplier": a.get("supplier"), "date": a.get("date") or None,
                                         "method": "purchase" if a.get("description", "").startswith("Purchase") else None,
                                         "register": re.findall(r"Acc\. \d+", a.get("description", ""))})
                                 for a in fragment.get("acquisitions", [])]})
    description = fragment.get("description") or ""
    obj.update(physical_facts(description, key))
    details = clean({"description_line_counts": line_counts(description), "join_groups": [[clean({"number": number(entry.get("museumNumber")),
                                  "joined_by": entry.get("joinedBy"), "date": entry.get("date"),
                                  "checked": entry.get("isChecked"), "envelope": entry.get("isEnvelope")})
                             for entry in group] for group in fragment.get("joins", [])],
                     "subcollection": fragment.get("collection"), "script": fragment.get("script"),
                     "date": fragment.get("date"), "dates_in_text": fragment.get("datesInText"),
                     "genres": fragment.get("genres"), "media_summary": fragment.get("mediaSummary"),
                     "traditional_references": fragment.get("traditionalReferences"),
                     "uncurated_references": [clean({k: ref.get(k) for k in ("document", "pages")})
                                              for ref in fragment.get("uncuratedReferences") or []],
                     "dossiers": fragment.get("dossiers"), "projects": fragment.get("projects"),
                     "legacy_publication": fragment.get("publication"),
                     "findspot_id": archaeology.get("findspotId"),
                     "findspot_uncertain": archaeology.get("isFindspotUncertain"),
                     "excavation_date": archaeology.get("date"),
                     "editorial_history": [clean({k: item.get(k) for k in ("user", "type", "date")})
                                           for item in fragment.get("record", [])],
                     "faces_in_atf": sorted(set(re.findall(
                         r"^@(obverse|reverse|left|right|top|bottom|edge|seal)\b",
                         fragment.get("atf", ""), re.M)))})
    # Older search receipts retain only derived keywords. Mark exactly
    # which of those would lose context or uncertainty in this description.
    legacy = set(re.findall(r"\b(?:partially repaired|repaired|friable|incomplete|chipped|disintegrated)\b",
                            description.lower()))
    revised = sorted(term for term in legacy if term not in obj.get("preservation", ()))
    if revised:
        details["superseded_search_conditions"] = revised
    return clean({"identifiers": ids, "object": obj, "resources": resources(fragment, key),
                  "publications": [publication(ref) for ref in fragment.get("references", [])],
                  "relations": joins(fragment, links), "details": details})


def read_archive(cache, links, records, *, fetch=False):
    path = cache / "selected"
    if not path.exists():
        archive = cache / "archive"
        if not archive.exists():
            if not fetch:
                raise FileNotFoundError("The eBL Zenodo snapshot is absent. Use --fetch to acquire it.")
            response = requests.get(ARCHIVE, timeout=180)
            response.raise_for_status()
            archive.write_bytes(response.content)
        data = archive.read_bytes()
        if hashlib.sha256(data).hexdigest() != ARCHIVE_HASH:
            raise ValueError("Unexpected eBL Zenodo archive hash")
        selected = [x for x in loads(data)
                    if x["externalNumbers"].get("cdliNumber") in records or x["_id"] in links]
        path.write_bytes(compact(selected))
    return {x["_id"]: x for x in loads(path.read_bytes())}


def add_candidates(links, records, public):
    keys = {pid: museum_key(row.get("museum_no")) for pid, row in records.items()}
    counts = collections.Counter(keys.values())
    assigned = {pid for ids in links.values() for pid in ids}
    for pid, key in keys.items():
        if pid not in assigned and key in public and key not in links and counts[key] == 1:
            links[key] = [pid]
    return keys


def fragment_entry(fragment, key, links):
    data = extract(fragment, key, links)
    thumbnail = data.get("details", {}).get("media_summary", {}).get(
        "primary", {}).get("thumbnail", {})
    if thumbnail.get("url", "").startswith("/media/"):
        thumbnail["url"] = ROOT + "api" + thumbnail["url"]
        data.setdefault("resources", []).append({"kind": "thumbnail",
            "url": thumbnail["url"], "format": thumbnail.get("mimeType")})
    return data


def evidence(links, records, public, archive, direct, outside=None):
    add_candidates(links, records, public)
    for key, snapshot in direct.items():
        fragment = snapshot.get("fragment") or {}
        external = fragment.get("externalNumbers", {}).get("cdliNumber")
        if external in records and number(fragment.get("museumNumber")) == key:
            if external not in links.setdefault(key, []):
                links[key].append(external)
    for key, fragment in archive.items():
        if key not in links and fragment["externalNumbers"].get("cdliNumber") in records:
            links[key] = [fragment["externalNumbers"]["cdliNumber"]]
    groups = collections.defaultdict(list)
    for key, ids in links.items():
        for pid in ids:
            if key not in groups[pid]:
                groups[pid].append(key)
    for pid, ids in sorted(groups.items()):
        row = records[pid]
        issues = []
        identifiers, resources_, publications, relations = [], [], [], []
        details, objects = {}, {}
        statuses = []
        for key in sorted(ids):
            url = LANDING + quote(key, safe="")
            explicit = any(x["external_resource_id"] == 254 and x["external_resource_key"] == key
                           for x in row["external_resources"])
            info = {"public_inventory": key in public, "explicit_cdli_link": explicit}
            status = "asserted" if explicit else "candidate"
            if key not in public:
                issues.append({"kind": "absent_public_inventory", "detail": key})
            raw_number = row.get("museum_no")
            comparable = museum_key(raw_number.rstrip(" .?")) if raw_number else None
            if comparable and comparable != key:
                issues.append({"kind": "different_inventory_forms", "detail": raw_number + " / " + key})
            snapshot = direct.get(key, {})
            if snapshot:
                if snapshot["status"] == 404:
                    issues.append({"kind": "api_not_found", "detail": key})
                    status = "candidate"
                info.update({"api": API + quote(key, safe=""), "http_status": snapshot["status"],
                             "retrieved": snapshot.get("date")})
                if snapshot.get("fragment"):
                    info["fragment_sha256"] = hashlib.sha256(compact(snapshot["fragment"])).hexdigest()
            fragment = snapshot.get("fragment") or archive.get(key)
            if fragment:
                if not snapshot.get("fragment"):
                    info["archive"] = "https://doi.org/10.5281/zenodo.10018951"
                external = fragment["externalNumbers"].get("cdliNumber")
                if external == pid and number(fragment["museumNumber"]) == key:
                    status = "confirmed"
                elif external and external != pid:
                    status = "candidate"
                    issues.append({"kind": "cdli_mismatch", "detail": key + " reports " + external})
                if number(fragment["museumNumber"]) != key:
                    status = "candidate"
                    issues.append({"kind": "ebl_number_mismatch", "detail": key})
                data = fragment_entry(fragment, key, links)
                if warning := case_warning(key, data.get("object", {})):
                    issues.append(warning)
                if warning := ductus_warning(key, fragment):
                    issues.append(warning)
                if status == "confirmed" and (digest := info.get("fragment_sha256")):
                    if context := described_date(pid, key, digest):
                        info["described_date"] = context
                        if context["role"] == "variant":
                            issues.append(dict(kind="ebl_date_variant", value=key,
                                detail=f"The eBL {key} description gives {context['reading']}. "
                                       f"The structured date gives {context['structured']}."))
                for edge in data.get("relations", ()):
                    check_partner(edge, key, direct, records, outside or {})
                    partner = edge.get("partner", {})
                    if partner.get("cdli_record_status") in (404, 410):
                        issues.append(dict(kind="ebl_partner_cdli_unavailable", value=partner["cdli"],
                                           key=edge["target_ebl_number"], http_status=partner["cdli_record_status"],
                                           detail="The eBL partner's CDLI link failed the catalogue check."))
                info.update(data.get("details", {}))
                if data.get("object"):
                    objects[key] = data["object"]
                for name, items in (("identifiers", identifiers), ("resources", resources_),
                                    ("publications", publications), ("relations", relations)):
                    for item in data.get(name, []):
                        if status == "candidate":
                            item["status"] = "candidate"
                        if len(ids) > 1:
                            item["ebl_number"] = key
                            if status == "asserted" and item.get("status") != "candidate":
                                item["status"] = status
                            else:
                                item.setdefault("status", status)
                        items.append(item)
            statuses.append(status)
            identifiers.append({"scheme": "ebl", "value": key, "url": url, "status": status})
            details[key] = info
        if len(ids) > 1:
            issues.append({"kind": "multiple_ebl_fragments", "detail": ", ".join(sorted(ids))})
            details["objects"] = objects
        # Preserve a confirmed individual key even if a different component
        # is disputed. Every child of a multi-key record carries its own status.
        rank = ("confirmed", "asserted", "candidate").index
        status = min(statuses, key=rank)
        best = min(zip(statuses, sorted(ids)), key=lambda pair: rank(pair[0]))[1]
        basis = {"confirmed": "Reciprocal CDLI number in eBL fragment",
                 "asserted": "CDLI external resource 254",
                 "candidate": "Inventory match or conflicting identifier"}[status]
        # Two keys can be alternatives. Require an explicit compound mark
        # or reciprocal, checked joins between members naming this same P.
        joint = {edge["target_ebl_number"] for edge in relations
                 if edge["target"] == pid and edge.get("checked") and
                 edge.get("partner", {}).get("reciprocal") and edge.get("status") != "candidate"}
        if (row.get("museum_no") and re.search(r"[&+]", row["museum_no"])) or (
                len(ids) > 1 and set(ids) == joint and set(statuses) == {"confirmed"}):
            details["scope"] = "component"
        yield clean({"source_id": pid, "source": "ebl", "status": status, "basis": basis,
                     "url": LANDING + quote(best, safe=""), "identifiers": identifiers,
                     "object": next(iter(objects.values()), None) if len(ids) == 1 else None,
                     "resources": resources_, "publications": publications, "relations": relations,
                     "issues": issues, "details": details})


def build(cache, output, links, records, *, allow_fetch=False):
    public = set(loads((cache / "all").read_bytes()))
    archive = read_archive(cache, links, records, fetch=allow_fetch)
    direct = {row["key"]: row for row in stored(cache)}
    targets = output.parent / "cdli_targets.json"
    outside = loads(targets.read_bytes())["targets"] if targets.is_file() else {}
    counts = collections.Counter()
    temp = output.with_name(output.name + ".tmp")
    with temp.open("wb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", mtime=0, filename="") as out:
        for record in evidence(links, records, public, archive, direct, outside):
            out.write(compact(record) + b"\n")
            counts[record["status"]] += 1
            counts.update(name for name in ("object", "resources", "publications", "relations", "issues")
                          if record.get(name))
    temp.replace(output)
    print(len(public), len(direct), len(archive), counts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cdli", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--priority-prefix", help="Prioritize eBL identifiers starting with this prefix")
    parser.add_argument("--priority-only", action="store_true",
                        help="Resolve pending and multi-part keys ahead of the media harvest")
    parser.add_argument("--until", type=datetime.datetime.fromisoformat,
                        help="Stop fetching by this ISO-8601 timestamp with timezone")
    parser.add_argument("--limit", type=int, help="Maximum new direct requests in this run")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    links, records = inputs(args.cdli)
    if not (args.output or args.fetch):
        parser.error("Specify --fetch or --output")
    if args.until and args.until.tzinfo is None:
        parser.error("--until must include the UTC offset")
    if args.fetch:
        fetch(args.cache, links, records, args.limit, args.until.timestamp() if args.until else None,
              args.priority_prefix, args.priority_only)
    if args.output:
        build(args.cache, args.output, links, records, allow_fetch=args.fetch)


if __name__ == "__main__":
    main()
