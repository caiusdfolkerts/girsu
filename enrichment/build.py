"""Assemble the distributable UTF-8 evidence files into a local SQLite catalogue.

All acquisition is separate. This build requires only Python and SQLite.
The database can be deleted and regenerated without contacting any provider.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path
import re
import sqlite3
import tempfile

from .common import CONFIDENCE, LOOKUP_TABLES, PID, ROOT, encode, normalize, read, sha, status_of
from .access import citation_class, manuscript_keys, resource_access
from .acquire.reported_works import disputed_locator
from .identifiers import external_labels, extra_labels, inventory_scope, inventory_status, publication_locator
from .publications import (WORK_TABLES, enclosing_doi, extra_citations, key_status, reference_labels,
                           reviewed_heading, reviewed_scans, work_key)
from .references import LEGACY, ReferenceIndex
from .relationships import resolve_remark_targets
from .resources import routes
from .work_catalogue import WorkCatalogue, author_labels, label_scope
from .reconcile import (CITATION_CONTEXT, Cautions, citation_scope, identifier_labels, identifier_url,
                        locator_map, object_labels, page_roles,
                        scope_of, weaker, work_terms)


def text(value):
    if value is None or isinstance(value, str):
        return value
    return encode(value).decode().rstrip()


def evidence_name(path):
    return path.name.removesuffix(".jsonl.gz")


def source_files(directory):
    files = {evidence_name(p): p for p in directory.glob("*.jsonl.gz")}
    # Anchors and primary references precede independent sources. All other
    # ordering is lexical, so repeated builds give the same occurrence IDs.
    for source in ("girsu", "cdli"):
        yield source, files.pop(source)
    yield from sorted(files.items())


class Builder:
    def __init__(self, connection, directory):
        self.db = connection
        self.directory = directory
        self.cautions = Cautions.from_sources(directory)
        self.work_keys = set()
        self.work_labels = set()
        self.registrations = {}
        self.locators = {}
        self.references = ReferenceIndex(directory)
        self.manuscripts = frozenset(manuscript_keys(directory))
        cdli_works = directory / "cdli_works.jsonl.gz"
        self.unavailable = {r["unavailable_url"] for r in read(cdli_works)
                            if r.get("unavailable_url")} if cdli_works.is_file() else set()
        self.tablets = set()
        self.catalogued = set()

    def anchors(self, row):
        pid = row["source_id"]
        details = row["details"]
        lines = details.get("atf", {}).get("numbered_lines")
        state = "no_atf" if lines is None else "numbered" if lines else "no_numbered_lines"
        if not PID.fullmatch(pid) or pid in self.tablets:
            raise ValueError(f"Duplicate or invalid Girsu identifier {pid}")
        self.tablets.add(pid)
        self.db.execute("INSERT INTO tablet VALUES (?,?,?,?,NULL,NULL,NULL)",
                        (pid, details["partition"], state, lines))

    def catalogue(self, row):
        pid = row["source_id"]
        if pid in self.catalogued:
            raise ValueError(f"Duplicate catalogue record {pid}")
        self.catalogued.add(pid)
        obj = row.get("object", {})
        snapshot = row["details"]["snapshot"]
        self.db.execute("UPDATE tablet SET designation=?, museum_no=?, snapshot=? WHERE source_id=?",
            (row.get("designation"), obj.get("museum_no"), snapshot, pid))
        self.db.executemany("INSERT INTO holding VALUES (?,?,?)",
                            [(pid, snapshot, n) for n in sorted(set(obj.get("collection_ids", ())))])
        if mapping := locator_map([row]):
            self.locators[pid] = mapping
        self.references.catalogue(row)

    def work(self, key):
        if not key or ":" not in key:
            raise ValueError(f"Expected a namespaced work key, got {key!r}")
        if key in self.work_keys:
            return
        self.db.execute("INSERT INTO work VALUES (?)", (key,))
        self.work_keys.add(key)
        self.label(key, "key", key, "confirmed", "work")
        namespace, _, identifier = key.partition(":")
        if namespace in {"bdtns", "doi", "ocb", "ebl"}:
            self.label(key, namespace, identifier, "asserted", "work")

    def label(self, key, field, value, status, scope):
        scope = label_scope(field, value, scope, key=key)
        label = (key, field, value, status, scope)
        if label in self.work_labels:
            return
        self.work_labels.add(label)
        term = normalize(value)
        if term:
            self.db.execute("INSERT INTO work_label VALUES (?,?,?,?,?,?)",
                            (key, field, value, term, status, scope))

    def index_work_labels(self, works):
        """Nested authority records and citation-only works also supply search terms."""
        for family in works.records():
            for item in family.get("labels", ()):
                for key in item["keys"]:
                    self.label(key, item["field"], item["value"], item["status"], item["scope"])
            for item in family.get("identifiers", ()):
                if item["scheme"] == "cdli":
                    continue  # use cdli:NNN, never a bare publication number
                for key in item["keys"]:
                    self.label(key, item["scheme"], item["value"], item["status"], item["scope"])
            for label, status in author_labels(family):
                self.label(family["key"], "author_year", label, status, "work")

    def register_work(self, dataset, row, raw):
        if dataset in ("work_links", "cdli_matches"):
            self.work(row["key"])
            self.work(row["target"])
            self.db.execute("INSERT INTO work_link VALUES (:key,:target,:relation,:status,:method,:basis)", row)
            return
        key = "cdli:" + str(row["publication_id"]) if dataset == "literature" else row["key"]
        self.work(key)
        status, scope = row["status"], row.get("scope", "work")
        self.db.execute("INSERT INTO work_record VALUES (?,?,?,?,?,?)",
                        (key, dataset, row["source"], scope, status, raw))
        for args in work_terms(row, status, scope):
            self.label(key, *args)

    def publication(self, row, eid, index, pub, aliases):
        inferred = reviewed_heading(row, pub)
        if inferred:
            pub = inferred
            issue = dict(kind="article_heading_as_item", key=pub["key"],
                         value=pub["source_designation"], reference=pub["reference"],
                         detail=pub["locator_basis"])
            self.db.execute("INSERT INTO issue VALUES (?,?,?)", (eid, issue["kind"], text(issue)))
        key = work_key(pub)
        match_status, status = key_status(row, pub), status_of(row, pub)
        status = self.cautions.fragment_status(row, pub, status)
        designation = pub.get("designation")
        if (pub.get("type") or "").replace(" ", "_").startswith(("rejected_", "disputed_")):
            status = weaker(status, "candidate")
        if pub.get("reference_status") in CONFIDENCE:
            status = weaker(status, pub["reference_status"])
        if row["source"] == "bdtns" and "p. 00 " in (pub.get("reference") or ""):
            issue = dict(kind="unresolved_page", key=key, reference=pub["reference"],
                         detail="The manuscript page is given as 00. Retain the inventory reference.")
            self.db.execute("INSERT INTO issue VALUES (?,?,?)", (eid, issue["kind"], text(issue)))
        if designation:
            status = self.cautions.label_status(row["source_id"], designation, status)
        status = self.cautions.locator(row, pub, status, navigation_key=key)
        if (key is None and designation and row["source"] in LEGACY
                and " = " not in designation and ";" not in designation):
            key = self.locators.get(row["source_id"], {}).get(normalize(designation))
            if key:
                match_status = weaker(match_status, "asserted")
                inferred = {**pub, "key_basis": "same P and unique full CDLI edition and text number"}
                if not pub.get("reference") and (match := re.fullmatch(
                        r"(.+?)[, ]+(\d+[a-zA-Z]?)", designation.strip())):
                    inferred.update(series=match[1], reference=match[2])
            if resolved := self.references.resolve(row["source_id"], pub):
                mapped, details = resolved
                families = self.references.families
                if key is None or families.get(mapped, mapped) == families.get(key, key):
                    key = mapped
                    match_status = weaker(match_status, details["key_status"])
                    inferred = {**(inferred or pub), **details}
            if inferred:
                pub = inferred
                status = self.cautions.locator(row, {**pub, "key": key}, status)
        elif key is None and (resolved := self.references.supplementary(row, pub)):
            key, details = resolved
            match_status = weaker(match_status, details["key_status"])
            inferred = pub = {**pub, **details}
            status = self.cautions.locator(row, {**pub, "key": key}, status)
        if inferred and inferred.get("key_conflict"):
            issue = {"kind": "legacy_citation_conflict", "key": key,
                     "value": designation, "fields": inferred["key_conflict"]}
            self.db.execute("INSERT INTO issue VALUES (?,?,?)", (eid, issue["kind"], text(issue)))
        if key:
            self.work(key)
            if parent := enclosing_doi(row, key, self.registrations):
                field, value, level = parent
                self.label(key, "doi", value, match_status, level)
                aliases.add((field, value, status, level))
            for args in work_terms(pub, match_status, "work"):
                if args[0] in ("title", "bibtexkey", "doi", "isbn", "abbreviation"):
                    self.label(key, *args)
                elif args[0] in ("publication_page", "jstor", "handle") and (
                        row["source"] in ("louvre", "edition_suter") or key.startswith("ebl:")):
                    self.label(key, *args)
                elif args[0] == "citation" and key.startswith("citation:"):
                    self.label(key, *args)
        scope = citation_scope(row, pub)
        url = pub.get("url")
        reference = pub.get("reference")
        if (key == "cdli:220475" and reference and reference == self.cautions.yrbc.get(row["source_id"])
                and "YRBC" in (designation or "")):
            scope = "prepublication"
        if row["source"] == "cdli" and reference in (",", "unpubl.", "(unpubl.)", "NFT"):
            # A separator, publication note or repeated abbreviation is
            # evidence about the citation but cannot locate the tablet.
            issue = dict(kind="empty_locator", key=key, reference=reference,
                         detail="The CDLI reference does not supply an item or page locator.")
            self.db.execute("INSERT INTO issue VALUES (?,?,?)", (eid, issue["kind"], text(issue)))
            reference = None
        self.db.execute("""INSERT INTO citation
            (evidence_id,position,work_key,status,key_status,type,designation,reference,url,derived,
             citation_class,scope,context_only) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (eid, index, key, status, match_status if key else None, pub.get("type"),
             text(designation), text(reference), None if url in self.unavailable else url,
             text(pub if index is None else inferred), citation_class(key, designation, self.manuscripts,
                 role=pub.get("type"), publication_status=pub.get("publication_status")), scope,
             scope in CITATION_CONTEXT))
        if reference is None and pub.get("reference"):
            pub = dict(pub, reference=None)
        if disputed_locator(row, pub):
            # The historical catalogue really prints the label, but that
            # does not make it safe to resolve the tablet by this coordinate.
            status = weaker(status, match_status)
        for value in reference_labels(pub, row["source"]):
            aliases.add(("publication", value, status, scope))
        if label := publication_locator(pub, scope):
            aliases.add(("publication_locator", label, status, scope))
        if pub.get("indexed_text"):
            aliases.add(("publication", pub["indexed_text"], status, scope))

    def record(self, dataset, row, raw):
        pid, status, scope = row["source_id"], self.cautions.association(row), self.cautions.scope(row)
        if status != row["status"] or scope != scope_of(row):
            row = {**row, "status":status, "scope":scope}
        if status not in CONFIDENCE:
            raise ValueError(f"Invalid record status {status!r}")
        if dataset == "girsu":
            self.anchors(row)
        if pid not in self.tablets:
            raise ValueError(f"{pid!r} is not a Girsu source")
        if dataset == "cdli":
            self.catalogue(row)
        elif dataset == "bdtns":
            self.references.catalogue(row)
        eid = self.db.execute("INSERT INTO evidence VALUES (NULL,?,?,?,?,?,?)",
                              (pid, dataset, row["source"], status, scope, raw)).lastrowid
        # A work heading can introduce both an inventory range and a
        # numbered tablet in the same source. Keep both readings.
        aliases = {(field, value, state, inventory_scope(row, field, value, scope, self.cautions))
                   for field, value, state in object_labels(row, self.cautions)}
        aliases.update(extra_labels(row, self.cautions))
        destinations = {}
        ebl_keys = {}
        for pos, item in enumerate(row.get("identifiers", ())):
            scheme, effective, item_scope = self.cautions.identifier(row, item)
            url = identifier_url(scheme, item, effective)
            if url:
                destinations.setdefault(url, []).append((effective, item_scope))
            if scheme == "ebl":
                ebl_keys[item["value"]] = (effective, item_scope)
            self.db.execute("INSERT INTO identifier VALUES (?,?,?,?,?,?,?)",
                            (eid, pos, scheme, item["value"], effective, item_scope, url))
            for label in identifier_labels(scheme, item, effective):
                aliases.add((*label, item_scope))
            aliases.update(external_labels(scheme, item, effective, item_scope, url))
        for pos, r in enumerate(row.get("resources", ())):
            effective, resource_scope = self.cautions.resource_claim(row, r)
            access = resource_access(r)
            if access == "invalid":
                effective = weaker(effective, "candidate")
            if row["source"] in ("ebl", "ebl_search", "ebl_media") and ebl_keys:
                # Only propagate a warning to media from the same fragment.
                number = r.get("ebl_number") or (next(iter(ebl_keys)) if len(ebl_keys) == 1 else None)
                if number in ebl_keys:
                    fragment_status, fragment_scope = ebl_keys[number]
                    effective = weaker(effective, fragment_status)
                    if resource_scope == "record":
                        resource_scope = fragment_scope
            # BDTNS often credits one particular museum object for a file.
            # Restrict the image only on an exact destination in this row.
            for url in (r["url"], r.get("credit_url")):
                for dest_status, dest_scope in destinations.get(url, ()):
                    effective = weaker(effective, dest_status)
                    if resource_scope == "record":
                        resource_scope = dest_scope
            self.db.execute("INSERT INTO resource VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (eid, pos, r["kind"], effective, None if access == "invalid" else r["url"],
                             text(r.get("face")), text(r.get("credit")), text(r.get("rights")), access,
                             resource_scope))
            for role, url in sorted(set(routes(row, r, access))):
                self.db.execute("INSERT INTO resource_route VALUES (?,?,?,?)", (url, eid, pos, role))
        for pos, r in enumerate(row.get("relations", ())):
            if r["target"] in ("S999999", "P533185"):
                raise ValueError(f"Dummy seal used as target on {pid}")
            effective = self.cautions.relation(row, r)
            if (r["kind"] == "witness_of" and r["target"] == "P546835"
                    and r.get("symbol") == "needed"):
                effective = "unresolved"
                issue = dict(kind="unidentified_composite", target=r["target"], link_id=r.get("link_id"),
                             detail="CDLI identifies this target as a dummy composite.")
                self.db.execute("INSERT INTO issue VALUES (?,?,?)", (eid, issue["kind"], text(issue)))
            self.db.execute("INSERT INTO relation VALUES (?,?,?,?,?)",
                            (eid, pos, r["kind"], r["target"], effective))
        for pos, pub in enumerate(row.get("publications", ())):
            self.publication(row, eid, pos, pub, aliases)
        for pub in extra_citations(row):
            self.publication(row, eid, None, pub, aliases)
        self.db.executemany("INSERT INTO issue VALUES (?,?,?)",
                            [(eid, issue["kind"], text(issue)) for issue in row.get("issues", ())])
        labels = []
        for field, value, s, label_scope in sorted(aliases):
            if value and (term := normalize(value)):
                effective = inventory_status(row, field, value, s)
                if (pid, term) in self.cautions.bad_reference or (pid, term) in self.cautions.bad_inventory:
                    effective = weaker(effective, "candidate")
                labels.append((eid, field, value, term, effective, label_scope))
        self.db.executemany("INSERT INTO alias VALUES (?,?,?,?,?,?)", labels)

    def build(self, progress=None):
        metadata = {}
        for path in sorted(self.directory.glob("*.json")):
            contents = path.read_text(encoding="utf-8")
            metadata[path.stem] = json.loads(contents)
            self.db.execute("INSERT INTO input_file VALUES (?,?,NULL,?)",
                            (path.name, sha(path), contents))
        self.registrations = {k: metadata[k] for k in ("zenodo", "zenodo_studies") if k in metadata}
        for name, entries in metadata["collections"].items():
            self.db.executemany("INSERT INTO collection VALUES (?,?,?,?)",
                [(name, int(code), entry.get("collection"), text(entry))
                 for code, entry in sorted(entries.items())])
        outsiders = metadata.get("cdli_targets", {}).get("targets", {})
        for pid, observations in metadata.get("oracc_targets", {}).get("targets", {}).items():
            if pid not in outsiders:
                raise ValueError(f"Refresh external target evidence for {pid}")
            outsiders[pid]["oracc"] = observations
        self.db.executemany("INSERT INTO outside VALUES (?,?)",
            [(pid, text(record)) for pid, record in sorted(outsiders.items())])
        for key, label in sorted(self.references.present):
            self.work(key)
            self.label(key, "abbreviation", label, "asserted", "work")
        for dataset, path in source_files(self.directory):
            digest, n = sha(path), 0
            process = self.register_work if dataset in WORK_TABLES else self.record
            with gzip.open(path, "rt", encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    try:
                        process(dataset, json.loads(line), line.rstrip())
                    except Exception as exc:
                        raise ValueError(f"{path.name} line {n}: {exc}") from exc
            if sha(path) != digest:
                raise RuntimeError(f"Evidence file changed during build: {path.name}")
            self.db.execute("INSERT INTO input_file VALUES (?,?,?,NULL)", (path.name, digest, n))
            if progress:
                progress(dataset, n)
        if self.tablets != self.catalogued or len(self.tablets) != metadata["girsu"]["catalogue_size"]:
            raise ValueError("Missing or extraneous Girsu records")
        if self.db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Broken foreign key in assembled catalogue")
        return len(self.tablets)


def build(path, evidence=ROOT / "evidence", progress=None, *, replace=False):
    """Build beside the destination, replacing only an explicitly selected catalogue."""
    path = Path(path)
    if path.exists() and not replace:
        raise FileExistsError(f"Database already exists: {path}. Choose a new path or specify --replace.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".girsu-") as directory:
        stage = Path(directory) / "catalogue.sqlite3"
        db = sqlite3.connect(stage)
        try:
            # A failed build discards the staging file and leaves the previous database intact.
            db.executescript("""PRAGMA foreign_keys=ON;
                PRAGMA page_size=8192;
                PRAGMA journal_mode=OFF;
                PRAGMA synchronous=OFF;
                PRAGMA cache_size=-32768;
                PRAGMA temp_store=FILE;""")
            db.executescript((ROOT / "schema.sql").read_text())
            tables = {name: sha(ROOT / name) for name in LOOKUP_TABLES}
            page_roles.cache_clear()
            with db:
                builder = Builder(db, Path(evidence))
                count = builder.build(progress)
            db.executescript((ROOT / "indexes.sql").read_text())
            with db:
                resolve_remark_targets(db)
                db.row_factory = sqlite3.Row
                for scan in reviewed_scans(db):
                    builder.register_work("work_scans", scan, text(scan))
                works = WorkCatalogue(db)
                db.executemany("INSERT INTO work_family VALUES (?,?)",
                               sorted(works.representatives.items()))
                # The manuscript indication may come from a different authority
                # for the same work. Do not spread it to a volume's other parts.
                db.executemany("""UPDATE citation SET citation_class='unpublished'
                    WHERE work_key=? AND citation_class='reference'""",
                    [(k,) for k in sorted(works.representatives) if works.is_unpublished(k)])
                builder.index_work_labels(works)
                db.row_factory = None
                for name, digest in tables.items():
                    if sha(ROOT / name) != digest:
                        raise RuntimeError(f"Lookup table changed during build: {name}")
                    db.execute("INSERT INTO input_file VALUES (?,?,NULL,NULL)", (name, digest))
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError("SQLite integrity check failed")
        finally:
            db.close()
        stage.replace(path)
        return count
