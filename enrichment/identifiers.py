"""Concordance identifiers, inventory marks and exact reverse lookup."""

from __future__ import annotations

from collections import defaultdict
import re
from urllib.parse import unquote

from .common import CONFIDENCE, compact, literal, normalize, status_of
from .locators import ebl_page_basis
from .reconcile import EMPTY, FIELDS, scope_of, weaker
from .work_catalogue import numbered_designation


def identifiers(record):
    """Keep distinct source judgements, scopes and destinations for each key."""
    groups = defaultdict(set)
    for row in record["identifiers"]:
        data = row.get("data") or {}
        key = (row["scheme"], row["value"], row["status"], row["scope"],
               row.get("url") or "", row.get("url_basis") or "", data.get("resolver_status") or "")
        groups[key].add(row["evidence_id"])
    result = []
    for key in sorted(groups, key=lambda k: (k[0], k[1], k[3], CONFIDENCE.index(k[2]), k[4:])):
        scheme, value, status, scope, url, basis, resolver = key
        result.append(compact(dict(scheme=scheme, value=value, status=status, scope=scope,
                                   url=url, url_basis=basis, resolver_status=resolver,
                                   evidence=sorted(groups[key]))))
    return result


# Use catalogue routes present in the evidence. A URL query selects a scheme
# and a key, not all the numeric identifiers with the same decimal value.
_UUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
_ROUTES = {
    "cdli.earth/artifacts/": ("cdli", r"[1-9][0-9]*"),
    "cdli.earth/inscriptions/": ("cdli_inscription", r"[0-9]+"),
    "cdli.earth/": ("cdli", r"P[0-9]{6,}"),
    "cdli.ucla.edu/": ("cdli", r"P[0-9]{6,}"),
    "cdli.network/entity/": ("cdli", r"P[0-9]{6,}"),
    "bdtns.cesga.es/catalogo_directo_new.php?numBDTS=": ("bdtns", r"[0-9]{6}"),
    "www.britishmuseum.org/collection/object/": ("bm", r"W_[0-9A-Za-z_-]+"),
    "collection.britishmuseum.org/id/object/": ("bm_rdf", r"W[A-Z]+[0-9]+"),
    "collections.louvre.fr/ark:/53355/": ("louvre", r"cl[0-9]{9}"),
    "collections.louvre.fr/en/ark:/53355/": ("louvre", r"cl[0-9]{9}"),
    "database.factgrid.de/wiki/Item:": ("factgrid", r"Q[0-9]+"),
    "www.wikidata.org/wiki/": ("wikidata", r"Q[0-9]+"),
    "oracc.museum.upenn.edu/etcsri/": ("etcsri", r"Q[0-9]{6}"),
    "oracc.museum.upenn.edu/armep/": ("armep", r"[PQ][0-9]{6}"),
    "www.armep.gwi.uni-muenchen.de/#documents/": ("armep", r"[PQ][0-9]{6}"),
    "oracc.museum.upenn.edu/": ("oracc", r"(?:[a-z0-9_-]+/)+[PQ][0-9]{6,}"),
    "www.ebl.lmu.de/library/": ("ebl", r"[^\s/?#]+\.[^\s/?#]+"),
    "isac-idb.uchicago.edu/id/": ("isac_uuid", _UUID),
    "collections.peabody.yale.edu/search/Record/": ("yale_peabody", r"YPM-BC-[0-9]{6}"),
    "manifests.collections.yale.edu/ypm/nat/": ("yale_iiif", r"[0-9]+"),
    "lux.collections.yale.edu/data/object/": ("yale_lux", _UUID),
    "n2t.net/ark:/": ("ucla_ark", r"21198/[A-Za-z0-9]+"),
    "doi.org/": ("doi", r"10\.[0-9]+/[^\s?#]+"),
    "www.penn.museum/collections/object.php?irn=": ("penn", r"[0-9]+"),
    "collections.penn.museum/collections/object/": ("penn", r"[0-9]+"),
    "findingaids.princeton.edu/catalog/": ("princeton", r"C0848_c[0-9]{9}"),
    "www.i3-mesop-oil.gwi.uni-muenchen.de/?p=": ("i3_mesopoil", r"[0-9]+"),
    "carmentis.kmkg-mrah.be/en/catalog/": ("carmentis", r"[0-9]+"),
    "hdl.handle.net/21.12126/": ("rmo", r"[0-9]+"),
    "heidicon.ub.uni-heidelberg.de/detail/": ("heidicon", r"[0-9]+"),
    "digitalcollections.nypl.org/items/": ("nypl", _UUID),
    "collections.ashmolean.org/object/": ("ashmolean", r"[0-9]+"),
    "dp.la/item/": ("dpla", r"[0-9a-f]{32}"),
    "museumdata.uk/objects/": ("museumdata_uk", _UUID),
    "www.metmuseum.org/art/collection/search/": ("met_object", r"[0-9]+"),
    "lccn.loc.gov/": ("lccn", r"[0-9]+"),
    "www.limis.lt/valuables/e/805391/": ("limis", r"[0-9]+"),
    "cyfrowe.mnw.pl/pl/zbiory/": ("mnw", r"[0-9]+"),
}
_URL_KEYS = {
    "lccn": r"www\.loc\.gov/item/([0-9]+)/?",
    "sketchfab": r"sketchfab\.com/3d-models/[^/?#]+-([0-9a-f]{32})",
    "pushkin": r"cuneiform\.pushkinmuseum\.art/data/cuneiforms/(i2b_[0-9]+)/index\.php\?lang=(?:en|ru)",
    "toledo_emuseum": r"emuseum\.toledomuseum\.org/objects/([0-9]+)/[^/?#]+",
    "walters": r"art\.thewalters\.org/object/([0-9]+\.[0-9]+)/",
}
_PREFIXES = {
    "cdli": ("cdli", r"P[0-9]+"),
    "louvre": ("louvre", r"cl[0-9]{9}"),
    "factgrid": ("factgrid", r"Q[0-9]+"),
    "wikidata": ("wikidata", r"Q[0-9]+"),
    "ebl": ("ebl", r"[^\s/?#]+\.[^\s/?#]+"),
    "doi": ("doi", r"10\.[0-9]+/[^\s?#]+"),
    "oracc": ("oracc", r"(?:[a-z0-9_-]+/)+[PQ][0-9]{6,}"),
}
_NUMBER_LABELS = {
    "sm_catalogue": "SM catalogue", "sm_accession": "SM accession",
    "pul_ex": "PUL Ex", "schrijver": "Schrijver", "de_la_fuye": "A. de la Fuÿe",
    "ucbc": "UCBC", "isac_irn": "ISAC IRN", "amherst": "Amherst",
    "groningen_gis": "GIS", "vat": "VAT",
}


def identifier_query(value, field=None):
    """Convert an explicit catalogue route or qualified key into a scoped query."""
    query = value.strip()
    if field in (None, "museum_no", "bm_inventory", "louvre_inventory", "printed_inventory"):
        # A collection name can qualify a complete inventory mark. Never
        # manufacture the inventory prefix from a bare institution and number.
        if match := re.fullmatch(
                r"(?:(?:Mus[ée]e du )?Louvre[:,]?\s+(A\.?\s*O\.?\s*\d+(?:\s*[.,]?\s*[a-z])?)"
                r"|British Museum[:,]?\s+(B\.?\s*M\.?\s*\d+(?:\s*[.,]?\s*[a-z])?))", query, re.I):
            inventory = "louvre_inventory" if match[1] else "bm_inventory"
            if field in (None, "museum_no", "printed_inventory", inventory):
                return match[1] or match[2], field or "museum_no"
    if field in (None, "cdli"):
        if match := re.fullmatch(r"CDLI(?:\s*:\s*|\s+)([0-9]{6,})", query, re.I):
            return "P" + match[1], "cdli"
    if match := re.fullmatch(r"CDLI(?:\s*:\s*|\s+)(S\d{6}(?:[a-z]|\.\d+)?|Q\d{6,})", query, re.I):
        scheme = "cdli_seal" if match[1][0].upper() == "S" else "cdli_composite"
        if field in (None, scheme):
            return match[1], scheme
    if match := re.fullmatch(r"https?://(.+)", query):
        target = match[1]
        if target.startswith("collections.louvre.fr/"):
            target = re.sub(r"/ark%3[aA]/", "/ark:/", target)
        for scheme, shape in _URL_KEYS.items():
            if field in (None, scheme) and (key := re.fullmatch(shape, target)):
                return key[1], scheme
        for prefix, (scheme, shape) in _ROUTES.items():
            if target.startswith(prefix):
                key = unquote(target[len(prefix):])
                if prefix == "cdli.earth/artifacts/" and re.fullmatch(r"[1-9][0-9]*", key):
                    key = "P" + key.zfill(6)
                elif not re.fullmatch(shape, key):
                    continue
                if scheme == "cdli" and field == "cdli_former":
                    scheme = field
                if field in (None, scheme):
                    return key, scheme
        return value, field
    if re.fullmatch(r"BDTNS(?:\s*:\s*|\s+)[0-9]{1,6}", query, re.I) and field in (None, "bdtns"):
        return value, "bdtns"
    if match := re.fullmatch(r"([a-zA-Z]+)(?:\s*:\s*|\s+)(.+)", query):
        prefix, key = match.groups()
        if prefix.lower() in _PREFIXES:
            scheme, shape = _PREFIXES[prefix.lower()]
            if field in (None, scheme) and re.fullmatch(shape, key, re.I):
                return key, scheme
    return value, field


_INITIALS = (("a o", "ao"), ("b m", "bm"), ("i m", "im"), ("v a t", "vat"),
             ("v a th", "vath"), ("n a b u", "nabu"), ("aot c", "aotc"),
             ("aot b", "aotb"), ("oim a", "oima"), ("y b c", "ybc"))
_VOLUMES = {"itt": 5, "tcti": 3, "hlc": 3, "svs": 1, "cbt": 3, "ct": 10,
            "ctpsm": 1, "mvn": 22, "ng": 3, "nsgu": 3, "sat": 3}
_UNITS = ("", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix")
_ROMAN = {i: "x" * (i // 10) + _UNITS[i % 10] for i in range(1, max(_VOLUMES.values()) + 1)}


def volume_terms(term, *, whole_work=False):
    """Alternate volume numerals for series in this catalogue, only at lookup."""
    series, _, rest = term.partition(" ")
    volume, _, tail = rest.partition(" ")
    if series in _VOLUMES and (whole_work or re.match(r"(?:\d|(?:p|pl|no|bm) \d)", tail)):
        for n in range(1, _VOLUMES[series] + 1):
            if volume in (_ROMAN[n], str(n)):
                other = _ROMAN[n] if volume == str(n) else str(n)
                return term, f"{series} {other} {tail}".rstrip()
    return (term,)


def _variant(value, term):
    """Convert only attested series and registration formats with a complete item."""
    # A short L mark may denote an Istanbul inventory. The reverse
    # operation would claim that every L number belongs to Istanbul.
    if re.fullmatch(r"l \d+(?: bis| [a-z])?", term):
        return "ist " + term
    for pair in _INITIALS:
        for prefix, alternative in (pair, pair[::-1]):
            if term.startswith(prefix + " ") and term[len(prefix) + 1].isdigit():
                return alternative + term[len(prefix):]
    if len(terms := volume_terms(term)) > 1:
        return terms[1]
    # BM uses YYYY,MMDD.number. CDLI often gives YYYY-MM-DD, number.
    raw = value.strip()
    compact_date = re.fullmatch(r"(1[89]\d{2}|20\d{2}),(\d{2})(\d{2})\.(\d+[.a-zA-Z0-9]*)", raw)
    split_date = re.fullmatch(r"(1[89]\d{2}|20\d{2})-(\d{1,2})-(\d{1,2}),\s*(\d+[.a-zA-Z0-9]*)", raw)
    if compact_date or split_date:
        year, month, day, number = (compact_date or split_date).groups()
        if 1 <= int(month) <= 12 and 1 <= int(day) <= 31:
            if compact_date:
                return normalize(f"{year}-{month}-{day}, {number}")
            return normalize(f"{year},{month.zfill(2)}{day.zfill(2)}.{number}")


def alias_terms(value):
    """Keep the supplied search key and, where supported, one spelling variant."""
    if not (term := normalize(value)):
        return ()
    if alternative := _variant(value, term):
        return term, alternative
    return (term,)


_OPAQUE = frozenset({"ucla_ark", "isac_uuid", "isac", "nypl", "museumdata_uk", "princeton",
                     "sketchfab", "dpla", "yale_lux", "bm", "bm_rdf", "oracc",
                     "mkgh", "pushkin", "inscriptifact", "doi", "concept_doi"})
_MARK_FIELDS = frozenset((*FIELDS, "other_inventory", "museum_number", "bm_inventory", "louvre_inventory",
                         "factgrid_alias", "factgrid_label", "designation", "printed_inventory"))
_PLACEHOLDER = re.compile(r"(?:\b(?:n\.?n\.?|xxx|unknown)|[—–]|-{2,})\s*\??\s*[)\]]?$", re.I)
_MISSING_PRIMARY = re.compile(
    r"^(?:Anonymous\s*\(|[^=\[(]*?(?:[—–-]{2,}|—)\s*\??\s*(?:[(\[]|$)"
    r"|[—–-]+\s*[a-z]$|[a-z]+\s+\(number lost\)$|[a-z]+\.unk$)", re.I)
# BDTNS 021047 names Harding-Smith as a former collection. The printed
# inventory for that tablet is APM 6434 (Nisaba 33, 1138).
_NO_MARK = frozenset({"none", "not listed in sicat", "missing designation", "cuneiform tablet missing designation",
                      "unpublished unassigned", "harding-smith"})
_DISPUTED = frozenset({"museum_number_difference", "inventory_number_conflict"})


def compatible_label(query, value):
    """Keep printed qualifiers on the same components of a recall hit."""
    if "°" in query or "°" in value:
        # N° (item number) and n. (footnote) share the same recall key.
        # A query for an item must never select a note by that shortcut.
        def items(label):
            return [normalize(s) for s in re.split(r"(?<!\w)n°(?=\.?\s*\d)", label, flags=re.I)[1:]]
        if items(query) != items(value):
            return False
    if any(ch in query or ch in value for ch in "§¶*"):
        # The recall index removes these marks. A literal heading such as
        # Nisaba 22, 006 must never answer a request for Nisaba 22 §6.
        def suffixes(label):
            return [(mark, normalize(rest)) for mark, rest in re.findall(r"([§¶*])([^§¶*]*)", label)]
        if suffixes(query) != suffixes(value):
            return False
    if query[:3].lower() == "sat":
        # The SAT two-volume title differs from SAT 2, tablet 3.
        return (re.fullmatch(r"sat\s*2\s*/\s*3", query.strip(), re.I) is not None) == (
            re.fullmatch(r"sat\s*2\s*/\s*3", value.strip(), re.I) is not None)
    return True


def alias_matches(query, field, value):
    """Filter hits from the recall index for opaque keys and incomplete marks."""
    if value.startswith(("https://", "http://")):
        return query.strip() == value.strip()
    if not compatible_label(query, value):
        return False
    if query[:3].lower() == "hlc" and re.fullmatch(r"hlc (?:[123]|i{1,3}) pl \d+", normalize(query)):
        # HLC 001 (pl. 051) names text 1. HLC 1 pl. 51 names a
        # volume. Both collapse to the same words in the recall index.
        if bool(re.search(r"\(\s*pl\.?\s*\d", query, re.I)) != bool(
                re.search(r"\(\s*pl\.?\s*\d", value, re.I)):
            return False
    if field in _OPAQUE:
        if field == "ucla_ark":
            return query.strip().removeprefix("ark:/") == value.strip().removeprefix("ark:/")
        if field in {"doi", "concept_doi", "isac", "isac_uuid", "nypl", "museumdata_uk", "yale_lux"}:
            return literal(query) == literal(value)
        return query.strip() == value.strip()
    if field in _MARK_FIELDS and (_PLACEHOLDER.search(value) or _MISSING_PRIMARY.search(value)):
        return literal(query) == literal(value)
    if field in _MARK_FIELDS and ("(+)" in value or "(+)" in query):
        return "(+)" in value and "(+)" in query
    return True


def inventory_scope(row, field, value, scope, cautions):
    """Keep the scope of each checked key when indexed as an inventory string."""
    if scope != "record" or row["source"] not in ("ebl", "ebl_search"):
        return scope
    pid = row["source_id"]
    # The eBL identification and the BM registration are separate claims.
    # A row can list several fragments, or give the case's accession on the
    # tablet record. Neither the scope nor the suffix of one proves the other.
    if field == "museum_no" and (pid, "ebl", value) in cautions.components:
        return "component"
    if field == "accession_no" and re.fullmatch(r"\d{4},\d{4}\.\d+(?:\.[aA])?", value):
        reviewed = row.get("details", {}).get("objects", {}).values() or [row.get("object", {})]
        if not any(o.get(field) == value and o.get("museum_no", "").startswith("BM.") for o in reviewed):
            return scope
        registration = "W_" + re.sub(r"[.,]", "-", value.lower())
        if (pid, "bm", registration) in cautions.components:
            return "component"
    return scope


def inventory_status(row, field, value, status):
    """Record missing numbers and locally disputed marks without changing the source."""
    if field not in _MARK_FIELDS:
        return status
    cleaned = value.strip()
    if EMPTY.fullmatch(cleaned) or _MISSING_PRIMARY.search(cleaned) or cleaned.casefold() in _NO_MARK:
        return "unresolved"
    if cleaned in {"Erm XXXX", "TG xxY"}:
        return weaker(status, "candidate")
    if _PLACEHOLDER.search(value):
        if (" = " in value or "(=" in value or "[" in value) and re.search(r"\d", value):
            return weaker(status, "candidate")
        return "unresolved"
    if "?" in value or "(+)" in value or " = " in value and re.search(r"[—–]|-{2,}", value):
        status = weaker(status, "candidate")
    if field in ("museum_no", "museum_number"):
        if any(issue["kind"] in _DISPUTED for issue in row.get("issues", ())):
            status = weaker(status, "candidate")
    return status


def external_labels(scheme, item, status, scope, url):
    """Add source forms not already covered by the identifier and its recall key."""
    value = item["value"]
    if scheme == "oracc_project":
        return
    if (original := item.get("source_value")) and normalize(original) != normalize(value):
        if scheme != "bdtns" or not original.casefold().startswith("bdtns:"):
            yield scheme, original, status, scope
    if scheme == "louvre" and re.fullmatch(r"cl[0-9]{9}", value):
        yield scheme, "ark:/53355/" + value, status, scope
    if scheme in _NUMBER_LABELS:
        yield scheme, _NUMBER_LABELS[scheme] + " " + value, status, scope
    if scheme == "i3_mesopoil" and url and "/single_text/" in url:
        yield scheme, url, status, scope
    if scheme == "ebl" and url and "/fragmentarium/" in url:
        # A historical Fragmentarium pointer can have a different status
        # from a later Library record carrying the same dotted string.
        yield scheme, url, status, scope
    if scheme == "mkgh" and url and url.startswith("https://www.mkg-hamburg.de/sammlung/objekt/"):
        yield scheme, url, status, scope
    if url and scheme in {"amherst", "groningen_gis", "peiser", "rifat_bey_collection",
                          "inscriptifact", "truro", "vat", "schoyen_ms"}:
        # A scan, workbook or bibliography can document several distinct
        # marks. Keep the link searchable without making it an object key.
        yield "source_url", url, status, "reference"


def _alternate_oracc(row, cautions):
    """A project may use another P suffix for an edition or catalogue entry."""
    for item in row.get("identifiers", ()):
        if item["scheme"] != "oracc":
            continue
        path, _, suffix = item["value"].rpartition("/")
        if not path or suffix == row["source_id"] or not re.fullmatch(r"P[0-9]{6,}", suffix):
            continue
        _, status, scope = cautions.identifier(row, item)
        field = "oracc_catalogue_key" if path.endswith("/catalogue") else "oracc_edition_key"
        yield field, suffix, status, scope


def _inventory_parts(row, cautions):
    """Use the component readings already checked in the source concordance."""
    for group in row.get("details", {}).get("inventory_groups", ()):
        for part in group["parts"]:
            value = part.get("name")
            if not value or part["status"] == "unresolved":
                continue
            status = weaker(cautions.inventory(row, "museum_no", value), part["status"])
            yield "museum_no", value, status, "component"


def istanbul_components(row, mark):
    """Expand an omitted L only where ITT cites every number on this card."""
    if (row["object"].get("collection") != "Istanbul Archaeological Museum, Istanbul, Turkey"
            or not re.fullmatch(r"L \d+(?:\s*\+\s*(?:L )?\d+)+", mark)):
        return []
    pieces = re.split(r"\s*\+\s*", mark)
    if any(not p.startswith("L ") for p in pieces):
        numbers = set()
        for pub in row.get("publications", ()):
            ref = pub.get("reference") or ""
            if (pub.get("type") in ("cataloguing", "edition")
                    and pub.get("key_status") in ("asserted", "confirmed")
                    and pub.get("status", "asserted") in ("asserted", "confirmed")
                    and re.fullmatch(r"ITT [1-5] " + re.escape(ref), pub.get("designation") or "")
                    and re.fullmatch(r"\d+(?:\s*\+\s*\d+)*", ref)):
                numbers.update(re.findall(r"\d+", ref))
        if not all(p.removeprefix("L ") in numbers for p in pieces):
            return []
    return ["Ist L " + p.removeprefix("L ") for p in pieces]


def _equated_marks(row, cautions):
    """Index explicit alternate marks while preserving the original compound."""
    for field in FIELDS:
        original = row.get("object", {}).get(field)
        if not isinstance(original, str):
            continue
        if row["source"] == "cdli" and field == "accession_no" and re.fullmatch(
                r"(?:\d+\.\d+; M\d+|GIS \d+; VAT \d+)", original):
            for value in original.split("; "):
                where = "historical" if original.startswith("GIS ") else scope_of(row)
                yield field, value, weaker(cautions.inventory(row, field, value), "asserted"), where
            continue
        # BDTNS names these pieces individually. Retain the source's
        # complete expression, including a different CDLI reading at P209919.
        if (row["source"] == "bdtns" and field == "museum_no" and "+" in original
                and (marks := istanbul_components(row, original))):
            # A component lookup does not settle a reported join or date.
            status = weaker(cautions.inventory(row, field, original), "asserted")
            for mark in marks:
                status = weaker(status, cautions.inventory(row, field, mark))
            yield field, " + ".join(marks), status, "record"
            for mark in marks:
                status = weaker(cautions.inventory(row, field, mark), "asserted")
                yield field, mark, status, "component"
            continue
        if row["source"] == "bdtns" and field == "museum_no" and re.fullmatch(
                r"W \d+ & W \d+|OIM A \d+[A-Z]?(?: \+ OIM A \d+[A-Z]?)+", original):
            for value in re.split(r" [\+&] ", original):
                yield field, value, weaker(cautions.inventory(row, field, value), "asserted"), "component"
            continue
        # A parenthesised former mark is an alternative, not a component.
        if match := re.fullmatch(r"(.+?)?\s*\(=\s*([^()]+)\)", original):
            terms = match.groups()
        elif match := re.fullmatch(r"(.+?)\s*\[=\s*([^\[\]]+)\]", original):
            terms = match.groups()
        elif match := re.fullmatch(r".+?\s*\(formerly\s+([^()]+)\)", original, re.I):
            value = match[1].strip()
            if re.search(r"[0-9]", value):
                yield field, value, cautions.inventory(row, field, value), "historical"
            continue
        elif " = " in original:
            terms = original.split(" = ")
        else:
            continue
        # A proposed join does not invalidate the first explicitly equated
        # pair when the same BDTNS record links its own Yale catalogue key.
        pair = None
        if row["source"] == "bdtns" and field == "museum_no" and "(+)" in original:
            pair = re.match(r"^(EAH \d+) = (BC (\d{6})) \(\+\) ", original)
            if pair and any(i.get("scheme") == "yale_peabody" and i["value"] == "YPM-BC-" + pair[3]
                            and cautions.identifier(row, i)[1] in ("asserted", "confirmed")
                            for i in row.get("identifiers", ())):
                for value in (pair[1], pair[2]):
                    yield field, value, weaker(cautions.inventory(row, field, value), "asserted"), "component"
                terms = terms[1:]
        for term in terms:
            value = (term or "").strip()
            if not value or not re.search(r"[0-9]", value) or EMPTY.fullmatch(value):
                continue
            if row["source"] == "oracc" and " = " in original and field == "museum_no":
                continue
            status = cautions.inventory(row, field, value)
            if "?" in original or "(+)" in original:
                status = weaker(status, "candidate")
            yield field, value, status, scope_of(row)


def _printed_labels(row, cautions):
    """Distinguish historical, printed and named cross-references from holdings."""
    details = row.get("details", {})
    source = row["source"]
    scope = scope_of(row)
    if source == "literature_pages":
        entries = [details, *details.get("captions", ()), *details.get("entries", ())]
        for entry in entries:
            if value := entry.get("printed_inventory"):
                yield "printed_inventory", value, status_of(row, entry), scope
    if source == "american_nisaba" and (value := details.get("inventory_as_printed")):
        yield "printed_inventory", value, row["status"], scope
    if source == "relations_cusas16" and (value := details.get("matching_accession_suffix")):
        yield "accession_no", value, weaker(cautions.inventory(row,"accession_no",value), "asserted"), scope
    if source == "reviewed" and (number := details.get("yrbc")):
        yield "historical_designation", f"YRBC {number}", row["status"], "historical"
    if source == "yale" and (value := details.get("catalog_number")):
        conflict = any(i["kind"] == "caption_conflict" for i in row.get("issues", ()))
        status = weaker(cautions.inventory(row,"other_inventory",value), "candidate" if conflict else "asserted")
        yield "other_inventory", value, status, scope
    if source == "american_hss4":
        for entry in details.get("register", ()):
            if value := entry.get("museum_number"):
                where = "component" if entry.get("component") else "historical"
                status = weaker(cautions.inventory(row, "museum_no", value), "asserted")
                yield "museum_no", value, status, where
                if (row.get("object", {}).get("collection") == "Harvard Semitic Museum"
                        and re.fullmatch(r"\d+[A-Za-z]?", value)):
                    yield "museum_no", "SM " + value, status, where
    if source == "edition_nsgu" and (number := details.get("historical_museum_no")):
        value = number["value"]
        status = weaker(cautions.inventory(row, "museum_no", value), "asserted")
        yield "museum_no", value, status, "historical"
        if row["source_id"] == "P133621" and value == "L 9009":
            yield "istanbul_inventory", "Ist " + value, status, "historical"
    if source == "bdtns":
        obj = row.get("object", {})
        value = obj.get("museum_no", "")
        if (obj.get("collection") == "Istanbul Archaeological Museum, Istanbul, Turkey"
                and re.fullmatch(r"L \d+(?: ?bis|[A-Za-z])?", value)):
            # Retain every suffix. Laval and unattributed short L numbers
            # cannot acquire an Istanbul mark from the spelling alone.
            yield "istanbul_inventory", "Ist " + value, cautions.inventory(row, "museum_no", value), scope
    if source == "europe_groningen" and (value := details.get("previous_inventory")):
        yield "museum_no", value, weaker(cautions.inventory(row, "museum_no", value), "asserted"), "historical"
    if source == "edition_sumerisch":
        for part in details.get("parts", ()):
            if value := part.get("inventory"):
                status = weaker(cautions.inventory(row, "museum_no", value), part.get("inventory_status", "asserted"))
                yield "museum_no", value, status, "component"
    if source == "american_oracc":
        for item in details.get("concordances", ()):
            if value := item.get("museum_no"):
                status = weaker(cautions.inventory(row, "museum_no", value), item.get("museum_no_status", "asserted"))
                yield "museum_no", value, status, scope
    if source == "istanbul_suter" and (value := details.get("cited_inventory")):
        yield "printed_inventory", value, row["status"], scope
    if source == "specialist_adab" and (value := details.get("museum_label")):
        yield "printed_inventory", value, row["status"], scope
    if source == "relations_keibi" and (value := details.get("accession_as_given")):
        yield "accession_no", value, weaker(row["status"], details["accession_status"]), scope
    if source == "paris_labels":
        for value in details.get("museum_numbers", ()):
            yield "louvre_inventory", value, cautions.inventory(row, "museum_no", value), scope
        for value in details.get("museum_field_numbers", ()):
            yield "excavation_no", value, cautions.inventory(row, "excavation_no", value), scope
    if source == "bdtns_boundary" and (value := details.get("museum")):
        yield "museum_no", value, cautions.inventory(row, "museum_no", value), scope
    if source in ("yale_delaporte", "yale_parrot"):
        if source == "yale_parrot" and details.get("role") == "excavated seal" and (mark := details.get("field_no")):
            # Parrot's TP series does not license expanding other bare T numbers.
            yield "excavation_no", mark, weaker(cautions.inventory(row, "excavation_no", mark), "asserted"), scope
        value = details.get("entry_inventory") or details.get("catalogue_inventory")
        if value:
            # A seal entry may give the mark of the clay bearing its impression.
            # Preserve the route for discovery, without identifying it as the seal.
            where = "seal_carrier" if details.get("role") == "seal record" else "catalogue_entry"
            if re.search(r"\d[–—-]\d", value):
                where = "inventory_range"
            status = row["status"] if re.search(r"\d", value) else "unresolved"
            yield "printed_inventory", value, status, where
    if source == "yale" and (value := details.get("caption_inventory")):
        if value != row.get("object", {}).get("museum_no"):
            yield "caption_inventory", value, weaker(row["status"], "candidate"), "photo"
    if source == "sketchfab" and (url := details.get("institutional_reference")):
        if re.fullmatch(r"https://viewer\.cbl\.ie/viewer/image/CT_[0-9]{3}/1/LOG_0000/", url):
            yield "institutional_reference", url, weaker(row["status"], "asserted"), scope


def _cited_labels(row, cautions):
    """Find a source by the exact item label printed in a secondary reference."""
    details = row.get("details", {})
    scope = scope_of(row)
    if row["source"] in ("relations_ast_bdtns", "relations_ast_cdli"):
        # The same entry is already indexed as a reviewed heading when known.
        indexed = {pub.get("designation") for pub in row.get("publications", ())}
    else:
        indexed = set()
    for pub in row.get("publications", ()):
        for key in ("cited_as", "cited", "combined_citation", "modern_designation", "compound_designation"):
            value = pub.get(key)
            if not isinstance(value, str) or value in indexed or not re.search(r"[0-9]", value):
                continue
            status = cautions.label_status(row["source_id"], value, status_of(row, pub))
            if "?" in value:
                status = weaker(status, "candidate")
            yield "cited_as", value, status, pub.get("scope") or scope
    if row["source"] in ("specialist_mesopoil", "paris_notizia", "paris_years", "aula_orientalis"):
        for key in ("designation", "cited_label", "printed_label"):
            if value := details.get(key):
                yield "cited_as", value, cautions.label_status(row["source_id"], value, row["status"]), scope
    if row["source"] == "relations_culbertson":
        if details.get("siglum") and details.get("printed_number"):
            value = details["siglum"] + " " + details["printed_number"]
            yield "cited_as", value, row["status"], scope
        if value := details.get("heading_ids"):
            yield "cited_as", value, row["status"], scope


def publication_locator(pub, scope="record"):
    """Make a searchable citation from separately attested label and locator."""
    designation, reference = pub.get("designation"), pub.get("reference")
    key = pub.get("key") or ""
    if not designation or not reference or key.startswith("cdli:"):
        return
    if (pub.get("scope") or scope) in ("group", "collection", "inventory_range", "lot"):
        return
    kind = pub.get("type")
    if kind not in ("edition", "copy", "reported_reference", "citation", "register_entry", "cataloguing"):
        if kind != "discussion" or not key.startswith("ebl:"):
            return
    ref = str(reference).strip()
    if key.startswith("ebl:") and ref.isdecimal():
        # A plain series-plus-number alias would assert an item reading,
        # even where eBL supplied a discussion beside a numbered edition.
        if not ebl_page_basis(key, kind, ref):
            return
        ref = "p. " + ref
    if numbered := numbered_designation(pub):
        if not re.match(r"(?:no|pp?|pl)\.\s*\d", ref):
            return  # The source has a locator but no explicit item/page/plate type.
        return numbered + " " + ref
    if not re.search(r"[0-9]", ref):
        return
    if re.fullmatch(r"pp\.\s*\d+\s*[-–—]\s*\d+\.?", ref):
        return
    name, locator = normalize(designation), normalize(ref)
    if not name or not locator or (" " + locator + " ") in (" " + name + " "):
        return
    if name in (normalize(pub.get(k) or "") for k in ("abbreviation", "series")):
        return
    if locator.startswith(name + " "):
        return ref
    return designation.strip() + " " + ref


def extra_labels(row, cautions):
    """Additional reverse concordances, with the original source scope."""
    if row["source"] == "american_oracc":
        yield from _alternate_oracc(row, cautions)
    elif row["source"] == "relations":
        yield from _inventory_parts(row, cautions)
    if row["source"] == "american_isac":
        for component in row.get("details", {}).get("components", ()):
            for field in FIELDS:
                if value := component.get("object", {}).get(field):
                    status = weaker(row["status"], component["status"])
                    yield field, value, status, "component"
    yield from _equated_marks(row, cautions)
    yield from _printed_labels(row, cautions)
    yield from _cited_labels(row, cautions)
