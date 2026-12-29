"""Tablet-level references with their own locators and evidence.

Work descriptions and their concordance live in the work catalogue.
"""
from __future__ import annotations

from collections import defaultdict
import re

from .access import citation_class as classify, scan_url
from .common import compact, encode
from .locators import ebl_page_basis, locator
from .reconcile import weaker
from .work_catalogue import numbered_designation


# The American collection tables predate the type field. Their locators
# identify particular registers, articles or editions rather than a whole book.
AMERICAN_TYPES = {
    "american_columbia": "catalogue",
    "american_harvard_lot": "collection_history",
    "american_haverford": "register_entry",
    "american_hss4": "register_entry",
    "american_kalamazoo": "edition",
    "american_kelsey": "catalogue",
    "american_newark": "edition",
    "american_nies": "edition",
    "american_nisaba": "concordance",
    "american_notizia": "edition",
    "american_princeton": "catalogue",
    "american_sta": "catalogue",
}

CATALOGUE_URL = re.compile(
    r"https://(?:cdli\.earth/publications/\d+|bdtns\.cesga\.es/"
    r"resultado_bibliografia_img\.php\?id_bdts=B\d+|www\.ebl\.lmu\.de/bibliography/references/[^/]+)"
)
MEDIA = frozenset({
    "hand_copy", "transliteration", "translation", "photo", "drawing",
    "seal_transliteration", "unnumbered_transliteration", "reconstruction",
    "transliteration_excerpt", "translation_excerpt", "transcription",
    "typeset_cuneiform", "cuneiform_type", "collation_data", "text_comparison",
})
SCAN_FORMATS = {
    "translation_and_notes": ("translation", "notes"),
    "translation": ("translation",),
    "transcription": ("transcription",),
    "seal_photo": ("seal_photo",),
    "photo": ("photo",),
    "hand_copy": ("hand_copy",),
    "hand_copy_page": ("hand_copy",),
    "hand_copy_plate": ("hand_copy",),
}
SCAN_FIELDS = (
    "section", "part", "printed_item", "printed_secondary_label", "printed_page", "printed_plate", "pdf_page",
    "scan_index", "locus", "loci", "annotated_lines", "translation_language",
    "cited_as", "components", "printed_inventory", "printed_registration",
    "hand_copy_pages", "description_pages", "corrected_page", "corrected_pages",
    "corrections", "erratum", "annotations", "heading", "illustration",
    "listed_pages", "signed_by", "attribution_scope", "cross_reference",
)
REFERENCE_FIELDS = (
    "cited_as", "cited", "indexed_text", "as_published", "compound_designation",
    "combined_citation", "location", "component", "coverage", "role", "section",
    "reference_scope", "key_scope", "locator_status", "publication_status", "source_reference", "locator_basis",
    "source_designation",
    "format_source", "reported_content", "year_as_cited", "lines_discussed",
    "line", "page", "pdf_page", "index_page", "index_line", "index_note", "end_page",
    "footnote", "figure", "plate", "plates", "table", "table_number", "columns",
    "example", "example_start_page", "locator", "composition_number", "remark",
    "passage_status", "registration_as_cited", "topic", "annotation", "note",
    "key_issues", "key_conflict", "comment", "htr_notes", "credit_keys",
    "chapter", "section_author", "cited_bdtns", "modern_designation", "historical_note",
    "modern_bdtns", "reference_status", "source_field", "source_url", "authority_urls",
    "chapter_pages", "chapter_title", "document_url", "edition_url", "study_date",
    "study_provenance", "csv_row", "microfilm", "huber_text", "place_label", "date_label",
    "century_label", "extent", "locator_source", "abbreviation_expansion", "cdli_reference",
)


def citation_class(row, works):
    if row["citation_class"] != "reference":
        return row["citation_class"]
    key = row["work_key"]
    if key and works.is_unpublished(key):
        return "unpublished"
    return classify(key, row["designation"], role=row["type"],
                    publication_status=row["data"].get("publication_status"))


def scan_fields(details):
    """The printed item, page, plate and scan leaf are distinct coordinates."""
    result = {k: details[k] for k in SCAN_FIELDS if k in details}
    formats = list(details.get("contents", ()))
    for kind in SCAN_FORMATS.get(details.get("section"), ()):
        if kind not in formats:
            formats.append(kind)
    if details.get("illustration") in ("hand_copy", "photo") and details["illustration"] not in formats:
        formats.append(details["illustration"])
    result["formats"] = formats
    if details.get("via_publication_id"):
        result["via_key"] = "cdli:" + str(details["via_publication_id"])
        result["via_reference"] = details.get("via_reference")
    # Repeated index occurrences can carry different line numbers on one page.
    for name in ("entries", "captions", "references"):
        entries = details.get(name, ())
        if len(entries) == 1 and set(entries[0]) == {"label"}:
            if entries[0]["label"] != details.get("printed_item"):
                result["printed_label"] = entries[0]["label"]
        elif entries:
            result[name] = entries
    return compact(result)


def remark_fields(details, index):
    """Keep the subject of a BDTNS remark distinct from its cited work."""
    for remark in details.get("remarks", ()):
        if remark["index"] == index:
            subjects = [fact["kind"] for fact in remark.get("facts", ())]
            return compact(dict(remark_subjects=subjects, attribution=remark.get("attribution")))
    return {}


def media_index(record):
    """Associate a medium only with a unique, co-located citation."""
    by_evidence = defaultdict(list)
    for row in record["publications"]:
        # A platform page can carry separate credits for a tablet's text
        # and photographs. A catalogue pointer or a synthetic group locator
        # cannot transfer those credits to a cited study.
        if (row["citation_class"] != "catalogue_label" and row["type"] not in (
                "component_reference", "reported_reference", "asset_publication", "work_locator")):
            by_evidence[row["evidence_id"]].append(row)
    result = defaultdict(list)
    for resource in record.get("resources", ()):
        if resource["kind"] not in MEDIA:
            continue
        data = resource["data"]
        key = data.get("work") or data.get("key")
        possible = [
            row for row in by_evidence[resource["evidence_id"]]
            if row["status"] == resource["status"]
            and (not key or key == row["work_key"])
            and (key or resource["url"] and scan_url(row["url"]) == scan_url(resource["url"]))
        ]
        if len(possible) > 1:
            possible = [row for row in possible if row["url"] == resource["url"]]
        if len(possible) > 1 and data.get("reference"):
            possible = [row for row in possible if row["reference"] == data["reference"]]
        if len(possible) == 1:
            result[possible[0]["id"]].append(resource)
    return result


def media_fields(row, resources):
    formats = list(row["data"].get("formats", ()))
    passages = []
    for resource in resources:
        kind = resource["kind"]
        if kind not in formats:
            formats.append(kind)
        data = resource["data"]
        if row["source"].startswith("relations_ast_"):
            # The AST locator already gives the printed page and PDF leaf.
            if kind != "transliteration" and data.get("coverage"):
                passages.append({"kind": kind, "coverage": data["coverage"]})
            continue
        passage = {"kind": kind}
        for field in ("coverage", "component", "face", "language", "locator",
                      "printed_page", "lines", "passage", "plate", "collation",
                      "pdf_pages", "last_numbered_line"):
            if field in data:
                passage[field] = data[field]
        if resource["scope"] != row["scope"]:
            passage["scope"] = resource["scope"]
        if row["url"] != resource["url"]:
            passage["url"] = resource["url"]
        if len(passage) > 1 and passage not in passages:
            passages.append(passage)
    return compact(dict(formats=formats, passages=passages))


def context(data, works):
    """A reported citation has two different locators in two different works."""
    result = {name: data[name] for name in REFERENCE_FIELDS if name in data}
    for name in ("reported_by", "cited_by", "also_cited_by", "via_key"):
        if key := data.get(name):
            result[name] = works.canonical(key)
    for name in ("reported_at", "cited_at", "also_cited_at", "via", "via_page",
                 "citation_url", "index_url", "title_reference", "title_url"):
        if name in data:
            result[name] = data[name]
    return result


# The main citation in these tables describes the study. Later citations
# may identify sources it quotes, without making the same observations.
STUDY_TEXT = {
    "american_nies": "editorial_observation", "american_nisaba": "reference_note",
    "american_reid": "reading", "europe_birmingham": "observation",
    "europe_judge": "observation", "glyptic_marks": "observation",
    "glyptic_envelopes": "observation", "glyptic_material": "observation",
    "paris_janneau": "observation", "yale_parrot": "note", "yale_parrot_history": "note",
    "europe_durham": "discussion", "europe_scheil": "discussion",
    "europe_fitzwilliam": "discussion", "headbands": "summary",
}


def study_fields(row, evidence):
    """Keep editorial comments on a particular occurrence, not on the object."""
    d = evidence.get("details", {})
    src = row["source"]
    if src == "headbands" and d.get("qualifier_locus") and row["data"].get("footnote") == "1":
        return dict(registered_lines=d["qualifier_locus"],
                    study_notes=[dict(note="This note concerns the qualifier níg-PI-eb.")])
    if src == "zenodo" and row["position"] is not None and d.get("rows"):
        # A deposit can have several readings of one line. Both the
        # version-specific DOI and the row's coordinates matter.
        item = d["rows"][row["position"]]
        if (row["data"].get("csv_row"), row["type"], row["reference"], row["designation"]) != (
                item["row"], item["kind"], item["line"], item["designation"]):
            raise ValueError(f"CSV citation mismatch on evidence {row['evidence_id']}")
        resource, = evidence["resources"]
        return dict(source_row=item, version_role=d["version_role"],
                    credit=resource["credit"], rights=resource["rights"], source_url=resource["url"])
    if row["position"] != 0:
        return {}
    notes = []
    fields = {}
    if (key := STUDY_TEXT.get(src)) and d.get(key):
        notes.append(dict(note=d[key]))
    if src == "istanbul_reviews" and row["type"] == "review":
        notes.extend(d.get("observations", ()))
    if src == "relations_accounts" and d.get("note"):
        notes.append(d["note"])
    if src == "relations_veldhuis" and d.get("observation"):
        notes.append(d["observation"])
    if src == "relations_groups" and d.get("subject"):
        fields["study_subject"] = d["subject"]
    if src == "relations_notizia2022" and d.get("lines"):
        fields["lines_discussed"] = d["lines"]
    if src == "headbands":
        fields["registered_lines"] = d["registered_lines"]
    if src == "aula_orientalis" and d.get("translation_pages"):
        fields["translation_pages"] = d["translation_pages"]
    if src == "edition_nsgu" and row["type"] == "edition" and row["work_key"] == "bdtns:B000332":
        if d.get("subject"):
            fields["study_subject"] = d["subject"]
        if obs := d.get("physical_observation"):
            notes.append(obs)
        if check := d.get("collation"):
            notes.append(check)
            if check["description"].startswith(("recollated by ", "E. Sollberger checked the plaster cast")):
                fields["additional_roles"] = ["collation"]
    if src in ("relations_jagersma", "glyptic_marks") and (check := d.get("collation")):
        fields["additional_roles"] = ["collation"]
        notes.append(check if isinstance(check, dict) else dict(note=check))
    if src == "glyptic_loans" and d.get("collation_marked") is True:
        fields["additional_roles"] = ["collation"]
        notes.append(dict(note="Collation marked in the table."))
    if notes:
        fields["study_notes"] = notes
    return fields


def citation(row, works, details, parents, resources):
    data = row["data"]
    source = row["source"]
    kind = (row["type"] or AMERICAN_TYPES.get(source, "reference")).replace(" ", "_")
    status = row["status"]
    if kind.startswith(("rejected_", "disputed_")):
        status = weaker(status, "candidate")
    key = row["work_key"]
    result = dict(
        work_key=works.canonical(key) if key else None, status=status,
        key_status=row["key_status"] if row["key_status"] != status else None,
        scope=row["scope"], type=kind, citation_class=citation_class(row, works),
        context_only=True if row.get("context_only") else None,
        designation=row["designation"], reference=row["reference"],
    )
    result.update(context(data, works))
    if series := numbered_designation(data):
        result["series_designation"] = series
    if source in ("bdtns", "bdtns_remarks"):
        # A reviewed attribution is narrower than a correction to the
        # date or authorship printed in either of the source records.
        if proof := data.get("key_evidence"):
            result["key_evidence"] = proof
        if host := data.get("container"):
            result["container"] = host
        if data.get("key_year") and data.get("year") and data["key_year"] != data["year"]:
            result.update(year_as_cited=data["year"], key_year=data["key_year"])
        if data.get("authors") and any("author" in problem for problem in (
                data.get("key_issues") or data.get("key_evidence", {}).get("source_differences", ()))):
            result["authors_as_cited"] = data["authors"]
    if source == "cdli" and not row["reference"] and data.get("reference"):
        result.update(source_reference=data["reference"], locator_status="no locator supplied")
    if data.get("key_basis") and (row["key_status"] == "candidate" or source in (
            "relations_culbertson", "edition_nsgu", "relations_ast_bdtns", "afo")):
        result["key_basis"] = data["key_basis"]
    if re.search(r"\bp\.\s*00\b", row["reference"] or row["designation"] or ""):
        result["locator_status"] = "page unresolved"
    if kind == "scan_locator" and source == "literature_pages":
        result.update(scan_fields(details))
    else:
        result.update(media_fields(row, resources))
        if location := locator(row["reference"], row["designation"], key=key, source=source,
                               role=row["type"], data=data):
            result["locator"] = location
            if "page" in location and (row["reference"] or "").isdecimal() and data.get("key_basis"):
                result["locator_basis"] = data["key_basis"]
    if source in ("ebl", "ebl_search") and (row["reference"] or "").isdecimal():
        ref = row["reference"]
        if basis := ebl_page_basis(key, row["type"], ref):
            result.update(locator_label="p. " + ref, locator_basis=basis, locator_status="page inferred")
        else:
            result["locator_label"] = "untyped reference " + ref
    if source == "bdtns_remarks" and data.get("remark"):
        result.update(remark_fields(details, data["remark"]))
    if source == "ebl_references" and (match := details.get("matched_to")):
        if key == match.get("work"):
            result["matched_reference"] = match.get("reference")
    if source == "relations_keibi":
        # KeiBi 38:287 is the reporting index for the article.
        result["reporting_source"] = details.get("credit")
    if source == "edition_pages" and kind == "edition":
        result["printed_pages"] = details.get("pages")
        result["scan_pages"] = details.get("scan_pages")
        if details.get("print_format") == "typeset cuneiform":
            result.setdefault("formats", []).append("typeset_cuneiform")
    if kind == "component_reference":
        parent = parents.get((row["evidence_id"], data["parent_position"]))
        if parent:
            result["parent_citation_id"] = parent["id"]
            result["role"] = parent["type"]
        # A format credited to the entire compound reference cannot be
        # attributed separately to each component.
        for field in ("start", "end"):
            if field in data:
                result[field] = data[field]
    if data.get("components") or data.get("locators"):
        result["compound"] = True
    if data.get("key_scope") == "image credit" and data.get("key"):
        result["credit_work_key"] = works.canonical(data["key"])
    if kind == "asset_publication":
        result["asset_id"] = data["asset_id"]
    if row["url"] and (not key or not CATALOGUE_URL.fullmatch(row["url"])):
        result["url"] = row["url"]
    if not key and (result["citation_class"] != "catalogue_label"
                    or data.get("reference_scope") == "record in CDLI"):
        # The local credit can be the only identification of an unkeyed
        # collation or of a contribution to a CDLI tablet record.
        result["credit"] = data.get("authors")
        result["year"] = data.get("year")
    return compact(result)


CBT_KEYS = {"bm:bibliography:8328", "bm:bibliography:1067", "bm:bibliography:8330",
            "cdli:1741846", "cdli:1660995", "cdli:1660857"}


def museum_locator(row, evidence):
    """Keep the CBT object's independent museum marks separate from a printed page."""
    if row["source"] not in ("bm", "british_review") or row["work_key"] not in CBT_KEYS:
        return
    obj = evidence.get("object", {})
    if not (obj.get("museum_no") and obj.get("accession_no")):
        return
    keys = [i["value"] for i in evidence.get("identifiers", ()) if i["scheme"] == "bm_rdf"]
    return compact(dict(museum_no="BM " + obj["museum_no"], accession_no=obj["accession_no"],
                        bm_rdf=keys[0] if len(keys) == 1 else None))


def citations(record, works):
    """Group only identical claims. Each original citation ID appears once."""
    rows = record["publications"]
    evidence = {r["id"]: r["data"] for r in record["evidence"]}
    parents = {(r["evidence_id"], r["position"]): r for r in rows if r["position"] is not None}
    media = media_index(record)
    grouped = {}
    for row in rows:
        eid = row["evidence_id"]
        item = citation(row, works, evidence[eid].get("details", {}), parents, media[row["id"]])
        if row["source"] == "bdtns" and row["scope"] == "component":
            if mark := evidence[eid].get("object", {}).get("museum_no"):
                item.setdefault("component", mark)
        item.update(study_fields(row, evidence[eid]))
        if marks := museum_locator(row, evidence[eid]):
            item["museum_locator"] = marks
        # An unkeyed label, a parent of distinct citations or a reference
        # without a locator cannot be identified by its display string alone.
        identity = row["id"]
        if (item.get("work_key") and not item.get("compound") and item.get("reference")
                and item["scope"] != "component"):
            # A primary citation may give the work abbreviation alone or
            # repeat the same text number inside the full designation.
            if item["type"] == "primary" and item["scope"] == "record":
                identity = encode({k: v for k, v in item.items() if k != "designation"})
            else:
                identity = encode(item)
        group = grouped.setdefault(identity, dict(item, evidence=[], citation_ids=[]))
        if item.get("designation") and item.get("designation") != group.get("designation"):
            labels = group.setdefault("alternate_designations", [])
            if item["designation"] not in labels:
                labels.append(item["designation"])
        group["citation_ids"].append(row["id"])
        if eid not in group["evidence"]:
            group["evidence"].append(eid)
    return list(grouped.values())
