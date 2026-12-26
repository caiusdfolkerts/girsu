"""Preserve joint options and exact-target compatibility in the evidence graph."""
from itertools import combinations, product
from math import prod
import json

from .connected import binding, target_pointer, walk


def address(version, pointer):
    return {"version_hash": version, "json_pointer": pointer}


def endpoint_error(owner, field, target):
    """Check direct endpoint classes, leaving other qualifications active."""
    kind, obj = owner
    target_kind, endpoint = target
    if field == "population_ref":
        return target_kind not in {"item", "measurement"} and not (
            target_kind == "entry" and endpoint["kind"] == "group")
    if kind != "relation" or field not in {"subject_id", "object_id"}:
        return False
    relation = obj["type"]
    if relation in {"balance_of", "discharges"}:
        return target_kind != "entry"
    if relation == "summarizes":
        return target_kind != ("membership" if field == "object_id" else "entry")
    if relation == "seal_owner":
        return target_kind != ("part" if field == "object_id" else "mention")
    if target_kind == "mention":
        return False
    if target_kind == "entry" and endpoint["kind"] == "group":
        return False
    if relation == "unclassified" and "value" in obj and field == "subject_id":
        return target_kind != "entry"
    if field == "object_id" and relation in {"unclassified", "nominal_association"}:
        return target_kind != "item"
    return True


def violations(option, ids, objects, owners):
    for assignment in option["assignments"]:
        target = assignment["target"]
        pointer = target_pointer(target, ids, objects)
        value = assignment["value"]
        field = target["field"].rsplit("/", 1)[-1]
        if field == "adopted" and isinstance(value, dict):
            field = "population_ref"
            value = value.get(field)
            pointer += "/" + field
        if field not in {"population_ref", "subject_id", "object_id"} or value is None:
            continue
        if value not in owners or endpoint_error(owners[target["record_id"]], field, owners[value]):
            diagnostic = {"reason": "mistyped_local_reference", "pointer": pointer,
                          "target_id": value, "field": field}
            yield diagnostic
            # The historical projection checks a rate endpoint both as a field
            # of the bundle and as a nested reference of the proposed object.
            if target["field"] == "/adopted":
                yield diagnostic.copy()


def deductions(qualification, q_pointer, branches, ids, version):
    """A coarse individual domain can be invariant across exhaustive readings."""
    if not qualification["alternatives"]["exhaustive"]:
        return []
    choices = [branch["assignments"] for branch in branches]
    if not choices or any(len(choice) != 1 for choice in choices):
        return []
    target = choices[0][0]["target"]
    if target["field"] != "/kind" or not ids[target["record_id"]].startswith("/mentions/"):
        return []
    if any(choice[0]["target"] != target for choice in choices):
        return []
    values = {choice[0]["value"] for choice in choices}
    if values != {"person", "unnamed_role_holder"}:
        return []
    return [{
        "rule": "exhaustive_individual_person_domain_v1", "kind": "conditional_domain_invariant",
        "target": address(version, ids[target["record_id"]] + target["field"]),
        "domain": "individual_person",
        "premise": ("IDENTITY_CONVENTIONS: person denotes an individual person; unnamed_role_holder "
                    "denotes an unnamed person designated by office. This coarse derived domain "
                    "selects neither canonical kind nor identity."),
        "canonical_promotion": False,
        "proof": {"qualification": q_pointer, "options": [b["option"] for b in branches],
                  "qualification_value": qualification,
                  "premise_policy": ("all listed atomic options, canonical target schema, and explicit "
                                     "direct endpoint constraints only; other qualifications remain active")},
    }]


def alternatives(record, row, source):
    qualifications = record["qualifications"]
    if not any("alternatives" in q for q in qualifications):
        return [], []
    version = row["version_hash"]
    objects, owners, ids = {}, {}, {}
    for pointer, obj, kind, _, candidate in walk(record):
        objects[pointer] = obj
        if "id" in obj and not candidate:
            owners[obj["id"]] = kind, obj
            ids[obj["id"]] = pointer
    sets, results = [], []
    for i, q in enumerate(qualifications):
        if "alternatives" not in q:
            continue
        q_pointer = f"/qualifications/{i}"
        exhaustive = q["alternatives"]["exhaustive"]
        branches, options = [], []
        for j, option in enumerate(q["alternatives"]["options"]):
            pointer = f"{q_pointer}/alternatives/options/{j}"
            problems = list(violations(option, ids, objects, owners))
            branches.append({"option": address(version, pointer), "option_id": option["id"],
                             "assignments": option["assignments"],
                             "status": "indeterminate_encoding" if problems else "admissible",
                             "violations": problems})
            assignments = [{**a["target"], "pointer": f"{pointer}/assignments/{k}",
                            "target": target_pointer(a["target"], ids, objects), "value": a["value"]}
                           for k, a in enumerate(option["assignments"])]
            options.append({"assignments": assignments, "id": option["id"], "pointer": pointer})
        evaluable = not any(b["violations"] for b in branches)
        status = "nonexhaustive_no_promotion"
        if exhaustive:
            status = "evaluated_exhaustive" if evaluable else "indeterminate_encoding"
        location = address(version, q_pointer)
        results.append({
            "binding": binding(row, source), "qualification": location, "exhaustive": exhaustive,
            "branch_set_evaluable": evaluable, "status": status, "branches": branches,
            "deductions": deductions(q, location, branches, ids, version) if evaluable else [],
            "target_errors": [],
            "other_qualification_context": [address(version, f"/qualifications/{k}")
                                            for k in range(len(qualifications)) if k != i],
            "scope": ("One encoded joint-option bundle at a time; no Cartesian mixing across "
                      "qualifications, no implicit independence, no canonical mutation"),
        })
        sets.append({"diagnostics": [], "exhaustive": exhaustive, "id": q["id"],
                     "options": options, "pointer": q_pointer, "unknown_other_branch": not exhaustive})
    return results, list(connections(sets, row))


def connections(sets, row):
    """Group sets linked by at least one exactly equal field address."""
    targets = [{a["target"] for option in s["options"] for a in option["assignments"]} for s in sets]
    remaining = set(range(len(sets)))
    while remaining:
        first = min(remaining)
        remaining.remove(first)
        component = [first]
        for i in component:
            neighbors = sorted(j for j in remaining if targets[i] & targets[j])
            component.extend(neighbors)
            remaining.difference_update(neighbors)
        if len(component) > 1:
            yield connection([sets[i] for i in sorted(component)], row)


def connection(sets, row):
    clauses = []
    for left, right in combinations(sets, 2):
        for a, b in product(left["options"], right["options"]):
            for x, y in product(a["assignments"], b["assignments"]):
                if x["target"] == y["target"] and x["value"] != y["value"]:
                    clauses.append({"assignments": [x, y], "not_both": [a["pointer"], b["pointer"]],
                                    "rule": "same_exact_field_cannot_have_unequal_typed_values",
                                    "target": x["target"]})
    count = prod(len(s["options"]) for s in sets)
    exhaustive = all(s["exhaustive"] for s in sets)
    worlds, forced, common = None, [], []
    reason = "nonexhaustive_unknown_other_branches"
    if exhaustive and count <= 100_000:
        worlds = []
        readings = []
        for options in product(*(s["options"] for s in sets)):
            pointers = [option["pointer"] for option in options]
            if any(set(clause["not_both"]).issubset(pointers) for clause in clauses):
                continue
            worlds.append(pointers)
            readings.append({a["target"]: a["value"] for option in options for a in option["assignments"]})
        if worlds:
            forced = [p for p in worlds[0] if all(p in w for w in worlds)]
            for target, value in readings[0].items():
                if all(target in world and world[target] == value for world in readings):
                    common.append({"target": target, "value": value})
        reason = None
    elif exhaustive:
        reason = "enumeration_limit"
    result = {"admissible_worlds": worlds, "cartesian_listed_worlds": count, "clauses": clauses,
            "common_assignments": common, "diagnostics": [], "enumeration_complete": worlds is not None,
            "forced_options": forced, "global_scientific_completeness": False,
            "model": "simultaneously_applicable_option_bundles_and_exact_target_equality_only",
            "sets": sets, "source_id": row["source_id"], "version_hash": row["version_hash"],
            "wholly_exhaustive": exhaustive}
    if worlds is None:
        result["withheld_reason"] = reason
    else:
        result["admissible_world_count"] = len(worlds)
        result["excluded_world_count"] = count - len(worlds)
    return result
