"""Check an option's assignments together in a detached source-local record."""

from copy import deepcopy

from .validator import _IMMUTABLE
from .validator.common import (
    exact_rational, local_index, reference_errors, resolve_target, schema, walk,
)

def _assign(index, qualification, option):
    """Apply one bundle, leaving other decisions at their canonical values."""
    targets = set()
    slots = set()
    covered = set()
    writes = []
    for assignment in option["assignments"]:
        target = assignment["target"]
        if target not in qualification["targets"]:
            raise ValueError(f"undeclared target {target}")
        owner, field = target["record_id"], target["field"]
        resolve_target(index, target)
        if any(part in _IMMUTABLE for part in field.split("/")):
            raise ValueError(f"immutable target {owner}{field}")
        parent, key = field.rsplit("/", 1)
        obj = index[owner] if not parent else resolve_target(
            index, {"record_id": owner, "field": parent})
        key = key.replace("~1", "/").replace("~0", "~")
        # A parent path and an independently named child can address the same
        # field. Resolve every slot against the untouched candidate world.
        slot = (id(obj), key)
        descendants = {id(child) for _, child in walk(obj[key])}
        if (slot in slots or id(obj) in covered
                or any(container in descendants for container, _ in slots)):
            raise ValueError(f"overlapping assignments at {owner}{field}")
        slots.add(slot)
        covered.update(descendants)
        targets.add((owner, field))
        if field == "/number" and assignment["value"] is not None:
            exact_rational(assignment["value"])
        writes.append((obj, key, assignment["value"]))
    for obj, key, value in writes:
        obj[key] = deepcopy(value)
    return targets


def _project(record, qualification, option):
    clone = deepcopy(record)
    # A candidate object carrying an ID becomes local only in this world.
    # Do not keep a second copy in its original assignment payload.
    for q in clone["qualifications"]:
        q.pop("alternatives", None)
    index = local_index(clone)
    targets = _assign(index, qualification, option)
    for relation in clone["relations"]:
        if relation["type"] not in {"spouse_of", "sibling_of"}:
            continue
        key = relation["id"]
        slots = {name for name in ("subject_id", "object_id") if (key, "/" + name) in targets}
        if len(slots) != 1:
            continue
        left, right = relation["subject_id"], relation["object_id"]
        # The assignment refers to an open slot. Sort only the completed pair,
        # without moving the known endpoint in the source or held default.
        if isinstance(left, str) and isinstance(right, str) and left > right:
            relation["subject_id"], relation["object_id"] = right, left
    return clone, targets


def _candidate_errors(clone, targets, evidence, qualification):
    """Check population endpoints and expression caches of affected measurements."""
    from .accounts import (
        UNITS, _check_ratio, _check_standard, _check_terms, _check_units, _check_vector,
        _native_bindings, _qualifications, expression_components,
    )

    index = local_index(clone)
    known = UNITS

    def units_for(keys, errors):
        nonlocal known
        if known is UNITS and any(key is not None and key not in known for key in keys):
            measures = {m["id"]: m for e in clone["entries"] for m in e.get("measurements") or ()}
            known = _native_bindings(clone, measures, evidence, errors)
        return known

    assessments = _qualifications(clone)
    spans = {a["id"]: a["spans"] for a in clone["document"]["evidence"]}
    subjects = {entry["id"] for entry in clone["entries"] if entry["kind"] == "group"}
    subjects.update(item["id"] for entry in clone["entries"] for item in entry.get("items") or [])
    owners = {key for key, _ in targets}
    for entry in clone["entries"]:
        replaced = (entry["id"], "/measurements") in targets
        for measure in entry.get("measurements") or []:
            key = measure["id"]
            value = measure["adopted"]
            expression = measure["expression"]
            if not replaced and not owners.intersection(
                    obj["id"] for _, obj in walk(measure) if "id" in obj):
                continue
            errors = []
            if expression:
                # A proposed unit can stand alone on a held amount. No
                # component vector exists to check its vocabulary below.
                units = units_for((term["unit"] for term in expression["terms"]), errors)
                _check_units(measure, units, evidence, spans, errors, proposal=True)
                if evidence is not None:
                    _check_terms(expression, evidence, assessments, errors, duplicates_only=True)
            yield from errors
            if not value:
                continue
            if replaced or (key, "/adopted") in targets or (key, "/adopted/population_ref") in targets:
                population = value.get("population_ref")
                if population is not None and population not in subjects:
                    yield f"{key}/adopted/population_ref: expected item or group, got {population!r}"
            quantity = value.get("numerator", value)
            errors = []
            # The option can complete one scalar slot in an otherwise existing
            # vector. Check the resulting dimension and standard as a whole.
            affected = replaced or any(owner == key and path.startswith("/adopted")
                                       for owner, path in targets)
            dimensions = {a["value"] for opt in qualification["alternatives"]["options"]
                          for a in opt["assignments"]
                          if a["target"] == {"record_id": key, "field": "/adopted/dimension"}}
            oil_alternatives = (dimensions == {"mass", "capacity"}
                                and index.get(measure["subject_ref"], {}).get("type_id") == "oil"
                                and quantity["components"].keys() == {"gin2"})
            for part in (quantity, value.get("denominator")):
                if part:
                    units = units_for(part["components"], errors)
                    _check_vector(part, key, units, errors, denominator=part is not quantity,
                                  oil_alternatives=oil_alternatives and part is quantity)
                    if affected:
                        _check_standard(measure, part, evidence, spans, errors)
                        _check_ratio(measure, part, assessments, evidence, errors)
            yield from errors
            if expression and "derivation" not in measure:
                expected = expression_components(expression)
                # A stand-alone hypothesis may leave its expression open.
                # A branch that explicitly supplies an operative evaluation
                # must have all the operands needed for its proposed cache.
                supplied = (replaced or (key, "/expression") in targets
                            or (key, "/expression/rule") in targets
                            or (expression["id"], "/rule") in targets)
                if expected is None and supplied and expression["rule"] != "unresolved":
                    yield f"{key}/adopted: incomplete operands for the option's evaluation rule"
                if expected is not None and expected != quantity["components"]:
                    yield f"{key}/adopted: components disagree with the option's expression"


def validate_alternatives(record: dict, evidence=None) -> list[dict]:
    """Return option-local diagnostics for a schema-valid canonical record.

    Each option is applied independently. This tests encodings and references
    without admitting candidates, choosing a default, or combining readings.
    """
    diagnostics = []
    baseline = None
    for qi, qualification in enumerate(record["qualifications"]):
        for oi, option in enumerate(qualification.get("alternatives", {}).get("options", [])):
            pointer = f"/qualifications/{qi}/alternatives/options/{oi}"
            details = []
            try:
                clone, targets = _project(record, qualification, option)
                problem = next(schema().iter_errors(clone), None)
                if problem is not None:
                    details.append(("candidate_type", problem.message))
                else:
                    if baseline is None:
                        baseline = set(reference_errors(record))
                    details.extend(("candidate_reference", error) for error in reference_errors(clone)
                                   if error not in baseline)
                    details.extend(("candidate_value", error)
                                   for error in _candidate_errors(clone, targets, evidence, qualification))
            except (KeyError, ValueError, TypeError) as exc:
                details.append(("candidate_target", str(exc)))
            for reason, detail in details:
                diagnostics.append({"pointer": pointer, "option_id": option["id"],
                                    "reason": reason, "detail": detail})
    return diagnostics
