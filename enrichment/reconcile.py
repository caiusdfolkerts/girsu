"""Conservative effective statuses for lookup. Source observations stay intact."""
from __future__ import annotations

from collections import defaultdict
import csv
from functools import cache
from html import unescape
import re
from urllib.parse import quote, urlsplit
from .common import CONFIDENCE, ROOT, normalize, read, status_of

CONTEXT_SCOPES = frozenset({"collection", "edition", "inventory_range", "lot", "group"})
CITATION_CONTEXT = CONTEXT_SCOPES | {"group_reference", "comparative_reference",
    "historical_context", "catalogue label", "historical exclusion", "published_collection", "prepublication"}
# A registry can use different names for the same external service. Keep the
# native scheme in evidence and expose the common key for scoped searches.
SCHEMES = {"i3.mesopoil": "i3_mesopoil", "ybc": "yale_peabody", "oi": "isac_uuid",
           "penn_museum": "penn", "philadelphia": "penn", "isac": "isac_uuid"}
EMPTY = re.compile(r'^(?:\?+|[-—]+|unknown|n\.?n\.?|.*?\s[—–]\s*\??|Anonymous\s*\d*)$', re.I)
FIELDS = ("museum_no", "accession_no", "excavation_no")

# Only unambiguous single-key routes observed in the source catalogues.
# Keep the literal evidence unchanged. A resolver URL is not an HTTP check.
ROUTES = {
    "bdtns": (r"[0-9]{6}", "https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS="),
    "bm": (r"W_[0-9A-Za-z_-]+", "https://www.britishmuseum.org/collection/object/"),
    "louvre": (r"cl[0-9]{9}", "https://collections.louvre.fr/ark:/53355/"),
    "etcsri": (r"Q[0-9]{6}", "https://oracc.museum.upenn.edu/etcsri/"),
    "ebl": (r"[^\s/?#]+\.[^\s/?#]+", "https://www.ebl.lmu.de/library/"),
    "isac_uuid": (r"[a-fA-F0-9-]{36}", "https://isac-idb.uchicago.edu/id/"),
    "wikidata": (r"Q[1-9][0-9]*", "https://www.wikidata.org/wiki/"),
}


def identifier_url(scheme, item, status):
    if item.get("url") or status == "unresolved":
        return item.get("url")
    value = item["value"]
    if scheme in ("cdli", "cdli_former") and re.fullmatch(r"P[0-9]{6,}", value):
        return f"https://cdli.earth/artifacts/{int(value[1:])}"
    if scheme == "yale_peabody" and re.fullmatch(r"(?:YPM-BC-|BC[.-])[0-9]{6}", value):
        return "https://collections.peabody.yale.edu/search/Record/YPM-BC-" + value[-6:]
    if scheme in ROUTES:
        shape, route = ROUTES[scheme]
        if re.fullmatch(shape, value):
            return route + quote(value, safe=".-_")


def checked_envelope(key, fragment):
    """The flag on the specified eBL member, independent of how its number ends."""
    own = [m for group in fragment.get("join_groups", ()) for m in group if m.get("number") == key]
    return len(own) == 1 and own[0].get("envelope") is True and own[0].get("checked") is True


def scope_of(row):
    if row.get("source") == "ebl":
        keys = [x["value"] for x in row.get("identifiers", ()) if x["scheme"] == "ebl"]
        if len(keys) == 1 and checked_envelope(keys[0], row.get("details", {}).get(keys[0], {})):
            return "component"
    if (row.get("source") == "american_collections"
            and row.get("details", {}).get("described_part") == "envelope"):
        return "component"
    if (row.get("source") == "mkgh" and row.get("details", {}).get("component")
            and re.search(r"\.[ab]$", row.get("object", {}).get("museum_no", ""))):
        return "component"
    if row.get("source") == "american_isac" and any(
            item["kind"] == "component_scope" for item in row.get("issues", ())):
        return "component"
    return row.get("scope") or row.get("details", {}).get("scope") or "record"


def citation_scope(row, pub):
    """Distinguish a citation of an item from a history of its series or lot.

    The record and an individual citation can describe different things.
    In ITT a catalogue entry and a page on the inventory range can occur
    together. In Rouen a numbered edition occurs in a collection record.
    """
    scope = scope_of(row)
    source, role = row["source"], pub.get("type")
    if (source in ("cdli", "history") and row["source_id"] == "P406735"
            and pub.get("designation") == "cf. Jones's article in as 20 on the office of bazi."
            and not pub.get("reference")):
        # A comparison about the office. Nothing here says Jones saw
        # the Harvard tablet or discussed this particular text.
        return "comparative_reference"
    if source == "bdtns_remarks":
        if role == "collection_reference":
            return "collection"
        # These notes cite a different item for comparison or refer to
        # the remarks on that item. Other comparisons cite an article
        # which discusses the present tablet and should remain visible.
        if (row["source_id"], role, pub.get("key"), pub.get("reference")) in {
            ("P133112", "comparison", "bdtns:B000143", "06866"),
            ("P414550", "comparison", "bdtns:B000771", "177"),
            ("P315748", "comparison", "bdtns:B005848", "0215"),
            ("P133108", "remark_reference", "bdtns:B000814", "03912, remarks"),
            ("P499938", "remark_reference", "bdtns:B000814", "03912, remarks"),
        }:
            return "comparative_reference"
    if ((source == "istanbul_itt" and role == "inventory_history")
            or (source == "american_hoffman" and role == "catalogue_range")
            or (role == "inventory" and (source == "europe_rylands"
                or row.get("basis") == "inventory_range"))):
        # A range establishes the catalogue or acquisition that contains
        # the number. The same record may have an independent edition.
        return "inventory_range"
    if source == "europe_limis" and role == "collection_history":
        return "group"
    if source == "europe_rouen" and role == "edition" and pub.get("reference"):
        return "item"
    if source == "american_harvard_lot" and pub.get("reference") and pub.get("key"):
        return "item"
    if scope in ("record", "object", "edition_concordance") and pub.get("scope"):
        return pub["scope"]
    return scope


def weaker(a, b):
    return max(a, b, key=CONFIDENCE.index)


def registry_key(pid, scheme, value):
    scheme = SCHEMES.get(scheme, scheme)
    if scheme == "yale_peabody":
        value = value.removeprefix("YPM-").replace("BC.", "BC-")
    return pid, scheme, value


def credit_key(pid, url):
    """Same public record over HTTP or HTTPS. Never guess from a filename."""
    location = urlsplit(url)
    if location.scheme not in ("http", "https") or location.query or location.fragment:
        return
    if location.netloc == "www.britishmuseum.org":
        if m := re.fullmatch(r"/collection/object/(W_[A-Za-z0-9_-]+)", location.path):
            return registry_key(pid, "bm", m[1])
    if location.netloc == "collections.peabody.yale.edu":
        if m := re.fullmatch(r"/search/Record/(YPM-BC-\d{6})", location.path):
            return registry_key(pid, "yale_peabody", m[1])
    if location.netloc == "collections.louvre.fr":
        if m := re.fullmatch(r"/ark:/53355/(cl\d{9})", location.path):
            return registry_key(pid, "louvre", m[1])
    if location.netloc == "cdli.earth" and re.fullmatch(r"/P[0-9]{6,}", location.path):
        return registry_key(pid, "cdli", location.path[1:])


def cast_credit(item):
    return bool(re.search(r"\b(?:casts?|reproduction)\b", str(item.get("credit", "")), re.I))


def composite_key(pid, project, link):
    # ARMEP records the seal on a composite, never on a manuscript listing.
    seal = link.get("seal_id") if link["kind"] == "composite_id" else None
    return pid, project, link["kind"], link["target"], seal


class Cautions:
    """Gather only source-specific conflicts that affect a particular lookup."""
    def __init__(self):
        self.disputed = set()
        self.components = set()
        self.parallels = set()
        self.bm_conflicts = set()
        self.bm_case_keys = set()
        self.bm_case_warnings = set()
        self.uncertain = set()
        self.bad_inventory = set()
        self.louvre_labels = set()
        self.bad_excavation = set()
        self.bad_reference = set()
        self.crossed_aliases = set()
        self.disputed_editions = set()
        self.disputed_exemplars = set()
        self.disputed_proxies = {}
        self.legend_conflicts = set()
        self.seal_only = defaultdict(set)
        self.edition_links = set()
        self.text_reviews = {}
        self.carriers = {}
        self.bare_bm = {}
        self.casts = set()
        self.cast_credits = set()
        self.only_casts = set()
        self.specimens = defaultdict(dict)
        self.competing = set()
        self.disputed_locators = set()
        self.disputed_works = set()
        self.secondary = set()
        self.secondary_accession = set()
        self.mark_warnings = set()
        self.reviewed_sources = set()
        self.yrbc = {}
        self.reviewed_images = set()
        self.reviewed_headings = defaultdict(set)

    def register(self, row):
        pid = row["source_id"]
        provider = row["source"]
        if provider == "oracc":
            # ARMEP can proxy an edition from another ORACC project. Preserve
            # the distinction between the composite and each listed witness.
            for link in row.get("relations", ()):
                if link["kind"] in ("composite_id", "listed_exemplar") and link.get("project"):
                    status = status_of(row, link)
                    if status in ("candidate", "unresolved"):
                        key = composite_key(pid, link["project"], link)
                        self.disputed_proxies[key] = weaker(status, self.disputed_proxies.get(key, status))
        if provider == "cdli" and status_of(row) in ("confirmed", "asserted"):
            # A mistaken article heading can recur in other catalogues.
            # Register the warning before loading any aliases.
            from .publications import reviewed_heading
            for pub in row.get("publications", ()):
                if reviewed_heading(row, pub):
                    heading = pub["designation"]
                    self.bad_reference.update((pid, normalize(s)) for s in
                                              (heading, heading + " " + pub["reference"]))
            # A trailing "(casts)" can qualify only the last members of a
            # mixed list. Require a separate mark on every single member.
            marks = row.get("object", {}).get("museum_no", "").split(" & ")
            if all(re.fullmatch(r"[^&+]+ \(cast\)", s, re.I) for s in marks):
                self.only_casts.add(pid)
        if provider in ("relations", "relations_firth"):
            for item in row.get("relations", ()):
                if status_of(row, item) not in ("confirmed", "asserted"):
                    continue
                if item["kind"] == "cast_reference":
                    self.specimens[pid][item["target"]] = "cast"
                elif item["kind"] == "cast_group_member":
                    # Group membership alone says nothing about which
                    # specimen was copied. See Firth, Table 1, n. iv.
                    self.specimens[pid].setdefault(item["target"], "component")
        if provider == "reviewed" and (editions := row.get("details", {}).get("seal_only")):
            self.seal_only[pid].update(editions)
        if provider == "british_review" and any(
                item.get("unregistered") and item["status"] == "candidate" for item in row.get("identifiers", ())):
            key = registry_key(pid, "bm", row["details"]["cdli_link"])
            self.components.add(key)
            self.bm_conflicts.add(key)
        if provider == "bm" and (code := row.get("details", {}).get("component_registration")):
            key = registry_key(pid, "bm", code)
            self.components.add(key)
            if row["status"] in ("candidate", "unresolved"):
                self.disputed.add(key)
            elif row["status"] == "confirmed" and scope_of(row) == "component":
                self.bm_case_keys.add(key)
        # A specific museum or fragment record for one part can recur in
        # the general references of several catalogues on the combined P.
        # Restrict only the same foreign key, never the P or BDTNS number.
        if provider in ("bm", "ebl_search", "ebl", "louvre") and scope_of(row) == "component":
            for item in row.get("identifiers", ()):
                scheme = item["scheme"]
                if scheme in ("bm", "ebl", "louvre") and status_of(row, item) == "confirmed":
                    key = registry_key(pid, scheme, item["value"])
                    self.components.add(key)
                    if provider == "bm" and row.get("details", {}).get("case_link"):
                        self.bm_case_keys.add(key)
        if provider == "reviewed" and (q := row.get("details", {}).get("qualifications")):
            if text := q.get("object_text"):
                self.text_reviews[pid] = text
                if text.get("seal"):
                    self.carriers[pid, text["seal"]] = text["event"]
            if old := row["details"].get("yrbc"):
                self.yrbc[pid] = str(old)
            self.reviewed_sources.update((pid, name) for name in q.get("sources", ()))
            self.reviewed_images.update((pid, name) for name in q.get("resources", ()))
            self.reviewed_headings[pid].update(normalize(s) for s in q.get("headings", ()))
            self.bad_reference.update((pid, term) for term in self.reviewed_headings[pid])
            self.bad_inventory.update((pid, normalize(s)) for s in q.get("marks", ()))
            self.disputed.update(registry_key(pid, k, v) for k,v in q.get("identifiers", ()))
            self.disputed_locators.update((pid,k,normalize(v)) for k,v in q.get("references", ()))
            self.disputed_works.update((pid, k) for k in q.get("works", ()))
        if provider == "concordance":
            for item in row.get("details", {}).get("component_identifiers", ()):
                self.components.add(registry_key(pid, item["scheme"], item["value"]))
        if provider == "yale" and scope_of(row) == "cast":
            for item in row.get("identifiers", ()):
                if item["scheme"] == "yale_peabody":
                    key = registry_key(pid, item["scheme"], item["value"])
                    self.casts.add(key)
                    if status_of(row, item) in ("candidate", "unresolved"):
                        self.disputed.add(key)
        if provider == "bdtns":
            for item in row.get("resources", ()):
                if cast_credit(item) and (key := credit_key(pid, item.get("credit_url", ""))):
                    self.cast_credits.add((row.get("url"), key))
        for issue in row.get("issues", []):
            kind = issue["kind"]
            if provider == "concordance" and kind == "parallel_edition":
                self.parallels.add((pid, "bdtns", issue["bdtns"]))
            elif provider == "inventory_review" and kind == "disputed_mark":
                self.mark_warnings.add((pid, issue["provider"], issue["field"], normalize(issue["value"])))
            elif provider == "yale_delaporte" and kind in ("catalogue_scope", "louvre_catalogue_number_conflict"):
                if issue.get("url") and issue.get("value"):
                    for label in [issue["value"], *issue.get("related_labels", ())]:
                        self.louvre_labels.add((pid, issue["url"], label))
            elif provider == "paris_labels" and kind == "inventory_suffix" and issue.get("alternative"):
                self.bad_inventory.add((pid, normalize(issue["alternative"])))
            elif provider == "concordance" and kind == "competing_objects":
                self.competing.update((pid, item["bdtns"]) for item in issue["objects"]
                                      if item["status"] == "candidate")
            elif provider == "american_isac" and kind == "component_scope":
                for item in row.get("identifiers", ()):
                    if item["scheme"] in ("isac_uuid", "isac_irn"):
                        self.components.add(registry_key(pid, item["scheme"], item["value"]))
            elif provider == "american_isac" and kind in ("registration_disagreement", "redirect"):
                value = issue.get("value") or row.get("url", "").rsplit("/", 1)[-1]
                if re.fullmatch(r"[a-fA-F0-9-]{36}", value):
                    self.disputed.add((pid, "isac_uuid", value))
            elif provider == "concordance" and kind == "secondary_identifier_conflict":
                self.secondary.add(registry_key(pid, issue["scheme"], issue["value"]))
                if issue.get("accession_no"):
                    self.secondary_accession.add((pid, normalize(issue["accession_no"])))
            elif kind == "bm_link_inventory_conflict":
                destination = self.components if issue.get("component_registration_confirmed") else self.bm_conflicts
                destination.add((pid, "bm", issue["value"]))
            elif provider == "bm" and kind == "bm_accession_inventory_conflict":
                plain = issue["inventory_match"]
                self.bad_inventory.add((pid, normalize(issue["expected"])))
                self.bare_bm[pid] = normalize(issue["expected"])
                self.disputed.add((pid, "bm", plain["bm"]))
                self.disputed.add((pid, "ebl", "BM." + plain["museum_no"]))
            elif provider == "bm" and kind in ("bm_case_number_difference", "bm_case_unassigned"):
                self.bm_case_warnings.add((pid, issue["target"], issue["object"]))
            elif provider in {"bdtns", "bdtns_index"} and kind in {
                    "empty_catalogue_record", "cross_reference_conflict", "bdtns_response_mismatch"}:
                # Do not let an empty record or a stale P target function as
                # an accepted reverse identifier via a different provider.
                value = issue.get("value") or issue.get("requested")
                if value:
                    self.disputed.add((pid, "bdtns", value))
            elif (provider == "bdtns" and kind == "bdtns_assignment_conflict"
                  and row["status"] in ("candidate", "unresolved")):
                self.disputed.add((pid, "bdtns", issue["value"]))
            elif kind in ("cdli_primary_disagreement", "bm_cdli_pointer"):
                self.bad_reference.add((pid, normalize(issue["cited_as"])))
            elif kind == "factgrid_crossed_aliases":
                self.crossed_aliases.update((pid, row["url"], value) for value in issue["values"])
            elif kind in ("cdli_publication_reference_conflict", "disputed_publication"):
                ref = issue.get("reference") or issue.get("value")
                if ref and issue.get("key"):
                    self.disputed_locators.add((pid, issue["key"], normalize(str(ref))))
            elif provider == "reviewed" and kind == "royal_exemplar_conflict":
                self.disputed_exemplars.add((pid, issue["project"], issue["target"]))
            elif kind in ("oracc_low_overlap", "oracc_seal_legend_conflict"):
                if kind == "oracc_seal_legend_conflict":
                    self.legend_conflicts.add((pid, issue["value"]))
                self.disputed_editions.add((pid, issue["value"]))
                self.disputed.add(registry_key(pid, "oracc", issue["value"] + "/" + pid))
            elif provider == "cdli" and kind == "cdli_seal_assignment_conflict":
                self.carriers[issue["carrier"], issue["seal"]] = issue["link_id"]
            elif provider == "concordance" and kind == "bdtns_edition_review":
                self.edition_links.add((pid, issue["url"], issue["resource_kind"]))
            elif kind == "excavation_number_conflict":
                for value in (issue.get("value"), issue.get("competing")):
                    if isinstance(value, str) and value.strip():
                        self.bad_excavation.add((pid, normalize(value)))
            elif kind in ("cdli_inventory_conflict", "source_inventory_conflict") and issue.get("value"):
                # The same disputed inventory can recur under a designation,
                # collection alias, or an online catalogue's dotted key.
                value = issue["value"]
                for term in [value, *value.split(" = ")]:
                    self.bad_inventory.add((pid, normalize(term)))
            elif kind == "disputed_identifier":
                key = registry_key(pid, issue["scheme"], issue["value"])
                self.disputed.add(key)
                if provider == "ebl" and scope_of(row) == "component":
                    self.components.add(key)
            elif kind == "obsolete_project_link":
                match = re.search(r'MesopOil key ([0-9]+) returned HTTP 404', issue.get("detail", ""))
                if match:
                    self.disputed.add((pid, "i3_mesopoil", match[1]))
            elif provider == "ebl" and kind in ("absent_public_inventory", "api_not_found"):
                self.uncertain.add((pid, "ebl", issue["detail"]))
            elif provider == "ebl" and kind == "cdli_mismatch":
                self.disputed.add((pid, "ebl", issue["detail"].partition(" reports ")[0]))
        if provider == "ebl":
            for key, details in row.get("details", {}).items():
                if isinstance(details, dict) and details.get("http_status") == 200:
                    self.uncertain.discard((pid, "ebl", key))

    @classmethod
    def from_sources(cls, directory, *, include_concordance=True):
        checks = cls()
        patterns = ("cdli", "bm", "bm_components", "british_review",
                    "ebl", "ebl_search", "ebl_supplement", "louvre",
                    "specialist_mesopoil", "paris_*", "oracc", "reviewed", "yale*",
                    "bdtns", "bdtns_index", "edition_audit", "factgrid_aliases", "american_isac",
                    "inventory_review", "relations", "relations_firth")
        for pattern in patterns + (("concordance",) if include_concordance else ()):
            for path in sorted(directory.glob(pattern + ".jsonl.gz")):
                for row in read(path):
                    checks.register(row)
        # A reviewed objection to a keyed CDLI citation can recur as a
        # full unkeyed label, for instance in FactGrid. Only compare the
        # exact work and locator on the same P, never the number alone.
        cdli = directory / "cdli.jsonl.gz"
        if checks.disputed_locators and cdli.is_file():
            checks.qualify_labels(read(cdli))
        return checks

    def qualify_labels(self, records):
        relevant = {pid for pid, _, _ in self.disputed_locators}
        for row in records:
            pid = row["source_id"]
            if pid not in relevant:
                continue
            for pub in row.get("publications", ()):
                ref, label = pub.get("reference"), pub.get("designation")
                if label and ref and (pid, pub.get("key"), normalize(ref)) in self.disputed_locators:
                    self.bad_reference.add((pid, normalize(f"{label} {ref}")))

    def association(self, row):
        """A warning about the provider's own key also qualifies its dependent claims."""
        provider, pid = row["source"], row["source_id"]
        if provider == "specialist_armep":
            keys = row.get("identifiers", ())
            if len(keys) == 1 and keys[0].get("role") == "composite":
                return self.identifier(row, keys[0])[1]
        if provider == "date_lines" and pid in self.text_reviews:
            return weaker(row["status"], "candidate")
        if (provider == "specialist_seals"
                and (pid, row.get("details", {}).get("project")) in self.disputed_editions):
            return weaker(row["status"], "candidate")
        if ((pid, provider) in self.reviewed_sources and
                any(self.locator(row, p, "asserted") == "candidate" for p in row.get("publications", ()))):
            return weaker(row["status"], "candidate")
        scheme = None
        if provider in ("bdtns", "bdtns_index", "bdtns_remarks"):
            scheme = "bdtns"
        elif provider in ("ebl", "ebl_search", "ebl_media", "ebl_references"):
            scheme = "ebl"
        if scheme:
            keys = {i["value"] for i in row.get("identifiers", ()) if i["scheme"] == scheme}
            if provider == "bdtns_remarks" and (bid := row.get("details", {}).get("bdtns")):
                keys.add(bid)
            # A different valid member of a multi-key record must remain usable.
            if keys and all((pid, scheme, k) in self.disputed or (pid, scheme, k) in self.uncertain
                            for k in keys):
                return weaker(row["status"], "candidate")
        return row["status"]

    def scope(self, row):
        scope = scope_of(row)
        if row["source"] in ("bdtns", "bdtns_remarks", "bdtns_index") and scope == "record":
            codes = {i["value"] for i in row.get("identifiers", ()) if i["scheme"] == "bdtns"}
            if row["source"] == "bdtns_remarks" and (bid := row.get("details", {}).get("bdtns")):
                codes.add(bid)
            if len(codes) == 1:
                key = row["source_id"], "bdtns", next(iter(codes))
                if key in self.components:
                    return "component"
                if key in self.parallels:
                    return "parallel edition"
        return scope

    def identifier(self, row, item):
        scheme = SCHEMES.get(item["scheme"], item["scheme"])
        if scheme == "oracc" and not re.search(r'(?:^|/)[PQ][0-9]{6,}$', item["value"]):
            scheme = "oracc_project"
        key = registry_key(row["source_id"], scheme, item["value"])
        status = self.fragment_status(row, item, status_of(row, item))
        scope = item.get("scope") or scope_of(row)
        if row["source"] == "specialist_armep" and scheme == "armep" and item.get("role") == "composite":
            for link in row.get("relations", ()):
                if link["kind"] == "composite_id" and link["target"] == item["value"]:
                    status = weaker(status, self.relation(row, link))
        # A reviewed museum assignment can establish the very registration
        # whose automated association failed. Keep the original warning and
        # restrict the exception to the confirmed subject and historical key.
        review = row.get("details", {})
        reviewed_bm = (scheme == "bm" and row["source"] == "british_review"
                       and status == "confirmed" and item.get("source_object")
                       and item["source_object"] == review.get("linked_object")
                       and item["value"] == review.get("cdli_link"))
        if (key in self.disputed or key in self.uncertain or
                (key in self.bm_conflicts and key not in self.bm_case_keys and not reviewed_bm) or
                (row["source"] == "bdtns" and key in self.secondary) or
                (scheme == "ebl" and (key[0], normalize(key[2])) in self.bad_inventory)):
            status = weaker(status, "candidate")
        if key in self.components and scope != "historical":
            scope = "component"
        if key in self.parallels and scope == "record":
            scope = "parallel edition"
        if key in self.casts and scope == "record":
            scope = "cast"
        if scheme == "etcsri" and scope == "record":
            scope = "composite"
        if scope == "record" and (editions := self.seal_only.get(key[0])):
            if ((scheme == "oracc" and row["source"] == "oracc" and
                 any(item["value"] == project + "/" + key[0] for project in editions if "/" in project))
                    or (scheme == "cdli_inscription" and row["source"] == "cdli" and "cdli" in editions)):
                scope = "seal legend only"
        if self.disputed_text(row) and scope == "record":
            if scheme == "cdli_inscription" or (scheme == "oracc" and "/catalogue/" not in item["value"]):
                scope = "edition"
        return scheme, status, scope

    def relation(self, row, item):
        status = self.fragment_status(row, item, status_of(row, item))
        if row["source"] in ("oracc", "specialist_armep"):
            project = item.get("project")
            if row["source"] == "specialist_armep":
                # The proxy project is on the Q metadata for a composite
                # but on the link itself for an individual manuscript.
                owner = item["kind"] == "composite_id"
                proxy = row.get("details", {}).get("composite", {}) if owner else item
                project = proxy.get("edition_project")
                key = composite_key(row["source_id"], project, item)
                if warning := self.disputed_proxies.get(key):
                    status = weaker(status, warning)
            if (item["kind"] == "listed_exemplar"
                    and (row["source_id"], project, item["target"]) in self.disputed_exemplars):
                return weaker(status, "candidate")
        if item["kind"] in ("impression_of", "impressed_on") and self.carriers:
            carrier, seal = row["source_id"], item["target"]
            if item["kind"] == "impressed_on":
                carrier, seal = seal, carrier
            event = self.carriers.get((carrier, seal))
            if event and item.get("link_id") in (event, None):
                status = weaker(status, "candidate")
        if row["source"] == "bm" and item["kind"] == "case_of":
            for i in row.get("identifiers", ()):
                if (i["scheme"] == "bm_rdf" and
                        (row["source_id"], item["target"], i["value"]) in self.bm_case_warnings):
                    return weaker(status, "candidate")
        return status

    def fragment_status(self, row, item, status):
        key = item.get("ebl_number")
        if key and row["source"] == "ebl":
            value = (row["source_id"], "ebl", key)
            if value in self.disputed or value in self.uncertain:
                status = weaker(status, "candidate")
        return status

    def inventory(self, row, field, value):
        status = status_of(row)
        obj = row.get("object", {})
        # A printed designation or former number need not be the museum
        # mark. An absent inventory must not invalidate an independent name.
        if obj.get(field + "_status") in CONFIDENCE and (
                not obj.get(field) or normalize(obj[field]) == normalize(value)):
            status = weaker(status, obj[field + "_status"])
        if value.casefold() == "missing designation":
            return "unresolved"
        if value.strip().endswith("?"):
            status = weaker(status, "candidate")
        if (row["source_id"], row.get("source"), field, normalize(value)) in self.mark_warnings:
            status = weaker(status, "candidate")
        if (row["source"] == "bdtns" and field == "accession_no"
                and (row["source_id"], normalize(value)) in self.secondary_accession):
            status = weaker(status, "candidate")
        if field == "museum_no" and (row["source_id"], normalize(value)) in self.bad_inventory:
            status = weaker(status, "candidate")
        if field in ("museum_no", "other_inventory"):
            if row["source"] == "louvre" and (
                    (row["source_id"], row.get("url"), value) in self.louvre_labels or any(
                        i["kind"] == "possible_duplicate_mark" and i["value"] == value
                        for i in row.get("issues", ()))):
                status = weaker(status, "candidate")
            # A disputed barcode can also be given in a museum-number
            # equation. Do not propagate the dispute to the YBC mark alone.
            if "BC" in value or " = " in value:
                for part in value.split(" = "):
                    if m := re.fullmatch(r"(?:YPM[ -])?BC[ .-](\d{6})", part.strip()):
                        if (row["source_id"], "yale_peabody", "BC-" + m[1]) in self.disputed:
                            status = weaker(status, "candidate")
                    if len(value) != len(part) and (row["source_id"], normalize(part)) in self.bad_inventory:
                        status = weaker(status, "candidate")
        if field in ("excavation_no", "museum_no") and (row["source_id"], normalize(value)) in self.bad_excavation:
            status = weaker(status, "candidate")
        return status

    def label_status(self, pid, value, status):
        if (pid, normalize(value)) in self.bad_reference:
            return weaker(status, "candidate")
        return status

    def resource(self, row, item):
        return self.resource_claim(row, item)[0]

    def disputed_text(self, row):
        review = self.text_reviews.get(row["source_id"])
        return review is not None and ("sources" not in review or row["source"] in review["sources"])

    def resource_claim(self, row, item):
        status = status_of(row, item)
        scope = item.get("scope") or scope_of(row)
        if scope == "record" and row["source"] == "bdtns" and self.scope(row) == "parallel edition":
            scope = "parallel edition"
        pid = row["source_id"]
        if (scope == "record" and (editions := self.seal_only.get(pid))
                and item["kind"] in ("transliteration", "annotated_edition")):
            # BDTNS can cite both its own edition and an edition at ePSD2.
            # The latter's coverage applies only to that link.
            if ((row["source"] == "oracc" and item.get("project") in editions)
                    or (row["source"] == "cdli" and "cdli" in editions)
                    or (row["source"] == "bdtns" and "epsd2/admin/ur3" in editions
                        and item["url"] in (f"http://oracc.museum.upenn.edu/epsd2/{pid}",
                                            f"https://oracc.museum.upenn.edu/epsd2/{pid}"))):
                scope = "seal legend only"
        visual = item.get("kind") in ("image", "photo", "hand_copy", "drawing", "3d_model")
        if (scope == "record" and visual and pid in self.only_casts
                and row["source"] in ("cdli", "cdli_media", "bdtns")):
            scope = "cast"
        if self.disputed_text(row) and item.get("kind") in (
                "transliteration", "translation", "annotated_edition", "seal_transliteration", "glossary"):
            # Keep the electronic witness and its credit under the issuing P.
            # Its attribution to the physical object is the disputed claim.
            if row["source"] in ("cdli", "oracc", "history", "relations_ast_cdli", "relations_ast_bdtns"):
                status = weaker(status, "candidate")
            elif row["source"] == "bdtns" and (item["kind"] == "seal_transliteration" or
                    urlsplit(item["url"]).hostname == "oracc.museum.upenn.edu"):
                status = weaker(status, "candidate")
        if row["source"] == "bdtns":
            # A BDTNS record can list several P numbers. The credit on an
            # individual image may concern a different member of that group.
            if visual and any(i["scheme"] == "bdtns" and (pid, i["value"]) in self.competing
                              for i in row.get("identifiers", ())):
                status = weaker(status, "candidate")
            if (pid, item["url"].rsplit("/", 1)[-1]) in self.reviewed_images:
                status = weaker(status, "candidate")
            if (pid, item["url"], item.get("kind")) in self.edition_links:
                status = weaker(status, "candidate")
            redirected = row.get("details", {}).get("redirected_p_ids", {})
            if cast_credit(item) and scope == "record":
                scope = "cast"
            for url in (item["url"], item.get("credit_url", "")):
                if key := credit_key(pid, url):
                    if key in self.disputed or key in self.secondary:
                        status = weaker(status, "candidate")
                    if (scope == "record" and visual
                            and (key in self.casts or (row.get("url"), key) in self.cast_credits)):
                        scope = "cast"
                    if key in self.components and scope == "record":
                        scope = "component"
                dest = urlsplit(url)
                if dest.hostname not in ("cdli.earth", "oracc.museum.upenn.edu"):
                    continue
                for other in re.findall(r"/(P[0-9]{6,})(?=/|$)", dest.path):
                    if other != pid and not (dest.hostname == "cdli.earth" and redirected.get(other) == pid):
                        status = weaker(status, "candidate")
            if scope == "record" and visual and pid in self.specimens:
                # Only a whole named inventory in this credit or a single
                # named member in the source record can identify a specimen.
                groups = re.findall(r"\(([^()]+)\)", item.get("credit", "") + " " + item.get("label", ""))
                mark = row.get("object", {}).get("museum_no")
                matches = [s for s in groups if s in self.specimens[pid]]
                if len(matches) == 1:
                    scope = self.specimens[pid][matches[0]]
                elif not groups and mark in self.specimens[pid]:
                    scope = self.specimens[pid][mark]
        if row["source"] in ("oracc", "specialist_seals"):
            project = item.get("project") or row.get("details", {}).get("project")
            if (row["source"] == "oracc" and scope == "composite"
                    and (pid, project, item.get("target")) in self.disputed_exemplars):
                status = weaker(status, "candidate")
            if (row["source_id"], project) in self.disputed_editions:
                status = weaker(status, "candidate")
        if (row["source"] == "literature_pages" and item["kind"] == "publication_scan"
                and str(item.get("publication_id")) == "17906" and item.get("reference")):
            # ITT II page links here are derived from the text number.
            # An independently read printed page has its own evidence.
            if (pid, "cdli:17906", normalize(str(item["reference"]))) in self.disputed_locators:
                status = weaker(status, "candidate")
        return status, scope

    def locator(self, row, pub, status, *, navigation_key=None):
        ref = pub.get("reference")
        # A reviewed omission can concern the whole reference to a volume,
        # including a bare key, without discrediting identically named volumes.
        if any((row["source_id"], k) in self.disputed_works for k in (pub.get("key"), navigation_key) if k):
            return weaker(status, "candidate")
        if review := self.text_reviews.get(row["source_id"]):
            if pub.get("key") in review["works"] or navigation_key in review["works"]:
                return weaker(status, "candidate")
        if ref and (bare := self.bare_bm.get(row["source_id"])):
            # A disputed catalogue lookup can recur as a CBT reference.
            # Do not strip the letter from a corroborated, suffixed mark.
            if normalize(str(ref).removesuffix(" (catalogue)")) == bare:
                return weaker(status, "candidate")
        # A printed edition can either give the full label or separate the
        # series from the item number. Require the exact reviewed combination.
        if names := self.reviewed_headings.get(row["source_id"]):
            label = pub.get("designation") or ""
            if normalize(label) in names or ref and normalize(f"{label} {ref}") in names:
                return weaker(status, "candidate")
        if ref:
            # A Louvre bibliography row has an occurrence key and a
            # separate navigation key based on the literal citation.
            term = normalize(str(ref))
            for key in (pub.get("key"), navigation_key):
                if key and (row["source_id"], key, term) in self.disputed_locators:
                    return weaker(status, "candidate")
        return status


def object_labels(row, cautions):
    """Report source inventory strings and only explicitly identified components."""
    source = row["source"]
    obj = row.get("object", {})
    for field in FIELDS:
        value = obj.get(field)
        if not value or not isinstance(value, str) or EMPTY.fullmatch(value):
            continue
        status = cautions.inventory(row, field, value)
        yield field, value, status
        if (field == "museum_no" and source in ("bm", "british_review")
                and re.fullmatch(r'\d+(?:,?[a-zA-Z])?', value)):
            yield "bm_inventory", "BM " + value, status
    details = row.get("details", {})
    if source == "factgrid":
        for value in details.get("aliases", ()):
            if isinstance(value, str) and value.strip():
                status = cautions.inventory(row, "museum_no", value)
                status = weaker(status, cautions.inventory(row, "factgrid_alias", value))
                if (row["source_id"], row.get("url"), value) in cautions.crossed_aliases:
                    status = weaker(status, "candidate")
                yield "factgrid_alias", value, status
        if details.get("label"):
            yield "factgrid_label", details["label"], cautions.inventory(row, "museum_no", details["label"])
    if source == "louvre":
        if details.get("metadata_url") and details["metadata_url"] == row.get("url", "") + ".json":
            yield "metadata_url", details["metadata_url"], row["status"]
        for number in details.get("numbers", ()):
            if number.get("value") and number["value"] not in (obj.get(k) for k in FIELDS):
                yield "louvre_inventory", number["value"], cautions.inventory(row, "museum_no", number["value"])
    if source == "oracc":
        # Combined edition / inventory strings can repeat the disputed
        # heading in a longer form. Leave unrelated catalogue fields alone.
        status = row["status"]
        if cautions.text_reviews.get(row["source_id"], {}).get("conflicting_catalogue"):
            status = weaker(status, "candidate")
        if details.get("designation"):
            heading = details["designation"]
            parts = heading.split(" = ")
            label = weaker(status, cautions.inventory(row, "museum_no", heading))
            if len(parts) > 1 and any((row["source_id"], i["value"]) in cautions.competing
                                      for i in row.get("identifiers", ()) if i["scheme"] == "bdtns"):
                label = weaker(label, "candidate")
            yield "designation", heading, label
        if isinstance(details.get("publication_history"), str):
            yield "publication_history", details["publication_history"], status
        if " = " in obj.get("museum_no", ""):
            for value in obj["museum_no"].split(" = "):
                if value and not EMPTY.fullmatch(value):
                    yield "museum_no", value, cautions.inventory(row, "museum_no", value)
    if source == "girsu":
        for key, value in details.get("catalogue", {}).items():
            if key in ("designation", "museum_number", "publication_number") and value and not EMPTY.fullmatch(value):
                yield key, value, cautions.inventory(row, "museum_no" if key == "museum_number" else key, value)
    if source == "ebl":
        statuses = {i["value"]: cautions.identifier(row, i)[1]
                    for i in row.get("identifiers", []) if i["scheme"] == "ebl"}
        for number, item in details.get("objects", {}).items():
            for field in FIELDS:
                if value := item.get(field):
                    yield field, value, weaker(statuses.get(number, "candidate"), cautions.inventory(row, field, value))
    if value := row.get("designation"):
        if not EMPTY.fullmatch(value):
            yield "designation", value, cautions.inventory(row, "museum_no", value)


def identifier_labels(scheme, item, status):
    value = item["value"]
    # A bare project path is membership, not a document identifier.
    if scheme == "oracc_project":
        return
    yield scheme, value, status
    if scheme == "bdtns" and re.fullmatch(r'[0-9]{6}', value):
        yield scheme, "BDTNS " + value, status
    if scheme == "ucla_ark":
        yield scheme, "ark:/" + value, status
    if scheme == "yale_peabody":
        if value.startswith("YPM-BC-"):
            yield scheme, value[4:], status
        elif re.fullmatch(r"BC[.-][0-9]{6}", value):
            yield scheme, "YPM-BC-" + value[-6:], status


def publication_identifier(url):
    """Persistent work identifiers carried in a publication URL."""
    for scheme, pattern in (
            ("doi", r"https?://(?:dx\.)?doi\.org/(10\.\d{4,9}/[^?#\s]+)"),
            ("jstor", r"https?://(?:www\.)?jstor\.org/stable/(\d+)"),
            ("handle", r"https?://hdl\.handle\.net/(\d+(?:\.\d+)*/[^?#\s]+)")):
        if match := re.fullmatch(pattern, url, re.I):
            return scheme, match[1]


def louvre_links(citation):
    """Extract the institution's final 'Disponible sur' field, keeping host scope."""
    tail = unescape(citation).rpartition(", Disponible sur : ")[2].strip().strip("<>")
    if not re.fullmatch(r"https?://[^\s<>\\]+", tail):
        return
    host = urlsplit(tail).hostname
    scope = "work"
    if host == "www.jstor.org" and publication_identifier(tail):
        kind = "digital_library"
    elif host in {"archive.org", "bibliotheque-numerique.inha.fr"}:
        kind = "publication_scan"
        if "», dans " in citation:
            scope = "host"
    elif host == "sepoa.fr":
        kind, scope = "issue_pdf", "host"
    elif tail == "https://www.archaeopress.com/Archaeopress/download/9781805830245":
        kind, scope = "book_pdf", "host"
    elif host == "orbi.uliege.be" and tail.endswith(".pdf"):
        kind = "article_pdf"
    elif host in {"opendata.uni-halle.de", "shs.hal.science"}:
        kind = "repository"
        if host == "opendata.uni-halle.de":
            scope = "unverified"
    else:
        return
    yield dict(kind=kind, url=tail, scope=scope, status="asserted", via="Louvre bibliography")


@cache
def page_roles():
    """The work a page describes and the work one can read there may differ."""
    roles = {}
    with (ROOT / "acquire/work_pages.tsv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            pair = row["key"], row["url"]
            if (pair in roles or not row["basis"] or row["role"] not in {"work", "host", "authority"}
                    or (row["role"] == "authority") != (not row["kind"])):
                raise ValueError(f"Invalid publication page assessment for {pair}")
            roles[pair] = row
    return roles


def page_scope(key, url, scope):
    page = page_roles().get((key, url))
    if not page:
        return "authority"
    return scope if page["role"] == "work" else page["role"]


def publication_links(data):
    """Keep pointers to the publication separate from its catalogue record."""
    for link in data.get("links", ()):
        if isinstance(link, dict) and link.get("check", {}).get("http_status") in (404, 410):
            yield dict(link, scope="historical")
        else:
            yield link
    if (data.get("key") or "").startswith("louvre:") and data.get("citation"):
        yield from louvre_links(data["citation"])
    if (data.get("key") or "").startswith("ebl:") and (address := data.get("document_url")):
        # eBL supplies its own bibliography record as well as a document URL.
        host = urlsplit(address).hostname
        access = {"www.smb.museum": "repository", "www.jstor.org": "digital_library",
                  "books.google.com": "digital_library", "cdli.earth": "article"}.get(host)
        if access:
            yield dict(kind=access, url=address, scope="work", status="asserted",
                       via="eBL document_url")
    if data.get("key") == "bm:bibliography:8330" and data.get("edition_url"):
        yield dict(kind="bookseller_record", url=data["edition_url"],
                   scope="work", status="asserted", via="edition_url")
    if (page := data.get("work_url")) and page.endswith(".pdf") and page.startswith("https://"):
        yield dict(kind="article_pdf", url=page, scope="work", status="asserted")
    url = data.get("how_published", "")
    if data.get("source") != "cdli" or not re.fullmatch(r"https?://[^\s<>\\]+", url):
        return
    host = urlsplit(url).hostname
    scope, status = "work", "asserted"
    if identified := publication_identifier(url):
        scheme, value = identified
        kind = {"doi": "doi", "jstor": "digital_library", "handle": "repository"}[scheme]
        # A reviewed external key overrides an inconsistent free-text route.
        # CDLI 19330 has this problem. The literature record explains it.
        keys = {i["value"].casefold() for i in data.get("identifiers", ())
                if i.get("scheme") == scheme and i["status"] in ("asserted", "confirmed")}
        if keys and value.casefold() not in keys:
            status = "candidate"
    elif host in {"archive.org", "web.archive.org", "digi.ub.uni-heidelberg.de", "etana.org"}:
        kind = "publication_scan"
    elif host == "digitalcommons.andrews.edu":
        kind = "repository"
    elif host == "cdli.earth" and urlsplit(url).path.startswith("/articles/"):
        kind = "article"
    elif host in {"cdli.ucla.edu", "cdli.mpiwg-berlin.mpg.de", "comptabilites.revues.org", "oi.uchicago.edu"}:
        kind, scope = "publication", "historical"
    else:
        # Includes an auction lot and a library redirect of unknown scope.
        return
    yield dict(kind=kind, url=url, scope=scope, status=status, via="CDLI how_published")


def work_terms(data, status, scope):
    """Authoritative work search terms. An ISSN remains scoped to its serial."""
    for name in ("bibtexkey", "title", "citation", "designation", "doi", "isbn", "issn", "abbreviation"):
        value = data.get(name)
        for label in value if isinstance(value, list) else [value]:
            if isinstance(label, str) and label.strip():
                yield name, label, status, "journal" if name == "issn" else scope
    for item in data.get("identifiers", ()):
        if item.get("value"):
            level = weaker(status, item.get("status", status))
            extent = item.get("scope", scope)
            if item["scheme"] == "publication_page" and data.get("source") == "bibliography":
                extent = page_scope(data["key"], item["value"], extent)
            yield item["scheme"], str(item["value"]), level, extent
            if item["scheme"] == "publication_page" and (identifier := publication_identifier(item["value"])):
                yield *identifier, level, extent
    for link in publication_links(data):
        if not isinstance(link, dict) or not (url := link.get("url")):
            continue
        if link.get("kind") not in {"article", "article_pdf", "book_pdf", "digital_library", "doi", "issue_pdf",
                                   "iiif_manifest", "publication", "publication_scan", "repository"}:
            continue
        level = weaker(status, link.get("status", "asserted"))
        extent = link.get("scope", scope) if scope == "work" else scope
        if identifier := publication_identifier(url):
            yield *identifier, level, extent
        if link.get("kind") != "doi":
            yield "publication_page", url, level, extent


def locator_map(rows):
    """Use only the same P number and the whole CDLI work-plus-text label."""
    found = defaultdict(set)
    for row in rows:
        if row["source"] != "cdli" or scope_of(row) == "historical":
            continue
        for pub in row.get("publications", ()):
            label, ref = pub.get("designation"), pub.get("reference")
            if (label and ref and re.fullmatch(r'0*[1-9]\d*[a-zA-Z]?', ref)
                    and status_of(row, pub) in ("confirmed", "asserted")
                    and pub.get("reference_status") not in ("candidate", "unresolved")):
                found[normalize(label + " " + ref)].add(pub["key"])
    return {k:next(iter(keys)) for k,keys in found.items() if len(keys) == 1}
