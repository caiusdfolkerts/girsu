"""Compact, evidence-linked digital resources for a single catalogue record."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from .access import page_link
from .common import compact, encode, status_of
from .reconcile import credit_key, registry_key


# File-level diagnostics and derivative thumbnails remain in the full evidence.
_DETAILS = {
    "kind", "url", "status", "scope", "access", "evidence", "credit", "face", "faces",
    "created", "modified", "metadata_sources", "collection_notices", "http",
    "rdf_bytes", "rdf_created", "rdf_height", "rdf_width", "rdf_type", "rdf_url",
    "file_page_revision", "file_page_sha256", "retrieved", "thumbnail_url",
    "thumbnails", "display",
}

# Descriptions of an envelope, detail or seal may say nothing about the
# photographed side. Preserve explicit partial views without expanding them.
_FACE = re.compile(r"(?:part of )?(?:obverse|reverse|(?:left|right|top|bottom)(?: edge)?)(?: detail)?")
_EDGE = re.compile(r"left|right|top|bottom")


def named_faces(label):
    """Return only named surfaces, preserving the source's qualifiers."""
    parts = re.split(r", | and ", label.removesuffix(" edges"))
    if label.endswith(" edges"):
        if not _EDGE.fullmatch(parts[-1]):
            return []
        parts = [part + " edge" if _EDGE.fullmatch(part) else part for part in parts]
    return parts if all(_FACE.fullmatch(part) for part in parts) else []


def ink_detail(data, details):
    """A Yale caption crop belongs only to its own IIIF canvas and image."""
    if (data.get("kind") == "photo" and data.get("canvas")
            and data["canvas"] == details.get("caption_canvas")
            and data["url"].endswith("/full/full/0/default.jpg")):
        base = data["url"].removesuffix("/full/full/0/default.jpg")
        crop = details.get("ink_detail_url")
        if crop and crop.startswith(base + "/pct:"):
            return crop


def glossary_pages(row, item):
    """Only later leaves carrying an annotation for this AST entry."""
    from .acquire.relations_ast_index import FILES, url
    group = row["source"].removeprefix("relations_ast_")
    volume, pages = item.get("volume"), item.get("pdf_pages")
    if (item.get("verification") != "exact record annotations" or item.get("scope") != "historical"
            or type(volume) is not int or not 0 < volume < len(FILES[group])
            or not isinstance(pages, list) or len(pages) < 2):
        return
    last = FILES[group][volume].pages
    if (any(type(n) is not int or not 1 < n <= last for n in pages)
            or any(a >= b for a, b in zip(pages, pages[1:]))
            or item["url"] != url(group, volume, pages[0])):
        return
    entry = item.get("edition_entry")
    entries = row.get("details", {}).get("entries", ())
    if (not entry or group == "cdli" and entry != row.get("source_id")
            or not any(e.get("identifier") == entry for e in entries)):
        return
    for page in pages[1:]:
        yield url(group, volume, page)


def rt19_reader(row, item):
    """The French translation can start on the leaf after the cuneiform."""
    from .acquire.istanbul_rt19 import IMAGES, PAGES, SCAN
    if item["kind"] not in ("cuneiform_type", "hand_copy", "translation"):
        return
    details = row.get("details", {})
    leaf = details.get("archive_leaf")
    page = next((p for p, n in PAGES.items() if n == leaf), None)
    if (not page or details.get("archive_scan_sha256") != IMAGES[page]
            or row.get("url") != f"{SCAN}#page={leaf}"):
        return
    reader = "https://archive.org/details/recueildetravaux00mas/page/n{}/mode/1up"
    if details.get("archive_reader") != reader.format(leaf - 1):
        return
    if item["kind"] == "translation" and details.get("translation_url"):
        if item["url"] != details["translation_url"]:
            return
        leaf = PAGES.get(details.get("translation_page"))
    if leaf and item["url"] == f"{SCAN}#page={leaf}":
        return reader.format(leaf - 1)


def routes(row, data, access):
    """Include exact digital leaves, preserving the full fragment or scan path."""
    if access == "invalid":
        return
    if (access in ("atf", "edition", "image_service", "manifest", "thumbnail", "viewer")
            or page_link(data["url"])
            or access == "file" and data["kind"] in (
                "photo", "hand_copy", "drawing", "image", "rendering", "model_3d")
            or data["kind"] == "info" and row["source"] == "cdli_media" and data.get("reader")):
        yield "url", data["url"]
    if data["kind"] == "glossary" and row["source"] in ("relations_ast_cdli", "relations_ast_bdtns"):
        for address in glossary_pages(row, data):
            yield "glossary_page", address
    if row["source"] == "istanbul_rt19" and (reader := rt19_reader(row, data)):
        yield "archive_reader", reader
    if data.get("reader") and data["reader"] != data["url"]:
        yield "reader", data["reader"]
    if data.get("display"):
        yield "display_url", data["display"]["url"]
    for light in data.get("alternate_lighting", ()):
        yield "alternate_lighting", light["url"]
    if row["source"] == "yale" and (crop := ink_detail(data, row.get("details", {}))):
        yield "ink_detail_url", crop


def _resource(row):
    data = row["data"]
    item = {key: value for key, value in data.items() if key not in _DETAILS}
    item.update(kind=row["kind"], access=row["access"], url=row["url"],
                status=row["status"], scope=row["scope"])
    if not row["url"] or row["access"] == "invalid" or any(c.isspace() for c in row["url"]):
        item.update(url_literal=data["url"], access="invalid", url=None,
                    status=status_of(row, {"status": "candidate"}))
    if data.get("evidence"):
        item["source_evidence"] = data["evidence"]
    if data.get("access") and data["access"] != row["access"]:
        item["access_note"] = data["access"]
    if data.get("credit"):
        credit = data["credit"]
        item["credits"] = [credit] if isinstance(credit, str) else credit
    if item.get("museum_credit") == data.get("credit"):
        item.pop("museum_credit", None)
    if data.get("faces"):
        item["faces"] = data["faces"]
    if data.get("face_status") == "candidate" and data.get("face"):
        # A catalogue tab can label one file as two different surfaces.
        item["face_label"] = data["face"]
    elif data.get("face"):
        faces = named_faces(data["face"])
        if "faces" in item or len(faces) != 1:
            item["face_label"] = data["face"]
        if faces:
            item.setdefault("faces", faces)
    if ("faces" not in item and data.get("face_status") != "candidate"
            and row["kind"] in ("photo", "hand_copy", "drawing")):
        # Some checked plate indexes express the photographed or copied faces as scope.
        label = (data.get("scope") or "").removeprefix("tablet, ")
        faces = named_faces(label)
        if faces:
            item["faces"] = faces
    if data.get("display"):
        item["display_url"] = data["display"]["url"]
    for key in ("record_url", "reader"):
        if key in item and item[key] == row["url"]:
            del item[key]
    return compact(item)


def _catalogue_link(row, pid, identifiers):
    """Keep distinct destinations, including possible matches and search results."""
    if row["kind"] != "external_record" or not row["url"] or row["access"] == "invalid":
        return False
    if any(row["data"].get(key) for key in ("credit", "credit_url", "rights", "rights_url")):
        return False
    if (row["evidence_id"], row["url"], row["status"], row["scope"]) in identifiers:
        return True
    target = urlsplit(row["url"])
    return (target.hostname == "cdli.earth" and target.path == f"/{pid}"
            and not target.query and not target.fragment
            and row["status"] in ("asserted", "confirmed") and row["scope"] == "record"
            and row["data"].get("label") == f"CDLI {pid}")


def resources(record):
    """Combine equal displayed claims without collapsing e.g. two plates at one URL."""
    identifiers = {(i["evidence_id"], i["url"], i["status"], i["scope"])
                   for i in record.get("identifiers", ()) if i.get("url")}
    # CDLI cites collection notices separately from the terms on the asset.
    # Keep the catalogue scope even when a notice names a specific licence.
    notices = {}
    for collection in record.get("collections", ()):
        terms = compact({k: collection["data"].get(k)
                         for k in ("license_attribution", "license_id", "license_comment")})
        if terms:
            key = collection["collection_id"]
            notices[key] = dict(collection_id=key, snapshot=collection["snapshot"],
                                collection=collection["name"], **terms)
    crops, models, inventories, parts, fragments, rt19 = {}, {}, {}, {}, {}, {}
    for evidence in record.get("evidence", ()):
        if evidence.get("source") in ("ebl", "ebl_search", "ebl_media"):
            keys = {i["value"] for i in evidence["data"].get("identifiers", ()) if i["scheme"] == "ebl"}
            if len(keys) == 1:
                fragments[evidence["id"]] = next(iter(keys))
        if evidence.get("source") == "bdtns" and evidence.get("scope") == "component":
            inventories[evidence["id"]] = evidence["data"].get("object", {}).get("museum_no")
        if evidence.get("source") == "concordance":
            for i in evidence["data"].get("details", {}).get("component_identifiers", ()):
                if i.get("inventory"):
                    parts[registry_key(record["source_id"], i["scheme"], i["value"])] = i["inventory"]
        if evidence.get("source") == "sketchfab":
            details = evidence["data"].get("details", {})
            model = compact({k:details.get(k) for k in (
                "model_title", "published", "vertices", "scanner", "api_record", "publisher")})
            # Mesh faces are not surfaces of the tablet.
            if details.get("faces"):
                model["mesh_faces"] = details["faces"]
            models[evidence["id"], evidence["data"].get("url")] = model
        if evidence.get("source") == "yale":
            crops[evidence["id"]] = evidence["data"].get("details", {})
        if evidence.get("source") == "istanbul_rt19":
            rt19[evidence["id"]] = evidence["data"]
    grouped = {}
    for row in record["resources"]:
        if _catalogue_link(row, record["source_id"], identifiers):
            continue
        item = _resource(row)
        if row["evidence_id"] in rt19 and (reader := rt19_reader(rt19[row["evidence_id"]], item)):
            item["archive_reader"] = reader
        if row["evidence_id"] in fragments:
            item.setdefault("ebl_number", fragments[row["evidence_id"]])
        if row.get("source") == "bdtns" and item["scope"] == "component":
            route = item.get("credit_url") or item.get("url") or ""
            if mark := inventories.get(row["evidence_id"]) or parts.get(credit_key(record["source_id"], route)):
                item.setdefault("component", mark)
        if row.get("source") == "cdli_media":
            cited = [notices[key] for key in row["data"].get("collection_notices", ()) if key in notices]
            if cited:
                item["collection_notices"] = cited
        if item["kind"] == "model_3d" and (model := models.get((row["evidence_id"], row["url"]))):
            item["model"] = model
        if row["evidence_id"] in crops and item.get("url"):
            if crop := ink_detail(item, crops[row["evidence_id"]]):
                item["ink_detail_url"] = crop
        key = encode(item)
        if key not in grouped:
            grouped[key] = dict(item, evidence=set())
        grouped[key]["evidence"].add(row["evidence_id"])
    for item in grouped.values():
        item["evidence"] = sorted(item["evidence"])
    return list(grouped.values())
