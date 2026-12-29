"""Verify the exported entries against the evidence and both database indexes."""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from .access import page_link
from .catalogue import ACCEPTED, item_match, numbered_series, reference_term, split_reference
from .common import CONFIDENCE, encode, normalize, read, sha
from .entry import input_digest
from .verify import require, valid_http_url


def checked_files(catalogue, folder):
    folder = Path(folder)
    manifest = json.loads((folder/"manifest.json").read_bytes())
    require(manifest["format"] == 1, "Unknown export format")
    require(manifest["inputs_sha256"] == input_digest(catalogue.db), "Export uses different evidence")
    for section in ("catalogue", "works"):
        name = section + ".jsonl.gz"
        item = manifest[section]
        require(item["file"] == name and sha(folder/name) == item["sha256"], f"Changed {name}")
    return manifest


def citations(db, entry, works, stats):
    """Match every exact label, locator and key, even within a group of witnesses."""
    pid = entry["source_id"]
    rows = {r["id"]:r for r in db.execute("""
        SELECT c.id,c.evidence_id,c.status,c.key_status,c.work_key,c.designation,c.reference,
               c.citation_class,c.scope,c.context_only
        FROM evidence e JOIN citation c ON e.id=c.evidence_id WHERE e.source_id=?""", (pid,))}
    for claim in entry["publications"]:
        key = claim.get("work_key")
        labels = {claim.get("designation"), *claim.get("alternate_designations", ())}
        for index in claim["citation_ids"]:
            row = rows.pop(index, None)
            require(row and row["evidence_id"] in claim["evidence"], f"Missing citation {index} on {pid}")
            require((not row["designation"] or row["designation"] in labels)
                    and (row["reference"] or None) == claim.get("reference"),
                    f"Lost designation or locator on {pid}, citation {index}")
            require((not row["work_key"] and not key) or works.get(row["work_key"]) == key and key,
                    f"Wrong work on {pid}, citation {index}")
            require(row["scope"] == claim["scope"] and row["citation_class"] == claim["citation_class"]
                    and bool(row["context_only"]) == claim.get("context_only", False)
                    and row["status"] == claim["status"]
                    and (not key or row["key_status"] == claim.get("key_status", claim["status"])),
                    f"Changed assessment on {pid}, citation {index}")
            stats["citation_occurrences"] += 1
            stats["context_occurrences"] += row["context_only"]
    require(not rows, f"Unexported citations on {pid}")
    stats["publication_claims"] += len(entry["publications"])


def check_entry(entry, targets, stats):
    pid = entry["source_id"]
    evidence = {x["id"]:x for x in entry["evidence"]}
    for section in ("object", "document", "identifiers", "publications", "relationships",
                    "resources", "editorial_history", "observations", "unidentified_seal_links", "review"):
        rows = entry[section]
        if isinstance(rows, dict):
            rows = (x for field in rows.values() for x in field)
        for row in rows:
            require(row.get("evidence") and all(i in evidence for i in row["evidence"]),
                    f"Untraceable {section} claim on {pid}")
            if section != "relationships":
                require(all(evidence[i].get("source_id",pid) == pid for i in row["evidence"]),
                        f"Claim imported from a different record on {pid}")
            if section != "review":
                require(row.get("status") in CONFIDENCE, f"Unknown {section} status on {pid}")
            if row.get("url"):
                require(valid_http_url(row["url"]), f"Invalid {section} URL on {pid}")
    for edge in entry["relationships"]:
        require(edge["target"] not in ("P533185","S999999"), f"Dummy seal target on {pid}")
        for observation in edge["observations"]:
            token = (observation["evidence_id"], observation["relation_index"], pid)
            require(token in targets, f"Unexpected link at {pid} {token}")
            targets.remove(token)
            stats["directional_observations"] += 1
    stats["relationships"] += len(entry["relationships"])
    stats["resource_claims"] += len(entry["resources"])
    stats["identifiers"] += len(entry["identifiers"])


def check_marks(catalogue, entry, stats):
    """Test every accepted numeric mark via the same lookup a reader uses."""
    pid = entry["source_id"]
    no_atf = entry["girsu"]["atf_state"] == "no_atf"

    def check(value):
        hits = catalogue.find(value, include_candidates=False)
        require(any(row["source_id"] == pid and any(item_match(m) for m in row["matches"])
                    for row in hits), f"Object lookup lost {value!r} on {pid}")

    seen = set()
    for field in ("museum_no", "other_inventory", "accession_no", "excavation_no"):
        for mark in entry["object"].get(field, ()):
            text = mark["value"]
            if mark["status"] not in ACCEPTED or not isinstance(text, str) or not re.search("[0-9]", text):
                continue
            stats["searched_marks"] += 1
            stats["component_marks"] += mark.get("scope") == "component"
            stats["no_atf_marks"] += no_atf
            if text in seen:
                continue
            check(text)
            seen.add(text)
            if m := re.fullmatch(r"Ist (L \d+)", text):
                check(m[1])
                stats["short_istanbul"] += 1
    stats["records_with_marks"] += bool(seen)
    stats["no_atf_with_marks"] += bool(seen) and no_atf


def compound_queries(catalogue):
    """Check full citations with qualifiers outside the ordinary item grammar."""
    queries = defaultdict(set)
    resolved = {}
    for key, pid, heading, ref in catalogue.db.execute("""
            SELECT f.canonical_key,e.source_id,c.designation,c.reference
            FROM citation c JOIN evidence e ON c.evidence_id=e.id JOIN work_family f ON f.key=c.work_key
            WHERE c.context_only=0 AND c.status IN ('confirmed','asserted')
              AND c.key_status IN ('confirmed','asserted') AND c.citation_class='reference'
              AND c.designation IS NOT NULL AND c.reference IS NOT NULL"""):
        if (not re.match(r"^(?:pp?\.|pls?\.|table|cols?\.|[§¶])\s*[0-9]", ref, re.I)
                or ref.startswith(heading) or heading.endswith(ref)):
            continue
        if heading not in resolved:
            try:
                resolved[heading] = catalogue.works.canonical(catalogue.resolve_work(heading))
            except ValueError:
                resolved[heading] = None
        if resolved[heading] != key:
            continue
        query = heading + " " + ref
        if split_reference(query, catalogue.resolve_work) != (heading, ref):
            queries[query].add(pid)
    return queries


def check_publication_queries(catalogue, stats):
    """Search the accepted bibliography through the public, unqualified reader.

    An abbreviation can also be a museum series or a text number. Test for
    omissions without declaring those independent readings to be errors.
    """
    def check(label, expected, counter):
        hits = catalogue.find(label, include_candidates=False)
        actual = {r["source_id"] for r in hits if any(item_match(m) for m in r["matches"])}
        missing = expected - actual
        require(not missing, f"Publication lookup lost {label!r} on {sorted(missing)[:3]}")
        stats[counter] += 1
        stats[counter + "_with_other_hits"] += bool(actual - expected)

    db = catalogue.db
    tablets = defaultdict(set)
    for key, pid in db.execute("SELECT canonical_key,source_id FROM work_tablet"):
        tablets[key].add(pid)
    labels = defaultdict(set)
    for label, field, key in db.execute("""
            SELECT DISTINCT l.value,l.field,f.canonical_key FROM work_label l
            JOIN work_family f ON l.key=f.key WHERE l.scope='work'
            AND l.status IN ('confirmed','asserted') ORDER BY 1,2,3"""):
        labels[label].add((field, key))
    series = defaultdict(set)
    for label, claims in labels.items():
        try:
            key = catalogue.works.canonical(catalogue.resolve_work(label))
        except ValueError:
            stats["ambiguous_work_labels"] += 1
            continue
        require({k for _, k in claims} == {key}, f"Unexpected work for {label!r}")
        if tablets[key]:
            check(label, tablets[key], "work_queries")
        if any(f in ("abbreviation", "designation") for f, _ in claims) and numbered_series(label):
            series[key].add(label)

    items = defaultdict(set)
    for key, pid, raw, native, heading in db.execute("""
            SELECT f.canonical_key,e.source_id,c.reference,c.work_key,c.designation
            FROM citation c JOIN evidence e ON c.evidence_id=e.id JOIN work_family f ON f.key=c.work_key
            WHERE c.context_only=0 AND c.status IN ('confirmed','asserted')
              AND c.key_status IN ('confirmed','asserted') AND c.reference IS NOT NULL"""):
        if key not in series or (native.startswith("ebl:") and re.fullmatch(r"\d+[a-z]?", raw, re.I)):
            continue
        ref = reference_term(raw)
        if re.fullmatch(r"\d+[a-z]?", ref):
            items[key, ref].add(pid)
        elif (heading or "").startswith("HLC") and (m := re.fullmatch(r"(?:hlc )?(\d+) \(pl\. \d+\)", ref)):
            items[key, m[1].lstrip("0")].add(pid)
    for (key, ref), pids in sorted(items.items()):
        seen = set()
        for label in sorted(series[key], key=lambda v: (len(v), v)):
            if normalize(label) not in seen:
                check(f"{label} {ref}", pids, "item_queries")
                seen.add(normalize(label))
    for label, pids in sorted(compound_queries(catalogue).items()):
        check(label, pids, "compound_queries")


def check_page_queries(catalogue, stats):
    """Every occurrence at an exact digital leaf must be reachable in both directions."""
    pages = defaultdict(list)
    for url, pid, cid in catalogue.db.execute("""
            SELECT c.url,e.source_id,c.id FROM citation c JOIN evidence e ON c.evidence_id=e.id
            WHERE c.url IS NOT NULL ORDER BY c.id"""):
        if page_link(url):
            pages[url].append((pid, cid))
    for url, occurrences in pages.items():
        hits = catalogue.find(url)
        found = [(r["source_id"], m["citation_id"]) for r in hits for m in r["matches"]
                 if m["field"] == "citation_page"]
        require(sorted(found) == sorted(occurrences), f"Incorrect page lookup for {url}")
    stats["page_queries"] = len(pages)
    stats["page_occurrences"] = sum(len(v) for v in pages.values())


def resource_urls(item):
    """Reconstruct exact item routes from the exported claim, including alternate views."""
    url = item.get("url")
    if not url or item["access"] == "invalid":
        return
    if (item["access"] in ("atf", "edition", "image_service", "manifest", "thumbnail", "viewer")
            or page_link(url)
            or item["access"] == "file" and item["kind"] in ("photo","hand_copy","drawing","image","model_3d","rendering")
            or item["kind"] == "info" and item.get("reader")):
        yield "url", url
    if item["kind"] == "glossary" and item.get("verification") == "exact record annotations":
        base = url.partition("#")[0]
        for page in item["pdf_pages"][1:]:
            yield "glossary_page", f"{base}#page={page}"
    for role in ("reader", "display_url", "ink_detail_url", "archive_reader"):
        if item.get(role) and (role != "reader" or item[role] != url):
            yield role, item[role]
    for light in item.get("alternate_lighting", ()):
        yield "alternate_lighting", light["url"]


def check_resource_queries(catalogue, addresses, stats):
    """Every view must lead back to the same evidence with the same qualifications."""
    total, = catalogue.db.execute("SELECT count(DISTINCT url) FROM resource_route").fetchone()
    require(len(addresses) == total, "Resource address count differs from the export")
    for url, claims in addresses.items():
        require(valid_http_url(url), f"Invalid linked resource {url!r}")
        shared = len({c[0] for c in claims}) > 1
        accepted = {c for c in claims if c[1] in ACCEPTED}
        for candidates, expected in ((True, claims), (False, accepted)):
            found = set()
            for entry in catalogue.find(url, field="resource_url", include_candidates=candidates):
                for hit in entry["matches"]:
                    require(hit["shared"] == shared and not ((shared or page_link(url)) and item_match(hit)),
                            f"Unsafe shared resource or digital page lookup {url!r}")
                    found.add((entry["source_id"], hit["status"], hit["role"], hit["kind"],
                               hit["scope"], hit["evidence_id"]))
            require(found == expected, f"Incorrect resource lookup for {url!r}")
        stats["resource_urls"] += 1
        stats["shared_resource_urls"] += shared
        stats["accepted_resource_urls"] += bool(accepted)


def audit(catalogue, directory):
    """Recreate all entries. Check the original occurrences independently of grouping."""
    db = catalogue.db
    folder = Path(directory)
    manifest = checked_files(catalogue, folder)
    stats = Counter()
    keys = dict(db.execute("SELECT key,canonical_key FROM work_family"))
    require(len(keys) == db.execute("SELECT count(*) FROM work").fetchone()[0], "Work without family")
    used = set()
    for work, expected in zip(read(folder/"works.jsonl.gz"), catalogue.works.records(), strict=True):
        require(work == expected, f'Work export changed for {work["key"]}')
        require(work["sources"] and work["key"] in work["keys"], "Unattested work")
        for key in work["keys"]:
            require(key not in used and keys.get(key) == work["key"], f"Misplaced work key {key}")
            used.add(key)
        stats["works"] += 1
    require(used == set(keys), "Incomplete work export")
    stats["work_keys"] = len(keys)
    by_work = {}
    addresses = defaultdict(set)
    targets = set()
    for eid, n, pid, other in db.execute("SELECT evidence_id,position,source_id,target_p FROM relationship"):
        targets.add((eid, n, pid))
        if other:
            targets.add((eid, n, other))
        stats["source_relations"] += 1
    for exported, expected in zip(read(folder/"catalogue.jsonl.gz"), catalogue.entries, strict=True):
        pid = exported["source_id"]
        require(exported == expected or encode(exported) == encode(expected), f"Stale entry on {pid}")
        check_entry(exported, targets, stats)
        check_marks(catalogue, exported, stats)
        citations(db, exported, keys, stats)
        for item in exported["resources"]:
            for role, url in resource_urls(item):
                for eid in item["evidence"]:
                    addresses[url].add((pid, item["status"], role, item["kind"], item["scope"], eid))
        for item in exported["publications"]:
            key = item.get("work_key")
            if (key and not item.get("context_only") and item["status"] in ("asserted","confirmed")
                    and item.get("key_status", item["status"]) in ("asserted","confirmed")):
                by_work.setdefault(key, Counter())[pid] += len(item["citation_ids"])
        stats["catalogue"] += 1
        stats[exported["girsu"]["atf_state"]] += 1
    require(not targets, f"Missing {len(targets)} relationship endpoints")
    for name in ("works", "catalogue"):
        require(stats[name] == manifest[name]["records"], f"Wrong {name} row count")
    require(stats["catalogue"] == len(catalogue), "Missing Girsu entries")
    # Compare both SQL and the public reader to the independently grouped
    # export, including works with no individual or accepted references.
    for key in sorted(set(keys.values())):
        expected = by_work.get(key, {})
        require(catalogue.work_tablets(key) == sorted(expected), f"Reverse lookup mismatch for {key}")
    pairs = sum(len(v) for v in by_work.values())
    for key, pid, n in db.execute("SELECT canonical_key,source_id,citations FROM work_tablet"):
        require(by_work.get(key, {}).pop(pid, None) == n, f"Reverse index disagreement on {key} {pid}")
    require(not any(by_work.values()), "Missing work–tablet pairs")
    stats["work_tablet_pairs"] = pairs
    check_publication_queries(catalogue, stats)
    check_page_queries(catalogue, stats)
    check_resource_queries(catalogue, addresses, stats)
    return dict(stats)
