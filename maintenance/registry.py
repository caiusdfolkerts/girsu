"""Cross-check the source register, historical witnesses and version selection."""

from base64 import b64decode, b64encode
from collections import Counter
from functools import cache
from pathlib import Path
import re
from types import MappingProxyType

from .storage import canonical, check_header, decode, digest, encode, require, rows


def unique(table, key):
    index = {}
    for row in table:
        value = row[key]
        require(value not in index, f"duplicate {key}: {value}")
        index[value] = row
    return index


def originals(root):
    witnesses, kinds = {}, {}
    for row in rows(root, "originals"):
        sid, kind, h = row["source_id"], row["kind"], row["sha256"]
        require(kind in {"registered", "canonical", "historical_local_archival_acceptance"}
                and (sid, kind) not in kinds, f"{sid}: unexpected or duplicate witness {kind}")
        raw = b64decode(row["original_bytes_b64"], validate=True)
        require(b64encode(raw).decode() == row["original_bytes_b64"] and digest(raw) == h,
                f"{sid}: corrupt witness")
        check_header(raw.decode("utf-8").split("\n"), sid)
        witnesses[sid, h] = raw
        kinds[sid, kind] = h
    return witnesses, kinds


@cache
def comparison_witnesses():
    """Share the bundled originals for version-bound comparisons during replay."""
    return MappingProxyType(originals(Path(__file__).resolve().parents[1])[0])


def check_source(row, witnesses, kinds):
    sid, ledger = row["source_id"], row["ledger"]
    v = row["current_version_hash"]
    head = ledger["canonical"] or {}
    require(re.fullmatch(r"P[0-9]{6}", sid) and ledger["source_id"] == sid
            and ledger["coverage_status"] == row["coverage_status"]
            and head.get("state") == row["canonical_state"] and head.get("current_hash") == v,
            f"{sid}: inconsistent ledger head")
    registered = kinds[sid, "registered"]
    require(ledger["registered_original"]["id"] == sid
            and ledger["registered_original"]["sha256"] == registered,
            f"{sid}: registration mismatch")
    if head:
        require(head["source_id"] == sid and head["original_hash"] ==
                kinds.get((sid, "canonical"), registered), f"{sid}: canonical witness mismatch")
    for kind in ("registered", "canonical"):
        artifact = ledger.get(kind + "_original_artifact")
        if kind == "registered" or artifact is not None:
            h = kinds[sid, kind]
            require(artifact and artifact["sha256"] == h
                    and artifact["bytes"] == len(witnesses[sid, h]), f"{sid}: {kind} artifact")
    current = ledger.get("current_record_artifact")
    require((current is None and v is None) or
            (v and current and current["sha256"] == v and current["source_id"] == sid),
            f"{sid}: version artifact mismatch")
    decision, delivery = ledger.get("current_decision"), ledger.get("current_delivery")
    if decision:
        require(v and decision["verdict"] == "accepted" and decision["version_hash"] == v,
                f"{sid}: decision on wrong version")
        report = decode(decision["findings"].encode())
        require(report["checks"] and not report["findings"], f"{sid}: decision findings")
    if delivery:
        require(decision and delivery["decision_id"] == decision["id"] and
                delivery["version_hash"] == v, f"{sid}: misbound delivery")
    audit = ledger.get("audit")
    if audit:
        require(audit["source_id"] == sid and audit["original_hash"] == head["original_hash"]
                and (audit["status"] != "paused_unverified" or audit["anchor_hash"] == v),
                f"{sid}: misbound audit")


def check_admissions(root, sources, versions, witnesses):
    active = {}
    seen = set()
    for r in rows(root, "admission"):
        sid, v, p = r["source_id"], r["version_hash"], r["admission"]
        key = r["binding"]
        require(key not in seen and sid in sources and type(r["active"]) is bool,
                f"{sid}: duplicate or invalid admission")
        seen.add(key)
        h = p["original_hash"]
        require(p["source_id"] == sid and p["version_hash"] == v == p["record_bytes_binding"]["sha256"]
                and p["original_bytes_binding"]["sha256"] == h
                and len(witnesses[sid, h]) == p["original_bytes_binding"]["bytes"],
                f"{sid}: admission payload mismatch")
        if v in versions:
            require(versions[v][:3] == (sid, h, p["record_bytes_binding"]["bytes"]),
                    f"{sid}: admitted byte count or original mismatch")
        if p.get("validation_raw"):
            report = decode(p["validation_raw"].encode())
            require(report["valid"] is True and not report["errors"]
                    and report["record_binding"]["sha256"] == v, f"{sid}: validation receipt")
        if r["active"]:
            require(sid not in active and sources[sid]["current_version_hash"] == v,
                    f"{sid}: wrong active admission")
            active[sid] = dict(version_hash=v, binding=key)
    require(active == {s: x["ledger"]["scientific_graph"] for s, x in sources.items()
                       if x["ledger"].get("scientific_graph")}, "admission heads disagree")
    return len(seen)


def check_documentary(root, sources, witnesses, kinds, versions):
    catalogue = unique(rows(root, "catalogue"), "source_id")
    require(not catalogue.keys() & sources.keys(), "catalogue-only ID also registered")
    for sid, row in catalogue.items():
        m = row["metadata"]
        require(m["p_number"] == sid and m["atf_present"] == "False"
                and m["atf_record_count"] == "0" and not m["atf_raw"], f"{sid}: catalogue-only")
    available = unique(rows(root, "availability"), "source_id")
    require(available.keys() == {s for s, x in sources.items() if x["ledger"].get("documentary_graph")},
            "documentary visibility mismatch")
    for sid, row in available.items():
        a = row["availability"]
        h = kinds[sid, "registered"]
        original = witnesses[sid, h]
        require(a["original"]["sha256"] == h and a["original"]["bytes"] == len(original)
                and row["current"] is True and sources[sid]["current_version_hash"] is None
                and a["canonical_scientific_record"] is None and not a["claims"] and not a["measurements"],
                f"{sid}: documentary witness or authority")
        lines = [dict(line=i, literal=t) for i, t in enumerate(original.decode().splitlines(), 1)
                 if t.strip()]
        require(lines == a["literal_source_lines"], f"{sid}: documentary literal mismatch")
        head = sources[sid]["ledger"]["documentary_graph"]
        require(head["binding"] == row["binding"] == digest(encode(a)[:-1])
                and head["authority_sha256"] == row["authority_sha256"], f"{sid}: availability hash")
    aliases = unique(rows(root, "aliases"), "source_id")
    for sid, row in aliases.items():
        target = row["target_source_id"]
        require(sid != target and row["identity_merge"] == 0
                and row["relation_kind"] == "documentary_alias_only_no_duplicate_transaction"
                and kinds[sid, "registered"] == row["original_hash"]
                and versions[row["target_version_at_disposition"]][0] == target
                and sources[sid]["current_version_hash"] is None, f"{sid}: invalid documentary alias")
    return dict(catalogue_only=len(catalogue), availability=len(available), aliases=len(aliases))


def register(row, witnesses, versions):
    sid, v, h = row["source_id"], row["version_hash"], row["original_hash"]
    raw = row["record_json"].encode()
    require(v not in versions and digest(raw) == v, f"{sid}: duplicate or corrupt version {v}")
    r = canonical(raw)
    d = r["document"]
    require(d["source_id"] == sid and d["source_version"] ==
            dict(sha256=h, bytes=len(witnesses[sid, h]), encoding="utf-8"),
            f"{sid}: canonical source binding")
    versions[v] = sid, h, len(raw), d["revision"]
    return r


def check_predecessor(doc, versions):
    prior = doc["supersedes"]
    if prior is None:
        require(doc["revision"] == 1, "missing predecessor")
        return None
    sid = doc["source_id"]
    require(prior["source_id"] == sid and prior["revision"] + 1 == doc["revision"]
            and prior["bytes"] > 0 and re.fullmatch("[0-9a-f]{64}", prior["sha256"]),
            f"{sid}: invalid predecessor reference")
    saved = versions.get(prior["sha256"])
    if saved is not None:
        require((saved[0], saved[2], saved[3]) == (sid, prior["bytes"], prior["revision"]),
                f"{sid}: misbound predecessor")
    return saved is not None


def content_counts(record):
    """Count objects at their owning V1 paths, keeping branch values separate."""
    doc, entries = record["document"], record["entries"]
    measures = [m for entry in entries for m in entry.get("measurements") or []]
    options = [q["alternatives"]["options"] for q in record["qualifications"] if "alternatives" in q]
    return {
        **{k: len(record[k]) for k in ("entries", "relations", "mentions", "qualifications", "reasoning")},
        **{k: len(doc[k]) for k in ("evidence", "parts", "dates", "purposes")},
        "supporting_sources": len(record.get("supporting_sources", [])),
        "items": sum(len(e.get("items") or []) for e in entries),
        "measurements": len(measures),
        "memberships": sum(e.get("membership") is not None for e in entries),
        "derivations": sum(m.get("derivation") is not None for m in measures),
        "geometric_axes": sum(m.get("geometric_axis") is not None for m in measures),
        "alternative_sets": len(options),
        "options": sum(map(len, options)),
        "assignments": sum(len(o["assignments"]) for group in options for o in group),
    }


def validate(root, *, semantics=True):
    """Check all scientific heads and the integrity (not acceptance) of history."""
    from .validator import validate as validate_record
    sources = unique(rows(root, "sources"), "source_id")
    witnesses, kinds = originals(root)
    require({s for s, k in kinds if k == "registered"} == sources.keys()
            and all(s in sources for s, _ in kinds), "registered population mismatch")
    for source in sources.values():
        check_source(source, witnesses, kinds)

    versions, history, ancestors = {}, {}, []
    missing = {}
    for row in rows(root, "history"):
        require(row["current"] is False, "historical head marked current")
        doc = register(row, witnesses, versions)["document"]
        ancestors.append({k: doc[k] for k in ("source_id", "revision", "supersedes")})
        history[row["version_hash"]] = row["record_json"].encode()
    selected, numbers, archived = set(), set(), []
    counts, population, present, archival = Counter(), Counter(), Counter(), Counter()
    genres, mentions, coverage = Counter(), Counter(), Counter()
    failures = []
    for row in rows(root, "records"):
        sid, v, no = row["source_id"], row["version_hash"], row["record_no"]
        require(sid not in selected and type(no) is int and no > 0 and no not in numbers,
                f"{sid}: duplicate selection or record number")
        selected.add(sid)
        numbers.add(no)
        r = register(row, witnesses, versions)
        doc = r["document"]
        found = check_predecessor(doc, versions)
        if found is False:
            missing[doc["supersedes"]["sha256"]] = doc["supersedes"]
        if found is not None:
            counts["resolved_predecessors" if found else "missing_predecessors"] += 1
        source = sources[sid]
        ledger = source["ledger"]
        current = v == source["current_version_hash"]
        require(row["current"] is current and row["gp_binding"] ==
                (ledger.get("scientific_graph") or {}).get("binding"), f"{sid}: head or admission")
        require(row["original_hash"] == ledger["canonical"]["original_hash"],
                f"{sid}: selected witness differs from ledger")
        if current:
            counts["current"] += 1
            contents = content_counts(r)
            population.update(contents)
            present.update(key for key, n in contents.items() if n)
            genres[doc["document_type"] or "null"] += 1
            mentions.update(m["kind"] or "null" for m in r["mentions"])
            coverage[doc["coverage"]["status"]] += 1
        else:
            require(source["current_version_hash"] is None and
                    ledger["archival_selection"]["selected_version_hash"] == v and
                    kinds[sid, "historical_local_archival_acceptance"] == row["original_hash"],
                    f"{sid}: not an archival selection")
            archived.append(sid)
            archival.update(content_counts(r))
        if semantics:
            errors = validate_record(r, witnesses[sid, row["original_hash"]], witnesses=witnesses,
                                     predecessor=history.get((doc["supersedes"] or {}).get("sha256")))
            if errors:
                failures.append((sid, errors))
        counts["canonical_bytes"] += versions[v][2]
    for doc in ancestors:
        if check_predecessor(doc, versions) is False:
            missing[doc["supersedes"]["sha256"]] = doc["supersedes"]
    unavailable = Path(__file__).with_name("evidence") / "baseline/unavailable.json"
    declared = unique(decode(unavailable.read_bytes()), "sha256")
    require(declared == missing, "predecessor inventory differs from the documented gaps")
    counts["unavailable_across_all_versions"] = len(missing)
    require(selected - set(archived) == {s for s, r in sources.items() if r["current_version_hash"]},
            "selected population mismatch")
    require(not failures, f"{len(failures)} invalid selections: {failures[:10]}")
    counts.update(records=len(selected), history=len(history), sources=len(sources), originals=len(kinds),
                  original_bytes=sum(len(witnesses[s, h]) for (s, _), h in kinds.items()),
                  admission=check_admissions(root, sources, versions, witnesses))
    counts.update(check_documentary(root, sources, witnesses, kinds, versions))
    return dict(counts, archival_source_ids=sorted(archived), archival_objects=dict(archival),
                current_objects=dict(population),
                current_sources_with=dict(present), current_document_types=dict(genres),
                current_mention_kinds=dict(mentions), current_coverage=dict(coverage))
