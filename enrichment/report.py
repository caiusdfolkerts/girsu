"""Reproduce the coverage tables and issue register from the assembled catalogue.

All measurements here count distinct P numbers. A face, variant spelling,
second collection or repeated edition never adds to the corpus denominator.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from urllib.parse import urlsplit

from .access import DIRECT, IMAGES, page_link
from . import availability
from .common import CONFIDENCE, read, write
from .reconcile import CITATION_CONTEXT, weaker
from .resources import named_faces

# Only institutional object and IIIF links in the named primary or registry
# datasets. An unlinked printed inventory or a museum's collection page does
# not qualify. Some British Museum links are explicitly historical RDF URIs.
OBJECT_LINKS = {
    "bm": {"www.britishmuseum.org"}, "louvre": {"collections.louvre.fr"},
    "american_isac": {"isac-idb.uchicago.edu"}, "carmentis": {"carmentis.kmkg-mrah.be"},
    "british_review": {"www.britishmuseum.org"},
    "yale": {"manifests.collections.yale.edu"}, "american_met": {"www.metmuseum.org"},
    "pushkin": {"cuneiform.pushkinmuseum.art"}, "europe_rmo": {"hdl.handle.net"},
    "mkgh": {"www.mkg-hamburg.de"}, "ashmolean": {"collections.ashmolean.org"},
    "walters": {"art.thewalters.org"}, "geneva": {"www.mahmah.ch"},
    "rmo": {"www.rmo.nl", "hdl.handle.net"}, "nypl": {"digitalcollections.nypl.org"},
    "american_congress": {"www.loc.gov"},
    "princeton": {"findingaids.princeton.edu"},
    "istanbul_toledo": {"emuseum.toledomuseum.org"},
    "europe_limis": {"www.limis.lt"}, "europe_mnw": {"cyfrowe.mnw.pl"},
}
HISTORY = {"historical", "historical_context"}
CONTEXT = CITATION_CONTEXT
ATF_STATES = ("numbered", "no_numbered_lines", "no_atf")
CLASSES = (*CONFIDENCE, "historical", "context")


def tabulate(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def category(status, scope):
    if scope in HISTORY:
        return "historical"
    if scope in CONTEXT:
        return "context"
    return status


class Coverage:
    """Small bitsets allow overlaps to be counted without per-tablet joins."""
    def __init__(self, tablets):
        self.positions = {}
        self.states = Counter()
        for i, (pid, state) in enumerate(tablets):
            self.positions[pid] = i
            self.states[state] |= 1 << i
        self.all = (1 << len(self.positions)) - 1
        self.counts = defaultdict(Counter)
        self.rows = Counter()

    def add(self, group, name, bit, status, scope="record"):
        label = (group, name)
        self.counts[label][category(status, scope)] |= bit
        self.rows[label] += 1

    def accepted(self, label):
        values = self.counts.get(label, Counter())
        return values["confirmed"] | values["asserted"]

    def groups(self, label):
        # The strongest qualifying observation for each P. Context-only and
        # historical-only are tails, even if an old record matched exactly.
        left = self.all
        for key in CLASSES:
            bits = self.counts[label][key]
            yield (bits & left).bit_count()
            left &= ~bits
        yield left.bit_count()

    def summary(self):
        for label in sorted(self.counts):
            group, name = label
            bits = self.accepted(label)
            yield [group, name, self.rows[label], bits.bit_count(),
                   *((bits & self.states[s]).bit_count() for s in ATF_STATES),
                   *self.groups(label)]


def observations(db, coverage):
    add = coverage.add
    exceptions = availability.bdtns_exceptions(db)
    for pid, provider, status, scope, raw in db.execute(
            "SELECT source_id,source,status,scope,data FROM evidence"):
        bit = 1 << coverage.positions[pid]
        row = json.loads(raw)
        availability.observe(coverage, row, bit)
        add("source", provider, bit, status, scope)
        add("scope", scope, bit, status)
        obj = row.get("object", {})
        details = row.get("details", {})
        if provider == "cdli":
            add("cdli_type", obj.get("artifact_type") or "untyped", bit, status)
            if (row.get("designation") or "").startswith("CDLI Seals "):
                add("cdli", "seal_series", bit, status)
            if obj.get("collection_ids"):
                add("cdli", "holding", bit, status)
            if details.get("snapshot") == "update":
                add("cdli", "current_match", bit, status)
        if provider == "ebl":
            if any(isinstance(v, dict) and v.get("http_status") == 200 for v in details.values()):
                add("retrieval", "ebl_detail", bit, status, scope)
        if provider in OBJECT_LINKS and urlsplit(row.get("url") or "").hostname in OBJECT_LINKS[provider]:
            add("object", "institutional_url", bit, status, scope)
        for field in ("collection", "department", "material", "dimensions", "preservation",
                      "acquisition", "provenience", "period", "artifact_type"):
            value = obj.get(field)
            if field == "artifact_type":
                value = value or obj.get("object_type")
            if not value or isinstance(value, str) and value.strip().casefold() in {"unknown", "?", "—"}:
                continue
            field_status = obj.get(field + "_status")
            add("object", field, bit, weaker(status, field_status) if field_status in CONFIDENCE else status, scope)
    # Include conflicts discovered by the builder as well as native warnings.
    for pid, kind in db.execute("SELECT source_id,kind FROM review"):
        add("issue", kind, 1 << coverage.positions[pid], "asserted")
    # Use effective statuses from reconciliation for every indexed assertion.
    for table, field in (("identifier", "scheme"), ("alias", "field")):
        identifier = "r.value" if table == "identifier" else "NULL"
        query = f"""SELECT e.source_id,r.{field},r.status,r.scope,{identifier}
                    FROM {table} r JOIN evidence e ON e.id=r.evidence_id"""
        if table == "alias":
            query += " WHERE r.field IN ('museum_no','accession_no','excavation_no')"
        for pid, value, status, scope, code in db.execute(query):
            bit = 1 << coverage.positions[pid]
            if table == "identifier" and value == "bdtns" and code in exceptions:
                add("bdtns_retrieval", exceptions[code], bit, "asserted")
            if table == "alias":
                add("object", value, bit, status, scope)
            else:
                add(table, value, bit, status, scope)
    for pid, kind, status, scope, target in db.execute(
            """SELECT source_id,kind,status,scope,target_p FROM relationship"""):
        bit = 1 << coverage.positions[pid]
        add("relation", kind, bit, status, scope)
        add("links", "outgoing", bit, status, scope)
        if target:
            add("links", "incoming", 1 << coverage.positions[target], status, scope)
    for pid, kind, access, face, credit, rights, status, scope in db.execute(
            """SELECT e.source_id,r.kind,r.access,r.face,r.credit,r.rights,r.status,r.scope
               FROM resource r JOIN evidence e ON e.id=r.evidence_id"""):
        bit = 1 << coverage.positions[pid]
        add("resource", kind, bit, status, scope)
        add("access", access, bit, status, scope)
        if kind in IMAGES and access in DIRECT:
            add("direct", kind, bit, status, scope)
            add("direct", "visual", bit, status, scope)
        if kind != "photo":
            continue
        for field, value in (("view_label", face), ("face", face and named_faces(face)),
                             ("credit", credit), ("rights", rights)):
            if value:
                add("photo", field, bit, status, scope)
                if access in DIRECT:
                    add("direct_photo", field, bit, status, scope)
    for pid, status, scope, key, key_status, ref, role, url, kind in db.execute(
            """SELECT e.source_id,c.status,c.scope,c.work_key,c.key_status,c.reference,c.type,c.url,c.citation_class
               FROM citation c JOIN evidence e ON e.id=c.evidence_id"""):
        bit = 1 << coverage.positions[pid]
        add("citation_class", kind, bit, status, scope)
        if kind == "catalogue_label":
            continue
        add("bibliography", "any", bit, status, scope)
        if key:
            add("bibliography", "key", bit, weaker(status, key_status), scope)
        if ref and kind == "reference":
            add("bibliography", "reference", bit, status, scope)
        if url:
            add("bibliography", "url", bit, status, scope)
        if role:
            add("citation", role, bit, status, scope)


def entry_coverage(entries, works, coverage):
    """Measure the final catalogue, including facts nested inside source observations."""
    doi = {w["key"] for w in works if any(i["scheme"] == "doi" and i["scope"] == "work"
           and i["status"] in ("confirmed", "asserted") for i in w.get("identifiers", ()))}
    for row in entries:
        bit = 1 << coverage.positions[row["source_id"]]

        def claim(group, label, item, status=None):
            scope = "historical" if item.get("historical") else item.get("scope", "record")
            coverage.add(group, label, bit, status or item["status"], scope)

        for field in ("object", "document"):
            for label, items in row[field].items():
                for item in items:
                    claim("entry_" + field, label, item)
                    if field == "object" and item["status"] in ("confirmed", "asserted"):
                        # The historic museum catalogues are often the only
                        # witnesses to a measurement or acquisition.
                        scope = item.get("scope", "record")
                        if scope in ("historical","record","component","object","item","tablet"):
                            coverage.add("documented", label, bit, item["status"])
                            if item.get("mm"):
                                coverage.add("documented", label + "_mm", bit, item["status"])
        for item in row["publications"]:
            # Match the reverse index, including historical reports and
            # keyed manuscripts. The narrower current counts below omit
            # both of those when measuring published references.
            status = weaker(item["status"], item.get("key_status", item["status"]))
            if item.get("work_key") and not item.get("context_only"):
                coverage.add("work_index", "item", bit, status)
                coverage.add("work_index", item["citation_class"], bit, status)
            if item["citation_class"] == "catalogue_label":
                continue
            claim("entry_citation", item["type"], item)
            for role in item.get("additional_roles", ()):
                claim("entry_citation", role, item)
            if item["citation_class"] == "unpublished":
                claim("entry_bibliography", "unpublished", item)
                continue
            claim("entry_bibliography", "reference", item)
            if page_link(item.get("url")):
                claim("entry_bibliography", "page_link", item, status)
            if item.get("museum_locator"):
                claim("entry_bibliography", "museum_locator", item, status)
            if item.get("work_key"):
                claim("entry_bibliography", "work", item, status)
                if item["work_key"] in doi:
                    claim("entry_bibliography", "work_doi", item, status)
                if item.get("reference"):
                    claim("entry_bibliography", "work_locator", item, status)
            for label in item.get("formats", ()):
                claim("publication_format", label, item)
        for item in row["relationships"]:
            claim("entry_relationship", item["category"], item)
            if item.get("in_corpus"):
                claim("entry_relationship", "internal", item)
        for item in row["editorial_history"]:
            claim("editorial", item["kind"], item)
        for item in row["observations"]:
            claim("observation", item["kind"], item)
        for item in row["resources"]:
            if item["kind"] != "external_record":
                claim("entry_resource", item["kind"], item)
                claim("entry_resource", "any", item)
                if item["kind"] in ("transliteration", "seal_transliteration"):
                    section = "text" if item["kind"] == "transliteration" else "seal"
                    if item.get("url_basis") == "bdtns_display_rows":
                        claim("bdtns_reading", section + "_rows", item)
                    elif item.get("url_basis") == "bdtns_contributor_role":
                        claim("bdtns_reading", section + "_credit", item)
                # Both the resource type and the recorded scope can limit
                # the reading. Count an explicit excerpt only once here.
                for kind in ("translation", "transliteration"):
                    if (item["kind"] == kind + "_excerpt" or
                            item["kind"] == kind and item.get("scope") == "excerpt"):
                        claim("excerpt", kind, item)
                if item.get("scope") == "seal legend only" or item["kind"] == "seal_transliteration":
                    claim("seal_legend", item["kind"], item)
                    claim("seal_legend", "any", item)


def collections(db, coverage):
    masks = Counter()
    found = 0
    for pid, cid, name in db.execute(
            """SELECT h.source_id,h.collection_id,c.name FROM holding h
               JOIN collection c USING(snapshot,collection_id)"""):
        bit = 1 << coverage.positions[pid]
        found |= bit
        masks[cid, name or ""] |= bit
    seals = coverage.accepted(("cdli", "seal_series"))
    if missing := coverage.all & ~found & seals:
        masks["", "No CDLI holding (CDLI Seals series)"] = missing
    if missing := coverage.all & ~found & ~seals:
        masks["", "No CDLI holding (other)"] = missing
    return sorted(masks.items(), key=lambda item: (-item[1].bit_count(), item[0][1], str(item[0][0])))


# Readable columns at collection level. The long table includes every
# individual provider, scheme, publication role and type of representation.
COLUMNS = [
    ("object", field) for field in ("museum_no", "accession_no", "excavation_no", "department",
        "dimensions", "material", "preservation", "provenience", "acquisition", "institutional_url")
] + [
    ("identifier", "bdtns"), ("source", "bdtns"), ("source", "ebl_search"), ("source", "oracc"),
    ("source", "factgrid"), ("resource", "photo"), ("direct", "photo"), ("direct_photo", "face"),
    ("direct_photo", "view_label"),
    ("resource", "hand_copy"), ("direct", "hand_copy"), ("direct", "visual"),
    ("resource", "drawing"), ("resource", "model_3d"), ("resource", "transliteration"),
    ("resource", "annotated_edition"), ("resource", "translation"), ("resource", "publication_scan"),
    ("bibliography", "key"), ("bibliography", "reference"), ("links", "outgoing"), ("links", "incoming"),
    ("documented", "museum_record"), ("documented", "dimensions"), ("documented", "dimensions_mm"),
    ("documented", "acquisition"), ("entry_document", "date"), ("entry_document", "genre"),
    ("work_index", "item"), ("work_index", "reference"), ("work_index", "unpublished"),
    ("entry_bibliography", "work"), ("entry_bibliography", "work_locator"),
    ("entry_bibliography", "work_doi"), ("entry_bibliography", "page_link"),
    ("entry_relationship", "internal"),
    ("seal_legend", "any"), ("observation", "month_formula"), ("observation", "year_formula"),
    ("entry_resource", "any"), ("editorial", "contribution"),
]


def by_collection(coverage, masks, columns=COLUMNS):
    for (cid, name), bits in masks:
        yield [cid, name, bits.bit_count(), *((coverage.states[key] & bits).bit_count() for key in ATF_STATES),
               *((coverage.accepted(key) & bits).bit_count() for key in columns)]


def breakdown(coverage, masks):
    for (cid, name), bits in masks:
        for label, grouped in sorted(coverage.counts.items()):
            by_status = [(bits & grouped[key]).bit_count() for key in CLASSES]
            if not any(by_status):
                continue
            accepted = bits & coverage.accepted(label)
            yield [cid, name, bits.bit_count(), *label, accepted.bit_count(),
                   (accepted & coverage.states["no_atf"]).bit_count(), *by_status]


def review_rows(db):
    for pid, source, scope, dataset, eid, raw in db.execute(
            """SELECT source_id,source,scope,dataset,evidence_id,data FROM review
               ORDER BY source_id,source,evidence_id,kind,data"""):
        yield dict(source_id=pid, source=source, scope=scope, dataset=dataset,
                   evidence_id=eid, issue=json.loads(raw))


def work_issues(db):
    for key, source, dataset, raw in db.execute(
            """SELECT key,source,dataset,data FROM work_record
               WHERE json_type(data,'$.issues')='array' ORDER BY key,source,dataset,data"""):
        for problem in json.loads(raw)["issues"]:
            yield dict(key=key, source=source, dataset=dataset, issue=problem)
    for key, target, relation, status, method, basis in db.execute("""
            SELECT key,target,relation,status,method,basis FROM work_link
            WHERE relation LIKE '%_conflict' OR status='candidate' ORDER BY key,target,relation"""):
        supplement = method in ("cdli_index", "cdli_pair")
        yield dict(key=key, source="cdli" if supplement else "bibliographic_comparison",
                   dataset="cdli_matches" if supplement else "work_links",
                   issue=dict(kind=relation, status=status, target=target, method=method, detail=basis))


def work_index(db, works, directory):
    """Provide one sortable row per work, including works with no item-level citation.

    The dimensions overlap. For example, an author can mention both the
    collection and an individual tablet in the same paper.
    """
    counts = {key: totals for key, *totals in db.execute("""
        WITH citations AS (
            SELECT f.canonical_key AS key, e.source_id AS pid, c.reference, c.context_only,
                   c.status IN ('confirmed','asserted') AND c.key_status IN ('confirmed','asserted') AS ok
            FROM citation c JOIN evidence e ON c.evidence_id=e.id JOIN work_family f ON c.work_key=f.key
        )
        SELECT key,
            count(DISTINCT pid) FILTER (WHERE ok AND NOT context_only),
            count(DISTINCT pid) FILTER (WHERE ok AND NOT context_only AND reference IS NOT NULL),
            count(DISTINCT pid) FILTER (WHERE ok AND context_only),
            count(DISTINCT pid) FILTER (WHERE NOT ok)
        FROM citations GROUP BY key""")}

    def rows():
        for w in works:
            ids = w.get("identifiers", ())
            def joined(field):
                v = w.get(field, "")
                return " | ".join(map(str, v)) if isinstance(v, list) else v
            def identifiers(scheme):
                return " | ".join(sorted({i["value"] for i in ids if i["scheme"] == scheme
                    and i["scope"] == "work" and i["status"] in ("asserted", "confirmed")}))
            links, scoped = set(), set()
            for source in w["sources"]:
                if source["status"] not in ("confirmed", "asserted"):
                    continue
                for item in source.get("links", ()):
                    if (not item.get("url") or item.get("status", "asserted") not in ("confirmed", "asserted")
                            or item.get("kind") not in {"publication_scan", "book_pdf", "article_pdf",
                                "issue_pdf", "article", "repository", "digital_library", "iiif_manifest"}):
                        continue
                    scope = item.get("scope", "work") if source["scope"] == "work" else source["scope"]
                    if scope == "work":
                        links.add(item["url"])
                    elif scope not in ("unverified", "historical", "authority"):
                        note = ", ".join(filter(None, (scope, str(item.get("part", "")))))
                        scoped.add(f"{note} — {item['url']}")
            yield (w["key"], *counts.get(w["key"], (0,0,0,0)), w.get("publication_status"),
                   *(w.get(k) for k in ("year","manuscript_date","title","designation")),
                   *(" | ".join(w.get(k, ())) for k in ("authors","editors","contributors")),
                   *(joined(k) for k in ("entry_type", "journal", "volume", "issue", "pages", "container",
                       "series", "series_number", "school", "institution", "address", "publisher", "citation")),
                   identifiers("doi"), identifiers("isbn"), " | ".join(sorted(links)),
                   " | ".join(sorted(scoped)), " | ".join(w["keys"]))
    tabulate(directory/"works.csv", ("key","tablets","with_locator","context","review",
        "publication_status","year","manuscript_date","title","designation","authors","editors","contributors",
        "entry_type","journal","volume","issue","pages","container","series","series_number","school",
        "institution","address","publisher","citation","doi","isbn","digital_links","scoped_links","keys"), rows())


def report(catalogue, directory, data=None):
    db = catalogue.db
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    stats = Coverage(db.execute("SELECT source_id,atf_state FROM tablet ORDER BY source_id"))
    observations(db, stats)
    if data:
        from .audit import checked_files
        checked_files(catalogue, data)
        works = list(read(Path(data)/"works.jsonl.gz"))
        entry_coverage(read(Path(data)/"catalogue.jsonl.gz"), works, stats)
    else:
        works = list(catalogue.works.records())
        entry_coverage(catalogue.entries, works, stats)
    indexed = 0
    for pid, in db.execute("SELECT DISTINCT source_id FROM work_tablet"):
        indexed |= 1 << stats.positions[pid]
    if indexed != stats.accepted(("work_index", "item")):
        raise ValueError("The publication index and entry coverage disagree on tablet membership")
    work_index(db, works, directory)
    masks = collections(db, stats)
    availability.save(directory, stats, CLASSES)
    tabulate(directory / "coverage.csv",
             ["group", "metric", "occurrences", "accepted", *ATF_STATES,
              "confirmed", "asserted_only", "candidate_only", "unresolved_only",
              "historical_only", "context_only", "absent"], stats.summary())
    tabulate(directory / "collections.csv",
             ["collection_id", "collection", "records", *ATF_STATES, *[".".join(key) for key in COLUMNS]],
             by_collection(stats, masks))
    tabulate(directory / "breakdown.csv",
             ["collection_id", "collection", "records", "group", "metric", "accepted", "accepted_no_atf",
              *CLASSES], breakdown(stats, masks))
    issues = write(directory / "issues.jsonl.gz", review_rows(db))
    bibliography = write(directory / "work_issues.jsonl.gz", work_issues(db))
    return dict(records=len(stats.positions), groups=len(masks), coverage_metrics=len(stats.counts),
                issues=issues, work_issues=bibliography)
