"""A reading view of an entry. Use JSON for the individual witnesses."""
from __future__ import annotations

from collections import defaultdict
from html import unescape
import re
from urllib.parse import urlsplit

NAMES = {
    "edition_suter":"Suter 2008", "work_locator":"Work reference", "mcs":"Manchester Cuneiform Studies",
    "cdli":"CDLI", "cdli_media":"CDLI assets", "cdli_previous":"CDLI, earlier record",
    "cdli_seal":"CDLI seal", "cdli_composite":"CDLI composite", "cdli_inscription":"CDLI inscription",
    "girsu":"Girsu", "bdtns":"BDTNS", "bdtns_index":"BDTNS index", "bdtns_remarks":"BDTNS notes",
    "ebl":"eBL", "ebl_media":"eBL media", "ebl_search":"eBL search", "ebl_references":"eBL references",
    "oracc":"ORACC", "factgrid":"FactGrid", "isac_irn":"ISAC IRN",
    "bm":"British Museum", "bm_rdf":"British Museum RDF", "american_isac":"ISAC",
    "history":"CDLI archive", "relations_ast_bdtns":"AST, BDTNS", "relations_ast_cdli":"AST, CDLI",
    "ucla_ark":"UCLA ARK", "louvre":"Louvre", "yale_peabody":"Yale Peabody",
    "museum_no":"Inventory", "accession_no":"Accession", "excavation_no":"Excavation mark",
    "artifact_type":"Object type", "museum_record":"Museum catalogue", "model_3d":"3D model",
    "atf":"ATF", "image_service":"Image service", "dates_referenced":"Dates referenced",
    "metadata_history":"Catalogue history", "text_history":"Edition history", "doi":"DOI",
    "oracc_project":"ORACC project", "iiif":"IIIF",
    "reported_reference":"Reported reference", "study":"Study", "photo":"Photograph",
    "hand_copy":"Hand copy", "no_atf":"No registered ATF", "no_numbered_lines":"ATF without numbered lines",
    "publication_page":"Published page", "file":"File", "invalid":"Invalid link",
    "etcsri":"ETCSRI", "oracc_edition":"ORACC edition", "epsd2":"ePSD2",
    "isac":"ISAC", "isac_uuid":"ISAC UUID", "iiif_manifest":"IIIF manifest",
    "cdli_former":"Former CDLI", "louvre_atlas":"Louvre Atlas", "wikidata":"Wikidata",
    "british_review":"British Museum concordance", "american_oracc":"ORACC concordance",
    "yale_iiif":"Yale IIIF", "yale_lux":"Yale LUX", "nypl":"NYPL", "afo":"AfO Register",
    "afo_passages":"Published passage", "europe_reid":"Reid, CDLB 2024:4",
    "bm_components":"British Museum cases and joins", "bm_cdli_pointer":"Historical BM cross-reference",
    "inventory_review":"Inventory comparison", "reviewed":"Source comparison",
    "edition_pinches":"Pinches, PSBA 21", "rdf_reference":"RDF reference",
    "article_pdf":"Article PDF", "book_pdf":"Book PDF", "issue_pdf":"Issue PDF",
    "thesis_pdf":"Thesis PDF", "headbands":"Firth 2012, ATR 54",
    "ebl_supplement":"eBL concordance", "factgrid_aliases":"FactGrid aliases",
    "display_counts":"Displayed lines", "atf_metadata":"ATF metadata",
    "atf_comparison":"Girsu and later CDLI", "display_status":"Display status",
    "date_lines":"Girsu calendar lines", "month_formula":"Month name", "year_formula":"Year name",
    "catalogue_note":"Catalogue note",
    "oracc_comparison":"Girsu and ePSD2", "edition_coverage":"Extent of the edition",
    "textiles":"Garcia Ventura 2012", "paris_years":"Molina 2023",
    "text_changes":"CDLI edition comparison",
    "object_text_conflict":"Object and text attribution",
    "competing_objects":"Competing object identifications",
    "bdtns_edition_review":"BDTNS edition check",
    "bdtns_unconfirmed_lead":"Unconfirmed BDTNS link",
    "empty_catalogue_record":"Empty BDTNS record",
    "dummy_seal_group":"ETCSRI seal placeholder",
    "bm_link_inventory_conflict":"BM registration and inventory",
    "bm_link_not_located":"BM registration not located",
    "absent_public_inventory":"Absent from the public eBL inventory",
    "bm_accession_inventory_conflict":"BM inventory and registration",
    "unidentified_seal":"Unidentified seal", "reflectance_transformation":"RTI",
}
ACTIVE = ("confirmed", "asserted")
FACTGRID_CREDITS = {"Q389597":"Cuneiform Project", "Q393513":"CDLI", "Q1894741":"TokenWorks",
                    "Q893818":"Heidelberg Cuneiform Benchmark Dataset"}
ARCHIVE_COMPARISONS = {"same_numbered_lines":"same numbered lines as the CDLI base snapshot",
                       "changed_numbered_lines":"numbered lines differ from the CDLI base snapshot",
                       "no_numbered_lines_in_base":"no numbered lines in the CDLI base snapshot",
                       "no_numbered_lines":"no numbered lines in this archive"}
VISUAL = frozenset({"photo", "hand_copy", "drawing", "image", "model_3d", "rendering",
                    "reflectance_transformation", "media_gallery", "image_record", "thumbnail",
                    "model_preview", "viewer_360", "folio", "image_archive"})
TEXT = frozenset({"annotated_edition", "transliteration", "translation", "seal_transliteration",
                  "transliteration_excerpt", "translation_excerpt", "unnumbered_transliteration",
                  "transcript", "transcription", "edition_record", "text_comparison", "atf_metadata",
                  "typeset_cuneiform", "cuneiform_type", "reconstruction"})


def name(key):
    return NAMES.get(key, key.replace("_"," ").capitalize())


def literal(value):
    if isinstance(value, list):
        return ", ".join(map(literal, value))
    if isinstance(value, dict):
        return ", ".join(f"{name(k)} {literal(v)}" for k,v in value.items())
    return re.sub(r"([\\\[\]<>*])", r"\\\1", " ".join(str(value).split()))


def link(label, url):
    if url and url.startswith(("https://","http://")) and not re.search(r'[\s<>\\]', url):
        return f"[{label}](<{url}>)"
    return label


def notes(row):
    parts = []
    if row["status"] not in ACTIVE:
        parts.append(row["status"])
    if row.get("key_status", "asserted") not in ACTIVE:
        parts.append("work " + row["key_status"])
    if row.get("scope", "record") not in ("record", "object"):
        parts.append(row["scope"].replace("_", " "))
    if row.get("historical") and "historical" not in parts:
        parts.append("historical")
    if row.get("component"):
        parts.append(row["component"])
    return f" *({literal(parts)})*" if parts else ""


def structured_heading(work):
    """Format a complete article citation, otherwise list the supplied fields."""
    if (all(work.get(k) for k in ("authors", "title", "journal", "year", "volume"))
            and (work.get("pages") or work.get("columns"))):
        authors = work["authors"]
        names = " and ".join(map(literal, authors)) if isinstance(authors, list) else literal(authors)
        issue = literal(work["volume"])
        if work.get("issue"):
            issue += "/" + literal(work["issue"])
        extent = ("cols. " + literal(work["columns"]) if work.get("columns")
                  else literal(work["pages"]))
        return (f'{names}, “{literal(work["title"])}”, {literal(work["journal"])} '
                f'{issue} ({literal(work["year"])}) {extent}')
    fields = ("authors", "title", "journal", "volume", "issue", "year", "pages", "columns",
              "school", "institution", "address", "publisher")
    parts = [literal(work[field]) for field in fields if work.get(field)]
    if work.get("authors") and work.get("author_role"):
        parts[0] += " (" + literal(work["author_role"]) + ")"
    parts = list(dict.fromkeys(parts))
    for i, part in enumerate(parts[:-1]):
        if not part.endswith((".", "!", "?")):
            parts[i] += "."
    return " ".join(parts)


def authority(work):
    citation = unescape(work.get("citation", ""))
    credits = {c.get("kind"):c for c in work.get("credit_basis", ()) if c.get("status") in ACTIVE}
    if "order" in credits:
        # Some catalogue headings reverse the two authors. Keep the
        # extent, where supplied, but use the article's own byline.
        original = next((s for s in work.get("sources", ())
                         if s.get("source") == "cdli_article" and s["status"] in ACTIVE
                         and s.get("scope") == "work" and s.get("title") == work.get("title")
                         and s.get("year") == work.get("year") and s.get("issue") == work.get("issue")
                         and s.get("names") and s.get("container")), None)
        if original:
            extent = re.search(r", (?:pp\. \d+[–-]\d+|\d+ pp\.)$", citation)
            authors = " and ".join(original["names"])
            journal = " ".join(original["container"])
            citation = (f'{authors}, “{original["title"]}”, {journal} '
                        f'{original["year"]}/{original["issue"]}' + (extent[0] if extent else ""))
    roles = credits.get("roles") if work["key"] == "cdli:40641" else None
    variants = [issue for s in work.get("sources", ()) if s.get("scope") == "source_variant"
                for issue in s.get("issues", ()) if issue["kind"] == "different_article"]
    # A different article in the same issue, a missing co-author or a
    # transcribed imprint can make the catalogue citation misleading here.
    # Both the verbatim citation and its separate witnesses stay available.
    if (work.get("title_basis", {}).get("edition") == "print" or variants or roles
            or work.get("volume_basis", {}).get("edition") == "publisher"
            or (work["key"] in ("cdli:1775775", "cdli:1644419") and work.get("date_basis"))):
        citation = ""
    if work.get("title") and any(s.get("dataset") in ("edition_suter", "edition_nsgu")
                                 and s["status"] in ACTIVE and s.get("title") == work["title"]
                                 for s in work.get("sources", ())):
        # Prefer the article or title page to an abbreviated catalogue citation.
        citation = ""
    # Keep the original in the structured entry and make the address clickable.
    before, marker, after = citation.rpartition(", Disponible sur : ")
    cited_url = after.strip().strip("<>")
    text = literal(before if marker and cited_url.startswith(("http://", "https://")) else citation)
    if not text:
        text = structured_heading(work)
    if roles and roles.get("detail"):
        text += " · " + literal(roles["detail"])
    if not text and work.get("designation"):
        text = literal(work["designation"])
        if work.get("designation_scope"):
            text += " (" + literal(work["designation_scope"]) + ")"
    if basis := work.get("pages_basis"):
        text += " · " + literal(basis["detail"])
    elif citation and any(s["source"] == "bdtns" and s.get("citation") == citation
                        for s in work.get("sources", ())):
        ranges = {issue["source_pages"] for s in work["sources"] for issue in s.get("issues", ())
                  if issue["kind"] == "page_range_difference" and issue.get("source_pages")
                  and issue.get("bdtns_pages", "—") in citation.replace("–", "-")}
        if ranges:
            text += " (BDTNS) · other reported pagination " + literal(sorted(ranges))
    if date_note := work.get("date_basis", {}).get("detail"):
        text += " · " + literal(date_note)
    urls = {}
    for issue in variants:
        text += " · " + literal(issue["detail"])
        if issue.get("url"):
            urls["Journal index"] = issue["url"]
    for item in work.get("identifiers", ()):
        if item["status"] in ACTIVE and item["scope"] == "work" and item["scheme"] == "doi":
            urls.setdefault("DOI", "https://doi.org/" + item["value"])
        elif item["status"] in ACTIVE and item["scope"] in ("versions", "host") and item["scheme"] == "doi":
            label = "All versions" if item["scope"] == "versions" else "Host DOI"
            urls.setdefault(label, "https://doi.org/" + item["value"])
    # Bibliographies, host volumes and individual publications can all
    # supply metadata. Show what a link actually opens.
    pages = {s["url"]: s for s in work["sources"] if s.get("url") and s["status"] in ACTIVE
             and s["source"] == "publication_page" and s.get("url_scope")}
    for item in work["sources"]:
        if item["status"] not in ACTIVE:
            continue
        for ref in item.get("links", ()):
            if (not isinstance(ref, dict) or ref.get("status", "asserted") not in ACTIVE
                    or ref.get("kind") in ("library_catalogue", "authority") or not ref.get("url")
                    or ref["url"] in urls.values()):
                continue
            page = pages.get(ref["url"], {})
            extent = page.get("url_scope", ref.get("scope", "work"))
            qualified_scan = ref.get("kind") == "publication_scan" and extent not in (
                "historical", "unverified", "authority")
            if (extent not in ("work", "part", "host") and not qualified_scan
                    or item["scope"] != "work" and not page):
                continue
            label = name(ref.get("kind", "publication"))
            qualifiers = []
            if extent != "work" and (extent != "part" or not ref.get("part")):
                qualifiers.append(extent)
            if part := ref.get("part"):
                qualifiers.append(("part " if str(part).isdigit() else "") + str(part))
            if qualifiers:
                label += " (" + literal(", ".join(qualifiers)) + ")"
            if page.get("file_status"):
                label += " (" + literal(page["file_status"]) + ")"
            if page.get("reprint_year"):
                label += " (reprint " + str(page["reprint_year"]) + ")"
            urls.setdefault(label, ref["url"])
        if item["scope"] != "work" or not (url := item.get("url")) or url in urls.values():
            continue
        extent = item.get("url_scope", "work")
        host = urlsplit(url).hostname or ""
        if extent == "authority":
            urls.setdefault("Bibliographic source", url)
        elif url in pages or extent != "work":
            continue
        elif host in ("cdli.earth", "bdtns.cesga.es"):
            urls.setdefault("CDLI" if host == "cdli.earth" else "BDTNS", url)
        elif host not in ("doi.org", "openalex.org"):
            urls.setdefault("Catalogue", url)
    if marker and cited_url not in urls.values() and re.fullmatch(r"https?://[^\s<>\\]+", cited_url):
        urls["Cited link"] = cited_url
    links = " · ".join(link(label, url) for label,url in urls.items())
    heading = work.get("designation")
    if not heading and not (work.get("citation") or work.get("title")):
        bibkey = next((i["value"] for i in work.get("identifiers", ())
                       if i["scheme"] == "bibtexkey" and i["scope"] == "work"
                       and i["status"] in ACTIVE), None)
        if bibkey:
            heading = "BibTeX " + bibkey
    if not heading and work.get("authors") and work.get("year"):
        heading = f'{literal(work["authors"])} ({literal(work["year"])})'
    elif heading:
        heading = literal(heading)
        if work.get("designation_scope"):
            heading += " (" + literal(work["designation_scope"]) + ")"
    if heading:
        text = f"**{heading}**" + (" · " + text if text and text != heading else "")
    elif not text and work.get("sources") and all(s["status"] == "candidate" for s in work["sources"]):
        # A proposed title helps identify a disputed work. Do not copy
        # that title to the accepted fields or present a verified link.
        for field in ("citation", "title", "designation"):
            variants = {x["value"] for x in work.get("labels", ()) if x["field"] == field
                        and x["scope"] == "work" and x["status"] == "candidate"}
            if len(variants) == 1:
                text = "**Proposed work** · " + literal(variants.pop())
                break
    return " · ".join(x for x in (text, links, literal(work["key"])) if x)


def study_note(item):
    parts = []
    if page := item.get("page"):
        parts.append("p. " + literal(page))
    for key in ("reference", "passage", "scope", "reference_in_review"):
        if item.get(key):
            parts.append(literal(item[key]))
    if item.get("parallel_in_review"):
        parts.append("parallel " + literal(item["parallel_in_review"]))
    if item.get("credit"):
        parts.append("collated by " + literal(item["credit"]))
    for key in ("note", "detail", "description"):
        if item.get(key):
            parts.append(literal(item[key]))
    return link(" · ".join(parts), item.get("url"))


def citation_role(key):
    # A primary designation can be an inventory label or an unpublished text.
    # CDLI's publication history is distinct from its archival snapshots.
    if key == "primary":
        return "Primary reference"
    if key == "history":
        return "Publication history"
    return name(key)


def publication(row, abbreviations=()):
    text = literal(row.get("series_designation") or row.get("designation") or "")
    ref = literal(row.get("locator_label") or row.get("reference") or "")
    if ref and text != ref and not (row.get("indexed_text") and row["type"] == "discussion"):
        # A text number may coincide with the volume (MVN 2, no. 2).
        # Conversely many witnesses supply a complete designation (DAS 311).
        if text and ref.startswith(text + " "):
            text = ref
        elif row.get("series_designation") or text in abbreviations or not re.search(r"(?:^|[\s,])" + re.escape(ref) + r"$", text):
            text = (text + (", " if text[-1:].isdigit() and ref[:1].isdigit() else " ") + ref).strip()
    role = citation_role(row.get("type") or "Reference")
    for additional in row.get("additional_roles", ()):
        role += " · " + citation_role(additional).lower()
    if row.get("context_only"):
        role += " (context only)"
    if row["citation_class"] == "unpublished":
        role += " (unpublished)"
    formats = [name(k).lower() for k in row.get("formats", ()) if k != row["type"]]
    if formats:
        role += " · " + ", ".join(formats)
    if row["type"] == "scan_locator":
        if row.get("section"):
            role += " · " + name(row["section"]).lower()
        if row.get("printed_secondary_label"):
            text += " · heading " + literal(row["printed_item"]) + " (" + literal(row["printed_secondary_label"]) + ")"
        for field, prefix in (("part","part"),("printed_page","p."),("printed_plate","pl.")):
            if row.get(field):
                label = prefix + " " + str(row[field])
                if label.casefold() not in text.casefold():
                    text += (" · " if text else "") + label
    if row.get("reported_at"):
        text += " · " + literal(row["reported_at"])
    if row.get("locator_status"):
        text += " · " + literal(row["locator_status"])
    if row.get("work_key") == "bdtns:B001115" and row.get("topic"):
        text += " · " + literal(row["topic"])
        if row.get("reference_scope"):
            text += " · " + literal(row["reference_scope"])
    if row.get("source_reference") and row.get("locator_basis"):
        text += " · given as " + literal(row["source_reference"]) + " · " + literal(row["locator_basis"])
    if row.get("source_designation") and row.get("locator_basis"):
        text += " · catalogue heading " + literal(row["source_designation"]) + " · " + literal(row["locator_basis"])
    if row.get("key_year") and row.get("year_as_cited"):
        text += " · cited as " + literal(row["year_as_cited"]) + ", bibliography " + literal(row["key_year"])
    if row.get("authors_as_cited"):
        text += " · credited to " + literal(row["authors_as_cited"])
    if row.get("url") and row["type"] not in ("primary", "history"):
        text = link(text or "Source", row["url"])
    if row.get("historical_note"):
        text += " · " + literal(row["historical_note"])
    if row.get("csv_row"):
        label = "CSV row " + literal(row["csv_row"])
        if row.get("version_role"):
            label += " (" + literal(row["version_role"]) + " deposit)"
        text += " · " + link(label, row.get("source_url"))
        item = row.get("source_row", {})
        if row.get("version_role") == "selected" and item.get("reading"):
            text += " · " + literal(item["reading"])
            if item.get("comment"):
                text += " · " + literal(item["comment"])
            text += " (" + literal(row["credit"]) + ", " + literal(row["rights"]) + ")"
    if subject := row.get("study_subject"):
        if isinstance(subject, dict):
            subject = [subject[k] for k in ("section", "category", "topic") if subject.get(k)]
        text += " · study subject " + literal(subject)
    if row.get("translation_pages"):
        text += " · translation " + ("pp. " if len(row["translation_pages"]) > 1 else "p. ")
        text += literal(row["translation_pages"])
    if row.get("lines_discussed") and row["type"] == "edition":
        text += " · " + literal(row["lines_discussed"])
    if row.get("registered_lines"):
        text += " · registered ATF " + literal(row["registered_lines"])
    for item in row.get("study_notes", ()):
        text += " · " + study_note(item)
    if host := row.get("container"):
        label = "volume " + literal(host["key"])
        if host.get("key_status", "asserted") not in ACTIVE:
            label += " (" + literal(host["key_status"]) + ")"
        text += " · " + link(label, host.get("url"))
    if marks := row.get("museum_locator"):
        number = marks["museum_no"]
        if (row.get("reference") or "").endswith(", " + number):
            text += " · registration " + literal(marks["accession_no"])
        else:
            text += " · museum record " + literal(number) + " (" + literal(marks["accession_no"]) + ")"
    return f"**{role}**  {text}" + notes(row)


def resource(row):
    face = literal(row.get("faces") or row.get("face_label") or "")
    label = name(row["kind"]) + (" · " + face if face else "")
    parts = [link(label, row.get("url")), name(row["access"])]
    if row.get("numbered_lines") is not None:
        count = row["numbered_lines"]
        parts.append(f"{count} numbered " + ("line" if count == 1 else "lines"))
    if row.get("kind") == "translation" and isinstance(row.get("markers"), dict):
        counts = row["markers"]
        parts.append("marked passages " + ", ".join(f"{n} ({lang})" for lang,n in sorted(counts.items())))
        if row.get("placeholders"):
            parts.append(f'{sum(row["placeholders"].values())} placeholder rows excluded')
    if title := row.get("model", {}).get("model_title"):
        parts.append(literal(title))
    if row.get("ebl_number") and row["ebl_number"] != row.get("component"):
        parts.append("eBL " + literal(row["ebl_number"]))
    if details := row.get("reference") or row.get("label") or row.get("project"):
        parts.append(literal(details))
    if row.get("url_basis") == "bdtns_contributor_role":
        parts.append("attributed in BDTNS credits")
    elif row.get("url_basis") == "bdtns_display_rows":
        parts.append("displayed lines recorded")
    if row.get("partial_credit"):
        parts.append("partial contribution")
    for key in ("coverage", "language"):
        if row.get(key) and literal(row[key]) not in parts:
            parts.append(literal(row[key]))
    if row.get("reader"):
        parts.append(link("Reader", row["reader"]))
    if row.get("display_url"):
        parts.append(link("Display image", row["display_url"]))
    if row.get("alternate_lighting"):
        parts.append("Other lighting " + ", ".join(link(literal(light["light"]), light["url"])
                     for light in row["alternate_lighting"]))
    if row.get("ink_detail_url"):
        parts.append(link("Ink detail", row["ink_detail_url"]))
    if row.get("year"):
        parts.append(literal(row["year"]))
    if (credit := row.get("credits")) and not (details and literal(details).endswith(literal(credit))):
        parts.append(literal(credit))
    if museum := row.get("museum_credit"):
        parts.append(literal(museum))
    if terms := row.get("museum_rights"):
        parts.append("eBL museum terms · " + literal(terms))
    if (rights := row.get("rights")) and not (credit and literal(rights) in literal(credit)):
        terms = link("Terms", rights) if isinstance(rights, str) and rights.startswith("http") else literal(rights)
        parts.append((literal(row["rights_source"]) + " · " if row.get("rights_source") else "") + terms)
    for notice in row.get("collection_notices", ()):
        lines = [literal(notice.get("license_attribution") or notice["collection"])]
        if code := notice.get("license_id"):
            lines.append(literal(code))
        if comment := notice.get("license_comment"):
            lines.append(link("Permissions", comment) if comment.startswith("http") else literal(comment))
        parts.append("CDLI collection notice · " + " · ".join(lines))
    return " · ".join(parts) + notes(row)


def resource_groups(rows):
    """Keep faces and credit statements distinct. Put direct files before search pages."""
    groups = defaultdict(list)
    for row in rows:
        kind = row["kind"]
        section = ("Images and models" if kind in VISUAL else "Textual editions" if kind in TEXT
                   else "Publication pages and indexes" if kind != "external_record" else "Other records")
        groups[section].append(row)
    def order(row):
        rank = {"file":0, "image_service":0, "atf":0, "edition":0, "publication_page":1,
                "viewer":2, "record":3, "search":4}.get(row["access"], 2)
        return (row["status"] not in ACTIVE, row.get("scope") == "historical", rank, row["kind"])
    for section in ("Images and models", "Textual editions", "Publication pages and indexes", "Other records"):
        if group := groups.get(section):
            yield section, sorted(group, key=order)


def visual_rows(rows):
    """eBL can cite the very same CDLI file, credit and terms as the asset record."""
    def key(row):
        values = ("kind", "url", "access", "status", "scope", "component", "faces", "face_label", "face_status",
                  "label", "reference", "coverage", "credits", "museum_credit", "year", "language", "project",
                  "ink_detail_url", "display_url", "alternate_lighting", "rights_source", "museum_rights")
        return tuple(literal(row.get(k, "")) for k in values)
    readers = {key(r): i for i, r in enumerate(rows)
               if r.get("rights") == "https://cdli.earth/terms-of-use" and r.get("reader")}
    extra, folded = defaultdict(list), set()
    numbers = defaultdict(set)
    for row in rows:
        if row.get("ebl_number"):
            numbers[row.get("url")].add(row["ebl_number"])
    for i, row in enumerate(rows):
        if (row.get("rights") == "See CDLI terms and individual object credit" and not row.get("reader")
                and len(numbers[row.get("url")]) <= 1 and not row.get("collection_notices")
                and (match := readers.get(key(row))) is not None):
            extra[match].extend(row["evidence"])
            folded.add(i)
    for i, row in enumerate(rows):
        if i not in folded:
            if i in extra:
                row = dict(row, evidence=sorted(set(row["evidence"] + extra[i])))
                if keys := numbers[row["url"]]:
                    row["ebl_number"], = keys
            yield row


FORMULAE = ("month_formula", "year_formula")
ROMAN = ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")


def dated_line(row):
    line = literal(row["location"]) + " · " + literal(row["value"])
    if row.get("restored"):
        line += " (restored month marker)"
    if row.get("damaged_marker"):
        line += " (damaged month marker)"
    if row.get("sign_qualifications"):
        line += " (" + literal(row["sign_qualifications"]) + " signs)"
    context = []
    if "girsu_month" in row:
        context.append("Girsu " + ROMAN[row["girsu_month"]] + (" intercalary" if row.get("intercalary") else ""))
    if "umma_parallel" in row:
        context.append("cf. Umma " + ROMAN[row["umma_parallel"]])
    if "alternatives" in row:
        context.append("abbreviated Simurrum formula · possible years " + " / ".join(row["alternatives"]))
    if context:
        line += " · " + link(literal(", ".join(context)),row["url"]) + " (" + literal(row["reference"]) + ")"
    if row.get("spelling_url"):
        line += " · " + link("IZI readings, Garcia Ventura 2012, p. 131", row["spelling_url"])
    return line + notes(row)


def review_rows(rows):
    """Combine the same comparison for reading while retaining every witness."""
    from .acquire.date_comparison import identical_labels
    keyed, skip = {}, set()
    for i, row in enumerate(rows):
        if row["kind"] == "date_label_difference":
            d = row["details"]
            keyed.setdefault((d["bdtns"], d["date"]), {})[d["provider"]] = i
    merged = {}
    for pair in keyed.values():
        if set(pair) != {"oracc", "cdli"}:
            continue
        cdli, oracc = rows[pair["cdli"]], rows[pair["oracc"]]
        a, b = cdli["details"], oracc["details"]
        if identical_labels(a["value"], b["value"]):
            d = dict(a, detail=a["detail"].replace("CDLI gives " + a["value"] + ".",
                     f"CDLI gives {a['value']} and ePSD2 gives {b['value']}.", 1))
            merged[pair["cdli"]] = dict(cdli, details=d, evidence=cdli["evidence"] + oracc["evidence"])
            skip.add(pair["oracc"])
    for i, row in enumerate(rows):
        if i not in skip:
            yield merged.get(i, row)


def editorial(row):
    label = link(name(row["kind"]), row.get("url"))
    if row["kind"] == "contribution":
        text = " · ".join(literal(row[k]) for k in ("role","credit","year") if row.get(k))
    elif row["kind"] == "display_counts":
        text = literal(row["counts"])
    elif row["kind"] in ("edition_coverage", "authority_note"):
        text = literal(row["note"])
    elif row["kind"] == "oracc_comparison":
        text = f'{row["cdl_lines"]} archived line starts'
        if row.get("registered_lines") and row["comparison"] != "no_comparable_oracc_forms":
            text += f' · {row["shared_nonempty_lines"]} matching nonempty lines after normalization'
    elif row["kind"] == "atf_comparison":
        old, new = row["numbered_lines"]
        parts = [f"numbered lines {old} → {new}", "changed " + literal(row["affected"])]
        if row["same_numbered_lines"]:
            parts.append("numbered lines unchanged")
        elif row["same_after_removing_spaces_and_hyphens"]:
            parts.append("numbered lines agree after removal of spaces and hyphens")
        text = " · ".join(parts)
    else:
        text = literal({k:v for k,v in row.items() if k not in ("kind","scope","status","url","evidence")})
    return label + (" · " + text if text else "") + notes(row)


def fact(key, claim):
    value = literal(claim["value"])
    if key == "date_note" and claim.get("scope", "").startswith("CDLI date table"):
        # Qualify the note before giving its contents. The same row can
        # supply hundreds of dates, including different calendar forms.
        value = "Shared " + literal(claim["scope"]) + " · " + value
        claim = dict(claim, scope="record")
    if key == "museum_record":
        value = link(urlsplit(claim["value"]).hostname or "Object record", claim["value"])
    if claim.get("mm"):
        value += " (" + " × ".join(map(str, claim["mm"])) + " mm)"
    if claim.get("qualification"):
        value += " — " + literal(claim["qualification"])
    return value + notes(claim)


def relation_detail(edge):
    """Keep proposals and join credits attached to the original member."""
    if edge["direction"] == "both":
        yield "reciprocal reports"
    if edge["direction"] == "within":
        yield "within this record"
    for row in edge["observations"]:
        if note := row.get("carrier_seal_information"):
            yield "CDLI carrier note · " + literal(note)
        if row.get("reciprocal_report") and row["source"] == "bm":
            yield link("reciprocal BM report (2014)", row["partner_url"])
        if row.get("orientation") == "unspecified":
            yield "orientation unspecified"
        for field in ("possible_cast", "competing_partner"):
            if row.get(field):
                yield name(field) + " " + literal(row[field])
        if row["source"] == "ebl":
            if partner := row.get("partner"):
                yield link("eBL " + literal(row["target_ebl_number"]), partner["url"])
                if partner.get("cdli_url"):
                    yield link("CDLI " + literal(partner["cdli"]), partner["cdli_url"])
                elif partner.get("cdli_record_status") in (404,410):
                    yield f'CDLI {literal(partner["cdli"])} returned HTTP {partner["cdli_record_status"]}'
            elif row.get("target_in_fragmentarium") is False:
                yield "partner not listed in the Fragmentarium"
            for number, agent, date in (("ebl_number","source_joined_by","source_join_date"),
                                        ("target_ebl_number","joined_by","date")):
                if row.get(number) and (row.get(agent) or row.get(date)):
                    yield " ".join(literal(row[k]) for k in (number,agent,date) if row.get(k))


def _heading(works, key):
    """Keep short headings per reader. Some works cite over 14,000 tablets."""
    cache = getattr(works, "display_headers", {})
    if key not in cache:
        work = works.record(key) if key else {}
        names = {literal(x["value"]) for x in work.get("labels", ()) if x["field"] == "abbreviation"}
        if work.get("designation"):
            names.add(literal(work["designation"]))
        heading = authority(work) if key else "**Citations without a secure work key**"
        cache[key] = heading, names
    return cache[key]


def warning_text(kind, details):
    """Identify the exact key affected by an absence or cross-reference warning."""
    text = literal(details["detail"]) if details.get("detail") else literal(details)
    value = details.get("value")
    if kind == "factgrid_crossed_aliases" and (labels := details.get("values")):
        text += " · " + literal(labels[:3])
        if len(labels) > 3:
            text += f" · {len(labels)-3} more in the review record"
    elif kind == "empty_catalogue_record" and value:
        text = f"BDTNS {literal(value)} returned the identifier alone."
    elif kind == "bdtns_unconfirmed_lead" and value:
        text = f"BDTNS {literal(value)} · proposed from " + name(details["detail"])
    elif kind == "image_credit_key_problem" and details.get("source_image"):
        text = f"BDTNS {literal(value)} · {literal(details['source_image'])} · " + text
    elif kind == "empty_locator" and details.get("key"):
        text = literal(details["key"]) + " · " + text
    elif kind == "cdli_seal_qualification" and details.get("target"):
        text = literal(details["target"]) + " · " + text
    elif kind == "bm_link_inventory_conflict" and value and details.get("observed"):
        observed = [o["museum_no"] for o in details["observed"] if o.get("museum_no")]
        if observed and details.get("expected"):
            text = (f"CDLI gives {literal(details['expected'])}. The linked registration "
                    f"{literal(value)} points to {literal(observed)} in the 2014 museum data.")
    elif kind in ("bm_link_not_located", "bm_inventory_not_located", "bm_period_review") and value:
        text = literal(value) + " · " + text
        if details.get("suffixed_inventory"):
            text += " The separate suffixed inventory has no recorded registration."
    return text


def markdown(entry, works):
    """Produce Markdown with original readings and local source numbers."""
    sources = {e["id"]:n for n,e in enumerate(entry["evidence"], 1)}

    def refs(ids, named=False):
        labels = []
        for i in sorted(set(ids)):
            number = sources[i]
            if named:
                # Date and place variants are easier to compare with
                # short source names beside the local reference numbers.
                provider = entry["evidence"][number-1]["source"]
                label = {"relations_ast_cdli":"AST 2014", "relations_ast_bdtns":"AST 2015"}.get(provider)
                labels.append(f"{label}, source {number}" if label else f"{literal(name(provider))} {number}")
            else:
                labels.append(str(number))
        return " (" + ", ".join(labels) + ")"

    def group(title):
        if lines[-1]:
            lines.append("")
        lines.extend(("## " + title, ""))

    def show(rows, render):
        items = defaultdict(list)
        for row in rows:
            items[render(row)].extend(row["evidence"])
        for label, ids in items.items():
            lines.append("- " + label + refs(ids))

    pid, g = entry["source_id"], entry["girsu"]
    title = pid + (" · " + literal(entry["designation"]) if entry["designation"] else "")
    if entry.get("designation_status") == "candidate":
        title += " *(disputed catalogue heading)*"
    elif entry.get("designation_status") == "unresolved":
        title += " *(unresolved catalogue heading)*"
    state = (f'{g["numbered_lines"]} numbered ATF lines' if g["atf_state"] == "numbered"
             else name(g["atf_state"]))
    if g.get("scope"):
        state += " · " + literal(g["scope"].replace("_", " "))
    if g.get("placeholders_only"):
        state += " · only unreadable signs in the numbered lines"
    lines = ["# " + title, "", f"Girsu · {state}" + refs(g["evidence"]), "",
             "Numbers in parentheses refer to the sources below. Disputed and historical readings are marked."]

    def warning(row):
        details = row.get("details", {})
        text = warning_text(row["kind"], details)
        if (note := details.get("year_context")) and note.get("reference"):
            text += " " + link(literal(note["reference"]), note["reference_url"])
        if context := row.get("context"):
            if context["kind"] == "bm_registration":
                subject = "a component only" if context["scope"] == "component" else "this record"
                text += f" The registration is confirmed for {subject} by source"
            elif context["kind"] == "authority_note":
                text += " " + link(literal(context["note"]), context.get("url"))
            else:
                text += " Compare " + dated_line(context)
            if context["kind"] == "bm_registration":
                text += " " + ", ".join(str(sources[i]) for i in context["evidence"]) + "."
            else:
                text += refs(context["evidence"])
        return name(row["kind"]) + (" · " + text if text else "")

    urgent = {"object_text_conflict", "bm_accession_inventory_conflict", "competing_objects"}
    for row in entry["review"]:
        if row["kind"] in urgent:
            lines.extend(("", "> " + warning(row) + refs(row["evidence"])))

    for field, heading in (("object","Object and collection"), ("document","Text and date")):
        dated = [x for x in entry["observations"] if x["kind"] in FORMULAE] if field == "document" else []
        if not entry[field] and not dated:
            continue
        group(heading)
        for key, claims in entry[field].items():
            named = key in ("provenience", "date", "dates_referenced")
            values = [fact(key, x) + refs(x["evidence"], named) for x in claims]
            lines.append(f"- **{name(key)}**  " + " · ".join(values))
        show(dated, dated_line)

    group("Concordance")
    items, targets = defaultdict(list), {}
    for x in entry["identifiers"]:
        label = f"{name(x['scheme'])} {literal(x['value'])}" + notes(x)
        items[label].extend(x["evidence"])
        if x.get("url"):
            targets.setdefault(label, x["url"])
    for label, ids in items.items():
        lines.append("- " + link(label, targets.get(label)) + refs(ids))

    by_work, markers = defaultdict(list), []
    for x in entry["publications"]:
        if x["citation_class"] == "catalogue_label":
            markers.append(x)
        else:
            by_work[x.get("work_key")].append(x)
    if by_work or markers:
        group("Publications and references")
    if markers:
        def marker(x):
            role = x.get("type")
            label = name(role) + " · " if role in ("collation", "edition", "study") else ""
            return "Catalogue label · " + label + literal(x["designation"]) + notes(x)
        show(markers, marker)
        lines.append("")
    for key, claims in by_work.items():
        heading, names = _heading(works, key)
        lines.extend((heading, ""))
        show(claims, lambda row: publication(row, names))
        lines.append("")

    if entry["resources"]:
        group("Images, editions and digital resources")
        for heading, rows in resource_groups(entry["resources"]):
            lines.extend(("### " + heading, ""))
            show(visual_rows(rows) if heading == "Images and models" else rows, resource)
            lines.append("")

    if entry["relationships"] or entry["unidentified_seal_links"]:
        group("Documentary relationships")
        for x in entry["relationships"]:
            subject, other = literal(x.get("origin", pid)), literal(x["target"])
            if x["direction"] == "in":
                subject,other = other,subject
            text = f'{subject} — {name(x["kind"]).lower()} — {other}'
            for k in ("symbol","link_id"):
                if x.get(k):
                    text += " · " + ("link " if k == "link_id" else "") + literal(x[k])
            for detail in dict.fromkeys(relation_detail(x)):
                text += " · " + detail
            lines.append("- " + text + notes(x) + refs(x["evidence"]))
        for x in entry["unidentified_seal_links"]:
            lines.append(f'- Unidentified seal · CDLI link {x["link_id"]}' + notes(x) + refs(x["evidence"]))

    linked = [x["context"] for x in entry["review"] if "context" in x]
    other_notes = [x for x in entry["observations"] if x["kind"] not in FORMULAE and x not in linked]
    if entry["editorial_history"] or other_notes:
        group("Editorial history and notes")
        show(entry["editorial_history"] + other_notes, editorial)
    if other_flags := [r for r in entry["review"] if r["kind"] not in urgent]:
        group("Review flags")
        show(review_rows(other_flags), warning)
    group("Sources")
    for e in entry["evidence"]:
        label = e.get("attribution") or name(e["source"])
        if "source_id" in e:
            label += " · " + e["source_id"]
        if e.get("item"):
            label += " " + e["item"]
        details = []
        if e.get("revision"):
            details.append(link("revision " + str(e["revision"]), e.get("revision_url")))
        if e.get("credited_items"):
            details.append("credits " + ", ".join(link(FACTGRID_CREDITS.get(item, item),
                "https://database.factgrid.de/wiki/Item:" + item) for item in e["credited_items"]))
        if e.get("atf_comparison") in ARCHIVE_COMPARISONS:
            details.append(ARCHIVE_COMPARISONS[e["atf_comparison"]])
        if e.get("archive_edition"):
            details.append("edition " + literal(e["archive_edition"]))
        if e.get("archive_source"):
            details.append("source " + literal(e["archive_source"]))
        for field, role in (("modified", "modified"), ("catalogue_timestamp", "catalogue"),
                            ("edition_catalogue_timestamp", "edition catalogue"),
                            ("edition_timestamp", "edition")):
            if e.get(field):
                details.append(role + " " + literal(e[field]))
        for number, moment in e.get("retrieved_by_number", {}).items():
            details.append(literal(number) + " accessed " + literal(moment))
        if e.get("retrieved"):
            details.append("accessed " + literal(e["retrieved"]))
        if e.get("basis") and e["status"] not in ACTIVE:
            details.append(literal(e["basis"]))
        if e.get("updated"):
            details.append("updated " + literal(e["updated"]))
        if e.get("title"):
            details.append(literal(e["title"]))
            details.extend(literal(e[k]) for k in ("publisher", "date", "rights") if e.get(k))
        if e.get("license"):
            details.append(link(literal(e["license"]), e.get("terms")))
        lines.append(f'{sources[e["id"]]}. ' + link(label, e.get("url")) +
                     f' · {e["status"]} · {e["dataset"]} row {e["line"]}' +
                     "".join(" · " + s for s in details))
    return "\n".join(lines) + "\n"
