"""Resolve stored references against canonical objects, independently of graph construction."""

from collections import Counter
from functools import lru_cache
import json

from girsu import resolve_pointer
from .graph.accounting import STREAMS
from .registry import unique
from .storage import decode, encode, require, rows


def contents(obj):
    yield obj
    if isinstance(obj, dict):
        for value in obj.values():
            yield from contents(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from contents(value)


def pointers(obj, path=""):
    """Build a flat lookup for the millions of node and incidence checks."""
    yield path, obj
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield from pointers(value, path + "/" + key.replace("~", "~0").replace("/", "~1"))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            yield from pointers(value, f"{path}/{i}")


def connected(row, record):
    paths = dict(pointers(record))
    objects = {p for p, obj in paths.items() if p and isinstance(obj, dict)}
    nodes = row["nodes"]
    require(not row["identity_unions"] and len(objects) == len(nodes), "node or identity scope")
    for path, key, kind, layer, _ in nodes:
        require(path in objects and paths[path].get("id") == key, f"node {path}")
        objects.remove(path)
        require((layer == "candidate") == ("/alternatives/options/" in path), f"layer {path}")
    references = 0
    for i, j, relation, path, layer, *destination in row["incidences"]:
        require(0 <= i < len(nodes) and 0 <= j < len(nodes), f"node index at {path}")
        start, end = nodes[i], nodes[j]
        require(path.startswith(start[0] + "/") and path in paths, f"origin {path}")
        if relation == "contains":
            require(path == end[0] and layer == end[3] and not destination, f"containment {path}")
        else:
            require(destination == ["local", end[0]] and layer == start[3]
                    and end[3] == "encoded" and end[1] and paths[path] == end[1],
                    f"reference {path}")
            references += 1
    for q in row["qualification_targets"]:
        require(paths[q["pointer"]]["id"] == q["id"], "qualification link")
        for t in q["targets"]:
            validate_target(paths, t, t["pointer"])
    for assignment in row["candidate_bundles"]:
        obj = paths[assignment["pointer"]]
        require(obj["target"] == assignment["target"], "candidate target")
        validate_target(paths, obj["target"], assignment["target_pointer"])
    return Counter(nodes=len(nodes), incidences=len(row["incidences"]), references=references,
                   candidate_nodes=sum(n[3] == "candidate" for n in nodes),
                   convention_edges=len(row["convention_edges"]))


def validate_target(paths, target, path):
    owner = path.removesuffix(target["field"])
    require(path in paths and owner != path and paths[owner]["id"] == target["record_id"],
            f"target {path}")


def shared(root, lookup):
    hubs = unique(rows(root, "shared_hubs"), "id")
    links, records = Counter(), Counter()
    for row in rows(root, "shared_incidences"):
        record = lookup(row["record_hash"])
        touched = set()
        for key, owner, path, mode, *detail in row["incidences"]:
            hub = hubs[key]
            require(resolve_pointer(record, owner).get("id"), f"shared owner {owner}")
            value = resolve_pointer(record, path)
            if mode == "property_name":
                value = path.rsplit("/", 1)[1].replace("~1", "/").replace("~0", "~")
            elif mode == "object_description":
                require(owner == path and value["kind"] == "calendar", "calendar owner")
                for name, state in hub["value"].items():
                    field = value.get(name)
                    if name == "occurrence" and field:
                        field = field["value"]
                    require(state == dict(present=name in value, value=field), "calendar component")
            else:
                require(mode == "value", f"unknown incidence mode {mode}")
            if mode != "object_description":
                require(value == hub["value"], f"shared feature {path}")
            for assignment in detail:
                target = resolve_pointer(record, assignment["assignment"])["target"]
                dest = assignment["target"]
                resolve_pointer(record, dest)
                require(dest.endswith(target["field"]) and
                        resolve_pointer(record, dest.removesuffix(target["field"]))["id"]
                        == target["record_id"], f"shared target {dest}")
            links[key] += 1
            touched.add(key)
        records.update(touched)
    require(links == Counter({k: h["incidences"] for k, h in hubs.items()})
            and records == Counter({k: h["records"] for k, h in hubs.items()})
            and all(n >= 2 for n in records.values()), "shared incidence counts")
    return dict(hubs=len(hubs), incidences=sum(links.values()))


def proofs(root):
    """Match the cited digest, one-based artifact line, inference and exact target."""
    pending = {}
    count = 0
    for row in rows(root, "accounting_conclusions"):
        require(row["proofs"], "unproved conclusion")
        for proof in row["proofs"]:
            location = proof["artifact"], proof["jsonl_line"], proof["json_pointer"]
            require(location not in pending, f"duplicate proof {location}")
            pending[location] = row, proof
            count += 1
    for name, filename in STREAMS.items():
        meta = decode((root / "data/graph" / name / "manifest.json").read_bytes())
        artifact, = meta["sources"]
        require(artifact["name"] == "accounting/" + filename, f"wrong source {name}")
        for line, row in enumerate(rows(root, name), 1):
            for i, inference in enumerate(row["inferences"]):
                location = filename, line, f"/inferences/{i}"
                require(location in pending, f"uncited inference {location}")
                conclusion, proof = pending.pop(location)
                target = conclusion["target"]
                require(artifact["sha256"] == proof["artifact_sha256"]
                        and encode(inference["value"]) == encode(conclusion["key"]["typed_value"])
                        and all(inference["output"][k] == v for k, v in target.items())
                        and proof["rule"] == inference["rule"]
                        and proof["conditions"] == inference["conditions"], f"wrong proof {location}")
    require(not pending, f"missing proof {next(iter(pending), None)}")
    return dict(accounting_proof_references=count)


def derived(root, lookup):
    counts = Counter()
    for name in ("accounting_accounts", "accounting_linear_systems", "accounting_conclusions",
                 "alternatives", "count_bounds", "documentary_bridges", "temporal"):
        for row in rows(root, name):
            if name == "alternatives":
                require(row["branch_set_evaluable"] and not row["target_errors"] and
                        all(not b["violations"] and b["status"] == "admissible" for b in row["branches"]),
                        f"{row['binding']['source_id']}: invalid alternative branch")
                counts["sets"] += 1
                counts["options"] += len(row["branches"])
            for obj in contents(row):
                if isinstance(obj, dict) and "version_hash" in obj and "json_pointer" in obj:
                    if obj.get("resolved") is False:
                        require(obj["json_pointer"] is None, "ambiguous unresolved address")
                        counts["unresolved"] += 1
                        continue
                    target = resolve_pointer(lookup(obj["version_hash"]), obj["json_pointer"])
                    if "local_id" in obj:
                        require(target["id"] == obj["local_id"], f"wrong local object {obj}")
                    counts["resolved"] += 1
                if name == "temporal" and isinstance(obj, str) and obj[64:66] == "#/":
                    require(obj[:64] == row["context"]["record_hash"], "temporal version")
                    resolve_pointer(lookup(obj[:64]), obj[65:])
                    counts["temporal"] += 1
    return dict(counts)


def validate(root):
    heads, raw = {}, {}
    for row in rows(root, "records"):
        heads[row["source_id"]] = row["version_hash"]
        raw[row["version_hash"]] = row["record_json"]

    @lru_cache(maxsize=8)
    def lookup(version):
        return json.loads(raw[version])

    counts = Counter()
    for row in rows(root, "connected"):
        header = row["binding"]
        record = lookup(header["version_hash"])
        require(record["document"]["source_id"] == header["source_id"], "graph source binding")
        counts.update(connected(row, record))
        counts["records"] += 1
    return dict(connected=dict(counts), shared=shared(root, lookup),
                derived=derived(root, lookup), documentary=documentary(root, lookup, heads),
                connected_assignments=connections(root, lookup), **proofs(root))


def unassigned_holds(record, paths, q, targets):
    """Report a screening lead when a hold masks an unassigned positive field."""
    declared = [paths[t["record_id"]] + t["field"] for t in q["targets"]]
    require(declared == targets, f"{q['id']}: default hold scope differs from canonical targets")
    assigned = {(a["target"]["record_id"], a["target"]["field"])
                for opt in q["alternatives"]["options"] for a in opt["assignments"]}
    for target, path in zip(q["targets"], declared):
        pair = target["record_id"], target["field"]
        if pair not in assigned and resolve_pointer(record, path) is not None:
            yield [record["document"]["source_id"], q["id"], *pair]


def default_policy(root):
    """Check exact targets and withheld fields without invoking the preference parser."""
    counts = Counter()
    current = Counter()
    indirect = []
    canonical = {r["version_hash"]: r["record_json"] for r in rows(root, "records")}
    for row in rows(root, "default_records"):
        v = row["version_hash"]
        record = json.loads(canonical.pop(v))
        source = row["source_id"]
        out = row["record"]
        require(record["document"]["source_id"] == source and not row["canonical_mutated"]
                and row["scientific_review_credit"] == 0, f"{source}: changed default authority")
        if row["current"]:
            current["records"] += 1
            current["with_branches"] += int(row["has_branches"])
            current["with_ambiguity"] += int(row["has_ambiguity"])
            for rel in record["relations"]:
                current[rel["type"]] += 1
        if not row["branches"]:
            require(out == record, f"{source}: unannotated default change")
            continue
        paths = {obj["id"]: path for path, obj in pointers(record)
                 if isinstance(obj, dict) and "id" in obj and "/alternatives/" not in path}
        previous = {}
        for branch in row["branches"]:
            q = resolve_pointer(record, branch["evidence_pointer"])
            require(q["id"] == branch["qualification_id"], f"{source}: qualification binding")
            for path in branch["targets"]:
                resolve_pointer(record, path)
            if not branch["is_identified_branch"]:
                counts["qualification_annotations"] += 1
                continue
            typed = "alternatives" in q
            counts[("typed_" if typed else "prose_") + branch["status"]] += 1
            if typed:
                bookmark = resolve_pointer(out, branch["evidence_pointer"])["branch_evidence"]
                require(bookmark == dict(source_id=source, version_hash=v,
                                         json_pointer=branch["evidence_pointer"] + "/alternatives"),
                        f"{source}: missing evidence pointer")
            if branch["status"] == "held":
                if typed and row["current"]:
                    indirect.extend(unassigned_holds(record, paths, q, branch["targets"]))
                for path in branch["targets"]:
                    require(held_null(out, path), f"{source}: held target active {path}")
                    counts["held_targets"] += 1
                continue
            require(branch["status"] == "selected", f"{source}: unknown branch status")
            for dependency in branch["dependencies"]:
                require(previous.get(dependency["qualification"]) == dependency["choice_sha256"]
                        and bool(dependency["choice_sha256"]), f"{source}: unproved dependency")
            previous[q["id"]] = branch["choice_sha256"]
            if branch["choice"] == "option":
                opt = resolve_pointer(record, branch["option_pointer"])
                require(opt in q["alternatives"]["options"] and opt["id"] == branch["option_id"],
                        f"{source}: option from wrong set")
                for assignment in opt["assignments"]:
                    target = assignment["target"]
                    path = paths[target["record_id"]] + target["field"]
                    require(path in branch["targets"] and
                            encode(resolve_pointer(out, path)) == encode(assignment["value"]),
                            f"{source}: partial option at {path}")
            else:
                require(branch["choice"] == "current" and all(resolve_pointer(out, p) ==
                        resolve_pointer(record, p) for p in branch["targets"]), f"{source}: retention")
    require(not canonical, "missing default rows")
    return dict(decisions=dict(counts), current=dict(current), unassigned_holds=sorted(indirect))


def held_null(record, path):
    """Only an actual null may hide a descendant, never a misspelled field."""
    obj = record
    for part in path.split("/")[1:]:
        if obj is None:
            return True
        obj = resolve_pointer(obj, "/" + part)
    return obj is None


def documentary(root, lookup, heads):
    """Check exact witness joins and keep unresolved citations in their own population."""
    missing = {}
    links = {}
    for row in rows(root, "cross_record_citations"):
        version, path = row["from"]
        support = resolve_pointer(lookup(version), path)
        cited = row["citation"]
        target = heads.get(support["source_id"])
        destination = row["to_record_version"]
        require(support["id"] == cited["owner_id"] and path == cited["pointer"]
                and support["source_version"] == cited["source_version"]
                and support["source_id"] == cited["source_id"]
                and row["relationship"] == "documentary_support_not_identity",
                f"citation binding at {version} {path}")
        if target and lookup(target)["document"]["source_version"] == support["source_version"]:
            require(target == destination and row["resolution"] == "exact_original_version",
                    "wrong citation destination")
            links[version, path] = destination
        else:
            require(destination is None, "ineligible documentary join")
            missing[version, path] = ("source_version_not_identical" if target
                                      else "no_selected_canonical_record")
    unresolved = list(rows(root, "unresolved_documentary_citations"))
    for row in unresolved:
        key = row["record_version"], row["pointer"]
        require(missing.pop(key, None) == row["reason"], "unmatched unresolved citation")
    require(not missing, "lost unresolved citations")
    bridges = 0
    for row in rows(root, "documentary_bridges"):
        origin, target = row["from"], row["to"]
        version, path = origin["version_hash"], origin["json_pointer"]
        prefix = path.rsplit("/evidence/", 1)[0]
        source, other = lookup(version), lookup(target["version_hash"])
        require(links[version, prefix] == target["version_hash"]
                and row["premise_pointer"] == prefix + "/source_version"
                and resolve_pointer(source, row["premise_pointer"]) == row["source_version"]
                and resolve_pointer(source, path)["spans"]
                == resolve_pointer(other, target["json_pointer"])["spans"]
                and row["identity_or_event_equivalence"] is False, "documentary bridge")
        bridges += 1
    return dict(exact=len(links), unresolved=len(unresolved), bridges=bridges)


def connections(root, lookup):
    count = 0
    for row in rows(root, "alternative_connections"):
        record = lookup(row["version_hash"])
        for group in row["sets"]:
            q = resolve_pointer(record, group["pointer"])
            require(q["id"] == group["id"] and q["alternatives"]["exhaustive"] is group["exhaustive"],
                    "qualification set mismatch")
            for option in group["options"]:
                original = resolve_pointer(record, option["pointer"])
                require(original["id"] == option["id"] and original in q["alternatives"]["options"],
                        "option set mismatch")
                for assignment in option["assignments"]:
                    stored = resolve_pointer(record, assignment["pointer"])
                    owner, field = assignment["record_id"], assignment["field"]
                    path = assignment["target"]
                    require(stored in original["assignments"]
                            and stored["target"] == dict(record_id=owner, field=field)
                            and encode(stored["value"]) == encode(assignment["value"])
                            and path.endswith(field)
                            and resolve_pointer(record, path.removesuffix(field))["id"] == owner,
                            "detached option assignment")
                    resolve_pointer(record, path)
                    count += 1
    return count
