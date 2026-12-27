"""The V1 documentary correspondence exception is local to one measurement pair."""

from .common import walk


def _quantity(value):
    return (value["components"], value["dimension"], value["standard_ref"],
            value.get("native_standard", {}).get("native_term_id"))


def _operands(pair, items):
    """Return exactly the differing designations, preserving member order."""
    left, right = pair
    if not left["function"] or left["function"] != right["function"]:
        return None
    a, b = left["adopted"], right["adopted"]
    if not a or not b or ("numerator" in a) != ("numerator" in b):
        return None
    refs = [(left["subject_ref"], right["subject_ref"])]
    if "numerator" in a:
        if a.get("time_basis_ref") != b.get("time_basis_ref"):
            return None
        values = [(a[k], b[k]) for k in ("numerator", "denominator")]
        refs.append((a["population_ref"], b["population_ref"]))
    else:
        values = [(a, b)]
    if any(not x["dimension"] or _quantity(x) != _quantity(y) for x, y in values):
        return None
    mappings = set()
    for x, y in refs:
        if not x or not y:
            return None
        if x == y and x not in items:
            continue
        if x not in items or y not in items:
            return None
        first, second = items[x], items[y]
        if not first["type_id"] or first["type_id"] != second["type_id"]:
            return None
        attrs = [{k: attr["value"] for k, attr in item.get("attributes", {}).items()}
                 for item in (first, second)]
        if attrs[0] != attrs[1] or None in attrs[0].values():
            return None
        if first["native_term_id"] != second["native_term_id"]:
            mappings.add((x, y))
    return mappings


def _joined(entries, context, disputed):
    members = set(context["members"] or ())

    def links(entry):
        return [(p["role"], p["ref"]) for p in entry.get("participants", ())
                if p["role"] not in (None, "associated_person", "unclassified")
                and p["ref"] in members and p["ref"] not in disputed
                and p["id"] not in disputed]

    return any(x != y and role == other for role, x in links(entries[0])
               for other, y in links(entries[1]))


def _local_witness(measurement, part, evidence):
    """At least one measurement anchor must come from this witness itself."""
    def inside(span):
        return any(r["start"] <= span["line"] < r["end"] for r in part["line_ranges"])

    return any(all(inside(span) for span in evidence[key]["spans"])
               for key in measurement["evidence"])


def supported(record, relation, pair, items, targets):
    if len(pair) != 2:
        return False
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    entries = [owners[m["id"]] for m in pair]
    parts = {p["id"]: p for p in record["document"]["parts"]}
    if {parts[e["part_id"]]["kind"] for e in entries} != {"tablet", "envelope"}:
        return False
    assertion = relation["documentary_correspondence"]
    mapped = {(p["left_item_id"], p["right_item_id"]) for p in assertion["item_pairs"]}
    if not mapped or mapped != _operands(pair, items):
        return False
    refs = assertion["context_relation_refs"]
    relations = {r["id"]: r for r in record["relations"]}
    contexts = [relations[key] for key in refs]
    uncertain = {target for target, qs in targets.items()
                 if any(q["support"] != "well_supported" for q in qs)}
    disputed = {key for key, _ in uncertain}
    anchors = {e["id"]: e for e in record["document"]["evidence"]}
    for entry, m in zip(entries, pair):
        if (entry["part_id"] in disputed
                or any((entry["id"], field) in uncertain for field in
                       ("/part_id", "/measurements", "/items", "/participants"))
                or not _local_witness(m, parts[entry["part_id"]], anchors)):
            return False
        disputed_inputs = {obj["id"] for _, obj in walk(m) if "id" in obj}
        disputed_inputs.update((m["subject_ref"], m["adopted"].get("population_ref"),
                                m["adopted"].get("time_basis_ref")))
        if disputed_inputs & disputed:
            return False
    evidence = set(relation["evidence"])
    for obj in [relation, *contexts]:
        if (obj["id"] in disputed or not targets.get((obj["id"], "/members"))
                or not set(obj["evidence"]) <= evidence):
            return False
    if any(not set(m["evidence"]) <= evidence for m in pair):
        return False
    if any(r["type"] != "local_coreference" or not _joined(entries, r, disputed)
           for r in contexts):
        return False
    reasons = {r["id"]: r for r in record["reasoning"]}
    premises = set(relation["members"]) | set(refs)
    return any({"meaning", "permitted_use"} <= set(q["impact"])
               and premises <= set(reasons[q["reasoning_ref"]]["premise_refs"])
               for q in targets.get((relation["id"], "/documentary_correspondence"), ()))
