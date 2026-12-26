"""Reconstruct the canonical, source-local evidence graph."""
from hashlib import sha256
import json


def escape(key):
    return key.replace("~", "~0").replace("/", "~1")


def binding(row, source):
    if row["source_id"] != source["source_id"]:
        raise ValueError("Source binding differs")
    if row["current"] != (source["current_version_hash"] == row["version_hash"]):
        raise ValueError(f"{row['source_id']}: current pointer differs")
    return {
        "source_id": row["source_id"], "version_hash": row["version_hash"],
        "origin": row["origin"], "canonical_state": source["canonical_state"],
        "coverage_status": source["coverage_status"], "inventory_grants_acceptance": False,
    }


def parse(row):
    text = row["record_json"]
    if sha256(text.encode()).hexdigest() != row["version_hash"]:
        raise ValueError(f"{row['source_id']}: canonical hash differs")
    record = json.loads(text)
    doc = record["document"]
    if doc["source_id"] != row["source_id"] or doc["source_version"]["sha256"] != row["original_hash"]:
        raise ValueError(f"{row['source_id']}: document binding differs")
    return record


# Arrays use the kind of their elements. The containing object disambiguates
# dates, purposes, relation values and candidate assignments.
CHILDREN = {
    "root": {"document": "document", "entries": "entry", "mentions": "mention",
             "qualifications": "qualification", "reasoning": "reasoning",
             "relations": "relation", "supporting_sources": "supporting_source"},
    "document": {"coverage": "coverage", "dates": "date", "evidence": "evidence",
                 "parts": "part", "purposes": "purpose", "source_version": "source_version",
                 "supersedes": "record_ref"},
    "coverage": {"gaps": "gap"},
    "date": {"offset": "offset", "occurrence": "ordinal_attribute"},
    "evidence": {"spans": "span"},
    "part": {"line_ranges": "line_range"},
    "supporting_source": {"evidence": "evidence", "source_version": "source_version"},
    "entry": {"action": "action", "dates": "date_link", "items": "item",
              "measurements": "measurement", "membership": "membership",
              "occurrence": "ordinal_attribute", "participants": "participant",
              "places": "place_link", "purposes": "purpose_link"},
    "item": {"attributes": "item_attributes"},
    "item_attributes": {"age_class": "ordinal_attribute", "grade": "ordinal_attribute",
                        "material": "lexical_attribute", "quality": "lexical_attribute",
                        "sex": "lexical_attribute", "species": "lexical_attribute",
                        "status": "lexical_attribute"},
    "measurement": {"derivation": "recipe", "expression": "expression"},
    "expression": {"terms": "term"},
    "rate": {"numerator": "quantity", "denominator": "quantity"},
    "quantity": {"components": "components", "native_standard": "native_standard",
                 "unit_evidence": "unit_evidence"},
    "relation": {"documentary_correspondence": "documentary_correspondence"},
    "documentary_correspondence": {"item_pairs": "documentary_item_pair"},
    "qualification": {"alternatives": "alternatives", "reading_marks": "reading_mark",
                      "targets": "target"},
    "alternatives": {"options": "option"},
    "option": {"assignments": "assignment"},
    "assignment": {"target": "target"},
}

CATEGORY = {
    "document": "document_provenance", "gap": "document_provenance",
    "part": "document_provenance", "supporting_source": "document_provenance",
    "evidence": "evidence", "qualification": "qualification_control",
    "reasoning": "reasoning_provenance", "expression": "expression_structure",
    "term": "expression_structure", "option": "candidate_interpretation",
}
for kind in ("date", "purpose", "entry", "action", "date_link", "item", "measurement",
             "recipe", "membership", "participant", "place_link", "purpose_link",
             "mention", "relation"):
    CATEGORY[kind] = "source_local_interpretation"

REFERENCE_ROLES = {
    "evidence": "evidence", "designation": "evidence", "evidence_refs": "evidence",
    "evidence_ref": "evidence", "supporting_evidence_refs": "evidence",
    "unit_evidence": "evidence", "part_id": "document_structure",
    "parent_id": "document_structure", "reasoning_ref": "reasoning",
    "premise_refs": "reasoning", "record_id": "qualification_target",
    "important_uncertainty": "qualification", "scope_refs": "scope",
}
for key in ("ref", "subject_ref", "subject_id", "object_id", "entity_refs",
            "member_measurement_ids", "members", "population_ref", "group_members",
            "target_measurement_ref", "measurement_ref", "input_measurement_ids",
            "time_basis_ref", "start_ref", "end_ref", "base_ref", "membership_id",
            "context_relation_refs", "left_item_id", "right_item_id"):
    REFERENCE_ROLES[key] = "encoded_endpoint"


def relation_value(relation):
    return {"title": "title_value", "person_status": "status_value"}.get(
        relation["type"], "unclassified_relation_value")


def child_kind(kind, obj, key, value, owners):
    if kind == "measurement" and key == "adopted":
        return "rate" if "numerator" in value else "quantity"
    if kind == "relation" and key == "value":
        return relation_value(obj)
    if kind == "assignment" and key == "value":
        target = obj["target"]
        owner_kind, owner = owners[target["record_id"]]
        fields = target["field"][1:].split("/")
        for field in fields[:-1]:
            child = owner[field]
            owner_kind = child_kind(owner_kind, owner, field, child, owners)
            owner = child
        return child_kind(owner_kind, owner, fields[-1], value, owners)
    try:
        return CHILDREN[kind][key]
    except KeyError as error:
        raise ValueError(f"Unknown graph object {kind}/{key}") from error


def walk(record):
    """Emit objects in canonical traversal order, with arrays in numeric order."""
    owners = {}
    for key in ("relations", "reasoning"):
        for obj in record[key]:
            owners[obj["id"]] = (CHILDREN["root"][key], obj)

    def visit(obj, kind, pointer, parent, candidate):
        if kind != "root":
            candidate = candidate or kind == "option"
            if "id" in obj and not candidate:
                owners[obj["id"]] = (kind, obj)
            yield pointer, obj, kind, parent, candidate
            parent = pointer
        for key in sorted(obj):
            value = obj[key]
            if isinstance(value, dict):
                child = child_kind(kind, obj, key, value, owners)
                yield from visit(value, child, pointer + "/" + escape(key), parent, candidate)
            elif isinstance(value, list) and value and isinstance(value[0], dict):
                child = child_kind(kind, obj, key, value, owners)
                prefix = pointer + "/" + key + "/"
                for i, element in enumerate(value):
                    yield from visit(element, child, prefix + str(i), parent, candidate)

    yield from visit(record, "root", "", None, False)


def references(obj, kind):
    for key in sorted(obj):
        value = obj[key]
        if kind == "unit_evidence":
            role = "evidence"
        elif kind == "assignment" and key == "value":
            field = obj["target"]["field"]
            if field != "/scope_refs" and REFERENCE_ROLES.get(field.rsplit("/", 1)[-1]) != "encoded_endpoint":
                continue
            role = "encoded_endpoint"
        else:
            role = REFERENCE_ROLES.get(key)
            if role is None:
                continue
        label = f"reference:{role}:{key}"
        if isinstance(value, str):
            yield label, "/" + escape(key), value
        elif isinstance(value, list):
            for i, ref in enumerate(value):
                if isinstance(ref, str):
                    yield label, f"/{escape(key)}/{i}", ref


def citation(pointer, obj):
    return {"kind": "supporting_source", "owner_id": obj["id"], "pointer": pointer,
            "source_id": obj["source_id"], "source_version": obj["source_version"],
            "layer": "encoded"}


def target_pointer(target, ids, objects):
    pointer = ids[target["record_id"]]
    current = objects[pointer]
    field = target["field"]
    if not field.startswith("/"):
        raise ValueError(f"Invalid target {target}")
    for step in field[1:].split("/"):
        key = step.replace("~1", "/").replace("~0", "~")
        if not isinstance(current, dict) or key not in current or escape(key) != step:
            raise ValueError(f"Invalid target {target}")
        current = current[key]
    return pointer + field


def controls(record, ids, objects):
    qualifications, candidates = [], []
    for i, q in enumerate(record["qualifications"]):
        pointer = f"/qualifications/{i}"
        targets = []
        for target in q["targets"]:
            resolved = target_pointer(target, ids, objects)
            targets.append({**target, "pointer": resolved, "resolved": True,
                            "valid_field_target": True, "invalid_reason": None})
        qualifications.append({"id": q["id"], "pointer": pointer, "targets": targets})
        alternatives = q.get("alternatives")
        if alternatives is None:
            continue
        for j, option in enumerate(alternatives["options"]):
            op = f"{pointer}/alternatives/options/{j}"
            for k, assignment in enumerate(option["assignments"]):
                target = assignment["target"]
                resolved = target_pointer(target, ids, objects)
                context = {"qualification_pointer": pointer, "option_id": option["id"],
                           "option_pointer": op, "joint_assignment": True,
                           "exhaustive": alternatives["exhaustive"],
                           "target_record_id": target["record_id"], "target_field": target["field"],
                           "target_pointer": resolved}
                candidates.append({"pointer": f"{op}/assignments/{k}", "target_pointer": resolved,
                                   "target": target, "layer": "candidate", "candidate_context": context})
    return qualifications, candidates


def assemble(record, row, source):
    doc = record["document"]
    header = dict(binding(row, source), revision=doc["revision"], gp_binding=row["gp_binding"],
                  ledger_lookup="cg_sources.ledger_json; join by source_id")
    ids, objects, named, anonymous, parents = {}, {}, [], [], {}
    for pointer, obj, kind, parent, candidate in walk(record):
        local = obj.get("id")
        layer = "candidate" if candidate else "encoded"
        category = CATEGORY.get(kind, "typed_component")
        if candidate and category in {"expression_structure", "source_local_interpretation"}:
            category = "candidate_interpretation"
        node = [pointer, local, kind, layer, category]
        if local is None:
            anonymous.append(node)
        else:
            named.append(node)
            if not candidate:
                if local in ids:
                    raise ValueError(f"Duplicate local ID {local}")
                ids[local] = pointer
        objects[pointer] = obj
        parents[pointer] = parent
    nodes = named + anonymous
    indexes = {node[0]: i for i, node in enumerate(nodes)}
    incidences = [[indexes[parents[p]], i, "contains", p, layer]
                  for i, (p, _, _, layer, _) in enumerate(nodes) if parents[p] is not None]
    references_by_pointer = []
    for pointer, obj in objects.items():
        i = indexes[pointer]
        for label, suffix, ref in references(obj, nodes[i][2]):
            if ref not in ids:
                raise ValueError(f"{row['source_id']}: dangling reference {pointer}{suffix} → {ref}")
            target = ids[ref]
            references_by_pointer.append([i, indexes[target], label, pointer + suffix, nodes[i][3], "local", target])
    def natural_pointer(edge):
        return tuple(int(k) if k.isdecimal() else k for k in edge[3].split("/"))
    incidences.extend(sorted(references_by_pointer, key=natural_pointer))
    qualifications, candidates = controls(record, ids, objects)
    conventions = []
    for i, entry in enumerate(record["entries"]):
        membership = entry.get("membership")
        if membership:
            parent = f"/entries/{i}"
            pointer = parent + "/membership"
            conventions.append([indexes[parent], indexes[pointer], "summarizes", pointer,
                                "DOCUMENT_ENTRY_CODES_V1: nested membership ownership supplies summarizes",
                                [q["id"] for q in qualifications if any(
                                    t["pointer"].startswith(pointer + "/") or t["pointer"] == pointer
                                    for t in q["targets"])]])
    citations = [citation(f"/supporting_sources/{i}", obj)
                 for i, obj in enumerate(record.get("supporting_sources", []))]
    if doc["supersedes"] is not None:
        citations.append({"kind": "supersedes", "pointer": "/document/supersedes",
                          "record_version": doc["supersedes"], "layer": "document_history"})
    return {"binding": header, "nodes": nodes, "incidences": incidences,
            "convention_edges": conventions, "qualification_targets": qualifications,
            "candidate_bundles": candidates, "external_record_citations": citations,
            "identity_unions": []}


def connected(record_row, source_row):
    """Build one evidence row from exact canonical bytes and source metadata."""
    return assemble(parse(record_row), record_row, source_row)
