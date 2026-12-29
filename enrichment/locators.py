"""Printed locations within one work. Never expand a range into its members."""
from __future__ import annotations

import re

from .acquire.bdtns_locators import NUMBERED
from .acquire.europe_leiden import ARTICLES as OMRO, ENTRIES as LEIDEN, reference as leiden_reference
from .acquire.relations_ast_works import NUMBERED as NUMBERED_ARTICLES
from .common import compact, literal
from .references import HLC
from .work_catalogue import MCS_VOLUMES


# A letter, a subdivision or "bis" belongs to the number. Pages have
# markers even where a book uses unmarked numbers for the individual texts.
PART = r"(?:(?:(?:vol|part)\.?\s+)?((?:[ivxl]+|\d+)(?:/\d+)?)[, ]+\s*)?"
SPAN = r"(?:pp?|pls?)\.\s*\d+\s*[-–]\s*\d+"
FOLLOWING = r"p\.\s*\d+\s+ff?\."
COLUMN = re.compile(r"cols?\.\s*(\d+)(?:\s*[-–]\s*(\d+))?")
LEAF = r"(?!p\d{6}\b)pl?\.?\s*(?:\d+[a-z]?|[ivxlcdm]+)(?: (?:bis|ter|quater))?"
TABLE = r"table\.?\s+(?:\d+[a-z]?|[ivxlcdm]+|[a-z])(?:\.[a-z0-9]+)*"
PRINT = rf"(?:{SPAN}|{FOLLOWING}|{LEAF}|{TABLE})"
QUALIFIER = (r"(?:no\.\s*\d+[a-z]?\*|(?:(?:with )?(?:n\.|note)|no\.|item|fig\.|(?:comment on )?"
             r"(?:ll?\.|lines?))\s*\d+[a-z]?(?:\s*[-–]\s*\d+[a-z]?)?)")
TYPED = rf"{PRINT}(?:,?\s+(?:{QUALIFIER}|{TABLE}|\((?:ll?\.|lines?)\s*\d+[-–]\d+\)))*"
PAGE_LIST = re.compile(r"pp\.\s+0*[1-9]\d*(?:,\s+0*[1-9]\d*)+")
PAGE_NOTES = re.compile(r"p\.\s*(\d+),?\s+(?:and\s+)?(?:(?:n\.|note)\s*(\d+)"
                        r"|(?:nn\.|notes)\s*(\d+)\s*[-–]\s*(\d+))")
SECTION_TEXT = re.compile(r"§\s*\d+(?:\.\d+)+[.,]?\s+text\s+[1-9]\d*")
SECTION_PAGE = re.compile(r"(§\s*\d+(?:\.\d+)+),?\s+(pp?\.\s*.+)")
CHAPTER = r"(?:¶\s*\d+|§\s*\d+(?:\.\d+)*)"
CHAPTER_QUERY = rf"(?:{CHAPTER}(?:,?\s+(?:{TYPED}|no\.\s*\d+))?|(?:{SPAN}|p\.\s*\d+),?\s+{CHAPTER})"
# A full stop can delimit clauses but not truncate Table 3.1.
END = r"(?![, ]*(?:[-–—/?*]|f{1,2}\.|bis\b|ter\b|quater\b))(?=$|[, ;(]|\.(?: |$))"
HEAD = re.compile(rf"^{PART}({PRINT}){END}")
DETAIL = re.compile(rf"(?:[, ]+|\. )({QUALIFIER}|{TABLE}|{LEAF}){END}")
REQUEST = re.compile(rf"{PART}{TYPED}")
ITEM = re.compile(r"(?:(?:no|nr|n°|nº)\.?\s*)?(0*[1-9]\d*[a-z]?)")
STAR_ITEM = re.compile(r"(?:(?:no|nr|n°|nº)\.?\s*)?0*([1-9]\d*[a-z]?\*)")
PAGE = re.compile(PART + r"(pl?|table)\.?\s*(\d+[a-z]?|[ivxlcdm]+|[a-z])"
                  r"((?:\.[a-z0-9]+)*)( (?:bis|ter|quater))?")
RANGE = re.compile(PART + r"(pp?|pls?)\.\s*(\d+)\s*[-–]\s*(\d+)")
LINE = re.compile(r" *\(((?:ll?\.|lines?)\s*\d+[a-z]?(?:\s*[-–]\s*\d+[a-z]?)?)\)")

# The earlier catalogues frequently omit 'p.'. A work match by page
# requires a different reading from a match by article or text number.
PAGE_BASES = {
    "same P, serial, volume and page within one CDLI article",
    "reviewed volume and page range",
    "reviewed volume and page range, CDLI attribution",
    "same P and reviewed volume and page range",
    "same P, reviewed work and explicit CDLI collation page",
}
TEXT_NUMBERS = {
    key: re.compile(pattern)
    for label, (pattern, bdtns, cdli) in NUMBERED_ARTICLES.items()
    if label in ("LAOS 1", "OMRO 56")
    for key in (f"cdli:{cdli}", f"bdtns:B{bdtns:06}")
}
HLC_PARTS = set(HLC.values())
HLC_REGISTER = re.compile(r"part ([123]), (p\. (\d+), no\. (\d+)), register cites pl\. (\d+(?:, \d+)*)")
BARE = re.compile(r"0*[1-9]\d*[a-z]?", re.I)
ITEM_PLATE_HLC = re.compile(r"(?:HLC )?(\d+(?:\+\d+)?|(?:2 )?Gould) \(pl\. (\d+)\)(?: \(A \d+\))?", re.I)
ITEM_SERIES = re.compile(
    rf"(?:{NUMBERED.pattern}|HLC(?: [123])?|NSGU II|NYPL|MTBM|Nisaba 0?(?:3[-/]2|33/[12])|"
    r"CBTLCU|Princeton [12]|Ontario 2|SANTAG 7|Hermitage 3|BPOA 0?[1267]|CM 26|(?:Waetzoldt, )?UNT|"
    r"Parrot,? Glyptique|(?:Buchanan, )?ENES|UCP 0?9[-/]0?2[- ][12]|LEM|Fs Tamburello 1547-1557|"
    r"TSDU|(?:Limet, )?TSU|DCS|DoCu(?: (?:EPHE|Strasbourg))?|Borrelli diss\.|"
    r"AuOr\.? Suppl\. 11|ITT [23]/[12]|Kennelmen|Yale Messenger|AGGT)", re.I)
PRINTED_ITEM = re.compile(r"(?:(?:pp?|pls?)\.\s*)?(?:[IVXLCDM]+|\d+)(?:[-–]\d+)?,?\s+no\.\s*(\d+[a-z]?)")

# In Römer's catalogues the final unmarked number is the printed item.
# The 1988 addenda identify a page only, even when citing the same tablets.
LEIDEN_ITEMS = {(f"cdli:{OMRO[e.volume].publication_id}", leiden_reference(e, e.volume)): e
                for e in LEIDEN}


def leiden_item(source, key, reference):
    if source in ("cdli", "europe_omro"):
        return LEIDEN_ITEMS.get((key, reference))


# Compact CDLI and earlier catalogue references with explicit BDTNS
# counterparts. Lambert's second installment numbers the entries 1–80.
COMPACT_ITEMS = {
    "cdli:1649494": {138: range(1, 5), 139: range(5, 23), 140: range(23, 36),
                     141: range(36, 55), 142: range(55, 64), 143: range(64, 73), 144: range(73, 81)},
    "cdli:19757": {177: (41,), 178: (45,), 179: (46, 47), 180: (50,)},
    "cdli:19761": {47: (57,)},
    "bdtns:B000203": {47: (57,)},  # The historical Mercer citation uses the other work key.
}


def compact_location(source, key, text):
    if source not in ("cdli", "cdli_previous", "history") or key not in COMPACT_ITEMS:
        return
    if pair := re.fullmatch(r"([1-9]\d{1,2}) (0{0,2}[1-9]\d?)", text or ""):
        page, n = map(int, pair.groups())
        if key == "cdli:1649494":
            if (page, n) == (136, 3):  # P133517, BDTNS 015372 explicitly marks a footnote.
                return {"page": pair[1], "note": pair[2]}
            if (page, n) == (139, 11):  # P114611, BDTNS 020322 instead cites no. 10.
                return {"page": pair[1]}
        if n in COMPACT_ITEMS[key].get(page, ()):
            return {"page": pair[1], "item": pair[2]}


def printed_location(position):
    value = "p. " + position["page"]
    if "item" in position:
        return value + " no. " + position["item"]
    if "note" in position:
        return value + " n. " + position["note"]
    return value


ENES_REGISTER = re.compile(r"(\d+(?:xx?| [AB])?), p\. (\d+)", re.I)
ENES_QUERY = re.compile(r"(?:(?:p\.\s*0*(\d+),?\s+)?no\.\s*)?0*(\d+(?:xx?| [ab])?)")


# eBL's 'pages' field also contains item and plate numbers. These
# readings are confined to reviewed works, roles and printed locations.
# Unknown numerals remain retrievable by their literal reference.
EBL_DISCUSSIONS = {
    "ebl:TSDU": ((3, 4, 5, 6, 130),
                 "eBL separates numbered editions from these discussions. Four correction references give 130, the final page."),
    "ebl:Pinches1915Berens": ((152, 153), "Pinches, Additional Notes, pp. 152–153. The editions use separate item numbers."),
    "ebl:MVN_9": ((19,), "eBL gives the same discussion location for nine copies numbered 160 to 183."),
    "ebl:Altavilla2005Neo-Sumerian": (range(44, 74), "The British Museum explicitly labels the matching seal discussions by page."),
    "ebl:waetzoldt1976hallo": (range(329, 333), "Article pp. 329–332 and matching CDLI collation pages."),
    "ebl:waetzoldt1976pohl": (range(319, 324), "Article pp. 317–328 and matching collation pages."),
    "ebl:Zimmern1918Brüssel": ((50,), "eBL cites a common discussion in the article on pp. 48–72."),
    "ebl:Sollberger1980Cuneiform": ((43,), "eBL cites the opening page of the article on pp. 43–59."),
    "ebl:Cagni1983Miscellanea": ((104, 108), "The collations have explicit page citations in the same work."),
}


def ebl_page_basis(key, role, text):
    if role == "discussion" and key in EBL_DISCUSSIONS and re.fullmatch(r"[1-9]\d{0,3}", text):
        pages, basis = EBL_DISCUSSIONS[key]
        if int(text) in pages:
            return basis


def locator(reference, label, *, key=None, source=None, role=None, data=None):
    """Read an entire reference. Retain the source's padding and letter suffix."""
    if not reference:
        return
    text = reference.strip()
    if key == "cdli:1645589" and source == "yale_seals" and (entry := ENES_REGISTER.fullmatch(text)):
        return {"item": entry[1], "page": entry[2]}
    if source in ("ebl", "ebl_search") and ebl_page_basis(key, role, text):
        return {"page": text}
    if entry := leiden_item(source, key, text):
        pages = "page_range" if "-" in entry.pages else "page"
        return {"item": str(entry.number), pages: entry.pages}
    if position := compact_location(source, key, text):
        return position
    # A singular 'p.' followed by a comma and number can introduce
    # a numbered text. Only a *complete* plural list supplies pages.
    pages = text.removeprefix("§6 ") if source == "relations_expenses" and key == "bdtns:B005859" else text
    if PAGE_LIST.fullmatch(pages):
        return {"pages": re.findall(r"\d+", pages)}
    if match := re.fullmatch(r"p\.\s*(0*[1-9]\d*)(?:,?\s+no\.\s*(\d+[a-z]?\*?))?", text):
        return compact(dict(page=match[1], item=match[2]))
    if match := re.fullmatch(r"pl\.\s*([IVXLCDM]+|\d+)(?:,?\s+no\.\s*(\d+[a-z]?))?", text):
        return compact(dict(plate=match[1], item=match[2]))
    if match := re.fullmatch(r"no\.\s*(\d+[a-z]?)", text):
        return {"item": match[1]}
    if match := PRINTED_ITEM.fullmatch(text):
        # A leading number can be a page, article or section.
        return {"item": match[1]}
    if key in HLC_PARTS or not key and (label or "").startswith("HLC"):
        if match := ITEM_PLATE_HLC.fullmatch(text):
            return {"item": match[1].removeprefix("2 "), "plate": match[2]}
    if not BARE.fullmatch(text) or (key or "").startswith("ebl:"):
        return
    data = data or {}
    basis = data.get("key_basis")
    if basis == "author, journal and article number, year":
        return {"article": text}
    # These numbered texts fall within the span of their article too.
    # The AST list uses at least two digits, CDLI sometimes just one.
    if key in TEXT_NUMBERS and TEXT_NUMBERS[key].fullmatch(text.lstrip("0").zfill(2)):
        return {"item": text}
    if key == "bdtns-abbrev:messaggeri-diss":
        # Both the AST abbreviation and the earlier Notizia, MT citation
        # use the thesis text numbers. Retain the distinct unpublished key.
        return {"item": text}
    if key in ("cdli:34975", "bdtns:B000152"):
        return  # RA 19 also has unmarked numbers outside the page span.
    if source == "relations_expenses" and key in MCS_VOLUMES:
        # Notizia §6 p. 129 abbreviates Liv 63 to 63 (cf. p. 132).
        return
    if text.isdecimal() and (basis in PAGE_BASES or source == "mcs" or key in MCS_VOLUMES):
        return {"page": text}
    if basis and basis.startswith(("reviewed volume and item in CDLI ",
                                   "same P and reviewed volume and item in CDLI ")):
        return {"item": text}
    if role == "published_collation":
        return  # A collation can use the page of a numbered edition.
    for heading in (label, data.get("abbreviation"), data.get("series")):
        if not isinstance(heading, str):
            continue
        name = " ".join(heading.split())
        if not ITEM_SERIES.fullmatch(name) and name.endswith(" " + text):
            name = name.removesuffix(text).rstrip(" ,")
        if ITEM_SERIES.fullmatch(name):
            return {"item": text}


def item_qualifiers(value):
    """Keep French and German item labels distinct from note numbers."""
    return re.sub(r"(?<!\S)(?:nr\.?|n[°º]\.?)\s*(?=\d)", "no. ", value, flags=re.I)


def reference_term(value):
    """Normalise an individual coordinate, keeping its printed type and volume."""
    term = literal(item_qualifiers(str(value or "")))
    if re.fullmatch(r"p\d{6}", term):
        return term  # CDLI record cited in its own right.
    if m := ITEM.fullmatch(term):
        return m[1].lstrip("0")
    if m := COLUMN.fullmatch(term):
        return "cols. " + m[1] + "–" + m[2] if m[2] else "col. " + m[1]
    if m := PAGE.fullmatch(term):
        part = (m[1] + ", ") if m[1] else ""
        return part + m[2] + (" " if m[2] == "table" else ". ") + (
            m[3].lstrip("0") or "0") + m[4] + (m[5] or "")
    if m := RANGE.fullmatch(term):
        prefix = "pls." if m[2].startswith("pl") else "pp."
        return (m[1] + ", " if m[1] else "") + f"{prefix} {m[3]}–{m[4]}"
    return term


def column_match(value, term, source, extent):
    """Some indexes use p. for a printed column. Require a checked article extent."""
    if not (span := re.fullmatch(r"(\d+)[–-](\d+)", extent or "")):
        return False
    requested = COLUMN.fullmatch(term)
    if not requested or not (int(span[1]) <= int(requested[1])
                             <= int(requested[2] or requested[1]) <= int(span[2])):
        return False
    if source == "glyptic":
        value = re.sub(r"^lb \d+, ", "", value)
    if source in ("bdtns", "oracc", "glyptic", "europe_weidner"):
        given = re.fullmatch(r"(?:pp?|cols?)\.\s*(\d+)(?:\s*[-–]\s*(\d+))?(?:, p\. \d+| lb \d+)?", value)
        return bool(given and given.groups() == requested.groups())
    return False


def subreference(text):
    """Compare explicit qualifiers only, e.g. 'with n. 2' and 'n. 2'."""
    text = re.sub(r"\s*[-–]\s*", "–", text)
    text = re.sub(r"^(?:with )?(?:n\.|note)\s*", "n. ", text)
    text = re.sub(r"^no\.\s*0*(?=[1-9])", "no. ", text)
    return re.sub(r"^(?:comment on )?(?:ll?\.|lines?)\s*", "line ", text)


def outside_examples(text):
    """Remove nested quotations including references to other books and PDF leaves."""
    text = LINE.sub(r", \1", text)
    if "(" not in text:
        return text
    depth, out = 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        elif not depth:
            out.append(ch)
    return "".join(out)


REGISTER = {"american_hss4", "american_nies", "american_notizia", "relations_nisaba22",
            "relations_expenses", "relations_culbertson", "aula_orientalis_bm",
            "europe_notizia_citations", "relations_cusas16"}
SECTION = re.compile(r"^(?:§[\d.]+|register|concordance|catalogue|synopsis|"
                     r"translations and summaries|hand copy|errata) ")
ITEM_PLATE = {"bdtns:B000143", "bdtns:B000071", "bdtns:B000050", "bdtns:B000068",
              "cdli:18567", "cdli:17906", "cdli:234", "cdli:1775173", "cdli:18242", "cdli:62024"}


def clauses(passage, source, key):
    """Start only at a recognised location or the register's own heading."""
    if source == "civil":
        passage = re.sub(r"^ii\.\d+, ", "", passage)
    if source == "edition_nsgu":
        passage = passage.removeprefix("addenda ")
        passage = re.sub(r"(^|, )(?:(?:index )?[abc] )(?=pp?\. )", r"\1", passage)
    if source == "louvre" and key == "citation:ada8ea26b62162381d68f768":
        passage = passage.removeprefix("ft 2, ")
    if source == "american_eames" and key == "cdli:1653846":
        # P 6 is an entry designation, parallel to J 8 and KK 24.
        passage = re.sub(r"^[a-z]{1,3} \d+, (?=pp?\. )", "", passage)
    if source == "europe_leipzig":
        passage = re.sub(r"^(?:katalog|no\. \d+, sil \d+), ", "", passage)
    if source == "yale_seals" or key == "cdli:1512708":
        passage = re.sub(r"^\d+(?:[a-z]|xx)?, (?=p\.)", "", passage)
    if key in ITEM_PLATE:
        passage = re.sub(r"^\d+[a-z]?(?:\+[ab])?,? (?=pl\.)", "", passage)
    if source in REGISTER:
        yield passage
        for part in passage.split(", "):
            yield SECTION.sub("", part)
        return
    # Keep a volume marker with its page. Stop before references to
    # another edition, as in "p. 30, n. 72, CT 10, pl. 24".
    passage = re.sub(r"(^|, |; )((?:(?:part|vol)\.? )?(?:[ivxl]+|\d+)(?:/\d+)?), "
                     r"(?=pp?\.|pl\.|table )", r"\1\2 ", passage)
    for part in re.split(r"\s*; ", passage):
        if source == "bdtns":
            part = re.sub(r"^app\. \d+, ", "", part)
        part = re.sub(r"^no\. \d+, (?=pp?\.|pl\.)", "", part)
        if source == "europe_judge" and part.startswith("pp. ") and ", table " in part:
            yield part.rpartition(", ")[2]
        for clause in re.split(r" and | & |, (?=(?:pp?\.|pl\.|[ivxl]+ p\.))", part):
            yield clause
            if source in ("paris_janneau", "edition_nsgu"):
                continue  # Lists of independent references to the same edition.
            if not (head := HEAD.match(clause)):
                break
            end = head.end()
            while extra := DETAIL.match(clause, end):
                end = extra.end()
            if clause[end:].strip():
                break


def coordinates(text):
    """Yield the head and its consecutive qualifications, e.g. p. 75, no. 13."""
    if not (head := HEAD.match(text)):
        return
    part = head[1] + ", " if head[1] else ""
    first = part + reference_term(head[2])
    yield first
    pos, secondary = head.end(), ""
    while extra := DETAIL.match(text, pos):
        detail = extra[1]
        if detail.startswith(("table", "pl.")):
            sub = reference_term(detail)
            secondary = part + sub
        else:
            sub = subreference(detail)
            if secondary:
                secondary += ", " + sub
        if secondary:
            yield secondary
        first += ", " + sub
        yield first
        pos = extra.end()


LEAF_ITEM = re.compile(rf"{PART}({LEAF}),?\s+no\.\s*(0*[1-9]\d*[a-z]?)")


def scan_match(info, item, term):
    """A plate or printed page and its text number must occur on the same scan."""
    # A scan can instead have a reference such as "p. 7 n. 2 (RTC 399)".
    # Only the single numbered forms identify an item in this edition.
    if "no." in term:
        pair = LEAF_ITEM.fullmatch(term)
        if not pair or not BARE.fullmatch(item or "") or reference_term(item) != reference_term(pair[3]):
            return False
        term = (pair[1] + ", " if pair[1] else "") + reference_term(pair[2])
    for field, tag in (("printed_page", "p."), ("printed_plate", "pl.")):
        if not (label := info.get(field)):
            continue
        leaf = reference_term(f"{tag} {label}")
        if term == leaf or info.get("part") and term == f"{info['part']}, {leaf}".lower():
            return True
    return False


def section_locations(value, source, key):
    """Individual printed locations within the reviewed compound references."""
    if source == "edition_oip104" and key == "bdtns:B001115":
        # A bracketed citation names the edition under discussion.
        clauses = re.split(r", (?=§)", outside_examples(value).strip())
    elif source == "europe_notizia" and key == "cdli:53560":
        clauses = value.split(" and ")
    elif source == "europe_notizia_citations" and key == "cdli:53560":
        # These are the article's own notes on the adjacent page.
        for part in re.split(r" and |, (?=pp?\.)", value):
            part = part.replace(", incl. n. ", ", n. ")
            if notes := re.fullmatch(r"(p\. \d+), nn\. (\d+(?:, \d+)+)", part):
                for n in notes[2].split(", "):
                    yield None, f"{notes[1]}, n. {n}", None
            elif re.fullmatch(r"pp?\. \d+(?:[–-]\d+)?(?:, (?:table|n\.) \d+)?", part):
                yield None, part, None
        return
    else:
        return
    for clause in clauses:
        match = SECTION_PAGE.fullmatch(clause)
        section, text = match.groups() if match else (None, clause)
        if PAGE_LIST.fullmatch(text):
            for page in re.findall(r"\d+", text):
                yield section, "p. " + page, None
        elif coord := re.fullmatch(r"(pp?\. \d+(?:[–-]\d+)?)(?:,? (?:text|no\.) (\d+))?", text):
            yield section, reference_term(coord[1]), coord[2]
        elif source == "europe_notizia" and text == "p. 285, table 1":
            yield section, text, None


def section_match(value, term, source, key):
    """Qualifiers stay with their own section. Preserve complete page spans."""
    match = SECTION_PAGE.fullmatch(term)
    section, query = match.groups() if match else (None, term)
    for name, leaf, item in section_locations(value, source, key):
        if section and section.replace(" ", "") != name:
            continue
        if item and query == item:
            return True
        if item:
            leaf += ", no. " + item
        if printed_match(leaf, query.replace(" text ", " no. "), None):
            return True
    return False


def chapter_match(value, term, source, key):
    """Keep the registers, editions and paragraphs of two indexed books distinct."""
    term = re.sub(r"([§¶])\s*", r"\1", term)
    if source == "relations_molina" and key == "bdtns:B007499":
        entry = re.fullmatch(r"(pp?\. \d+(?:–\d+)?), ([§¶][\d.]+)", value)
        if not entry:
            return False
        page, chapter = entry.groups()
        if term == chapter:
            return True
        for marker, leaf in ((chapter, page), (page, chapter)):
            if re.fullmatch(re.escape(marker) + r",?\s+" + re.escape(leaf), term.replace("-", "–")):
                return True
    elif source == "relations_expenses" and key == "bdtns:B005859" and value.startswith("§6 "):
        if term == "§6":
            return True
        if query := re.fullmatch(r"§6,? (p\. \d+)", term):
            page = query[1]
            head = value[3:]
            return page == head or bool(PAGE_LIST.fullmatch(head) and page[3:] in head[4:].split(", "))
    elif source == "relations_nisaba22" and key == "bdtns:B005859":
        if entry := re.fullmatch(r"§8\.3 (pp?\. \d+(?:–\d+)?), no\. (\d+)", value):
            page, number = entry.groups()
            if term in ("§8.3", "§8.3 no. " + number):
                return True
            query = re.sub(r"^§8\.3,? ", "", term)
            return printed_match(f"{page}, no. {number}", query, None)
        if value.startswith("§8.4 "):
            return term == "§8.4" or (term.startswith("§8.4 ") and
                                     printed_match(value[5:], term[5:], None))
        # BM 23446 also has the label 76 on the catalogue page alone.
        # It is absent from both the concordance and the edition.
        if entry := re.fullmatch(r"§8\.1 (p\. \d+), bm \d+, numbered (\d+)", value):
            return register_match(term, "8.1", *entry.groups())
    elif source == "american_notizia" and key == "cdli:110576":
        entry = re.fullmatch(r"§8 no\. (\d+), catalogue (p\. \d+), concordance (p\. \d+)", value)
        if entry:
            return (register_match(term, "8.1", entry[2], entry[1]) or
                    register_match(term, "8.2", entry[3], entry[1]))
    return False


def register_match(term, section, page, number):
    for label in ("§8", "§" + section):
        if term in (label, f"{label} no. {number}"):
            return True
        if term.startswith(label + " ") or term.startswith(label + ", "):
            term = term[len(label):].lstrip(", ")
            break
    return printed_match(f"{page}, no. {number}", term, None)


def printed_match(value, term, source, key=None):
    """An item, footnote or line must belong to the same explicitly cited page."""
    if "n" in term and (query := PAGE_NOTES.fullmatch(term)) and (notes := PAGE_NOTES.fullmatch(value)):
        if query[1] != notes[1]:
            return False
        if query.groups() == notes.groups():
            return True
        # Two consecutive notes are both explicitly named. A longer
        # span, a different page or an incomplete phrase cannot supply
        # the same evidence for an individual note.
        return bool(query[2] and notes[3] and query[2] in notes.groups()[2:]
                    and int(notes[4]) == int(notes[3]) + 1)
    if item := leiden_item(source, key, value):
        value = f"p. {item.pages}, no. {item.number}"
        # Treat both "p. 9-12 8" and "pp. 9–12, no. 8" as the entire
        # range and its item, never as a list of individual leaves.
        term = re.sub(r"^(pp?\.\s*\d+(?:\s*[-–]\s*\d+)?),?\s+(\d+)$", r"\1, no. \2", term)
    if position := compact_location(source, key, value):
        value = printed_location(position)
    if source == "civil":
        # The collection identifies both the chapter and the page. A
        # parenthesised original text is not another page of the collection.
        for raw in value.split(" · "):
            if chapter := re.match(r"^(ii\.\d+), (p\. \d+)\b", raw):
                if term in (chapter[0], raw[chapter.start(2):]):
                    return True
    query = LINE.sub(r", \1", term)
    if not REQUEST.fullmatch(query):
        return False
    wanted = list(coordinates(query))
    if not wanted:
        return False
    for raw in outside_examples(value).split(" · "):
        for clause in clauses(raw.strip(), source, key):
            if wanted[-1] in coordinates(clause):
                return True
    return False


_STUDY_PAGE = r"(?:i,?\s+)?(?:p\.\s*\d+|pp\.\s*\d+\s*[-–]\s*\d+)"
_STUDY_SECTION = r"§\s*(?:\d+|[iv]+)(?:\.\d+){1,3}"
_STUDY_EXAMPLE = r"(?:ex\.|example)\s*\d+[abc]?"
_STUDY_NOTE = r"(?:(?:n\.|note)\s*\d+|(?:nn\.|notes)\s*\d+\s*[-–]\s*\d+)"
# A terminal I can be part of a title (NSGU I). Do not split off an
# unqualified volume, page and note from an arbitrary work label.
STUDY_QUERY = (rf"(?:{_STUDY_PAGE},?\s+{_STUDY_SECTION}|{_STUDY_SECTION},?\s+{_STUDY_PAGE})"
               rf"(?:,?\s+(?:{_STUDY_EXAMPLE}|{_STUDY_NOTE}))?|p\.\s*\d+,?\s+{_STUDY_EXAMPLE}")


def study_match(value, term, source, key):
    """Keep the study's page, section and example or note together."""
    # The parenthesis names a different publication, sometimes with its own page.
    head = value.partition(" (")[0]
    if "?" in value:
        # II p. 95 gives TÉL 270. Only its proposed equivalence is uncertain.
        return (source == "sallaberger" and key == "bdtns:B001093"
                and value == "ii p. 95, table 57 (tél 270 (= itt 5 9486?))"
                and printed_match(head, term, source, key))
    if source == "jagersma" and key == "bdtns:B006242":
        match = re.fullmatch(r"(p\. \d+), (§\d+(?:\.\d+){1,2})(?:, (ex\. \d+[abc]?))?", head)
    elif source == "sallaberger" and key == "bdtns:B001093":
        if head.startswith("ii "):
            # Lettered notes belong to a particular table in volume II.
            entry = re.fullmatch(r"ii p\. (\d+), table (\d+[a-z]?), n\. ([a-z])", head)
            query = re.fullmatch(r"ii,? (?:p\. *(\d+),? )?(?:table *(\d+[a-z]?),? )?(?:n\.|note) *([a-z])", term)
            if not entry or not query or not (query[1] or query[2]):
                return False
            return query[1] in (None, entry[1]) and query[2] in (None, entry[2]) and query[3] == entry[3]
        # Keep each printed span intact, including when both section and note are supplied.
        match = re.fullmatch(r"(i (?:p\. \d+|pp\. \d+–\d+)), (§[iv]+(?:\.\d+){1,3})"
                             r"(?:, (n\. \d+|nn\. \d+–\d+))?", head)
    else:
        return False
    if not match or not re.fullmatch(rf"{STUDY_QUERY}|{_STUDY_PAGE},?\s+{_STUDY_NOTE}", term):
        return False
    page, section, detail = (s.replace(" ", "") if s else None for s in match.groups())
    query = re.sub(r"[, ]", "", term.replace("example", "ex.").replace("notes", "nn.")
                   .replace("note", "n.").replace("-", "–"))
    if detail:
        if query == page + detail:
            return True
        query = query.removesuffix(detail)
    # Only volume I has sections. Without a section, require the volume above.
    return any(query in (p + section, section + p) for p in (page, page.removeprefix("i")))
