"""Independent offline checks of scope, references, relationships and URL structure."""
from __future__ import annotations

from base64 import b64decode
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from .common import PID, ROOT, CONFIDENCE, LOOKUP_TABLES, atf_profile, read, sha
from .relationships import verify_remark_targets

BAD_URL = re.compile(r'[\s<>"\\\x00-\x1f]|%(?![0-9a-fA-F]{2})')
SHAPES = {
    "cdli": r"P[0-9]{6,}", "cdli_former": r"P[0-9]{6,}",
    "bdtns": r"[0-9]{6}", "cdli_inscription": r"[1-9][0-9]*",
    "cdli_seal": r"S[0-9]{6}(?:[a-zA-Z]|\.[0-9]+)?",
    "cdli_composite": r"Q[0-9]{6}", "factgrid": r"Q[1-9][0-9]*",
    "wikidata": r"Q[1-9][0-9]*", "louvre": r"cl[0-9]{9}",
    "isac_uuid": r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",
    "yale_peabody": r"(?:YPM-BC-|BC[.-])[0-9]{6}",
    "yale_iiif": r"[0-9]+",
    "princeton": r"C0848_c[0-9]+",
    "yale_lux": r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",
}
INVERSE = {"impression_of": "impressed_on", "impressed_on": "impression_of",
           "witness_of": "has_witness", "has_witness": "witness_of"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


@lru_cache(maxsize=16384)
def valid_http_url(url):
    """Syntactic and host checks only. Network tests are separate evidence."""
    if not url or BAD_URL.search(url):
        return False
    try:
        parts = urlsplit(url)
        return bool(parts.scheme in ("https", "http") and parts.hostname and
                    not parts.username and not parts.password and
                    parts.hostname not in ("localhost", "127.0.0.1", "::1") and
                    (not parts.port or 1 <= parts.port <= 65535))
    except ValueError:
        return False


def urls(data):
    """Yield every named URL including alternate lighting and repository files."""
    if isinstance(data, dict):
        for field, value in data.items():
            if isinstance(value, str):
                if field == "url" or field.endswith("_url") or value.startswith(("http://", "https://")):
                    yield field, value
            elif isinstance(value, (list, dict)):
                yield from urls(value)
    elif isinstance(data, list):
        for value in data:
            if isinstance(value, (list, dict)):
                yield from urls(value)
            elif isinstance(value, str) and value.startswith(("http://", "https://")):
                yield "list", value


def check_id(pid, scheme, value, url, status):
    if status not in ("confirmed", "asserted"):
        return
    if scheme in SHAPES:
        require(re.fullmatch(SHAPES[scheme], value), f"Invalid {scheme} identifier {value!r} on {pid}")
    if scheme == "cdli":
        require(pid == value, f"Contradictory CDLI number on {pid}: {value}")
    if not url:
        return
    target = unquote(url)
    if scheme in ("cdli", "cdli_former", "cdli_seal", "cdli_composite"):
        number = value if scheme == "cdli_former" else pid
        require(urlsplit(target).path.rstrip("/") == f"/artifacts/{int(number[1:])}",
                f"CDLI object URL mismatch {pid}, {target}")
    elif scheme == "princeton":
        require(target == "https://findingaids.princeton.edu/catalog/" + value,
                f"Princeton component mismatch {pid}, {target}")
    elif scheme == "yale_peabody" and target.startswith("https://manifests.collections.yale.edu/"):
        # The IIIF manifest has its own numeric ID. Verify both together on
        # the source observation in check_yale_manifest below.
        require(re.fullmatch(r"https://manifests\.collections\.yale\.edu/ypm/nat/[0-9]+", target),
                f"Unexpected Yale manifest path {pid}, {target}")
    elif scheme == "yale_peabody":
        require(urlsplit(target).path.rstrip("/").endswith("/YPM-BC-" + value[-6:]),
                f"Yale collection number {value} disagrees with {target} on {pid}")
    elif scheme in ("bdtns", "ebl", "bm", "yale_iiif", "yale_lux", "isac_uuid", "louvre",
                    "etcsri", "factgrid", "wikidata", "cdli_inscription", "ucla_ark"):
        require(value.lower() in target.lower(), f"Identifier {value} missing from {target} on {pid}")


def check_yale_manifest(record):
    identifiers = {item["scheme"]:item for item in record.get("identifiers", [])}
    item = identifiers.get("yale_peabody", {})
    if not item.get("url", "").startswith("https://manifests.collections.yale.edu/"):
        return
    details = record["details"]
    manifest = identifiers.get("yale_iiif", {})
    require(manifest.get("url") == item["url"]
            and item["url"].endswith("/" + manifest["value"])
            and details["manifest_homepage"].endswith("/" + item["value"])
            and details["catalog_number"].replace(" ", "-") == item["value"],
            "Yale BC identifier and IIIF manifest disagree on " + record["source_id"])


def verify_inputs(db, evidence, repository):
    files = db.execute("SELECT filename,sha256,records FROM input_file").fetchall()
    paths = {p.name:p for p in evidence.glob("*") if p.name.endswith((".json", ".jsonl.gz"))}
    source_count = len(paths)
    paths.update({key: ROOT / key for key in LOOKUP_TABLES})
    require({r[0] for r in files} == set(paths), "Different input file list. Rebuild the catalogue.")
    for name, digest, _ in files:
        require(sha(paths[name]) == digest, f"New or altered input {name}. Rebuild the catalogue.")
    manifest = json.loads(paths["girsu.json"].read_bytes())
    ids = [row[0] for row in db.execute("SELECT source_id FROM tablet ORDER BY source_id")]
    digest = hashlib.sha256("".join(p + "\n" for p in ids).encode()).hexdigest()
    require(len(ids) == manifest["catalogue_size"] and digest == manifest["ids_sha256"],
            "Girsu population or membership differs")
    if repository:
        require(sha(repository/"MANIFEST.json") == manifest["manifest_sha256"],
                "Canonical Girsu release differs from the one described here")
        for path, digest in manifest["inputs"].items():
            require(sha(repository/path) == digest, f"Girsu input changed: {path}")
    return {"files": source_count, "lookup_tables": len(LOOKUP_TABLES),
            "tablets": len(ids), "registered": manifest["registered"],
            "canonical_files_verified": len(manifest["inputs"]) if repository else None}


def verify_originals(repository, evidence):
    """Reopen each registered witness and check the line locators against its bytes."""
    from .acquire.corpus import Snapshot
    expected = {r["source_id"]:r["details"] for r in read(evidence/"girsu.jsonl.gz")
                if r["details"].get("registered_sha256")}
    dates = evidence/"date_lines.jsonl.gz"
    located = {r["source_id"]:r["details"] for r in read(dates)} if dates.is_file() else {}
    stats = Counter()
    for row in Snapshot(repository).rows("originals"):
        if row["kind"] != "registered":
            continue
        pid = row["source_id"]
        details = expected.pop(pid, None)
        raw = b64decode(row["original_bytes_b64"], validate=True)
        digest = hashlib.sha256(raw).hexdigest()
        require(details and digest == row["sha256"] == details["registered_sha256"],
                f"Unverified original on {pid}")
        text = raw.decode()
        profile = atf_profile(text)
        profile["tokens_sha256"] = hashlib.sha256(" ".join(text.split()).encode()).hexdigest()
        require(profile == details["atf"], f"Different registered ATF profile on {pid}")
        stats["originals_verified"] += 1
        if group := located.pop(pid, None):
            require(group["registered_sha256"] == digest, f"Stale calendar evidence on {pid}")
            lines = text.splitlines()
            for item in group["expressions"]:
                n = item["atf_line"]
                require(0 < n <= len(lines) and lines[n-1].strip().split(maxsplit=1) ==
                        [item["line"] + ".", item["value"]], f"Wrong calendar line on {pid}, offset {n}")
                stats["calendar_lines_verified"] += 1
    require(not expected and not located, "Missing registered witnesses")
    return stats


def verify_editions(db, evidence):
    """Compare every registered original to its own archived CDLI record."""
    original, current = {}, {}
    same_lines = defaultdict(set)
    listed = {}
    stats = Counter()
    for pid, payload in db.execute("SELECT source_id,data FROM evidence WHERE dataset='girsu'"):
        row = json.loads(payload)
        atf = row["details"].get("atf")
        if atf is None:
            stats["no_atf"] += 1
            continue
        require(atf.get("headers") == [pid], f"Original header differs on {pid}")
        original[pid] = atf["tokens_sha256"]
        if atf["numbered_lines"]:
            stats["numbered"] += 1
            if atf.get("placeholders_only"):
                stats["unreadable_lines_only"] += 1
            same_lines[atf["numbered_sha256"]].add(pid)
        else:
            stats["no_numbered_lines"] += 1
        for issue in row.get("issues", []):
            if issue["kind"] == "identical_numbered_lines":
                listed[pid] = set(issue["peers"])
    expected = {p:group-{p} for group in same_lines.values() if len(group) > 1 for p in group}
    require(expected == listed, "Reported groups of identical numbered lines differ")
    stats["equal_numbered_groups"] = sum(len(group) > 1 for group in same_lines.values())
    stats["equal_numbered_tablets"] = len(expected)
    for pid, payload in db.execute("SELECT source_id,data FROM evidence WHERE dataset='cdli'"):
        details = json.loads(payload)["details"]
        signature = details.get("inscription", {}).get("profile", {}).get("tokens_sha256")
        if signature:
            current[pid] = signature
        elif details.get("inscription"):
            stats["empty_cdli_inscription_rows"] += 1
    base = evidence.parent / "inputs/cdli.jsonl.gz"
    if base.is_file():
        for row in read(base):
            pid = f"P{row['id']:06d}"
            signature = (row.get("inscription") or {}).get("profile", {}).get("tokens_sha256")
            if pid in original:
                stats["baseline_tokens_equal" if signature == original[pid] else "baseline_tokens_differ"] += 1
            elif signature:
                stats["baseline_extra_edition"] += 1
    stats["latest_tokens_equal"] = sum(current.get(k) == v for k,v in original.items())
    stats["latest_tokens_differ_or_absent"] = len(original) - stats["latest_tokens_equal"]
    stats["latest_additional"] = len(current.keys() - original.keys())
    return dict(stats)


def verify_relations(db):
    events, baseline, current = set(), set(), set()
    review = Counter()
    outside = {x[0] for x in db.execute("SELECT target FROM outside")}
    boundary = set()
    for r in db.execute("SELECT * FROM relationship"):
        pid, target = r["source_id"], r["target"]
        info = json.loads(r["data"])
        require(target == info["target"] and r["kind"] == info["kind"], f"Misdirected edge from {pid}")
        require(target not in ("P533185", "S999999"), f"Dummy seal appears as target on {pid}")
        if target == "P546835" and info.get("symbol") == "needed":
            require(r["status"] == "unresolved", f"Dummy composite accepted on {pid}")
            review["unidentified_composites"] += 1
        if r["resolution_evidence_id"] is not None and re.fullmatch(r"[QS]\d{6}(?:[a-zA-Z]|\.\d+)?", target):
            scheme = "cdli_composite" if target.startswith("Q") else "cdli_seal"
            authority = db.execute("""
                SELECT e.source_id FROM evidence e JOIN identifier i ON i.evidence_id=e.id
                WHERE e.id=? AND e.source='cdli' AND e.status='confirmed'
                    AND i.scheme=? AND i.value=? AND i.status IN ('confirmed','asserted')
                    AND i.scope='record'""", (r["resolution_evidence_id"], scheme, target)).fetchone()
            require(authority and authority[0] == r["target_p"], f"No CDLI authority for {target} on {pid}")
            review[scheme + "_resolved_edges"] += 1
        elif (r["resolution_evidence_id"] is not None and r["source"] == "bdtns_remarks"
                and ":" not in target):
            review["bdtns_label_resolved_edges"] += 1
        elif r["resolution_evidence_id"] is not None:
            scheme, value = target.split(":", 1)
            authority = db.execute("""
                SELECT e.source_id FROM evidence e JOIN identifier i ON i.evidence_id=e.id
                WHERE e.id=? AND i.scheme=? AND i.value=? AND i.status='confirmed'
                    AND i.scope IN ('record','object')""",
                (r["resolution_evidence_id"], scheme, value)).fetchone()
            require(authority and authority[0] == r["target_p"], f"No authority for {target} on {pid}")
            review["authority_resolved_edges"] += 1
        elif target.startswith(("bdtns:", "ebl:")):
            review["unresolved_authority_edges"] += 1
        if PID.fullmatch(target) and not r["in_corpus"]:
            boundary.add(target)
        if r["source"] in ("cdli", "cdli_previous") and r["kind"] in INVERSE:
            entry = (pid, target, r["kind"], info.get("symbol"), info["link_id"])
            historical = r["scope"] == "historical"
            (baseline if historical else current).add(entry)
            if info.get("reciprocal"):
                events.add((entry, historical))
            elif r["source"] == "cdli" and r["in_corpus"]:
                review["one_way_cdli_within_scope"] += 1
    for (pid, target, kind, symbol, link_id), historical in events:
        # A retired record may have an exact October inverse on the other
        # object's withdrawn assertions. Only active data can verify a live link.
        inverse = (target,pid,INVERSE[kind],symbol,link_id)
        require(inverse in current or (historical and inverse in baseline),
                f"Missing reciprocal {kind} {pid} to {target} for {link_id}")
    review["bdtns_labels_resolved"] = verify_remark_targets(db)
    return {"reciprocal_cdli_directions":len(events), "outside_p_targets": len(boundary),
            "unchecked_external_targets": sorted(boundary-outside), **review}


def check_glossary_pages(db, eid, record):
    """Check individual annotation positions before the reader groups equal claims."""
    count = 0
    for pos, item in enumerate(record.get("resources", ())):
        if item.get("kind") != "glossary" or item.get("verification") != "exact record annotations":
            continue
        base = item["url"].partition("#")[0]
        for i, leaf in enumerate(item["pdf_pages"]):
            role = "glossary_page" if i else "url"
            url = f"{base}#page={leaf}"
            hit = db.execute("""SELECT 1 FROM resource_route
                WHERE url=? AND evidence_id=? AND position=? AND role=?""", (url, eid, pos, role)).fetchone()
            require(hit, f"Missing glossary leaf {leaf} on evidence {eid}, resource {pos}")
            count += int(i != 0)
    return count


def verify_rows(db):
    stats = Counter()
    invalid = Counter()
    for pid, status, raw in db.execute("""SELECT e.source_id,r.status,
            json_extract(e.data,'$.resources[' || r.position || '].url')
            FROM resource r JOIN evidence e ON r.evidence_id=e.id
            WHERE r.access='invalid' AND r.url IS NULL"""):
        require(status in ("candidate", "unresolved") and raw, f"Unmarked broken link on {pid}")
        invalid[pid, raw] += 1
    stats["quarantined_resource_urls"] = sum(invalid.values())
    for table in ("identifier", "resource", "relation", "citation", "work_record",
                  "work_link", "alias", "work_label", "evidence"):
        statuses = dict(db.execute(f"SELECT status,count(*) FROM {table} GROUP BY status"))
        require(set(statuses) <= set(CONFIDENCE), f"Invalid status in {table} {statuses}")
        stats[table] = sum(statuses.values())
    for row in db.execute("""SELECT e.source_id,i.scheme,i.value,i.url,i.status
                             FROM identifier i JOIN evidence e ON e.id=i.evidence_id"""):
        check_id(*row)
    expected = Counter()
    warnings = Counter()
    for table in ("evidence", "work_record", "outside"):
        key = "id" if table == "evidence" else "NULL"
        for eid, raw in db.execute(f"SELECT {key},data FROM {table}"):
            record = json.loads(raw)
            if table == "evidence":
                if record.get("source") == "yale":
                    check_yale_manifest(record)
                if record.get("source") in ("relations_ast_cdli", "relations_ast_bdtns"):
                    stats["additional_glossary_pages"] += check_glossary_pages(db, eid, record)
                warnings.update((eid, issue["kind"]) for issue in record.get("issues", ()))
                for field in ("identifiers", "publications", "relations", "resources"):
                    expected[field] += len(record.get(field, ()))
            for key, url in urls(record):
                if not valid_http_url(url):
                    if (key == "url" and table == "evidence" and invalid[record["source_id"], url]
                            and any(i["kind"] == "resource_url_problem" and i.get("url") == url
                                    for i in record.get("issues", ()))):
                        # The evidence and the corresponding issue both retain
                        # the literal. Neither is used as a clickable resource.
                        stats["malformed_resource_literals_retained"] += 1
                        continue
                    if key == "rdf_literal":
                        stats["malformed_rdf_literals_retained"] += 1
                        continue
                    raise ValueError(f"Bad URL in {key}: {url!r}")
                stats["url_occurrences"] += 1
    for fields, table in (("identifiers","identifier"), ("relations","relation"), ("resources","resource")):
        require(expected[fields] == stats[table], f"Index omitted {fields}")
    extra, = db.execute("SELECT count(*) FROM resource_route WHERE role='glossary_page'").fetchone()
    require(stats["additional_glossary_pages"] == extra, "Unexpected glossary leaf in the resource index")
    count = db.execute("SELECT count(*) FROM citation WHERE position IS NOT NULL").fetchone()[0]
    require(expected["publications"] == count, "Index omitted citations")
    verify_issues(db, warnings, stats)
    stats["derived_citations"] = stats["citation"] - count
    return dict(stats)


def verify_issues(db, warnings, stats):
    """Reconstruct derived warnings from their claims. An extra warning on
    one witness must never compensate for a missing one on another."""
    derived = {
        "legacy_citation_conflict": """SELECT evidence_id FROM citation
            WHERE json_extract(derived,'$.key_conflict') IS NOT NULL AND key_status='candidate'""",
        "unidentified_composite": """SELECT evidence_id FROM relationship
            WHERE kind='witness_of' AND target='P546835' AND json_extract(data,'$.symbol')='needed'""",
        "unresolved_page": """SELECT evidence_id FROM publication
            WHERE source='bdtns' AND instr(reference,'p. 00 ') > 0""",
        "empty_locator": """SELECT evidence_id FROM publication
            WHERE source='cdli' AND reference IS NULL AND json_extract(data,'$.reference') <> ''""",
        "article_heading_as_item": """SELECT c.evidence_id FROM citation c JOIN evidence e ON c.evidence_id=e.id
            WHERE e.source='cdli' AND json_extract(c.derived,'$.source_designation') =
                  json_extract(e.data,'$.publications[' || c.position || '].designation')
              AND c.designation <> json_extract(c.derived,'$.source_designation')""",
    }
    counts = Counter()
    for kind, sql in derived.items():
        for eid, in db.execute(sql):
            warnings[eid, kind] += 1
            counts[kind] += 1
    actual = Counter((eid, kind) for eid, kind in db.execute("SELECT evidence_id,kind FROM issue"))
    require(warnings == actual, f"Issue discrepancies on evidence rows. Missing {list(warnings-actual)[:5]}, "
            f"unexpected {list(actual-warnings)[:5]}")
    stats["warnings"] = sum(warnings.values())
    stats["empty_cdli_locators"] = counts["empty_locator"]
    stats["legacy_citation_conflicts"] = counts["legacy_citation_conflict"]
    stats["article_headings_corrected"] = counts["article_heading_as_item"]


def verify_disputed_lookups(catalogue):
    """A repeated BM registration or old catalogue pointer must not bypass a warning."""
    checked = set()
    for pid, payload in catalogue.db.execute("""
            SELECT source_id,data FROM review WHERE kind IN ('disputed_mark','bm_cdli_pointer')"""):
        issue = json.loads(payload)
        if issue["kind"] == "disputed_mark" and "museum_registration" not in issue:
            continue
        value = issue["value"]
        if (pid, value) in checked:
            continue
        all_ids = {row["source_id"] for row in catalogue.find(value)}
        accepted = {row["source_id"] for row in catalogue.find(value, include_candidates=False)}
        require(pid in all_ids and pid not in accepted,
                f"Disputed British Museum reference {value!r} must remain a review hit on {pid}")
        checked.add((pid, value))
    return len(checked)


def verify_identifier_urls(catalogue):
    """Reverse every accepted identifier URL locally, including shared pages."""
    from .catalogue import item_match
    counts = Counter()
    previous = None
    for url, pid in catalogue.db.execute("""
            SELECT DISTINCT i.url, e.source_id
            FROM identifier i JOIN evidence e ON e.id=i.evidence_id
            WHERE i.status IN ('confirmed','asserted') AND i.url IS NOT NULL
              AND i.scheme <> 'oracc_project'
            ORDER BY i.url,e.source_id"""):
        if url != previous:
            previous = url
            matches = catalogue.find(url, include_candidates=False)
            targets = {x["source_id"] for x in matches}
            counts["identifier_urls"] += 1
            if not any(item_match(m) for x in matches for m in x["matches"]):
                counts["reference_only_urls"] += 1
        require(pid in targets, f"Identifier URL does not lead back to {pid}: {url}")
        counts["identifier_url_pairs"] += 1
    return counts


def verify_lookup(catalogue):
    """Audit the reverse indexes independently of the order of returned hits."""
    from .identifiers import alias_matches, alias_terms, identifier_query
    db = catalogue.db
    stats = Counter()
    for value, field, term in db.execute("SELECT value,field,term FROM alias"):
        query, scheme = identifier_query(value, field)
        require(scheme == field and term in alias_terms(query) and alias_matches(query, field, value),
                f"Unsearchable alias {field} {value!r}")
        stats["searchable_aliases"] += 1
    total, matched = db.execute("""SELECT count(*),sum(EXISTS(
            SELECT 1 FROM alias a WHERE a.evidence_id=i.evidence_id AND a.field=i.scheme
            AND a.value=i.value AND a.status=i.status AND a.scope=i.scope))
        FROM identifier i WHERE i.scheme!='oracc_project'""").fetchone()
    require((matched or 0) == total, f"Only {matched} of {total} identifier rows have matching aliases")
    stats["indexed_identifiers"] = total
    stats["disputed_museum_lookups"] = verify_disputed_lookups(catalogue)
    stats.update(verify_identifier_urls(catalogue))
    for work in catalogue.works.records():
        for field in ("title", "designation", "abbreviation", "citation"):
            if value := work.get(field):
                matches = catalogue.find_work(value)
                require(any(row["key"] in work["keys"] for row in matches),
                        f"Unsearchable {field} for work {work['key']}")
                stats["searchable_work_headings"] += 1
        stats["work_families"] += 1
    return dict(stats)


def verify_backlinks(db, evidence):
    """Compare single-publication API records with the independent tablet feed.

    Never require a secondary reference from another catalogue to be in CDLI.
    """
    path = evidence / "cdli_works.json"
    if not path.exists():
        return {}
    checks = {}
    for record in json.loads(path.read_bytes()).get("reverse", []):
        key, links = record["key"], record["links"]
        require(len(links) + len(record["outside"]) == record["count"], f"Missing links for {key}")
        require(all(not db.execute("SELECT 1 FROM tablet WHERE source_id=?", (p,)).fetchone()
                    for p in record["outside"]), f"Corpus member excluded from {key}")
        expected = Counter((x["source_id"], x["link_id"], x.get("reference"), x.get("type")) for x in links)
        actual = Counter(tuple(r) for r in db.execute("""
            SELECT source_id, json_extract(data, '$.link_id'), reference, type
            FROM publication WHERE source='cdli' AND work_key=? AND scope!='historical'""", (key,)))
        require(actual == expected, f"Recheck publication and artifact records for {key}, "
                f"only in tablet records {list(actual - expected)[:5]}, "
                f"only in publication {list(expected - actual)[:5]}")
        checks[key] = {"links": len(links), "tablets": len({x["source_id"] for x in links}),
                       "outside": len(record["outside"])}
    return checks


def verify(catalogue, evidence=ROOT/"evidence", repository=None):
    """Raise for broken joins or stale indexes. Expose unresolved scholarship separately."""
    db = catalogue.db
    evidence = Path(evidence)
    require(not db.execute("PRAGMA foreign_key_check").fetchone(), "Broken foreign key")
    require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity failure")
    scope = verify_inputs(db, evidence, Path(repository) if repository else None)
    editions = verify_editions(db, evidence)
    if repository:
        editions.update(verify_originals(repository, evidence))
    require(editions["numbered"] + editions["no_numbered_lines"] == scope["registered"],
            "Registered original count mismatch")
    return {"scope": scope, "editions": editions, "relationships": verify_relations(db),
            "publication_backlinks": verify_backlinks(db, evidence),
            "records": verify_rows(db), "lookup": verify_lookup(catalogue), "sqlite_integrity": "ok"}
