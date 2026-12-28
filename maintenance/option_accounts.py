"""Apply the V1 operand checks in each conditional world, without combining options."""

from .accounts import (
    _axis, _check_membership_axes, _check_order, _check_scope, evaluate_recipe, recipe_inputs,
)
from .alternatives import _project
from .recaps import _partial_operands, _unwritten_positions
from .storage import decisions_for, require
from .validator.common import cycle_nodes, local_index


def decisions():
    return decisions_for("option_accounts", key="option")


def repair(record, plan, original):
    """Only restore the physical order of these proposed recap operands."""
    index = local_index(record)
    changes = []
    for step in plan:
        q, key = index[step["qualification"]], step["membership"]
        option, = (o for o in q["alternatives"]["options"] if o["id"] == step["option"])
        target = dict(record_id=key, field="/member_measurement_ids")
        assignment, = (a for a in option["assignments"] if a["target"] == target)
        members = assignment["value"]
        require(members == step["members"] and index[key]["state"] == "unresolved"
                and index[key]["member_measurement_ids"] is None and target in q["targets"],
                f"{key}: changed membership")

        def line(mid):
            first = index[mid]["expression"]["terms"][0]["evidence"][0]
            return index[first]["spans"][0]["line"]

        lines = list(map(line, members))
        require(lines == step["lines"] and len(set(lines)) == len(lines)
                and lines != sorted(lines), f"{key}: changed operand positions")
        assignment["value"] = sorted(members, key=line)
        changes.append(dict(id=option["id"], membership=key, prior=members,
                            result=assignment["value"]))
    return changes


def _check(view, targets):
    entries = view["entries"]
    measures = {m["id"]: m for e in entries for m in e.get("measurements") or ()}
    groups = {g["id"]: g for e in entries if (g := e.get("membership"))}
    recipes = {k: m["derivation"] for k, m in measures.items() if "derivation" in m}
    deps = {k: recipe_inputs(d, groups) for k, d in recipes.items()}
    issues = []
    if nodes := cycle_nodes(deps):
        issues.append("numerical_cycle " + ", ".join(nodes))
    _check_scope(measures, groups, view["relations"], deps, issues)
    _check_membership_axes(entries, measures, issues)
    _check_order(view, measures, groups, issues)
    issues.extend(_unwritten_positions(view))
    issues.extend(_partial_operands(entries))
    # A proposed scalar alone does not choose all the open inputs of a
    # different calculation. Check the results the option itself supplies.
    changed = {owner for owner, _ in targets}
    changed.update(m["id"] for e in entries if (e["id"], "/measurements") in targets
                   for m in e.get("measurements") or ())
    for k, recipe in recipes.items():
        value = measures[k]["adopted"]
        if changed.isdisjoint((k, recipe["id"], recipe.get("membership_id"))):
            continue
        try:
            # Even a held output cannot license a duplicate additive input.
            # An open operand can still leave the calculation unevaluated.
            expected = evaluate_recipe(recipe, measures, groups)
            if not value:
                continue
            quantity = value.get("numerator", value)
            if expected != (*_axis(quantity), quantity["components"]):
                issues.append(f"{k}: proposed result differs from recipe or lacks inputs")
        except ValueError as exc:
            issues.append(f"{k}: {exc}")
    return issues


def errors(record):
    """For publication, after structural and branch-local reference checks."""
    options = [(q, o) for q in record["qualifications"]
               for o in q.get("alternatives", {}).get("options", ())]
    if not options:
        return
    relevant = {r["id"] for r in record["relations"] if r["type"] == "repeated_representation"}
    for entry in record["entries"]:
        if group := entry.get("membership"):
            # A proposed member function or dimension can invalidate an
            # otherwise unchanged additive scope.
            relevant.update((group["id"], group["target_measurement_ref"]))
            relevant.update(group["member_measurement_ids"] or ())
        for m in entry.get("measurements") or ():
            if "derivation" in m:
                relevant.update((m["id"], m["derivation"]["id"]))
    for q, option in options:
        if not any(t["record_id"] in relevant or t["field"].split("/")[1]
                   in {"membership", "measurements", "derivation"}
                   for t in (a["target"] for a in option["assignments"])):
            continue
        for issue in _check(*_project(record, q, option)):
            yield f"{q['id']}/{option['id']}: {issue}"
