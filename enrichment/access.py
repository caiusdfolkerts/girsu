"""Classify where a resource link leads, independently of its subject and status."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from .common import read

FILES = re.compile(r"\.(?:jpg|jpeg|png|gif|tiff?|webp|jp2|ply|obj|glb|gltf|stl|ptm|rti)$", re.I)
SERVICE = {
    "www.limis.lt": "/api/media/",
    "img.rmo.nl": "/imageproxy/",
    "goskatalog.ru": "/muzfo-imaginator/rest/images/",
    "images.nypl.org": "/index.php",
    "images.collections.yale.edu": "/iiif/",
    "www.ebl.lmu.de": "/api/media/",
}
DIRECT = frozenset({"file", "image_service"})
IMAGES = frozenset({"photo", "hand_copy", "drawing", "image", "rendering", "model_3d"})
MARKER = re.compile(r"^(?:unpublished(?:\s+(?:un)?assigned)?(?:\s*\?)?|CDLI (?:Seals|School Texts)\b.*)$", re.I)


def resource_access(item):
    """Classify the target only. No implicit assertion that a URL returned HTTP 200."""
    parsed = urlsplit(item["url"])
    host, path = parsed.hostname, parsed.path
    kind = item["kind"]
    if re.search(r"\s", item["url"]) or (
            host == "cdli.earth" and re.fullmatch(r"/P[0-9]{6,}//P[0-9]{6,}", path)):
        return "invalid"
    if kind == "thumbnail":
        return "thumbnail"
    if host == "commons.wikimedia.org" and path.startswith("/wiki/File:"):
        return "record"
    if host == "media.githubusercontent.com" and path.endswith(".atf"):
        return "file"
    if host == "oracc.museum.upenn.edu" and re.fullmatch(r"/epsd2/P[0-9]{6,}", path):
        return "edition"
    if kind in IMAGES and FILES.search(path):
        return "file"
    if host == "zenodo.org" and "/files/" in path and path.endswith("/content"):
        return "file"
    if kind == "reflectance_transformation" and path.endswith(".xml"):
        return "manifest"
    if kind == "reflectance_transformation" and FILES.search(path):
        return "file"
    if kind in IMAGES and (host in SERVICE and path.startswith(SERVICE[host]) or
            host == "www.ebl.lmu.de" and re.fullmatch(r"/api/fragments/[^/]+/photo", path)):
        return "image_service"
    if parsed.fragment.startswith("page=") or host == "archive.org" and "/page/" in path:
        return "publication_page"
    if path.lower().endswith(".pdf"):
        return "document"
    if host == "cdli.earth":
        if "/reader/" in path:
            return "viewer"
        if path.startswith("/inscriptions/") and path.endswith("/atf"):
            return "atf"
    if host in {"sketchfab.com", "www.sketchfab.com"} or kind == "viewer_360":
        return "viewer"
    if path.startswith(("/recherche", "/search/", "/results.php")) and "/Record/" not in path:
        return "search"
    if host and host.endswith(".princeton.edu") and "search_field=" in parsed.query:
        return "search"
    if kind == "annotated_edition":
        return "edition"
    return "record"


def manuscript(row):
    return (str(row.get("entry_type")).casefold() == "unpublished"
            or re.search(r",\s+unpubl\. (?:ms\.|photos)|\[unpubl\. ms\. included in |"
                         r"Unveröff\. Habilitationsschrift",
                         row.get("citation", ""), re.I) is not None)


def manuscript_keys(folder):
    """Use the work record rather than a word in a published article's title."""
    for name in ("bdtns_works", "cdli_works"):
        path = folder / (name + ".jsonl.gz")
        if not path.exists():
            continue
        for row in read(path):
            if manuscript(row):
                yield row["key"]


def cdli_pointer(designation):
    """A P label, optionally repeated as the old UCLA catalogue link."""
    m = re.fullmatch(r"CDLI (P[0-9]{6,})(?: :: https?://cdli\.ucla\.edu/\1)?", designation or "")
    return m[1] if m else None


def citation_class(key, designation, manuscripts=(), *, role=None, publication_status=None):
    """Exclude placeholders when measuring bibliography coverage.

    A manuscript can have an exact locator without being a publication.
    Keep the locator but count manuscripts and catalogue labels separately.
    """
    s = (designation or "").strip()
    if not key and (MARKER.fullmatch(s) or cdli_pointer(s)):
        return "catalogue_label"
    if (publication_status or "").startswith("unpublished") or key in manuscripts or key in {
            "cdli:223528", "cdli:55946", "bdtns:B007159", "bdtns:B006479",
            "bdtns-abbrev:messaggeri-diss"} or re.search(
                r"\bunpubl?\.\s*(?:ms\.|\)|$)|\(unpublished\)", s, re.I):
        return "unpublished"
    return "reference"


def page_link(url):
    """A link to a specific digital leaf, without interpreting a printed page."""
    if not url:
        return False
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return False
    return bool(re.match(r"page=[1-9][0-9]*(?:&|$)", parts.fragment)
                or parts.hostname in ("archive.org", "www.archive.org")
                and re.search(r"/page/(?:n?\d+|[ivxlcdm]+)(?:/|$)", parts.path))


def scan_url(url):
    """A PDF or Internet Archive volume can have multiple page links."""
    if not url:
        return None
    if url.startswith("https://archive.org/details/"):
        return url.partition("/page/")[0]
    return re.sub(r"#page=\d+$", "", url)
