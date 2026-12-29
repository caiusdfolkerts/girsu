"""Separate acquisition state, explicit negative observations and unknowns.

Each column in the record matrix has exactly one value for every Girsu ID.
A missing pointer in the consulted sources is not evidence that none exists.
"""
from __future__ import annotations

import csv
import json

from .access import DIRECT, resource_access

FIELDS = (
    "object.institutional_url", "object.museum_no", "object.accession_no", "object.excavation_no",
    "object.dimensions", "object.acquisition", "object.preservation", "object.material",
    "identifier.bdtns", "identifier.ebl", "source.ebl_search", "source.factgrid",
    "direct.photo", "direct.hand_copy", "resource.model_3d", "resource.transliteration",
    "resource.annotated_edition", "resource.translation", "bibliography.key",
    "bibliography.reference", "links.outgoing", "links.incoming",
    "documented.museum_record", "documented.dimensions", "documented.dimensions_mm",
    "work_index.item", "work_index.reference", "work_index.unpublished",
    "entry_bibliography.reference", "entry_bibliography.work", "entry_bibliography.work_locator",
    "entry_bibliography.work_doi", "entry_bibliography.page_link", "entry_bibliography.unpublished",
    "entry_document.date", "entry_document.genre", "entry_relationship.internal",
    "entry_resource.any", "editorial.contribution",
    "bdtns_reading.text_rows", "bdtns_reading.text_credit",
    "bdtns_reading.seal_rows", "bdtns_reading.seal_credit",
    "excerpt.transliteration", "excerpt.translation", "seal_legend.any",
)


def bdtns_exceptions(db):
    result = db.execute("SELECT metadata FROM input_file WHERE filename='bdtns_details.json'").fetchone()
    if not result:
        return {}
    doc = json.loads(result[0])
    return {bid: state for state in ("not_cached", "parse_errors", "no_assignment") for bid in doc[state]}


def observe(coverage, row, bit):
    """Record retrieval facts even when the proposed correspondence is disputed."""
    def emit(field, state):
        coverage.add(field, state, bit, "asserted")

    source = row["source"]
    details = row.get("details", {})
    if source == "girsu":
        if details.get("atf", {}).get("placeholders_only"):
            emit("registered_absence", "unreadable_lines")
        elif reason := details.get("availability_class"):
            emit("registered_absence", reason)
        elif details.get("absence_note") == "$ (no linguistic content)":
            emit("registered_absence", "source_reports_no_linguistic_content")
    elif source == "cdli_media":
        for facet in details.get("asset_facets", ()):
            if facet in ("photo", "lineart"):
                emit("cdli_photo" if facet == "photo" else "cdli_hand_copy", "in_facet")
        for item in row.get("resources", ()):
            kind = item["kind"]
            if kind not in ("photo", "hand_copy"):
                continue
            if item.get("status", row["status"]) not in ("confirmed", "asserted"):
                state = "review_pointer"
            else:
                state = "direct_pointer" if resource_access(item) in DIRECT else "other_pointer"
            emit("cdli_" + kind, state)
    elif source == "ebl":
        for value in details.values():
            if not isinstance(value, dict):
                continue
            if value.get("http_status"):
                emit("ebl_detail", "http_" + str(value["http_status"]))
            elif value.get("public_inventory"):
                emit("ebl_detail", "listed_not_retrieved")
            elif value.get("api") or "public_inventory" in value:
                emit("ebl_detail", "not_listed")
            if value.get("archive"):
                emit("ebl_detail", "archive")
    elif source == "oracc" and details.get("edition_project"):
        emit("oracc_edition", "edition_project")


def states(coverage, classes):
    """Strongest applicable category first. Preserve overlaps in the long report."""
    count = len(coverage.positions)
    def mask(group, name):
        return coverage.accepted((group, name))

    def present(group, name):
        result = 0
        for bits in coverage.counts.get((group, name), {}).values():
            result |= bits
        return result

    def assign(pairs, default):
        values = [default] * count
        taken = 0
        for name, mask_value in pairs:
            todo = mask_value & ~taken
            taken |= todo
            # One conversion per state, not per tablet.
            for index, chunk in enumerate(todo.to_bytes((count + 7) // 8, "little")):
                while chunk:
                    lowest = chunk & -chunk
                    values[index * 8 + lowest.bit_length() - 1] = name
                    chunk ^= lowest
        return values

    text = [(k, mask("registered_absence", k)) for group, k in sorted(coverage.counts)
            if group == "registered_absence"]
    text.extend((name, coverage.states[name]) for name in ("numbered", "no_atf"))
    yield "registered_text", assign(text, "no_numbered_lines")
    yield "cdli_record", assign([
        ("redirect", mask("issue", "cdli_retirement_redirect")),
        ("current", mask("cdli", "current_match")),
        ("historical", present("source", "cdli"))], "not_observed")
    for field in ("cdli_photo", "cdli_hand_copy"):
        yield field, assign([(s, mask(field, s)) for s in ("direct_pointer", "other_pointer", "review_pointer")]
                            + [("indexed_unlocated", mask(field, "in_facet"))], "not_observed")

    matched = mask("source", "bdtns")
    yield "bdtns_detail", assign([
        ("matched", matched), ("empty_record", mask("issue", "empty_catalogue_record")),
        ("wrong_header", mask("issue", "bdtns_response_mismatch")),
        ("review", present("source", "bdtns")),
        *[(s, mask("bdtns_retrieval", s)) for s in ("parse_errors", "no_assignment", "not_cached")],
        ("identifier_only", present("identifier", "bdtns"))], "no_lead")
    # When several keys are supplied, a successful match need not exhaust them.
    yield "bdtns_uncached_lead", assign([("yes", mask("bdtns_retrieval", "not_cached"))], "none_recorded")
    direct = mask("ebl_detail", "http_200")
    absent = mask("ebl_detail", "http_404")
    yield "ebl_detail", assign([
        ("mixed_200_404", direct & absent), ("http_200", direct), ("http_404", absent),
        ("bulk_record", mask("ebl_detail", "listed_not_retrieved") & mask("source", "ebl_search")),
        ("listed_not_retrieved", mask("ebl_detail", "listed_not_retrieved")),
        ("not_listed", mask("ebl_detail", "not_listed")),
        ("identifier_only", present("identifier", "ebl"))], "no_lead")
    yield "oracc_record", assign([
        ("check_alignment", mask("issue", "oracc_low_overlap") | mask("issue", "oracc_seal_legend_conflict")),
        ("empty_edition", mask("issue", "empty_edition")),
        ("unreadable_edition", mask("issue", "unreadable_edition")),
        ("edition", mask("oracc_edition", "edition_project")),
        ("catalogue", present("source", "oracc"))], "not_observed")

    for label in FIELDS:
        observed = coverage.counts.get(tuple(label.split(".")), {})
        yield label, assign(((k, observed.get(k, 0)) for k in classes), "not_observed")


def save(directory, coverage, classes):
    """Matrix of individual Girsu IDs in the same order as the input population."""
    table = dict(states(coverage, classes))
    with (directory / "availability.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["source_id", *table])
        for pid, row in zip(coverage.positions, zip(*table.values(), strict=True), strict=True):
            writer.writerow([pid, *row])
