"""One display record per accepted family of bibliographic work keys."""
from __future__ import annotations

from collections import defaultdict
import json
import re
import unicodedata

from .access import citation_class, manuscript, page_link
from .common import CONFIDENCE, compact, encode, normalize
from .reconcile import page_roles, page_scope, publication_links, weaker
from .work_credits import (BYLINE_SURNAMES, REPOSITORIES, SURNAME, carmentis_credit, cdli_imprint, credited_names,
                           dissertation, parse_citation, prefer_print_date, reviewed_credits, supplied_surnames)


ACCEPTED = ("confirmed", "asserted")
LABELS = ("title", "designation", "abbreviation", "citation")
LEAD = re.compile(rf"^({SURNAME})[,.] ([^\W\d_])\.")
FIELDS = LABELS + ("authors", "editors", "contributors", "year", "journal", "volume", "issue", "pages",
                   "series", "series_number", "book_title", "container", "publisher",
                   "entry_type", "institution", "edition", "translator", "names", "responsibility",
                   "address", "school")
NAMESPACES = ("cdli", "bdtns", "ebl", "doi")
# CDLI distinguishes publication records, including a few individual pages.
# Only accepted same-work edges join them. Containment never joins records.
PRIORITY = ("edition_nsgu", "cdli_works", "bdtns_works", "afo_articles", "literature", "bibliography",
            "cdli_bibliography")

# Numbered eBL series in this corpus. For Berens and TUT the designation
# already identifies a book. Their series number 16 belongs to another title.
NUMBERED = frozenset("aaicab anor be bpoa brm cbt ct cusas dubsar msl mvn nisaba oip rime "
                     "rinap sat tcl tcs tim tlb tmh vs yos".split()) | {"auor suppl"}
MCS_VOLUMES = {f"cdli:{k}": str(v) for v, k in enumerate(
    (19915, 19938, 19988, 20094, 20135, 20146, 20176, 20200), 1)}
SERIAL = re.compile(
    r"(?:aaa|afo|aion|ajsl|akkadica|al adab|al rafidan|anabasis|anadolu arastirmalari|"
    r"ahdo|annuaire ephe|aof|ar rim|aror|asj|atr|auor|aura antica|babyloniaca|bagm|baom|bgdlwu|bior|bjrl|"
    r"bgdl waseda university|bmhba|bsa|(?:bull )?buffalo sns|bwath|comptabilités|daa|dabir|genava(?: ns)?|iamy|iraq|"
    r"jac|janeh|janer|jaos|jcs|jeol|jesho|"
    r"jmeos|jnes|jras|jsor|jss|kaskal|mcs|mes|mesopotamia|olp|olz|omro|orant|orsp|"
    r"orient|origini|phoenix|psba|ra|rb|revsem|rhm|ro|rso(?: ns)?|rt|sefarad|sel|smea|"
    r"specimina nova|stor|sumer|syria|uf|vdi|wzkm|za(?: nf)?|zapklass|zeitschrift für assyriologie|"
    r"rmnw|rocznik toruniu|ummaab|zinbun|zko|zvo)"
    r"(?: (?:\d+(?: \d+)?|[ivxl]+))?")
HOST = re.compile(
    r"(?:fs|mél|studies|studi|mem|hom|crrai|documenta asiana|ois|wsawm|tuat|rla|"
    r"melammu symposia) [^\d]+|(?:crrai|documenta asiana|ois|wsawm|tuat(?: nf)?|rla|melammu symposia)"
    r" \d+(?: \d+)?")
HOST_TITLES = {
    "aoat 401", "ifao bibliothèque d étude 159", "sjmrc 8",
    "aanea 7", "abaa", "ammann festgabe", "aoat 25", "aoat 240", "aoat 267", "aoat 274",
    "aos 68", "arcane 3", "ats 12", "atsnm 2", "auor suppl 22", "aussenseiter und randgruppen",
    "bbvo 18", "bimes 6", "bimes 25", "bpoa 5", "care of the elderly", "cdog 4",
    "construction of value", "cos", "creating economic order", "ctmma 1", "cusas 6", "cusas 17",
    "debt and economic renewal", "from the 21 st century bc", "gplh 9", "hanel",
    "hommage andré salvini", "i diritti del mondo cuneiforme", "iconea 2009 2010",
    "jubileumstentoonstelling", "keilschriftrecht", "kyoto 2000", "labor in the ancient world 5",
    "landless and hungry", "laos 1", "ldas 8", "menschen und märkte", "mujeres oriente cuneiforme",
    "ohcc", "oip 138", "ola 5", "pap vin 8", "pihans 87", "priests and officials", "rjm",
    "saner 36", "saoc 71", "security for debt", "studies civil 2", "subartu 39", "subartu 43",
    "susa and elam", "tuat i 1", "waw 43", "witnessing in the ancient near east", "woo 6", "woo 8",
}
SET_TITLES = {
    "die umma texte aus den archäologischen museen zu istanbul",
    "inventaire des tablettes de tello conservées au musée impérial ottoman",
}

# These CDLI headings cite specific passages in longer publications.
# They are valid on the source citation, not across the whole work.
PASSAGES = {
    "cdli:8332": "Ammann-Festgabe, p. 19 1",
    "cdli:8333": "Ammann-Festgabe, p. 24 2",
    "cdli:19761": "JSOR 14, 47 54",
    "cdli:31748": "OLZ 15, 392 P284",
    "cdli:117766": "ZA 045, 186, W 15876,ao",
    "cdli:142197": "Fs Laroche 104-105",
    "cdli:167274": "BPOA 05, 112-113",
    "cdli:202440": "BPOA 05, 070, 078 Fig. 5",
    "cdli:221806": "Labor in Ancient World 5, 219 T16a",
    "cdli:1645232": "Gomi, JAOS 107, 153",
    "cdli:1645526": "AJA 84, 344 n. 26",
    "cdli:1648502": "Fs Jacobsen (AS 20), 059-060",
    "cdli:1649635": "Petschow, RLA 04, 248",
    "cdli:1653164": "RAI 47 (2002) 625-628",
    "cdli:1653172": "AOAT 247, 110-111 (Fs Röllig)",
    "cdli:1656035": "AfO 42-43, 229",
    "cdli:1656072": "JCS 40, 048 n. 6",
    "cdli:1657189": "Construction of Value 438-440",
    "cdli:1657699": "RA 057, 215 Vir 351",
    "cdli:1659878": "53rd RAI (2010) 310 n. 9",
    "cdli:1669940": "Thureau-Dangin, F., RA 010, 099",
    "cdli:1684215": "ZA 97, 221-222",
    "cdli:1684434": "RA 002, 79 (incomplete copy)",
    "cdli:1700155": "JCS 20, 1966, 119",
    "cdli:1756494": "Fs Jacobsen (AS 20) 145 n. 36",
}


def label_scope(field, value, scope, key=None):
    """Keep ambiguous labels searchable without identifying a single work."""
    if field == "publication_page" and value.startswith("https://collections.louvre.fr/"):
        # A museum object's bibliography attests the work. Its URL
        # belongs to that object, not to all tablets cited by the work.
        return "object_bibliography"
    if scope == "work" and field == "publication_page" and page_link(value):
        # A link opening at the start of an article can also occur on an
        # individual citation. Exact leaf lookup must not expand the article.
        return "locator"
    if scope != "work" or field not in ("abbreviation", "designation", "ebl", "title"):
        return scope
    term = normalize(value)
    if field == "title":
        if key == "bdtns:B001019" and value == "[Ergänzungen, OrSP 47/49]":
            return "source_variant"
        if (key, term) in {("cdli:1788670", "ra 85 pp 63 66"), ("cdli:1788702", "cavigneaux 2016")}:
            return "description"
        if term in SET_TITLES:
            return "series"
        if term in {"review", "forthcoming", "miszellen", "acquisitions", "antiquities"}:
            return "description"
        # Two CDLI literature entries name the reviewed book as the review.
        if ((key == "cdli:1661338" and term.startswith("tablettes cunéiformes de tello "))
                or (key == "cdli:19296" and term.startswith("adam falkenstein "))):
            return "reviewed_work"
        return scope
    if term in NUMBERED or term in {"bct", "babyloniaca", "bm", "tcti"}:
        return "series"
    if term == "hlc" and key in ("bdtns:B005778", "bdtns:B005779", "bdtns:B005780"):
        # HLC 2 Gould (pl. 100) on P110272 was divided after 'HLC'.
        # The unqualified title denotes the entire collection.
        return "series"
    if key in ("cdli:17906", "bdtns:B000050") and re.fullmatch(r"itt (?:ii|2) [12]", term):
        # Both fascicles belong to ITT II. A text number may occur in
        # the 1910 catalogue and be reused in the 1911 appendix.
        return "fascicle"
    if field == "ebl":
        return scope
    if key in MCS_VOLUMES and term == "mcs " + MCS_VOLUMES[key]:
        return "work"
    if key == "cdli:1776986" and term == "fish mcs 3 1953":
        return "journal"  # Fish has several contributions to this volume.
    if key == "cdli:1741546" and term.startswith("cf jones "):
        return "description"
    if field == "designation" and PASSAGES.get(key) == value.strip():
        return "locator"
    # These three descriptions identify the volume itself. The same
    # designation on a contribution merely identifies its host.
    if (key, term) in {("cdli:1750640", "oip 138"), ("cdli:1775965", "stor 58"),
                       ("cdli:1787381", "fs black")}:
        return "work"
    if term in {"mercer", "mendelsohn", "such gutiérrez", "owen", "jagersma"}:
        return "surname"
    if (term.startswith("pages ") or re.search(r"\bpl\.", value, re.I)
            or re.fullmatch(r"(?:fs|studi|jubileum) [^\d]+ \d+", term)):
        return "locator"
    if (term in {"bdtns", "japanese catalogue", "university of birmingham phd thesis",
                 "university of pennsylvania dissertation", "zenodo", "private collection"}
            or "?" in value or term.endswith(" forthcoming")):
        return "description"
    if term == "mvn 15" and key == "bdtns:B005842":
        return "locator"
    if key == "bdtns-abbrev:kyoto-2000" and term == "kyoto 2000":
        return "work"
    if "," in value and (SERIAL.fullmatch(term) or HOST.fullmatch(term)):
        return "locator"
    if (term in HOST_TITLES or HOST.fullmatch(term) or term.startswith("de babylone aux routes ")
            or (term == "nisaba 18" and key == "bdtns:B006172")):
        return "host"
    if (SERIAL.fullmatch(term) or term in {"rend acc linc viii 32 1 2", "syria 49 3 4"}
            or re.fullmatch(r"(?:nabu|n a b u|cdl[bjn]) \d{4}", term)
            or term in {"nabu 1994 3", "türk arkeoloji dergisi vii 2", "irsh 68 s 31"}):
        return "journal"
    return scope


# These secondary titles include a name, extra page digits, misread glyphs
# or missing letters. BDTNS quotes the article title for each key.
TRANSCRIPTIONS = {
    "bdtns:B000039", "bdtns:B000064", "bdtns:B000937", "bdtns:B005769", "bdtns:B005771",
    "bdtns:B006386", "bdtns:B007183", "bdtns:B007441",
    "bdtns:B007711", "bdtns:B007716", "bdtns:B007719", "bdtns:B007720",
}


def quoted_titles(sources):
    """Use only the actual quoted headings, keeping every registry transcription."""
    for source in sources:
        if source["dataset"] != "bdtns_works" or source["status"] not in ACCEPTED:
            continue
        citation = source.get("citation", "")
        match = re.search(r'["“](.+?)["”],', citation)
        if match and (source["key"] in TRANSCRIPTIONS or match[1].startswith("[Review of]")):
            yield source["key"], match[1]


def numbered_designation(item):
    """Include eBL's series number only for a matching series abbreviation."""
    if ((item.get("key") or "").startswith("ebl:") and item.get("series_number")
            and normalize(item.get("designation") or "") in NUMBERED):
        return f"{item['designation']} {item['series_number']}"


def label_values(source, headings):
    """Yield scoped labels for one description, without altering the source."""
    for field in LABELS:
        if not (value := source.get(field)):
            continue
        key = source["key"]
        scope = label_scope(field, value, source["scope"], key)
        if field == "title" and scope == "work" and (heading := headings.get(key)):
            if heading.startswith("[Review of]"):
                if not re.search("review|rezension", value, re.I):
                    scope = "reviewed_work"
            elif value != heading:
                scope = "source_variant"
        yield field, value, scope, source["status"]
        if field == "designation" and source["scope"] == "work" and (numbered := numbered_designation(source)):
            yield field, numbered, label_scope(field, numbered, "work", key), weaker(source["status"], "asserted")
    # A NABU number after the year identifies a note. Exclude compound
    # readings such as B005654 (2000:010, 030) and issue-only headings.
    if source.get("dataset") == "bdtns_works" and source["scope"] == "work":
        note = re.search(r"Nouvelles Assyriologiques Brèves et Utilitaires (\d{4}): *(\d+)"
                         r"(?:, pp\. \d+[-–]\d+)?$", source.get("citation", ""))
        if note:
            yield "designation", f"NABU {note[1]}:{note[2]}", "work", weaker(source["status"], "asserted")
    # Expand only article headings supplied by the Notes witnesses. A
    # cited journal siglum can be wrong, as in ORACC's Durham references.
    if source["scope"] == "work":
        issue = None
        if source.get("dataset") in ("relations_firth", "relations_englund"):
            if note := re.fullmatch(r"CDLN (\d{4})[/:]0*(\d+)", source.get("designation", "")):
                issue = f"{note[1]}:{note[2]}"
        elif source.get("source") == "cdli_article" and source.get("container") == ["Cuneiform Digital Library Notes"]:
            issue = f"{source.get('year')}:{source.get('issue')}"
        if issue and re.fullmatch(r"\d{4}:[1-9]\d*", issue):
            yield "designation", f"Cuneiform Digital Library Notes {issue}", "work", weaker(source["status"], "asserted")


def rank(key):
    namespace = key.partition(":")[0]
    return (NAMESPACES.index(namespace) if namespace in NAMESPACES else len(NAMESPACES), key)


def metadata(data):
    fields = compact({k: data.get(k) for k in FIELDS})
    if data.get("key") == "cdli:19761" and fields.get("designation") == PASSAGES["cdli:19761"]:
        # CDLI uses the first text's locator as the heading of Mercer's
        # article. Keep it as a source string, including in citation-only
        # catalogues. It cannot designate the article or its other texts.
        fields["source_designation"] = fields.pop("designation")
        fields["source_designation_scope"] = "locator"
    if isinstance(fields.get("journal"), dict):
        fields["journal"] = fields["journal"].get("title")
    for role in ("authors", "editors"):
        if isinstance(fields.get(role), str):
            # A comma can be internal to one name. Preserve unparsed credits.
            fields[role] = [s.strip() for s in fields[role].split(";") if s.strip()]
    return compact(fields)


def display_fields(source):
    """Keep verbatim placeholders and structured container records in sources."""
    firms = source.get("publisher", [])
    deposit = any(p in REPOSITORIES for p in (firms if isinstance(firms, list) else [firms]))
    for field in FIELDS:
        if field not in source or field in ("names", "responsibility"):
            continue
        if source.get("key") in MCS_VOLUMES and field in ("entry_type", "authors"):
            continue
        value = source[field]
        # A handful of catalogues put a locality or the format of a
        # dissertation in the wrong field. Keep the source rows intact.
        if source.get("key") == "ebl:OIP_22" and (source.get("address"), firms) == (
                "The University of Chicago Press", "Chicago"):
            if field == "address":
                value = firms
            elif field == "publisher":
                value = source["address"]
        if (source.get("key") == "ebl:Studevent-Hickman2006Manual_Labor"
                and source.get("address") == "PhD thesis" and field in ("address", "publisher")):
            continue
        if field == "publisher" and isinstance(value, list):
            # Exclude an imprint's lithographer, place and serial title.
            value = [p for p in value if not p.startswith("Lithographed by ")
                     and p not in {"San Diego, CA", "London [u.a.]", "Orientalia Lovaniensia periodica"}]
        if source.get("ref") == "k10plus:569057876" and field == "address" and value == ["Baltimoore"]:
            # A second library record and BDTNS supply Baltimore.
            continue
        if deposit and field in ("address", "publisher"):
            continue
        if field == "publisher" and source["source"] == "cdli" and isinstance(value, str):
            places, value = cdli_imprint(value)
            if places and "address" not in source:
                yield "address", places
        if field == "year":
            value = str(value).strip().removesuffix(".0")
            if not re.fullmatch(r"\d{4}(?:[-–/]\d{1,4})?", value):
                continue
        if field == "entry_type" and value.lower() == "entry":
            continue
        if field in ("container", "publisher", "series"):
            if isinstance(value, dict):
                value = value.get("citation") or value.get("title")
            if not value:
                continue
            if isinstance(value, str):
                value = [value]
        yield field, value


def author_labels(family):
    """Author/year search aids. Never join separate author and year claims.

    CDLI and reviewed article citations supply inverted author names and
    explicit bylines. Other catalogues can mix authors with editors and
    translators. In those name lists require corroboration
    of the BDTNS citation's lead surname, initial and year on the same key.
    """
    sources = [s for s in family.get("sources", ())
               if s["scope"] == "work" and s["status"] in ACCEPTED]
    citations = {s["key"]: s["citation"] for s in sources
                 if s["dataset"] == "bdtns_works" and s.get("citation")}
    found = set()
    for source in sources:
        if source["key"] in MCS_VOLUMES or source.get("year_role") == "catalogue_error":
            continue
        parsed = source.get("parsed", {})
        year = str(source.get("year", parsed.get("year", ""))).strip()
        if not re.fullmatch(r"\d{4}", year):
            continue
        if (year == family.get("year") and "year" in source and
                family.get("publication_status") != "unpublished"):
            found.update(f"{surname} {year}" for surname in supplied_surnames(source))
        authors = ()
        if source["dataset"] in ("cdli_works", "cdli_bibliography", "afo_articles",
                                 "zenodo", "zenodo_studies") or source.get("authority_urls"):
            authors = source.get("authors", ())
        elif source["dataset"] == "paris_babylone":
            # Credits on the two chapters of the 2025 volume.
            if source.get("authors") == ["Jaroslaw Maniaczyk"]:
                authors = ["Maniaczyk, Jaroslaw"]
            if source.get("authors") == ["Nicolas Benoit and Anne Dunn-Vaturi"]:
                authors = ["Benoit, Nicolas", "Dunn-Vaturi, Anne"]
        elif parsed and year == family.get("year") and family.get("publication_status") != "unpublished":
            authors = parsed.get("authors", ())
        for name in authors:
            if name in BYLINE_SURNAMES:
                # The comma can separate multiple authors in a byline.
                continue
            surname, comma, given = unicodedata.normalize("NFC", name).partition(", ")
            if (comma and given and re.fullmatch(SURNAME, surname)
                    and surname.casefold() != "anonymous"):
                found.add(f"{surname} {year}")
        citation = citations.get(source["key"], "")
        lead = LEAD.match(citation)
        if not lead or not re.search(rf"\b{year}\b", citation):
            continue
        surname, initial = lead.groups()
        for name in source.get("names", ()):
            if (name.startswith(f"{surname}, {initial}")
                    or (name.startswith(initial) and name.endswith(" " + surname))):
                found.add(f"{surname} {year}")
    for label in sorted(found):
        yield label, "asserted"


def work_sources(row):
    """Report each catalogue description, with separate scopes for nested authorities."""
    data = json.loads(row["data"])
    base = {k: row[k] for k in ("key", "dataset", "source", "scope", "status")}
    url = data.get("url")
    url_scope = None
    if row["dataset"] == "bibliography" and url:
        for i in data.get("identifiers", ()):
            if i.get("url") == url:
                if i["scheme"] == "publication_page":
                    url_scope = page_scope(base["key"], url, i["scope"])
                elif i["scheme"].endswith("_locator"):
                    url_scope = "authority"
                else:
                    url_scope = i["scope"]
                break
    yield compact(dict(base, **metadata(data), url=url,
                       url_scope=url_scope,
                       authorities=data.get("details", {}).get("sources") if row["dataset"] == "afo_articles" else None,
                       issues=data.get("issues"), links=list(publication_links(data))))
    if row["dataset"] == "bibliography":
        for record in data.get("details", {}).get("records", ()):
            # An authority's list of names may include editors or translators.
            part = dict(base, **metadata(record), source=record["registry"],
                        ref=record["ref"], scope=record["scope"], url=record.get("url"))
            if record["ref"] == "k10plus:1588691764" and "pages:435-450" in record.get("parts", ()):
                part["pages"] = "435-450"  # K10plus analytical entry for Sollberger, AOAT 25
            if record["registry"] in ("bnf", "k10plus") and "publisher" in part:
                # The discovery export combined the place and publisher.
                # Keep that field and the MARC subfields in the evidence.
                part["imprint"] = part.pop("publisher")
                statement = record.get("imprint", {})
                part.update({k: statement[k] for k in ("address", "publisher") if k in statement})
            if record["registry"].endswith("_locator"):
                part["url_scope"] = "authority"
            if record["registry"] == "publication_page":
                # The review applies only to this URL for this work. Preserve
                # the bibliographical scope of its descriptive fields.
                page = page_roles().get((base["key"], record["url"]))
                part.update({k: record[k] for k in ("credit", "inspection", "fetched", "file_status", "columns",
                             "access", "reprint_year", "reprint_section", "reprint_page", "license_url",
                             "rights_url", "file_sha256") if k in record})
                part["url_scope"] = "authority"
                if page:
                    extent = page_scope(base["key"], record["url"], record["scope"])
                    part.update(url_scope=extent, url_basis=page["basis"])
                    if page["kind"]:
                        part["links"] = [dict(kind=page["kind"], scope=extent, url=record["url"],
                                              status="asserted", via=record["ref"])]
                if (base["key"] == "bdtns:B001019" and part.get("title") == "[Ergänzungen, OrSP 47/49]"
                        and record["url"] == "https://epub.ub.uni-muenchen.de/6382/1/6382.pdf#page=16"):
                    # The register's OrSP entry describes Gomi's *next* note.
                    part.update(scope="source_variant", issues=[dict(kind="different_article",
                        detail="Sallaberger p. XV cites the OrSP collations on pp. 140–141. "
                               "Gomi’s corrections to MVN 12 occupy pp. 139–140 in the same issue.",
                        url="https://cdli.earth/journals/13")])
            yield compact(part)


def citation_sources(db, key):
    """Recover metadata for keys supplied only in tablet citations.

    Exclude tablet locators, including a cited tablet's own designation in
    a study. Group exact descriptions, retaining their evidence IDs.
    """
    sources = {}
    for row in db.execute("""
        SELECT p.source,e.dataset,p.evidence_id,p.status,p.key_status,p.data,
               CASE WHEN e.dataset='relations_molina' THEN e.data END AS witness
        FROM publication p JOIN evidence e ON e.id=p.evidence_id
        WHERE p.work_key=? ORDER BY p.id""", (key,)):
        data = json.loads(row["data"])
        fields = metadata(data)
        if data.get("reference") and fields.get("designation", "").endswith(", " + str(data["reference"])):
            fields["designation"] = fields["designation"].removesuffix(", " + str(data["reference"]))
        if row["source"] in ("louvre", "zenodo", "zenodo_studies", "specialist_aggt",
                             "specialist_mesopoil", "bdtns", "civil"):
            fields.pop("designation", None)
        if row["source"] in ("bm", "british_review"):
            # The BM display label can include the cited page and text.
            if "title" not in fields:
                fields["designation"] = re.split(r"(?<=\d[a-z]) ", fields.get("designation", ""))[0]
        if key == "bdtns-abbrev:messaggeri-diss":
            fields["designation"] = "Messaggeri, Diss."
        if key == "bdtns-abbrev:kyoto-2000":
            fields["designation"] = "Kyoto 2000"
            fields.pop("abbreviation", None)
        if not fields:
            continue
        if key.startswith("ebl:") and data.get("publisher_place"):
            fields.setdefault("address", data["publisher_place"])
        links = (list(publication_links(data)) if key.startswith(("ebl:", "bm:bibliography:"))
                 or row["source"] in ("louvre", "edition_suter") else [])
        url = data.get("work_url")
        if key == "bdtns:B007499" and row["witness"] and data.get("doi") == "10.13173/9783447124522.265":
            volume = json.loads(row["witness"])["details"].get("volume_url")
            if volume:
                links.append(dict(kind="volume", url=volume, scope="host", status="asserted"))
        if url and row["source"] in ("headbands", "textiles"):
            kind = "article_pdf" if row["source"] == "headbands" else "thesis_pdf"
            links.append(dict(kind=kind, url=url, scope="work", status="asserted"))
            if landing := data.get("catalogue_url"):
                links.append(dict(kind="institutional_record", url=landing, scope="work", status="asserted"))
        if row["source"] == "edition_nsgu" and data.get("badw_id"):
            fields["series_number"] = data["number"]
            links.append(dict(kind="book_pdf", url=data["url"].split("#")[0], scope="work",
                              status="asserted"))
        if url and any(link["url"] == url for link in links):
            url = None
        if key.startswith(("ebl:", "carmentis:")) or row["source"] in ("zenodo", "zenodo_studies"):
            url = data.get("url")
        if key.startswith("carmentis:") and fields.get("designation"):
            fields.update(carmentis_credit(fields["designation"]))
        description = compact(dict(fields, key=key, source=row["source"], dataset=row["dataset"],
                                   scope="work", status=weaker(row["status"], row["key_status"]),
                                   url=url, key_scope=data.get("key_scope"), key_issues=data.get("key_issues"),
                                   authority_urls=data.get("authority_urls"), links=links))
        entry = sources.setdefault(encode(description), dict(description, evidence=[]))
        entry["evidence"].append(row["evidence_id"])
    for record in sources.values():
        record["evidence"] = sorted(set(record["evidence"]))
        yield record


# Checked against the article, its index or a library's analytical entry.
# A page outside the catalogue extent is insufficient to identify an error.
_NINO = "publication_page:https://www.nino-leiden.nl/14544/BiOr_indexes_2023.pdf#page="
_EXTENTS = {
    # BDTNS key, original extent, reviewed authority, corroborated extent, heading, explanation.
    "bdtns:B006553": ("189-192", "crossref:10.1017/irq.2014.7", "189-203", "Iraq 76, 189-203",
        "The publisher and BDTNS give pp. 189–203. CDLI ends the article on p. 192."),
    "bdtns:B001101": ("31-58", "publication_scan", "31-76", "OMRO 66, pp. 31-76",
        "The text on pp. 31–58 is followed by plates on pp. 59–76 in the Leiden scan."),
    "bdtns:B000498": ("439-450", "k10plus:1588691764", "435-450", "AOAT 025 (pp. 435-450)",
        "BDTNS, K10plus and KeiBi 38:287 start the article on p. 435. CDLI starts it on p. 439."),
    "bdtns:B007251": ("1-35", "crossref:10.1515/janeh-2017-0008", "81-115", "JANEH 3, pp. 81-115",
        "The published issue uses pp. 81–115. CDLI gives pp. 1–35 under 2017."),
    "bdtns:B000078": ("196-197", "publication_scan", "392-393", "OLZ 15, cols. 392-393",
        "The September issue prints cols. 392–393. The publisher indexes the article on pp. 196–197."),
    "bdtns:B005737": ("412-420", _NINO + "144", "411-419", "BiOr 41, cols. 411-419",
        "The cumulative review index and BDTNS give cols. 411–419. CDLI gives 412–420."),
    "bdtns:B006582": ("558-565", _NINO + "145", "558-565", "BiOr 48, cols. 558-565",
        "The cumulative review index and BDTNS agree on cols. 558–565."),
    "bdtns:B007554": ("283–285", "medra:10.2143/BIOR.75.3.3285888", "283-285", "BiOr 75, cols. 283-286",
        "TU Delft cites cols. 283–286 for the published version. BDTNS and mEDRA stop at 285."),
}


def reviewed_extent(display, sources, links):
    """Keep alternate pagination on the witnesses and use checked print extents for display."""
    if "pages" not in display:
        return
    sources = [s for s in sources if s["scope"] == "work" and s["status"] in ACCEPTED]
    for credit in sources:
        key = credit["key"]
        if key not in _EXTENTS or credit["dataset"] != "bdtns_works":
            continue
        old, authority, span, heading, detail = _EXTENTS[key]
        if display.get("pages") != old or not credit.get("citation", "").rstrip(".").endswith(" " + span):
            continue
        if not any(key in (link["key"], link["target"]) and link["status"] in ACCEPTED
                   and link["relation"] in ("same_work", "same_work_pages_conflict") for link in links):
            continue
        witness = next((s for s in sources if s["key"] == key and s["dataset"] == "bibliography" and s.get("ref")
                        and str(s.get("columns") or s.get("pages", "")).replace("–", "-") == span
                        and (s.get("ref") == authority or any(a.get("kind") == authority
                             and a.get("scope") == "work" and a.get("status") in ACCEPTED
                             for a in s.get("links", ())))), None)
        if not witness:
            continue
        via = [key, witness["ref"]]
        if key == "bdtns:B007251":
            # De Gruyter dates the issue to 2016 and the online publication to 2018.
            printed = next((s for s in sources if s.get("ref") == "openalex:W2772157266"
                            and s.get("names") == ["John Nicholas Reid"]
                            and (s.get("year"), s.get("volume"), s.get("issue"), s.get("pages"))
                            == ("2016", "3", "2", span)), None)
            if not printed or display.get("year") != "2017" or display.get("volume") != "2017":
                continue
            display.update(volume="3", issue="2", year="2016", date_basis=dict(edition="print",
                           via=[printed["ref"], "https://www.degruyterbrill.com/document/doi/"
                                                "10.1515/janeh-2016-frontmatter2/pdf#page=3"]))
            if display.get("authors") == ["Reid, Nicholas"]:
                display["authors"] = printed["names"]  # The byline also appears in the issue contents.
        if key == "bdtns:B000078":
            if witness.get("issue") != "9" or witness.get("columns") != span:
                continue
            display.update(issue="9", columns=span)  # Keep the publisher's parallel page numbers.
        elif key == "bdtns:B007554":
            url = "https://repository.tudelft.nl/file/File_26c5bc24-6909-4b0d-9b5b-6ff254ef372f"
            if not any(a.get("url") == url and a.get("scope") == "work" and a.get("status") in ACCEPTED
                       for s in sources if s["dataset"] == "work_scans"
                       and s["key"] == "doi:10.2143/bior.75.3.3285888" for a in s.get("links", ())):
                continue
            via.append(url)
            display.pop("pages")
            display.update(issue="3-4", columns="283-286")
        elif authority.startswith(_NINO):
            display.pop("pages")
            display["columns"] = span
        else:
            display["pages"] = span
        display.update(designation=heading, pages_basis=dict(via=via, detail=detail))
        return key


# An edition or issue date cannot be inferred by ordering catalogue years.
# Each correction requires the named source record and the matching volume
# and pagination. The source years and the status of each witness survive.
_ISSUE_DATES = {
    # CDLI year, preferred year, volume, pages, authority, lookup surnames
    "cdli:1642579": ("1977", "1987", "77", "22-91", "https://doi.org/10.1515/zava.1987.77.1.22", ("Heimpel",)),
    "cdli:19336": ("1970", "1971", "23", "68-75", "crossref:10.2307/1359184", ("Owen", "Young")),
    "cdli:19340": ("1970", "1971", "23", "95-115", "crossref:10.2307/1359399", ("Owen", "Young")),
    "cdli:1775775": ("1986", "1987", "26", "291-298", "author_locator:waetzoldt/II/32", ("Waetzoldt", "Yıldız")),
    "cdli:1506662": ("2018", "2012", "22", None, "k10plus:1616883677", ("Gütschow",)),
    "cdli:1790544": ("2006", "2013", None, "459-478", "crossref:10.1515/9781575068671-028", ("Steinkeller",)),
}

# Separate dates on the digital edition, publisher's site or deposited copy.
# Only the named witnesses have been checked for the corresponding date role.
_DIGITAL_DATES = {
    # authority, print year, other year, role
    "crossref:10.2307/jj.30625915.45": ("2012", "2025", "digital"),
    "crossref:10.2307/jj.30625914.5": ("2011", "2025", "digital"),
    "crossref:10.1515/janeh-2017-0008": ("2016", "2018", "online"),
    "crossref:10.24033/rhm.130": ("2003", "2018", "online"),
    "crossref:10.1093/oxfordhb/9780199557301.013.0001": ("2011", "2012", "online"),
    "datacite:10.11588/propylaeumdok.00006155": ("2006", "2024", "repository"),
    "datacite:10.11588/propylaeumdok.00000743": ("1996", "2010", "repository"),
    "datacite:10.11588/propylaeumdok.00006168": ("2015", "2024", "repository"),
    "datacite:10.11588/propylaeumdok.00005708": ("1994", "2023", "repository"),
    "datacite:10.11588/propylaeumdok.00006145": ("1992", "2024", "repository"),
    "datacite:10.11588/propylaeumdok.00000634": ("1994", "2010", "repository"),
}


def reviewed_dates(display, sources, terms):
    """Keep author-year lookups attached to the edition actually described."""
    works = [s for s in sources if s["scope"] == "work" and s["status"] in ACCEPTED]
    refs = {s.get("ref") or s.get("url"): s for s in works}
    for source in works:
        key = source["key"]
        if source["source"] != "cdli" or key not in _ISSUE_DATES:
            continue
        old, year, volume, pages, ref, surnames = _ISSUE_DATES[key]
        witness = refs.get(ref)
        if (not witness or source.get("year") != old or witness.get("year") != year
                or display.get("year") not in (old, year)
                or tuple(name.partition(",")[0] for name in source.get("authors", ())) != surnames
                or (source.get("volume"), source.get("pages")) != (volume, pages)
                or pages != witness.get("pages") or witness.get("volume", volume) != volume):
            continue
        basis = dict(edition="print", via=[key, ref])
        role = "catalogue_error"
        if key in ("cdli:19336", "cdli:19340"):
            issue = "3" if key == "cdli:19336" else "4"
            if witness.get("issue") != issue or "(1970-71)" not in display.get("citation", ""):
                continue
            role = "volume_start"
            basis.update(volume_year="1970–71", detail=f"JCS 23 spans 1970–71. Issue {issue} is dated 1971.")
        elif key == "cdli:1642579":
            if witness.get("issue") != "1" or witness.get("title") != source.get("title"):
                continue
            basis.update(detail="Crossref dates Heimpel’s article in ZA 77/1 to 1987. CDLI gives 1977.")
        elif key == "cdli:1775775":
            basis.update(release_year="1988", detail="Waetzoldt credits F. Yıldız as co-author and dates "
                         "Oriens Antiquus 26 to 1987, released in 1988. CDLI gives 1986.")
        elif key == "cdli:1506662":
            if (source.get("designation") != "Gütschow 2018" or witness.get("names") != ["Gütschow, Carmen"]
                    or normalize(source.get("title", "")) != normalize(witness.get("title", ""))):
                continue
            display["designation"] = "Gütschow 2012"
            basis.update(detail="BDTNS and K10plus date BBVO 22 to 2012. CDLI labels it Gütschow 2018.")
        else:
            if normalize(source.get("title", "")) != normalize(witness.get("title", "")):
                continue
            basis.update(detail="Crossref and K10plus date Steinkeller’s chapter to 2013. CDLI gives 2006.")
        source["year_role"] = role
        witness["year_role"] = "print"
        display.update(year=year, date_basis=basis)
        for name in surnames:
            terms["author_year", f"{name} {year}", "work", "asserted"].add(witness["key"])

    for source in works:
        ref = source.get("ref")
        if ref in _DIGITAL_DATES:
            printed, other, role = _DIGITAL_DATES[ref]
            if display.get("year") != printed or source.get("year") != other:
                continue
            basis = display.setdefault("date_basis", dict(edition="print", via=[source["key"]]))
            basis[role + "_year"] = other
            if ref not in basis["via"]:
                basis["via"].append(ref)
            for record in works:
                if record.get("year") == other and (record["key"] == source["key"]
                                                    or source.get("url") and record.get("url") == source["url"]):
                    record["year_role"] = role
            if role == "digital" and source.get("names") in (["Pomponio, Francesco"], ["Neumann, Hans"]):
                name = source["names"][0].partition(",")[0]
                terms["author_year", f"{name} {other}", "work", "asserted"].add(source["key"])
            if ref == "crossref:10.1515/janeh-2017-0008" and source.get("names") == ["Reid, John Nicholas"]:
                basis.update(detail="JANEH 3/2 is dated 2016. CDLI and BDTNS cite 2017. "
                             "The publisher released the article online in 2018.")
                terms["author_year", "Reid 2018", "work", "asserted"].add(source["key"])
        elif (ref == "crossref:10.1515/za-2017-0101" and display.get("year") == source.get("year") == "2017"
              and (source.get("volume"), source.get("issue"), source.get("pages")) == ("107", "2", "151-217")):
            display["date_basis"] = dict(edition="print", online_year="2018", via=[ref, "https://doi.org/10.1515/za-2017-0101"],
                                         detail="De Gruyter dates the print issue to 2017 and online publication to 2018.")
        elif (ref == "author_locator:waetzoldt/I/6" and display.get("year") == source.get("year") == "1988"
              and display.get("designation") == "MVN 14"):
            display["date_basis"] = dict(edition="print", release_year="1989", via=[ref],
                                         detail="Waetzoldt gives the imprint year 1988 and reports release in 1989.")
        elif (source["key"] == "cdli:1788354" and source.get("year") == "2012"
              and source.get("authors") == ["Andersson, Jakob"]
              and display.get("year") in ("2012", "2013")
              and display.get("designation") == "Studia Semitica Upsaliensia 28"):
            from .acquire.europe_rouen import IMPRINT
            display.update(year="2012", date_basis=dict(edition="print", via=[source["key"], IMPRINT],
                           detail="The thesis imprint and defence both give 2012. The work key retains 2013."))
        elif source["key"] == "cdli:110387" and display.get("year") == "1973":
            # The two fascicles make both catalogue dates meaningful.
            parts = {s.get("ref"): s.get("year") for s in sources if s.get("key") == "bdtns:B000379"
                     and s["scope"] == "part" and s["status"] in ACCEPTED}
            if parts.get("k10plus:428363717") == "1963" and parts.get("k10plus:428363725") == "1973":
                display["date_basis"] = dict(edition="print", via=["k10plus:428363717", "k10plus:428363725"],
                                             detail="TLB 3 plates 1–25 appeared in 1963 and plates 26–62 in 1973.")


def reviewed_headings(display, sources, terms):
    """Prefer a checked imprint. Leave every catalogue spelling searchable."""
    for source in sources:
        if source["scope"] != "work" or source["status"] not in ACCEPTED:
            continue
        key = source["key"]
        if (source.get("source") == "crossref" and source.get("ref", "").startswith("crossref:10.1017/")
                and display.get("designation", "").startswith("JRAS ")
                and display.get("journal", "").startswith("Journal of the Royal Asiatic Society")
                and source.get("year") and source.get("pages") and source.get("issue")
                and source.get("year") == display.get("year") and source.get("pages") == display.get("pages")
                and source.get("volume") and source.get("issue") == display.get("issue")
                and display.get("volume") in (source["volume"], source["year"])):
            # JRAS is usually cited by year. The Cambridge issue headings
            # and DOI deposits distinguish this from the serial volume.
            volume = source["volume"]
            display.update(volume=volume, volume_basis=dict(via=[source["ref"]], edition="publisher"))
            for value in (volume, source["year"]):
                terms["abbreviation", "JRAS " + value, "journal", "asserted"].add(key)
        if source["dataset"] == "literature":
            for item in source.get("links", ()):
                if item.get("kind") == "issue_contents" and item.get("url", "").startswith("https://doi.org/"):
                    terms["doi", item["url"].removeprefix("https://doi.org/"), "issue", "asserted"].add(key)
        if (key in ("ast:cdli:2014", "ast:bdtns:2015") and source["dataset"].startswith("relations_ast_")
                and source.get("authors") == ["Walter Sommerfeld"] and source.get("year") == key[-4:]):
            # Both title pages say 'bearbeitet von', followed by the name.
            display["author_role"] = "compiler"
        if (source["dataset"] == "headbands" and source.get("journal") == "Archaeological Textiles Review"
                and source.get("volume") == "54" and source.get("year") == "2012"):
            terms["abbreviation", "ATR 54", "journal", "asserted"].add(key)
        if (key == "bdtns:B005859" and source.get("ref") == "openalex:W3212131313" and
                source.get("title") == "I testi dei messaggeri da Ĝirsu-Lagaš della Terza Dinastia di Ur" and
                display.get("title") == source["title"].replace("messaggeri", "messageri")):
            display.update(title=source["title"], title_basis=dict(
                via=[source["ref"], "https://www.academia.edu/432544/I_testi_dei_messaggeri_da_"
                                     "%C4%9Cirsu_Laga%C5%A1_della_Terza_Dinastia_di_Ur"]))
        if (source.get("source") == "publication_page" and source.get("url_scope") == "work"
                and source.get("inspection") == "Museum article scan, printed heading and issue cover"
                and (source.get("url") or "").startswith("https://www.rmo.nl/")
                and source.get("volume") == display.get("volume") and source.get("title")
                and source.get("year") == display.get("year")
                and source.get("container") == ["Oudheidkundige Mededelingen uit het Rijksmuseum van Oudheden te Leiden"]):
            display.update(journal=source["container"][0], title=source["title"],
                           title_basis=dict(via=[source["ref"]], edition="print"))
        if key == "bdtns:B007499" and source["dataset"] == "relations_molina":
            for item in source.get("links", ()):
                if item["kind"] != "volume" or item["scope"] != "host":
                    continue
                terms["publication_page", item["url"], "host", "asserted"].add(key)
                if (display.get("pages") == "265-340" and
                        display.get("citation", "").endswith("Wiesbaden 2026, pp. 265-339")):
                    display.update(pages="265-339", pages_basis=dict(via=[key, item["url"]],
                                   detail="The last numbered page of Molina’s bibliography is 339. "
                                          "The DOI record includes p. 340."))


def prefer_corroborated_locator(display, sources, links):
    """Prefer a reviewed print locator over an isolated registry variant."""
    prefer_print_date(display, sources)
    credits = [s.get("citation", "") for s in sources if s["dataset"] == "bdtns_works"]
    for link in links:
        if link["method"] != "cdli_index" or link["status"] not in ACCEPTED:
            continue
        if not link["relation"].startswith("same_work"):
            continue
        source = next((s for s in sources if s["key"] == link["target"] and s["status"] in ACCEPTED), {})
        pages = str(source.get("pages", "")).replace(" ", "").replace("–", "-")
        if (link["relation"] == "same_work_pages_conflict" or
                str(display.get("pages", "")) == pages.partition("-")[0]):
            if re.fullmatch(r"\d+-\d+", pages) and any(
                    s.rstrip(".").replace("–", "-").endswith(" " + pages) for s in credits):
                display["pages"] = pages
        if link["relation"] == "same_work_journal_conflict":
            journal = source.get("journal")
            if journal and any(journal in s for s in credits):
                display["journal"] = journal


def work_families(keys, links):
    """Canonical keys shared by citation reconciliation and the work index."""
    graph = defaultdict(set, {k: set() for k in keys})
    supplemental = set()
    for row in links:
        relation = row["relation"]
        if row.get("method") == "cdli_index":
            # A second record in the publication index should not re-key
            # a family already used in tablet-level citations.
            supplemental.add(row["target"])
        if row["status"] in ACCEPTED and (relation == "same_work" or relation.startswith("same_work_")):
            a, b = row["key"], row["target"]
            graph[a].add(b)
            graph[b].add(a)
    representatives = {}
    for key in sorted(graph, key=lambda k: (k in supplemental, rank(k))):
        todo = [key]
        while todo:
            node = todo.pop()
            if node not in representatives:
                representatives[node] = key
                todo.extend(graph[node])
    return representatives


class WorkCatalogue:
    """Resolve keys cheaply, loading full descriptions only for export."""

    def __init__(self, db):
        self.db = db
        self.display_headers = {}
        links = [dict(row) for row in db.execute("SELECT * FROM work_link ORDER BY key,target,relation")]
        self.representatives = work_families((key for key, in db.execute("SELECT key FROM work")), links)
        self.links = defaultdict(list)
        for row in links:
            self.links[row["key"]].append(row)
            self.links[row["target"]].append(row)
        self.groups = defaultdict(list)
        self.unpublished = set()
        for key, parent in self.representatives.items():
            self.groups[parent].append(key)
            if citation_class(key, "") == "unpublished":
                self.unpublished.add(parent)

        for k, data in db.execute("""SELECT key,data FROM work_record
                WHERE dataset IN ('cdli_works','bdtns_works') AND status IN ('confirmed','asserted')"""):
            if manuscript(json.loads(data)):
                self.unpublished.add(self.canonical(k))

    def canonical(self, key):
        return self.representatives.get(key, key)

    def is_unpublished(self, key):
        return self.canonical(key) in self.unpublished

    def records(self):
        for key in sorted(self.groups):
            yield self.record(key)

    def record(self, key):
        if key not in self.representatives:
            raise KeyError(key)
        representative = self.canonical(key)
        ordered = sorted(self.groups[representative], key=lambda k: (k != representative, rank(k)))
        return self._record(representative, ordered)

    def _record(self, key, keys):
        terms = defaultdict(set)
        sources, links = [], []
        for alias in keys:
            for edge in self.links[alias]:
                if edge not in links:
                    links.append(edge)
            records = self.db.execute("""SELECT * FROM work_record WHERE key=?
                                         ORDER BY dataset,source,rowid""", (alias,)).fetchall()
            for row in records:
                sources.extend(work_sources(row))
                journal = json.loads(row["data"]).get("journal")
                if isinstance(journal, dict) and (issn := journal.get("issn")):
                    for number in issn if isinstance(issn, list) else [issn]:
                        terms["issn", number, "journal", row["status"]].add(alias)
            if not any(row["dataset"] != "work_scans" for row in records):
                sources.extend(citation_sources(self.db, alias))
            elif alias == "bdtns:B007499":
                sources.extend(s for s in citation_sources(self.db, alias)
                               if s["dataset"] == "relations_molina" and s.get("links"))
            elif alias in ("bdtns:B007653", "bdtns:B000332", "badw:009605842"):
                # The title pages correct both an omitted n in the CDLI
                # heading and the attribution repeated in one BDTNS citation.
                sources.extend(s for s in citation_sources(self.db, alias) if s["dataset"] == "edition_nsgu"
                               and s.get("url", "").startswith("https://publikationen.badw.de/"))
            for field, value, scope, status in self.db.execute(
                    "SELECT field,value,scope,status FROM work_label WHERE key=? AND field!='key'", (alias,)):
                terms[field, value, label_scope(field, value, scope, alias), status].add(alias)
            namespace, _, identifier = alias.partition(":")
            if namespace in {"cdli", "isbn", "badw", "hdl", "handle", "ia", "googlebooks", "urn"}:
                scheme = "handle" if namespace == "hdl" else namespace
                status = min((s["status"] for s in sources if s["key"] == alias),
                             key=CONFIDENCE.index, default="asserted")
                terms[scheme, identifier if scheme != "urn" else alias, "work", status].add(alias)

        # A citation or a journal alone can support lookup without supplying
        # a title, year, page extent, or author for the work itself.
        display, fallback = {}, {}
        headings = dict(quoted_titles(sources))
        for alias, heading in headings.items():
            terms["title", heading, "work", "asserted"].add(alias)
        sources.sort(key=lambda s: (s["dataset"] == "cdli_bibliography",
                                    PRIORITY.index(s["dataset"]) if s["dataset"] in PRIORITY
                                    else len(PRIORITY), CONFIDENCE.index(s["status"]),
                                    "title" not in s, "authors" not in s, rank(s["key"])))
        disputed_credit = {l["target"] for l in links if l["relation"] == "same_work_authorship_conflict"
                           and l["method"] == "cdli_index"}
        for item in sources:
            # Only the issuing article owns its landing page. Studies
            # mentioned in it can carry the same URL on a citation.
            if item["scope"] == "work" and item["status"] in ACCEPTED:
                url = item.get("url") or ""
                if item["source"] == "cdli_article" and (page := re.fullmatch(
                        r"https://cdli\.earth/articles/(cdl[bjn])/(\d{4})-([1-9]\d*)", url)):
                    if (item.get("ref") == f"cdli_article:{page[1]}/{page[2]}-{page[3]}"
                            and (item.get("year"), item.get("issue")) == page.groups()[1:]):
                        terms["publication_page", url, "work", item["status"]].add(item["key"])
                if item["dataset"] in ("relations_firth", "relations_englund") and (
                        note := re.fullmatch(r"CDLN (\d{4})[/:]0*([1-9]\d*)", item.get("designation", ""))):
                    if item["key"] == f"cdln:{note[1]}:{note[2]}":
                        url = f"https://cdli.earth/articles/cdln/{note[1]}-{note[2]}"
                        terms["publication_page", url, "work", "asserted"].add(item["key"])
                        # The issuing articles' headings and citation_issn
                        # agree. The number identifies the journal only.
                        if item.get("year") == note[1] and (item["key"], item["dataset"]) in {
                                ("cdln:2010:4", "relations_englund"), ("cdln:2015:10", "relations_firth")}:
                            terms["issn", "1546-6566", "journal", "asserted"].add(item["key"])
                        if item["key"] == "cdln:2010:4" and item["dataset"] == "relations_englund":
                            terms["publication_page", "https://cdli.earth/articles/cdln/423",
                                  "work", "asserted"].add(item["key"])
            if (item["key"] in MCS_VOLUMES and item["status"] in ACCEPTED
                    and item.get("journal") == "Manchester Cuneiform Studies"
                    and item.get("volume") == MCS_VOLUMES[item["key"]]):
                # The eight index records span multiple articles by Fish.
                # Keep the source credit, without making him the volume author.
                display["entry_type"] = "serial_volume"
                volume = f'{item["journal"]} {item["volume"]}'
                terms["designation", volume, "work", "asserted"].add(item["key"])
            for term in label_values(item, headings):
                terms[term].add(item["key"])
                field, value, scope, status = term
                if scope == "work" and status in ACCEPTED:
                    display.setdefault(field, value)
                elif (field == "designation" and item["scope"] == "work"
                      and status in ACCEPTED and not fallback):
                    fallback = dict(designation=value, designation_scope=scope)
            if item["scope"] != "work" or item["status"] not in ACCEPTED:
                continue
            if item["key"] in headings and item["dataset"] == "bdtns_works":
                display.setdefault("title", headings[item["key"]])
            for field, value in display_fields(item):
                if field in ("authors", "editors") and item["key"] in disputed_credit:
                    continue
                if (field == "entry_type" and value.lower() == "unpublished"
                        and item["dataset"] == "cdli_bibliography" and not self.is_unpublished(key)):
                    # In this index the same bibliographic type covers
                    # theses and unpublished manuscripts.
                    continue
                if field not in LABELS:
                    display.setdefault(field, value)
        prefer_corroborated_locator(display, sources, links)
        reviewed = reviewed_extent(display, sources, links)
        if reviewed:
            terms["designation", display["designation"], "work", "asserted"].add(reviewed)
            if reviewed == "bdtns:B007251":
                terms["author_year", "Reid 2016", "work", "asserted"].add(reviewed)
        for credit in sources:
            if (credit["dataset"] != "bdtns_works" or credit["status"] not in ACCEPTED or
                    credit["scope"] != "work" or not credit.get("citation")):
                continue
            degree = dissertation(credit["key"], credit["citation"])
            if not degree:
                continue
            credit["degree"] = dict(degree, status="asserted")
            for k, v in degree.items():
                if k == "school" and display.get("institution"):
                    if display["institution"] + '"' == v:
                        display["institution"] = v
                else:
                    display.setdefault(k, v)
            if "title" in degree:
                terms["title", degree["title"], "work", "asserted"].add(credit["key"])
                if ("Thèse de doctorat" in display["title"] or
                        display["title"] == degree["title"].replace("Lagaš", "Lagas")):
                    display["title"] = degree["title"]
            break
        if "bdtns:B007252" in keys and disputed_credit:
            # The University of Tübingen names the author explicitly.
            # K10plus supplies the inverted form. Neither source identifies
            # the different given name in the CDLI description.
            names = {s.get("ref"): s.get("names") for s in sources if s["scope"] == "work"
                     and s["status"] in ACCEPTED and s["key"] == "bdtns:B007252"}
            institution = "publication_page:https://ub01.uni-tuebingen.de/xmlui/handle/10900/72587?show=full"
            if names.get(institution) == ["Ulrich Lehmann"] and names.get("k10plus:869355287") == ["Lehmann, Ulrich"]:
                display["authors"] = names["k10plus:869355287"]
        unpublished = self.is_unpublished(key)
        # A chapter can give the editors of its host in CDLI while
        # BDTNS identifies the chapter author in its opening byline.
        contribution = display.get("entry_type") in ("incollection", "inproceedings", "inbook")
        need_credit = "authors" not in display and ("editors" not in display or contribution)
        if need_credit or unpublished:
            accepted = [s for s in sources if s["scope"] == "work" and s["status"] in ACCEPTED]
            # Use a single opening credit. A second catalogue may describe
            # another edition or list the contributors in a different order.
            credit = next((s for s in accepted if s["dataset"] in ("bdtns_works", "louvre", "paris_louvre")
                           and s.get("citation")), None)
            if credit:
                parsed = parse_citation(credit, accepted, unpublished)
                if not need_credit:
                    parsed = {k: v for k, v in parsed.items() if k in ("title", "manuscript_date")}
                if "title" in parsed:
                    scope = label_scope("title", parsed["title"], "work", credit["key"])
                    if "title" in display or scope != "work":
                        del parsed["title"]
                    else:
                        terms["title", parsed["title"], "work", "asserted"].add(credit["key"])
                if parsed:
                    credit["parsed"] = dict(parsed, status="asserted")
                    for field, value in parsed.items():
                        display.setdefault(field, value)
        credited_names(display, sources)
        reviewed_credits(display, sources, terms)
        reviewed_dates(display, sources, terms)
        reviewed_headings(display, sources, terms)
        if not any(field in display for field in LABELS):
            display.update(fallback)
        # Retain qualifications on the terms. A duplicate asserted and
        # confirmed spelling from the same key needs just one index entry.
        labels, identifiers = [], []
        for (field, value, scope, status), origins in sorted(terms.items()):
            if status == "asserted":
                origins = origins - terms.get((field, value, scope, "confirmed"), set())
                if not origins:
                    continue
            item = dict(value=value, scope=scope, status=status, keys=sorted(origins))
            if field in LABELS or field == "author_year":
                labels.append(dict(item, field=field))
            else:
                identifiers.append(dict(item, scheme=field))
        return compact(dict(display, key=key, keys=keys, identifiers=identifiers, labels=labels,
                            links=links, sources=sources,
                            publication_status="unpublished" if unpublished else None))
