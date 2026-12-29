"""Read-only, provenance-preserving navigation of Girsu evidence and works."""
from __future__ import annotations

from collections import defaultdict
from functools import cached_property
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import unquote

from .access import page_link
from .common import literal, normalize
from .identifiers import alias_matches, alias_terms, compatible_label, identifier_query, volume_terms
from .locators import (BARE, CHAPTER_QUERY, COLUMN, ENES_QUERY, ENES_REGISTER, HLC_PARTS, HLC_REGISTER, ITEM_SERIES,
                       PAGE_LIST, PAGE_NOTES, SECTION_TEXT, STAR_ITEM, STUDY_QUERY, TYPED, chapter_match, column_match,
                       item_qualifiers, locator, printed_match, reference_term, scan_match, section_match, study_match)
from .reconcile import CITATION_CONTEXT, publication_identifier, weaker
from .work_catalogue import HOST, MCS_VOLUMES, SERIAL

ACCEPTED = ("confirmed", "asserted")

WORK_ROUTES = {
    r"cdli\.earth/publications/([1-9]\d*)": "cdli:",
    r"bdtns\.cesga\.es/resultado_bibliografia_img\.php\?id_bdts=(B\d{6})": "bdtns:",
    r"www\.ebl\.lmu\.de/bibliography/references/([^/?#]+)": "ebl:",
}

# Some publishers put the DOI inside a longer landing-page address.
# Do not strip arbitrary hosts, reader fragments or subresource paths.
PUBLISHER_ROUTES = (
    r"https?://www\.degruyterbrill\.com/document/doi/(10\.(?:1515|1524)/[\w.-]+)/html(?:\?lang=de)?",
    r"https?://(?:www\.)?jstor\.org/stable/(10\.2307/[\w.-]+)",
    r"https?://www\.inlibra\.com/(10\.5771/\d+)",
)

# A citation can end with a complete table row, museum mark or quoted
# edition. In such cases try the literal coordinate as a single unit.
COORDINATE = re.compile(r"\s+(?=(?:(?:pp?|pls?|cols?|no|fig)\.|table\b|[§¶])\s*(?:\d|[ivxlcdm]+\b|[a-z]\b))", re.I)


def work_query(value):
    """Keep punctuation in DOIs and recognize complete publication routes."""
    value = value.strip()
    if route := re.fullmatch(r"https?://(.+)", value):
        for pattern, prefix in WORK_ROUTES.items():
            if m := re.fullmatch(pattern, route[1]):
                return prefix + unquote(m[1]), "key"
        # Follow the scoped registry identifier. A catalogue address alone
        # may refer to a serial, the host volume or a multivolume set.
        for field, pattern in (
                ("k10plus", r"opac\.k10plus\.de/DB=2\.299/PPNSET\?PPN=([0-9]{8,9}[0-9X])"),
                ("bnf", r"catalogue\.bnf\.fr/ark:/12148/(cb[0-9]{8}[0-9a-z])"),
                ("openalex", r"openalex\.org/(W[0-9]{8,10})")):
            if m := re.fullmatch(pattern, route[1]):
                return m[1], field
    if doi := re.fullmatch(r"(?:https?://(?:dx\.)?doi\.org/|doi:\s*)?(10\.\d{4,9}/\S+)", value, re.I):
        return unquote(doi[1]) if value.startswith(("http://", "https://")) else doi[1], "doi"
    if identifier := publication_identifier(value):
        return identifier[1], identifier[0]
    if match := re.fullmatch(r"JSTOR[: ]\s*(\d+)", value, re.I):
        return match[1], "jstor"
    if match := re.fullmatch(r"(?:hdl|handle)[: ]\s*(\d+(?:\.\d+)*/\S+)", value, re.I):
        return match[1], "handle"
    if match := re.fullmatch(r"(ISBN(?:-1[03])?|ISSN)\s*:?\s*([\d Xx-]+)", value, re.I):
        return match[2], match[1][:4].lower()
    return value, None


def values(count):
    return ",".join("?" for _ in range(count))


def reference_filter(term, spelling=None):
    """Skip impossible coordinates in long volumes before loading the evidence."""
    if spelling:
        return " AND c.reference=? COLLATE NOCASE", [spelling]
    if term and term.isascii() and term.isdecimal():
        return " AND (instr(c.reference,?) OR c.reference GLOB '*[^ -~]*')", [term]
    if term and (leaf := re.match(r"^(?:pp?|pl)\.\s*0*([1-9][0-9]*)", term)):
        # A scan can supply a page independently of the cited text
        # number. Retain these and Unicode spellings for the full parser.
        return (" AND (instr(c.reference,?) OR c.reference GLOB '*[^ -~]*'"
                " OR c.type IN ('scan_locator','work_locator'))"), [leaf[1]]
    return "", []


def item_match(hit):
    """A shared source or a range cannot select an individual entry."""
    if hit["field"] in ("composite_witness", "composite_association") or (
            hit["field"] == "etcsri" and hit.get("source") == "ebl" and hit["scope"] == "composite"):
        # A fragment can cite an entire composite. Even a single local
        # exemplar cannot stand for a composite outside the corpus.
        return False
    if hit["field"] == "resource_url":
        # A digital leaf can mention further objects outside the local corpus.
        return (not hit["shared"] and not page_link(hit["value"]) and hit["scope"] not in CITATION_CONTEXT
                and hit["scope"] not in ("composite", "historical", "seal_carrier"))
    if hit["field"] == "printed_inventory" and hit["scope"] in ("seal_carrier", "inventory_range"):
        return False
    if hit["field"] in ("source_url", "citation_page") or (
            hit["field"] in ("concept_doi", "doi") and hit["scope"] in ("versions", "host")):
        return False
    return not (hit["field"] in ("publication", "publication_locator", "cited_as")
                and hit["scope"] in CITATION_CONTEXT)


def numbered_series(label):
    """Only these works have a checked convention for unmarked text numbers."""
    return bool(ITEM_SERIES.fullmatch(label) or
                any(ITEM_SERIES.fullmatch(v) for v in volume_terms(normalize(label), whole_work=True)))


# Most searches do not need to load the original (sometimes large) evidence
# record. Consult the method of identification for unmarked numbers only.
LOCATOR_DATA = """CASE WHEN c.type='work_locator' THEN c.derived
    WHEN c.reference GLOB '[0-9]*'
    AND e.source IN ('history','oracc','factgrid','relations_ast_bdtns','bdtns','bdtns_remarks')
    THEN coalesce(c.derived, json_extract(e.data,'$.publications[' || c.position || ']')) END"""


def reference_matches(value, term, designation=None, *, key=None, number=False, scan=None, source=None,
                      role=None, data=None):
    """A named page or plate also retrieves its explicitly qualified entries."""
    if scan and key in ("cdli:8213", "cdli:13235") and ("(" in term or term == "appendix"):
        info = json.loads(scan) if isinstance(scan, str) else scan
        # Pinches's paired numbers can disambiguate an old mark. Keep
        # shared headings such as Amherst 80 on both numbered subdivisions.
        if label := info.get("printed_secondary_label"):
            if key == "cdli:8213" and info["printed_item"] == "Appendix":
                # This entry is unnumbered. The small 136 under its title
                # is a secondary mark and never a text no. 136.
                if term == "appendix":
                    return True
                if m := re.fullmatch(r"(appendix|p\. *\d+) *\(([^()]+)\)", term):
                    return (m[1] == "appendix" or reference_term(m[1]) == reference_term(value)) and (
                        m[2] == literal(label))
            pair = re.fullmatch(r"(?:no\. *)?0*(\d+[a-z]?) *\(([^()]+)\)", term)
            if pair and pair[1] in (info["printed_item"], reference_term(value)):
                return pair[2] == literal(label)
    if scan and key == "cdli:1649743" and re.fullmatch("[ivxl]+", term):
        info = json.loads(scan) if isinstance(scan, str) else scan
        return info.get("printed_label", "").lower() == term
    if scan and ("p." in term or "pl." in term):
        info = json.loads(scan) if isinstance(scan, str) else scan
        if scan_match(info, value, term):
            return True
    ref = reference_term(value)
    if isinstance(data, str):
        data = json.loads(data)
    data = data or {}
    if ref == term:
        if number and BARE.fullmatch((value or "").strip()):
            # A literal number can still find the source reading. A typed
            # number requires an item, a numbered article or a register entry.
            where = locator(value, designation, key=key, source=source, role=role, data=data)
            if where:
                return "item" in where or "article" in where
            return bool(scan or source == "cdli" and role in (None, "cataloguing"))
        return bool(term)
    # BDTNS sometimes qualifies only the final citation. Keep the two
    # readings together for display, but only index the unqualified part.
    if source == "bdtns" and re.fullmatch(r"p\. \d+ n\. \d+; \d+ n\. \d+ \(last ref\.=\?\)", ref):
        ref = ref.partition(";")[0]
    if source in ("jagersma", "sallaberger") and study_match(ref, term, source, key):
        return True
    if "?" in ref:
        return False
    if source in ("edition_oip104", "europe_notizia", "europe_notizia_citations") and section_match(ref, term, source, key):
        return True
    if key in ("bdtns:B007499", "bdtns:B005859", "cdli:110576") and chapter_match(ref, term, source, key):
        return True
    if source == "yale_seals" and key == "cdli:1645589" and (entry := ENES_REGISTER.fullmatch(ref)):
        if requested := ENES_QUERY.fullmatch(term):
            return requested[2] == entry[1] and requested[1] in (None, entry[2])
        return term == "p. " + entry[2]
    if key == "bdtns:B006946" and SECTION_TEXT.fullmatch(term):
        # Greco gives the section, the text number and then the prior
        # edition. Neither the section alone nor its commentary suffices.
        pair = re.sub(r"[.,]? text ", ", text ", term.replace("§ ", "§"))
        if source == "europe_greco" and role == "edition":
            return ref.startswith(pair + ", ")
        if source == "bdtns" and role == "study":
            return ref == "2 " + pair.replace(", text ", " text ")
    if source in ("american_haverford", "reviewed") and (key == "cdli:17304" or key in HLC_PARTS):
        # A parent-work query needs the part too. The derived locator
        # retains the original register line and already selects the part.
        child = key in HLC_PARTS
        line = data.get("locator_source", "") if child else ref
        if entry := HLC_REGISTER.fullmatch(line):
            if term == entry[4]:
                return True
            if "pl." in term:
                prefix = "" if child else entry[1] + ", "
                return any(printed_match(f"{prefix}pl. {plate}, no. {entry[4]}", term, source, key)
                           for plate in entry[5].split(", "))
    if not scan and (term.startswith(("p. ", "pp. ", "pl. ")) or BARE.fullmatch(term) or term.endswith("*")):
        where = locator(value, designation, key=key, source=source, role=role, data=data) or {}
        if pages := where.get("pages"):
            return (term == "pp. " + ", ".join(pages) or
                    any(term == reference_term("p. " + page) for page in pages))
        if "page" in where and term == reference_term("p. " + where["page"]):
            return True
        if "item" in where and term == reference_term(where["item"]):
            return True
        if (star := STAR_ITEM.fullmatch(term)) and where.get("item", "").lstrip("0") == star[1]:
            return True
        if key in HLC_PARTS and "plate" in where and "item" in where:
            # A parenthesised plate in HLC is explicitly tied to this
            # entry. The separate HLC work key already limits the part.
            plate = reference_term("pl. " + where["plate"])
            if "+" in where["item"]:
                return term == plate or term in where["item"].split("+")
            return term == plate or printed_match(f"{plate}, no. {where['item']}", term, source, key)
    if key == "cdli:17906" and source == "istanbul_itt" and role == "historical_catalogue":
        # The two fascicles of volume II restart at page one. The
        # designation supplies the fascicle for the page and its item.
        if part := re.fullmatch(r"ITT (II/[12])", designation or ""):
            if printed_match(f"{part[1].lower()}, {ref}", term, source, key):
                return True
    if source != "relations_expenses" and (key in MCS_VOLUMES or source == "mcs") and term.startswith("p. "):
        if key == "cdli:20146" and ref == "79+106":
            return term in ("p. 79", "p. 106")
        if page := re.match(r",?\s*(?:p\.\s*)?0*(\d{1,3})(?:[ ,.]|$)", ref):
            return term == "p. " + page[1]
    if source == "edition_suter" and ref.startswith("p. "):
        if term in ref.split(", ")[1:]:
            return True
    if term.isdecimal():
        # A text number remains a locator when followed by its plate.
        # A join can be cited with both numbers under the same siglum.
        # Do not interpret '+' in a page reference or expand a range.
        if m := re.fullmatch(r"no\. (\d+), pp?\. \d+(?:[–-]\d+)?", ref):
            return m[1].lstrip("0") == term
        if m := re.fullmatch(r"(?:hlc )?(\d+) \(pl\. \d+\)", ref):
            return m[1].lstrip("0") == term and (designation or "").startswith("HLC")
        if m := re.fullmatch(r"(\d+) *[&+=] *(\d+)", ref):
            if term not in {x.lstrip("0") for x in m.groups()}:
                return False
            # The TCTI titles specify their L ranges. A join can include
            # inventory numbers outside them, e.g. TCTI II 4284 with
            # L. 7211, separately catalogued in ITT IV.
            if "+" in ref:
                n = int(term)
                if key in ("cdli:1648545", "bdtns:B000976") and not 617 <= n <= 1038:
                    return False
                if key in ("cdli:39298", "bdtns:B000814") and not (
                        2544 <= n <= 2819 or 3158 <= n <= 4342 or 4708 <= n <= 4713):
                    return False
            # A history field can abbreviate a cross-volume equivalence.
            # E.g. MVN 3 no. 282 = MVN 13 no. 787 on P113842.
            if "=" in ref and role in ("history", "publication_history"):
                return False
            name = (designation or "").removesuffix(value).rstrip(" ,")
            return numbered_series(name)
    return not term.isdecimal() and printed_match(ref, term, source, key)


def split_reference(value, resolve_work=None):
    """Split explicit locators, work keys and author–year citations.

    Never split arbitrary digit sequences in a shelfmark, URL or title.
    """
    value = item_qualifiers(value.strip())
    # ZA 53, 90 Nr. 26 means no. 26 on p. 90. The item marker is
    # essential. Do not reinterpret a bare number as a journal page.
    if m := re.fullmatch(r"(.+?)(?:,\s*|\s+)([1-9]\d*),?\s+no\.\s*(\d+[a-z]?\*?)", value, re.I):
        work = normalize(m[1])
        if (HOST.fullmatch(work) or work == "aoat 25" or
                (SERIAL.fullmatch(work) and re.search(r"\s\d+$", work))):
            return m[1], f"p. {m[2]} no. {m[3]}"
    if m := re.fullmatch(r"(Amherst),?\s+(Appendix|(?:Appendix|p\.\s*\d+)\s*\(\d+\))", value, re.I):
        return m.groups()
    if m := re.fullmatch(r"((?:Amherst|Berens)),?\s+((?:no\.\s*)?\d+[a-z]?\s*\([^()]+\))", value, re.I):
        return m.groups()
    # Keep every clause, including a parenthesised quotation of another
    # edition. Only a complete match may consume the entire compound.
    if m := re.fullmatch(r"(OIP 104),?\s+(?:Text,?\s+)?((?:§\s*\d|pp?\.\s*\d).*)", value, re.I):
        return m.groups()
    # Here I or II qualifies a page or table. In titles such as NSGU I, the numeral
    # belongs to the work and must stay with its heading.
    if m := re.fullmatch(r"((?:Der )?Kultische Kalender(?: der Ur[ -]III-Zeit)?|Kalender|"
                         r"Sallaberger1993KultischeKalender),?\s+(II?,?\s+(?:pp?\.|table)\s*\d.*)", value, re.I):
        return m.groups()
    # The ITT key spans separately paginated fascicles. Retain the
    # fascicle in the coordinate even when a short alias is also indexed.
    if m := re.fullmatch(rf"ITT\s+(II|III|2|3)/([12]),?\s+({TYPED})", value, re.I):
        volume = {"2":"II", "3":"III"}.get(m[1], m[1].upper())
        return "ITT " + volume, f"{volume}/{m[2]}, {m[3]}"
    # Buchanan distinguishes, for example, 617, 617x and 617xx.
    # Keep double suffixes and lettered subdivisions local to ENES.
    if m := re.fullmatch(r"((?:Buchanan,? )?ENES),?\s+((?:p\.\s*\d+,?\s+)?(?:no\.\s*)?\d+(?:xx| [ab]))",
                         value, re.I):
        return m.groups()
    # A note number is part of the article heading. Otherwise the colon
    # in NABU 2011:50 p. 52 looks like the end of an author–year label.
    if m := re.fullmatch(rf"((?:N\.?A\.?B\.?U\.?|CDL[BJN]) \d{{4}}[:/]\s*\d+)\s*,?\s+({TYPED})", value, re.I):
        return m.groups()
    short = re.fullmatch(
            r"((?:bdtns:)?B\d{6}|cdli:\d+|[^\W\d_][^\d/:]*\s(?:18|19|20)\d{2}[a-z]?)"
            r"\s*[,:\s]\s*([^:]*\d[^:]*)", value, re.I)
    # A compound label such as "Molina 2023, ch. IX" can identify a
    # single work even when its author and date identify several.
    typed = (rf"(?:§\s*\d+(?:\.\d+)+,?\s+)?{TYPED}(?:,?\s+text\s+[1-9]\d*)?"
             rf"|{PAGE_LIST.pattern}|{PAGE_NOTES.pattern}|{SECTION_TEXT.pattern}|{COLUMN.pattern}|{CHAPTER_QUERY}"
             rf"|{STUDY_QUERY}|(?:no|nr|n°|nº)\.?\s*\d+[a-z]?")
    if m := re.fullmatch(rf"(.+?)\s*,?\s+({typed})", value, re.I):
        if short and m[1] != short[1] and resolve_work:
            try:
                resolve_work(m[1])
            except ValueError:
                return short.groups()
        return m[1], m[2]
    if short:
        return short.groups()
    if m := re.fullmatch(r"(.+?)\s*,?\s+(\d+[a-z]?)", value, re.I):
        if numbered_series(m[1]):
            return m.groups()


def unpack(row):
    result = dict(row)
    if "data" in result:
        result["data"] = json.loads(result["data"])
    return result


class Catalogue:
    """Open an enrichment database. A missing database is never created here."""
    def __init__(self, path="girsu-enrichment.sqlite3"):
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        self.db = sqlite3.connect(uri, uri=True)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA query_only=ON")
        self.version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if self.version != 2:
            self.db.close()
            raise ValueError("Expected catalogue version 2. Rebuild the database from matching evidence.")
        # Older v2 indexes predate exact resource lookup.
        self.has_routes = self.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='resource_route'").fetchone() is not None

    def __enter__(self):
        return self

    def close(self):
        self.db.close()

    def __exit__(self, *exc):
        self.close()

    def __len__(self):
        return self.db.execute("SELECT count(*) FROM tablet").fetchone()[0]

    @cached_property
    def works(self):
        from .work_catalogue import WorkCatalogue
        return WorkCatalogue(self.db)

    @cached_property
    def entries(self):
        from .entry import Entries
        return Entries(self)

    def entry(self, source_id):
        """One structured Girsu catalogue entry, keyed by its permanent P number."""
        return self.entries.one(source_id)

    def resolve(self, value):
        """Find a single accepted record. Never resolve a tie or a candidate by rank."""
        pid = value.strip().upper()
        if self.db.execute("SELECT 1 FROM tablet WHERE source_id=?", (pid,)).fetchone():
            return pid
        results = [r for r in self.find(value, include_candidates=False)
                   if any(item_match(m) for m in r["matches"])]
        if len(results) != 1:
            raise ValueError(f"{value!r} has {len(results)} accepted matches. Use find to see all readings.")
        hits = [m for m in results[0]["matches"] if item_match(m)]
        if all(m["field"] in ("accession_no", "museum_no", "historical_inventory") for m in hits):
            # A second use can lie outside this corpus. Preserve a correct
            # accession in find(), without resolving an ambiguous bare label.
            for note in self.review(results[0]["source_id"], "reused_number"):
                if normalize(value) == normalize(note["data"]["value"]):
                    raise ValueError(f"{value!r} is ambiguous. {note['data']['detail']} Use find for the readings.")
        if all(m["field"] in ("publication","publication_locator","cited_as") for m in hits):
            labels = self.find_work(value)
            headings = {"journal", "fascicle", "series", "surname", "host", "description"}
            if labels and all(m["scope"] in headings for m in labels):
                raise ValueError(f"{value!r} is a publication heading. Supply the individual reference.")
        if (re.fullmatch(r"\d+[a-z]?", value.strip(), re.I)
                and all(m["source"] == "american_hss4" and m["field"] == "museum_no" for m in hits)):
            raise ValueError(f"{value!r} is a register number. Use find to review its collection.")
        return results[0]["source_id"]

    def _rows(self, sql, args=()):
        return [unpack(r) for r in self.db.execute(sql, args)]

    def tablet(self, source_id):
        """One Girsu source. 'museum_no' here is the CDLI literal, even if disputed."""
        row = self.db.execute("SELECT * FROM tablet WHERE source_id=?", (source_id,)).fetchone()
        if row is None:
            raise KeyError(source_id)
        return dict(row)

    def identifiers(self, source_id):
        """Effective status, original observation and issuing source for each ID."""
        rows = self._rows("""
            SELECT i.*, e.source, json_extract(e.data,'$.identifiers[' || i.position || ']') AS data
            FROM evidence e JOIN identifier i ON i.evidence_id=e.id
            WHERE e.source_id=? ORDER BY i.scheme, i.value, e.id, i.position""", (source_id,))
        for r in rows:
            if r["url"] and not r["data"].get("url"):
                r["url_basis"] = "scheme_route"
        return rows

    def resources(self, source_id, kind=None):
        """Preserve each provider, face, rights and credit, including repeated URLs."""
        return self._rows("""
            SELECT e.source, r.scope, r.evidence_id, r.position, r.status, r.kind, r.access, r.url,
                json_extract(e.data,'$.resources[' || r.position || ']') AS data
            FROM evidence e JOIN resource r ON r.evidence_id=e.id
            WHERE e.source_id=? AND (? IS NULL OR r.kind=?)
            ORDER BY r.kind, r.evidence_id, r.position""", (source_id, kind, kind))

    def related(self, target):
        """Both directions. Editions of a seal belong to its own record.

        For a CDLI seal symbol report the exact observations marked with that
        symbol. Reciprocal assertions are not two physical impressions.
        A historical observation can occur in current evidence. The view gives
        its own scope and the enclosing evidence's source_scope separately.
        """
        from .relationships import historical

        target = target.strip()
        if re.fullmatch(r"[Ss][0-9]{6,}(?:[a-zA-Z]|\.[0-9]+)?|[Qq][0-9]{6}", target):
            symbol = target[0].upper() + target[1:]
            rows = self._rows("""
                SELECT CASE WHEN kind IN ('impressed_on','has_witness','composite_id')
                       THEN 'out' ELSE 'in' END AS direction,*
                FROM relationship WHERE trim(json_extract(data,'$.symbol'))=? OR target=?
                ORDER BY direction,source_id,target,evidence_id,position""", (symbol, symbol))
        else:
            rows = self._rows("""
                SELECT 'out' AS direction,* FROM relationship WHERE source_id=?
                UNION ALL
                SELECT 'in' AS direction,* FROM relationship
                WHERE (target=? OR target IN (SELECT target FROM resolved_target WHERE source_id=?))
                     AND source_id<>?
                ORDER BY direction,kind,source_id,target,evidence_id,position""",
                (target, target, target, target))
        seals = {}
        for r in rows:
            if "source_scope" not in r:  # Older version 2 relationship views.
                r["source_scope"] = r["scope"]
                if historical(r["data"]):
                    r["scope"] = "historical"
            if not r["in_corpus"]:
                external = self.db.execute("SELECT data FROM outside WHERE target=?", (r["target"],)).fetchone()
                if external:
                    r["external_target"] = json.loads(external[0])
            if r["kind"] == "impression_of" and r["in_corpus"]:
                pid = r["target_p"]
                if pid not in seals:
                    seals[pid] = self._rows("""
                        SELECT e.source_id,e.source,r.kind,r.status,r.scope,r.url,r.evidence_id
                        FROM evidence e JOIN resource r ON e.id=r.evidence_id
                        WHERE e.source_id=? AND e.dataset='oracc' AND
                            r.kind IN ('annotated_edition','transliteration')
                        ORDER BY e.id,r.position""", (pid,))
                if seals[pid]:
                    r["target_editions"] = seals[pid]
        return rows

    def review(self, source_id=None, kind=None):
        """All source warnings and unresolved conflicts, never applied as edits."""
        clauses, params = [], []
        for field, value in (("source_id", source_id), ("kind", kind)):
            if value is not None:
                clauses.append(field + "=?")
                params.append(value)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        return self._rows("SELECT * FROM review" + where +
                          " ORDER BY source_id,kind,evidence_id", params)

    def find(self, value, *, field=None, include_candidates=True):
        """An exact normalized alias search. Return every matching P, with evidence."""
        requested = field
        typed = value.strip()
        value, field = identifier_query(value, field)
        terms = alias_terms(value)
        if not terms:
            return []
        fields = (field,)
        if requested is None:
            if field == "museum_no":
                # The institution qualifies a complete mark. Keep each
                # separate source field and the scope of printed references.
                collection = "bm_inventory" if value[0].lower() == "b" else "louvre_inventory"
                fields += (collection, "printed_inventory")
            elif field in ("cdli", "doi"):
                fields += ("cdli_former" if field == "cdli" else "concept_doi",)
        rows = self.db.execute(f"""
            SELECT e.source_id,e.id AS evidence_id,e.source,a.scope,a.field,a.value,a.status
            FROM alias a JOIN evidence e ON a.evidence_id=e.id
            WHERE a.term IN ({values(len(terms))}) AND (? IS NULL OR a.field IN ({values(len(fields))}))
            ORDER BY e.source_id,e.id,a.field,a.value,a.status,a.scope""", (*terms, field, *fields))
        matches = defaultdict(list)
        for row in rows:
            if (row["status"] in ACCEPTED or include_candidates) and alias_matches(
                    value, row["field"], row["value"]):
                data = dict(row)
                matches[data.pop("source_id")].append(data)
        if (field in (None, "cdli_composite", "composite_witness", "composite_association") and
                requested in (None, "composite_witness", "composite_association")
                and re.fullmatch(r"[Qq][0-9]{6}", value)):
            # Keep ORACC lists and ATF alignments separate from a direct
            # identifier. Include disputed Q assignments even if there is
            # no corresponding alias, e.g. the platter on P472746.
            for hit in self.db.execute("""
                    SELECT e.source_id,e.id AS evidence_id,e.source,r.kind,r.position,r.status,r.target AS value
                    FROM relation r JOIN evidence e ON e.id=r.evidence_id
                    WHERE r.target=? AND r.kind IN ('listed_exemplar','witness_of','atf_alignment',
                                                     'composite_id','composite_reference')
                    ORDER BY e.source_id,e.id,r.position""", (value.upper(),)):
                role = ("composite_association" if hit["kind"] in ("composite_id", "composite_reference")
                        else "composite_witness")
                if requested in (None, role) and (include_candidates or hit["status"] in ACCEPTED):
                    scope = "historical" if hit["kind"] == "composite_reference" else "composite"
                    data = dict(hit, field=role, scope=scope)
                    matches[data.pop("source_id")].append(data)
        if self.has_routes and requested in (None, "resource_url") and typed.startswith(("https://", "http://")):
            # Match the exact file or edition, including its query and case.
            # A shared asset is a route to the observations, not an identifier.
            paths = self.db.execute("""
                SELECT e.source_id,e.id AS evidence_id,e.source,r.scope,r.kind,r.access,
                       r.position,r.status,u.url AS value,u.role
                FROM resource_route u JOIN resource r USING (evidence_id,position)
                    JOIN evidence e ON e.id=r.evidence_id
                WHERE u.url=?
                ORDER BY e.source_id,e.id,r.position,u.role""", (typed,)).fetchall()
            shared = len({r["source_id"] for r in paths}) > 1
            for hit in paths:
                if include_candidates or hit["status"] in ACCEPTED:
                    data = dict(hit, field="resource_url", shared=shared)
                    matches[data.pop("source_id")].append(data)
        if (field in (None, "citation_page") and typed.startswith(("https://", "http://"))
                and page_link(typed)):
            # A PDF leaf may be a table, a bibliography or a secondary
            # report. It is an exact citation route, never an object key.
            pages = self.db.execute("""
                SELECT e.source_id,e.id AS evidence_id,e.source,c.id AS citation_id,
                       c.url AS value,c.reference,c.scope,c.type,c.status,c.work_key,c.key_status
                FROM citation c JOIN evidence e ON c.evidence_id=e.id
                WHERE c.url=? AND (instr(c.url,'#page=') OR instr(c.url,'/page/'))
                ORDER BY e.source_id,c.id""", (typed,))
            for hit in pages:
                status = weaker(hit["status"], hit["key_status"] or hit["status"])
                if include_candidates or status in ACCEPTED:
                    data = dict(hit, field="citation_page", status=status)
                    matches[data.pop("source_id")].append(data)
        if field is None:
            parts = split_reference(value, self.resolve_work)
            direct = {hit["evidence_id"] for group in matches.values() for hit in group
                      if hit["status"] in ACCEPTED and item_match(hit)}
            # A short alias may coexist with a different spelling of the
            # same citation on another P. Never let a literal match hide it.
            if parts:
                for pid, row in self._reference_hits(*parts, include_candidates):
                    if row["evidence_id"] not in direct:
                        matches[pid].append(row)
            # A printed heading can contain a year, issue or page span of
            # its own. Accept other splits only on a complete cited string,
            # never from separate occurrences of the page and the item.
            for boundary in COORDINATE.finditer(typed):
                label, ref = typed[:boundary.start()].rstrip(","), typed[boundary.end():]
                if parts == (label, ref):
                    continue
                for pid, row in self._reference_hits(label, ref, include_candidates, exact=True):
                    if row["evidence_id"] not in direct and row not in matches[pid]:
                        matches[pid].append(row)
        # A work may occur under dozens of labels. A literal heading
        # on just one P must not make it the unique answer for that work.
        # cdli:110334 is also a publication key, distinct from P110334.
        # A qualified P number or a publication URL selects just one namespace.
        publication_key = re.fullmatch(r"cdli:\d+", typed, re.I)
        if requested is None and (publication_key or field in (None, "doi") and (
                not matches or value.isdecimal() or any(
                    m["field"] in ("publication", "publication_locator", "doi", "work_locator", "source_url")
                    for group in matches.values() for m in group))):
            for pid, row in self._reference_hits(typed.lower() if publication_key else value, None, include_candidates):
                matches[pid].append(row)
        return [{"source_id": key, "matches": hits} for key, hits in sorted(matches.items())]

    def _reference_hits(self, label, reference, include_candidates, *, exact=False):
        """An explicit coordinate can match several articles under a shared heading."""
        proposed = set()
        try:
            keys = [self.resolve_work(label)]
        except ValueError:
            # Only search individual citations, never the bibliographic
            # extent of the work. Preserve every matching work key.
            if not reference or not re.match(
                    r"(?:[§¶]\s*(?:\d|[IVXL]+\.|$)|(?:[IVXL]+,?\s+)?(?:(?:pp?|pl|cols?)\.|table\.?)\s*\d)",
                    reference, re.I):
                return
            accepted = set()
            for row in self.find_work(label):
                shared = row["scope"] == "host" or (
                    row["scope"] == "journal" and re.fullmatch(r".+\s\d+(?:[-–/]\d+)*", label))
                if ((shared and row["field"] in ("designation", "abbreviation")) or
                        (row["scope"] == "work" and row["field"] == "author_year")):
                    if row["status"] in ACCEPTED:
                        accepted.add(self.works.canonical(row["key"]))
                    elif include_candidates and row["status"] == "candidate":
                        proposed.add(self.works.canonical(row["key"]))
            proposed -= accepted
            keys = sorted(accepted | proposed)
        term = reference_term(reference) if reference is not None else None
        numbered = bool(term and BARE.fullmatch(term) and (
            numbered_series(label) or re.match(r"(?:no|nr|n°|nº)", reference, re.I)))
        for key in keys:
            for pid, row in self._work_hits(key, term, numbered, include_candidates,
                                            spelling=reference if exact else None):
                if key in proposed:
                    row.update(status=weaker(row["status"], "candidate"), label_status="candidate")
                yield pid, row

    def _match(self, value, term, designation, *, key, source, **options):
        if term.startswith("col") and COLUMN.fullmatch(term):
            work = self.works.record(self.works.canonical(key))
            if work.get("pages_basis") and column_match(reference_term(value), term, source, work.get("columns")):
                return True
        return reference_matches(value, term, designation, key=key, source=source, **options)

    def _work_hits(self, key, term, numbered, include_candidates, *, spelling=None):
        gate, args = reference_filter(term, spelling)
        for r in self.db.execute(f"""
            SELECT e.source_id,e.source,c.evidence_id,c.status,c.key_status,c.scope,c.reference,
                   c.id,c.work_key,c.designation,c.type,c.derived,
                   {LOCATOR_DATA if term else "NULL"} AS locator_data
            FROM citation c JOIN evidence e ON c.evidence_id=e.id
              JOIN work_family f ON f.key=c.work_key
            WHERE f.canonical_key=? AND c.context_only=0 {gate}
            ORDER BY e.source_id,c.id""", [self.works.canonical(key), *args]):
            status = weaker(r["status"], r["key_status"])
            if not include_candidates and status not in ACCEPTED:
                continue
            scan = r["derived"] if r["type"] == "scan_locator" else None
            if term is not None and not self._match(r["reference"], term, r["designation"],
                    key=r["work_key"], number=numbered, scan=scan,
                    source=r["source"], role=r["type"], data=r["locator_data"]):
                continue
            printed = {k:v for k,v in json.loads(scan).items() if k in (
                "part","printed_page","printed_plate","printed_label","printed_item",
                "printed_secondary_label","section")} if scan and term else {}
            yield r["source_id"], dict(field="work" if term is None else "work_locator",
                value=key if term is None else r["reference"], reference=r["reference"],
                designation=r["designation"], work_key=r["work_key"], citation_id=r["id"],
                source=r["source"], scope=r["scope"], evidence_id=r["evidence_id"], status=status, **printed)

    def find_work(self, label):
        """Find publication keys, allowing several works with the same label."""
        label, field = work_query(label)
        serial = re.sub(r"[-\s]", "", label).upper()
        number = {8:"issn", 10:"isbn", 13:"isbn"}.get(len(serial))
        if field not in (None, number) or not re.fullmatch(r"\d+[\dX]", serial):
            number = None
        terms = volume_terms(normalize(label), whole_work=True)
        rows = self._rows(f"""SELECT * FROM work_label WHERE term IN ({values(len(terms))})
            ORDER BY key,scope,field,value,status""", terms)
        if number:
            # A printed ISBN can use different hyphenation or no hyphens at all.
            rows = [r for r in rows if r["field"] != number]
            rows.extend(r for r in self._rows("""SELECT * FROM work_label WHERE field=?
                ORDER BY key,scope,field,value,status""", (number,))
                if re.sub(r"[-\s]", "", r["value"]).upper() == serial)
        hits = [r for r in rows if (not field or r["field"] == field)
                and compatible_label(label, r["value"])
                and (r["field"] not in ("doi", "publication_page", "isbn", "issn", "jstor", "handle",
                                         "k10plus", "bnf", "openalex") or
                     r["field"] == number or literal(r["value"]) == literal(label))]
        if not hits and field is None and label.startswith(("https://", "http://")):
            # Prefer an exact, separately described page. Otherwise follow
            # only an indexed DOI, preserving its scope (including host).
            for pattern in PUBLISHER_ROUTES:
                if match := re.fullmatch(pattern, label):
                    return self.find_work(match[1])
        return hits

    def resolve_work(self, label):
        """Accept only a unique work. A serial, container or competing work needs review."""
        if self.db.execute("SELECT 1 FROM work WHERE key=?", (label,)).fetchone():
            return label
        keys = {self.works.canonical(row["key"]) for row in self.find_work(label)
                if row["scope"] == "work" and row["status"] in ACCEPTED}
        if len(keys) != 1:
            raise ValueError(f"{label!r} has {len(keys)} accepted works. Use works to inspect the labels.")
        return keys.pop()

    def _family(self, key, include_parts):
        if not self.db.execute("SELECT 1 FROM work WHERE key=?", (key,)).fetchone():
            raise KeyError(key)
        found, queue = {key}, [key]
        while queue:
            node = queue.pop()
            for a,b,relation,status in self.db.execute("""
                SELECT key,target,relation,status FROM work_link
                WHERE key=? OR target=?""", (node, node)):
                if status not in ACCEPTED:
                    continue
                follow = include_parts and ((relation == "part_of" and node == b)
                                        or (relation == "has_part" and node == a))
                if relation != "same_work" and not relation.startswith("same_work_") and not follow:
                    continue
                other = b if node == a else a
                if other not in found:
                    found.add(other)
                    queue.append(other)
        return sorted(found)

    def work_tablets(self, key, *, include_parts=False, include_candidates=False, include_context=False,
                     reference=None):
        """Return P numbers without loading potentially thousands of full citations."""
        keys = self._family(key, include_parts)
        gate = "" if include_candidates else (
            "AND c.key_status IN ('confirmed','asserted') AND c.status IN ('confirmed','asserted')")
        if not include_context:
            gate += " AND c.context_only=0"
        columns = "e.source_id" if reference is None else (
            "e.source_id,e.source,c.reference,c.designation,c.work_key,c.type,"
            f"CASE WHEN c.type='scan_locator' THEN c.derived END,{LOCATOR_DATA}")
        term = reference_term(reference)
        condition, args = reference_filter(term)
        rows = self.db.execute(f"""SELECT DISTINCT {columns}
            FROM citation c JOIN evidence e ON c.evidence_id=e.id
            WHERE c.work_key IN ({values(len(keys))}) {gate} {condition}
            ORDER BY e.source_id""", keys + args)
        if reference is None:
            return [row[0] for row in rows]
        numbered = re.match(r"(?:no|nr|n°|nº)", str(reference).strip(), re.I)
        return sorted({pid for pid, source, ref, name, key, role, scan, data in rows
                       if self._match(ref, term, name, key=key, number=numbered, scan=scan,
                                      source=source, role=role, data=data)})

    def work(self, key, *, include_parts=False, include_candidates=False, metadata_only=False,
             include_context=False, reference=None):
        """Return publication authorities and exact per-tablet references.

        Only positive same-work links are followed by default. Inclusion of
        component works follows the edited volume towards its parts only.
        Set include_context for citations assigning a tablet to a group,
        inventory range or collection without discussing it individually.
        """
        keys = self._family(key, include_parts)
        slots = values(len(keys))
        records = self._rows(f"""SELECT * FROM work_record WHERE key IN ({slots})
            ORDER BY key,dataset,source,rowid""", keys)
        links = self._rows(f"""SELECT * FROM work_link WHERE key IN ({slots}) OR target IN ({slots})
            ORDER BY key,target,relation""", keys * 2)
        result = {"key": key, "keys": keys, "records": records, "links": links}
        if metadata_only:
            return result
        gate = "" if include_candidates else (
            "AND key_status IN ('confirmed','asserted') AND status IN ('confirmed','asserted')")
        if not include_context:
            gate += " AND context_only=0"
        result["references"] = self._rows(f"""
            SELECT * FROM publication WHERE work_key IN ({slots}) {gate}
            ORDER BY source_id,work_key,id""", keys)
        if reference is not None:
            term = reference_term(reference)
            numbered = re.match(r"(?:no|nr|n°|nº)", str(reference).strip(), re.I)
            result["references"] = [r for r in result["references"]
                                    if self._match(r["reference"], term, r["designation"],
                                        key=r["work_key"], number=numbered, source=r["source"],
                                        role=r["type"], data=r["data"],
                                        scan=r["data"] if r["type"] == "scan_locator" else None)]
        result["tablets"] = sorted({r["source_id"] for r in result["references"]})
        return result

    def get(self, source_id, *, works=False):
        """Return a dossier with the supplied evidence unchanged and reviews alongside."""
        record = self.tablet(source_id)
        record["collections"] = self._rows("""
            SELECT c.* FROM holding h JOIN collection c USING(snapshot,collection_id)
            WHERE h.source_id=? ORDER BY c.collection_id""", (source_id,))
        record["evidence"] = self._rows("""
            SELECT id,dataset,source,status,scope,data FROM evidence
            WHERE source_id=? ORDER BY id""", (source_id,))
        record["aliases"] = self._rows("""
            SELECT a.*,e.source FROM evidence e JOIN alias a ON e.id=a.evidence_id
            WHERE e.source_id=? ORDER BY e.id,a.field,a.value,a.status,a.scope""", (source_id,))
        record["identifiers"] = self.identifiers(source_id)
        record["resources"] = self.resources(source_id)
        record["publications"] = self._rows("""
            SELECT * FROM publication WHERE source_id=? ORDER BY id""", (source_id,))
        record["relations"] = self.related(source_id)
        record["issues"] = self.review(source_id)
        if works:
            described = set()
            record["works"] = []
            for citation in record["publications"]:
                key = citation["work_key"]
                if key and key not in described and citation["key_status"] in ACCEPTED:
                    data = self.work(key, metadata_only=True)
                    described.update(data["keys"])
                    record["works"].append(data)
        return record

    def with_source(self, graph, source_id, *, structured=False, **options):
        """Join to girsu.Graph.source() without modifying either returned object."""
        canonical = graph.source(source_id)
        if canonical["source_id"] != source_id:
            raise ValueError(f"Unexpected canonical source for {source_id}")
        data = self.entry(source_id) if structured else self.get(source_id, **options)
        return {"source": canonical, "enrichment": data}
