"""Accounting checks for structurally validated Girsu V1 evidence records.

All arithmetic uses native vectors. A membership is an assertion of scope.
Only an explicit recipe can authorize a calculated cache.
"""

from collections import defaultdict
from fractions import Fraction
from itertools import groupby
import re
from urllib.parse import quote, unquote

from .validator import correspondence
from .validator.common import (
    cycle_nodes, exact_rational, native_term_id, walk, written_coefficient,
)


# Frozen V1 native quantities, vocabulary 0.5.1. None is an open dimension.
UNITS = {
    "count": "count", "sila3": "capacity", "ban2": "capacity",
    "barig": "capacity", "gur": "capacity", "gin2": "mass",
    "ma-na": "mass", "gu2": "mass", "sar": None, "iku": None,
    "esze3": None, "bur3": None, "bur'u": None, "worker-day": None,
    "u4": "time", "month": "time", "year": "time", "ratio": "ratio",
}
STANDARDS = {
    "gur_lugal": {
        "native_designation": "gur lugal", "dimension": "capacity", "unit": "gur",
        "component_units": ["gur", "barig", "ban2", "sila3"],
        "conversion": None, "evidence_required": True,
    },
}


def _standard(quantity):
    return quantity.get("standard_ref"), quantity.get("native_standard", {}).get("native_term_id")


def _axis(quantity):
    return quantity["dimension"], _standard(quantity)


def _components(values):
    result = {key: str(value) for key, value in values.items() if value}
    if not result and values:
        # Distinguish an exact cancellation from a missing quantity.
        result[min(values)] = "0"
    return result


def expression_components(expression):
    """Evaluate an ordered expression. Unknown operands propagate as None."""
    if expression is None or expression["rule"] == "unresolved":
        return None
    values = defaultdict(Fraction)
    for term in expression["terms"]:
        if term.get("deleted"):
            continue
        unit = "count" if expression["rule"] == "entity_count" else term["unit"]
        if unit is None or term["number"] is None or term["op"] is None:
            return None
        number = exact_rational(term["number"])
        values[unit] += number if term["op"] == "add" else -number
    return _components(values) if values else None


def recipe_inputs(recipe, memberships):
    """Resolve the single authority for the ordered operands."""
    if recipe["operation"] == "sum_members":
        return memberships[recipe["membership_id"]]["member_measurement_ids"] or []
    return recipe["input_measurement_ids"]


def _scalar(quantity):
    values = quantity["components"]
    if len(values) != 1:
        raise ValueError("expected scalar quantity")
    return exact_rational(next(iter(values.values())))


def _quotient(left, right):
    if _axis(left) != _axis(right) or left["components"].keys() != right["components"].keys():
        raise ValueError("incompatible quotient operands")
    denominator = _scalar(right)
    if not denominator:
        raise ValueError("zero denominator")
    return _scalar(left) / denominator


def _multiply(inputs):
    left, right = inputs
    a, b = left["adopted"], right["adopted"]
    if "numerator" in b or a.get("dimension") == "ratio":
        left, right = right, left
        a, b = b, a
    if "numerator" in b:
        raise ValueError("two rate operands")
    if "numerator" in a:
        if a["population_ref"] != right["subject_ref"]:
            raise ValueError("rate population mismatch")
        if a["population_ref"] is None and right["function"] != "duration":
            raise ValueError("rate population missing")
        return a["numerator"], _quotient(b, a["denominator"])
    if b["dimension"] != "ratio":
        raise ValueError("multiply requires rate or ratio")
    return a, _scalar(b)


def evaluate_recipe(recipe, measurements, memberships):
    """Return (dimension, standard identity, components), or None if held.

    Inputs are the record's adopted quantities. Validation checks every input
    cache and rejects cycles independently. No standard defines a conversion.
    """
    operation = recipe["operation"]
    if recipe.get("standard_ref") is not None:
        raise ValueError("unimplemented conversion")
    if operation == "sum_members" and memberships[recipe["membership_id"]]["state"] != "complete":
        return None
    operands = recipe_inputs(recipe, memberships)
    if operation in {"add", "sum_members"} and len(operands) != len(set(operands)):
        raise ValueError("duplicate additive operand")
    inputs = [measurements[key] for key in operands]
    values = [m["adopted"] for m in inputs]
    if not values or any(value is None for value in values):
        return None
    if operation == "multiply":
        quantity, factor = _multiply(inputs)
        result = {key: exact_rational(value) * factor
                  for key, value in quantity["components"].items()}
        return (*_axis(quantity), _components(result))
    if any("components" not in value for value in values):
        raise ValueError("expected quantity, got rate")
    if operation == "divide":
        return "ratio", (None, None), {"ratio": str(_quotient(*values))}
    if any(_axis(value) != _axis(values[0]) for value in values[1:]):
        raise ValueError("incompatible dimensions or standards")
    result = defaultdict(Fraction)
    for i, value in enumerate(values):
        sign = -1 if i and operation == "subtract" else 1
        for unit, number in value["components"].items():
            result[unit] += sign * exact_rational(number)
    return (*_axis(values[0]), _components(result))


def _qualifications(record):
    targets = defaultdict(list)
    for q in record["qualifications"]:
        for target in q["targets"]:
            targets[target["record_id"], target["field"]].append(q)
    return targets


def _supported(qualifications):
    return any(q["support"] == "well_supported" and q.get("reasoning_ref")
               for q in qualifications)


def _blocked(record, measurements, dependencies):
    """Apply uncertainty to the affected numerical field and its dependants.

    A known native vector can retain a null physical dimension, including a
    rate numerator. An ambiguous whole numerator still blocks its adoption.
    """
    blocked = set()
    for q in record["qualifications"]:
        if q["support"] not in {"ambiguous", "unresolved"}:
            continue
        for target in q["targets"]:
            key, field = target["record_id"], target["field"]
            if key not in measurements or not field.startswith("/adopted"):
                continue
            if field.endswith("/dimension"):
                continue
            if re.match(r"^/adopted(?:$|/(?:numerator|denominator|components|standard_ref|native_standard)(?:/|$))", field):
                blocked.add(key)
    reverse = defaultdict(list)
    for key, inputs in dependencies.items():
        for operand in inputs:
            reverse[operand].append(key)
    pending = list(blocked)
    while pending:
        for key in reverse[pending.pop()]:
            if key not in blocked:
                blocked.add(key)
                pending.append(key)
    return blocked


def _native_bindings(record, measurements, evidence, errors, conditional=None):
    """A native component must have an exact source-local unit witness."""
    known = set(UNITS)
    for measurement in measurements.values():
        expression = measurement["expression"] or {}
        bindings = [(term["unit"], term["unit_evidence"])
                    for term in expression.get("terms", []) if "unit_evidence" in term]
        for unit, anchors in bindings:
            if unit is None or evidence is not None and unit != native_term_id(anchors, evidence):
                errors.append(f"native_unit_evidence {measurement['id']}: {unit}")
            else:
                known.add(unit)
    for path, obj in walk(record):
        bindings = obj.get("unit_evidence")
        if not isinstance(bindings, dict):
            continue
        for unit, anchors in bindings.items():
            if (unit not in obj.get("components", {})
                    or evidence is not None and unit != native_term_id(anchors, evidence)):
                errors.append(f"native_unit_evidence {path}: {unit}")
            elif conditional is not None and "alternatives" in path:
                conditional.add(unit)
            else:
                known.add(unit)
    return known


def _check_dimension(quantity, path, errors, *, oil_alternatives=False):
    for unit in quantity["components"]:
        # A held GIN2 oil vector can expose competing weight and capacity
        # readings without asserting either as its active dimension.
        if oil_alternatives and unit == "gin2":
            continue
        expected = UNITS.get(unit)
        if expected and quantity["dimension"] not in (expected, None):
            errors.append(f"dimension {path}: {unit}")
    if "ratio" in quantity["components"] and quantity["dimension"] != "ratio":
        errors.append(f"ratio_dimension {path}")


def _check_vector(obj, path, known, errors, *, denominator=False, oil_alternatives=False):
    for unit, number in obj["components"].items():
        try:
            if not exact_rational(number):
                if len(obj["components"]) > 1:
                    errors.append(f"zero_component {path}: {unit}")
                elif denominator:
                    errors.append(f"rate_zero_denominator {path}")
        except ValueError as exc:
            errors.append(f"rational {path}: {exc}")
        if unit not in known:
            errors.append(f"vocabulary {path}: unbound {unit}")
    _check_dimension(obj, path, errors, oil_alternatives=oil_alternatives)
    standard = obj["standard_ref"]
    if standard is not None and standard not in STANDARDS:
        errors.append(f"vocabulary {path}: unknown standard {standard}")


def _check_quantities(record, known, evidence, errors, conditional):
    # Each candidate is checked again with only its own projected bindings.
    possible = known | conditional
    for path, obj in walk(record):
        if "number" in obj and obj["number"] is not None:
            try:
                exact_rational(obj["number"])
            except ValueError as exc:
                errors.append(f"rational {obj.get('id', path)}: {exc}")
        if "native_standard" in obj:
            label = obj["native_standard"]
            if label["native_term_id"] != native_term_id(label["evidence"], evidence):
                errors.append(f"native_standard_evidence {path}")
            if obj.get("standard_ref") is not None:
                errors.append(f"standard_conflict {path}")
        if "components" not in obj:
            continue
        units = possible if "alternatives" in path else known
        _check_vector(obj, path, units, errors, denominator=path[-1:] == ("denominator",))


def _local_unit(unit, measure, term, spans, evidence):
    """Match the exact unit anchor inside a term or its enclosing amount.

    A proposed unit alone cannot add an absent unit_evidence field. Its
    unadopted amount can still have an exact local unit witness.
    """
    # Number signs such as 1/2(asz@c) can themselves carry the native unit.
    name = unquote(unit[4:])
    if not name or "atf:" + quote(name, safe="-._~") != unit:
        return False
    for ref in term["evidence"]:
        if any(word == name or f"({name})" in word for word in evidence[ref].split()):
            return True
    context = [s for ref in measure["evidence"] + term["evidence"] for s in spans[ref]]

    def covered(piece):
        return any(s == piece or ("character_start" not in s and s["line"] == piece["line"]
                   and s["token_start"] <= piece["token_start"] and piece["token_end"] <= s["token_end"])
                   for s in context)

    return any(native_term_id([ref], evidence) == unit and all(map(covered, pieces))
               for ref, pieces in spans.items())


def _check_units(measure, known, evidence, spans, errors, *, proposal=False):
    expression = measure["expression"]
    for term in expression["terms"]:
        unit = term["unit"]
        if unit is None or unit in known:
            continue
        if not unit.startswith("atf:") or (expression["rule"] != "unresolved"
                                           and not (proposal and measure["adopted"] is None)):
            errors.append(f"unknown_unit {term['id']}: {unit}")
        elif evidence is not None and not _local_unit(unit, measure, term, spans, evidence):
            errors.append(f"native_unit_evidence {term['id']}: {unit}")


def _check_term(term, literal, targets, errors):
    key, unit = term["id"], term["unit"]
    if term.get("deleted"):
        if not re.search(r"<<.*?>>", literal, re.S):
            errors.append(f"deletion_notation {key}")
        return
    if term["number"] is None:
        return
    written = written_coefficient(literal, unit)
    supported = _supported(targets.get((key, "/number"), ()))
    if (written is None and not supported) or (written is not None and written != exact_rational(term["number"])):
        errors.append(f"numeral_fidelity {key}")


def _check_terms(expression, evidence, targets, errors, *, duplicates_only=False):
    # One compound token may support several explicitly qualified operands.
    # Check each component in order, never the whole token against each one.
    seen = set()
    for anchors, group in groupby(expression["terms"], key=lambda term: term["evidence"]):
        terms = list(group)
        literal = " ".join(evidence[anchor] for anchor in anchors)
        pieces = literal.split("+")
        split = len(terms) > 1 and len(terms) == len(pieces) and all(
            _supported(targets.get((term["id"], "/number"), ())) for term in terms
        )
        for i, term in enumerate(terms):
            if not split and not term.get("deleted") and term["number"] is not None:
                operand = (tuple(anchors), term["number"], term["unit"], term["op"])
                if operand in seen:
                    errors.append(f"duplicate_operand {term['id']}")
                seen.add(operand)
            if not duplicates_only:
                _check_term(term, pieces[i] if split else literal, targets, errors)


def _royal_evidence(anchors, evidence, spans):
    """Match the designation itself on the measurement, including split anchors."""
    unit_ends, starts, continued = set(), set(), set()
    royal = r"lugal(?:-ta|-sze3|-am3)?(?= |$)"
    for ref in anchors:
        for span, part in zip(spans[ref], evidence[ref].split("\n"), strict=True):
            # A substring of a personal name or a deleted sign cannot supply it.
            if "character_start" in span:
                continue
            text = re.sub(r"\[|\]|[#?!]|(?<!<)<(?!<)|(?<!>)>(?!>)", "", part)
            if re.search(r"(?<!\S)gur[ -]" + royal, text):
                return True
            line = span["line"]
            if re.search(r"(?<!\S)gur$", text):
                unit_ends.add((line, span["token_end"]))
            if re.match(royal, text):
                starts.add((line, span["token_start"]))
                if span["token_start"] == 0 and text == "lugal":
                    continued.add(line - 1)
    return bool(unit_ends & starts) or any(line in continued for line, _ in unit_ends)


def _check_standard(measurement, quantity, evidence, spans, errors):
    standard = STANDARDS.get(quantity["standard_ref"])
    if not standard:
        return
    key = measurement["id"]
    if (quantity["dimension"] != standard["dimension"]
            or not quantity["components"].keys() <= set(standard["component_units"])):
        errors.append(f"standard_applicability {key}")
    if evidence is not None and not _royal_evidence(
            measurement["evidence"], evidence, spans):
        errors.append(f"standard_evidence {key}")


def _check_ratio(measurement, quantity, targets, evidence, errors):
    if quantity["dimension"] != "ratio":
        return
    key = measurement["id"]
    expression = measurement["expression"] or {}
    owners = {key, expression.get("id"), measurement.get("derivation", {}).get("id")}
    owners.add(measurement.get("derivation", {}).get("membership_id"))
    owners.update(term["id"] for term in expression.get("terms", []))
    qualifiers = [q for (owner, field), qs in targets.items() if owner in owners
                  and field in {"/adopted", "/function", "/expression", "/number", "/unit", "/subject_ref",
                                "/member_measurement_ids",
                                "/adopted/dimension", "/adopted/numerator", "/adopted/denominator"}
                  for q in qs if q.get("reasoning_ref")]
    # A generic qualification on an amount is not an arithmetic operation.
    # Explicit reciprocal and fractional signs can carry a scaling reading
    # independently of the precise function assigned to the surrounding row.
    reciprocal = evidence is not None and any(
        re.search(r"(?<![a-z])igi(?:-|\s)|\d+/\d+\(", evidence[k])
        for term in expression.get("terms", []) for k in term["evidence"])
    context = (measurement.get("derivation") or measurement["function"] == "relative_work"
               or measurement["adopted"].get("denominator") is quantity)
    if not ((context and _supported(qualifiers)) or (reciprocal and qualifiers)):
        errors.append(f"ratio_qualification {key}")


def _check_measurement(measurement, items, measurements, memberships, known,
                       evidence, spans, targets, errors):
    key = measurement["id"]
    adopted = measurement["adopted"]
    expression = measurement["expression"]
    recipe = measurement.get("derivation")
    if expression:
        rule = expression["rule"]
        if rule == "entity_count":
            item = items.get(measurement["subject_ref"], {})
            if item.get("type_id") in {"barley", "oil", "beer", "flour", "silver", "land"}:
                errors.append(f"count_subject {key}")
        _check_units(measurement, known, evidence, spans, errors)
        _check_terms(expression, evidence, targets, errors)
    if recipe:
        expected = evaluate_recipe(recipe, measurements, memberships)
    else:
        expected = expression_components(expression)
    if not adopted:
        return
    quantity = adopted.get("numerator", adopted)
    _check_standard(measurement, quantity, evidence, spans, errors)
    _check_ratio(measurement, quantity, targets, evidence, errors)
    if "denominator" in adopted:
        denominator = adopted["denominator"]
        _check_standard(measurement, denominator, evidence, spans, errors)
        _check_ratio(measurement, denominator, targets, evidence, errors)
    if recipe:
        actual = (*_axis(quantity), quantity["components"])
    else:
        actual = quantity["components"]
    if expected != actual:
        errors.append(f"arithmetic {key}: adopted cache differs or unresolved authority")


def _native_signature(value, supported):
    if not isinstance(value, str) or not supported:
        return value
    text = unquote(value)
    if "<<" in text or ">>" in text:
        return value
    return re.sub(r"[<>\[\]#]", "", text)


def _item_signature(item, supported):
    return (
        item["type_id"], _native_signature(item["native_term_id"], supported),
        {key: _native_signature(attr["value"], supported)
         for key, attr in item.get("attributes", {}).items()},
    )


def _value_signature(value, items, supported):
    if not value:
        return None
    if "numerator" in value:
        population = value["population_ref"]
        if population in items:
            population = _item_signature(items[population], supported)
        return (_value_signature(value["numerator"], items, supported),
                _value_signature(value["denominator"], items, supported),
                population, value.get("time_basis_ref"))
    ref, native = _standard(value)
    return value["dimension"], value["components"], ref, _native_signature(native, supported)


def _qualified_detail(relation, pair, items, parts, targets):
    """Allow witness-specific detail only when the exact difference is reviewed."""
    if len(pair) != 2 or {parts[m["id"]] for m in pair} != {"tablet", "envelope"}:
        return False
    first, second = (items.get(m["subject_ref"]) for m in pair)
    if not first or not second or not first["type_id"] or not first["native_term_id"]:
        return False
    a, b = _item_signature(first, True), _item_signature(second, True)
    if a[:2] != b[:2]:
        return False
    if any(a[2][key] != b[2][key] for key in a[2].keys() & b[2].keys()):
        return False
    qualifications = targets.get((relation["id"], "/members"), ())
    for item, attrs, other in ((first, a[2], b[2]), (second, b[2], a[2])):
        for key in attrs.keys() - other.keys():
            if attrs[key] is None or not any(
                q in qualifications and _supported([q])
                for q in targets.get((item["id"], f"/attributes/{key}/value"), ())
            ):
                return False
    return True


def _check_repetition(record, items, measurements, targets, errors):
    kinds = {part["id"]: part["kind"] for part in record["document"]["parts"]}
    parts = {m["id"]: kinds[entry["part_id"]] for entry in record["entries"]
             for m in entry.get("measurements") or []}
    for relation in record["relations"]:
        if relation["type"] != "repeated_representation":
            continue
        key = relation["id"]
        members = relation["members"] or []
        if not members or not all(mid in measurements for mid in members):
            if "documentary_correspondence" in relation:
                errors.append(f"documentary_correspondence {key}")
            continue
        pair = [measurements[mid] for mid in members]
        if "documentary_correspondence" in relation:
            if not correspondence.supported(record, relation, pair, items, targets):
                errors.append(f"documentary_correspondence {key}")
            continue
        qualifications = targets.get((key, "/members"), ())
        supported = _supported(qualifications)
        conflict = any(q["support"] in {"ambiguous", "unresolved"}
                       and "permitted_use" in q["impact"] and q.get("reasoning_ref")
                       for q in qualifications)
        if len({m["function"] for m in pair}) != 1:
            errors.append(f"repeated_compatibility {key}: functions")
        values = [_value_signature(m["adopted"], items, supported) for m in pair]
        if not conflict and any(value != values[0] for value in values[1:]):
            errors.append(f"repeated_compatibility {key}: values")
        subjects = [m["subject_ref"] for m in pair]
        signatures = [_item_signature(items[key], supported) if key in items else key
                      for key in subjects]
        if any(value != signatures[0] for value in signatures[1:]):
            if not supported or not _qualified_detail(relation, pair, items, parts, targets):
                errors.append(f"repeated_subject {key}")


def _check_scope(measurements, memberships, relations, dependencies, errors):
    """Prevent arithmetic overlap, including nested recaps and repetitions."""
    parents = defaultdict(set)
    repeats = defaultdict(set)
    for relation in relations:
        if relation["type"] == "repeated_representation":
            group = set(relation["members"] or [])
            for member in group:
                repeats[member].update(group)
    for membership in memberships.values():
        target = membership["target_measurement_ref"]
        parents[target].update(membership["member_measurement_ids"] or [])
    for key, operands in dependencies.items():
        if measurements[key]["derivation"]["operation"] in {"sum_members", "add"}:
            parents[key].update(operands)
    if cycles := cycle_nodes(parents):
        errors.append("membership_cycle " + ", ".join(cycles))
        return
    for target, members in parents.items():
        used = set()
        # The first overlap is part of the stored diagnostic. Traverse both
        # levels in a fixed order even when several operands overlap.
        for member in sorted(members):
            branch = set()
            pending = [member]
            while pending:
                node = pending.pop()
                if node in used:
                    errors.append(f"overlapping_members {target}: {node}")
                    break
                if node in branch:
                    continue
                branch.add(node)
                branch.update(repeats.get(node, ()))
                pending.extend(sorted(parents.get(node, ()), reverse=True))
            used.update(branch)


def _check_membership_axes(entries, measurements, errors):
    """Check additive scope without comparing the source's numerical results."""
    owners = {m["id"]: entry for entry in entries for m in entry.get("measurements") or []}
    for entry in entries:
        membership = entry.get("membership")
        if not membership or membership["state"] != "complete":
            continue
        key = membership["id"]
        target = measurements[membership["target_measurement_ref"]]
        value = target["adopted"] or {}
        if target["function"] == "rate" and value:
            # A monthly subtotal can be the numerator of a periodic rate.
            periods = owners[target["id"]].get("dates") or []
            if (value["denominator"]["dimension"] != "time"
                    or value["population_ref"] is not None
                    or not any(link["role"] == "service_period"
                               and link["ref"] is not None
                               and link["ref"] == value.get("time_basis_ref")
                               for link in periods)):
                errors.append(f"membership_rate_basis {key}: {target['id']}")
            value = value["numerator"]
        dimension = value.get("dimension")
        for mid in membership["member_measurement_ids"]:
            member = measurements[mid]
            if member["function"] == "rate":
                errors.append(f"membership_rate_member {key}: {mid}")
                continue
            component = (member["adopted"] or {}).get("dimension")
            if component is None:
                continue
            if dimension is None:
                dimension = component
            elif component != dimension:
                errors.append(f"membership_dimension {key}: {mid} {component} vs {dimension}")


def _check_order(record, measurements, memberships, errors):
    """Compare operand positions, ignoring secondary anchors for shared units."""
    starts = {}
    for anchor in record["document"]["evidence"]:
        first = anchor["spans"][0]
        starts[anchor["id"]] = (
            first["line"], first["token_start"], first.get("character_start", 0)
        )
    positions = {}
    for key, measurement in measurements.items():
        expression = measurement["expression"]
        if not expression:
            continue
        terms = expression["terms"]
        positions[key] = starts[terms[0]["evidence"][0]]
        operative = [starts[t["evidence"][0]] for t in terms
                     if t["number"] is not None and not t.get("deleted")]
        if operative != sorted(operative):
            errors.append(f"term_order {key}")
    for membership in memberships.values():
        members = membership["member_measurement_ids"] or []
        # A calculation has no single written position.
        if all(key in positions for key in members):
            sequence = [positions[key] for key in members]
            if sequence != sorted(sequence):
                errors.append(f"member_order {membership['id']}")


def validate_accounting(record, evidence_text):
    """Validate a schema-valid record and its decoded source-local evidence.

    The caller checks local ID and reference types. Errors identify the local
    object or JSON path. A discrepancy in a source-written total is retained.
    """
    errors = []
    entries = record["entries"]
    measurements = {m["id"]: m for e in entries for m in e.get("measurements") or []}
    items = {item["id"]: item for e in entries for item in e.get("items") or []}
    memberships = {e["membership"]["id"]: e["membership"] for e in entries if "membership" in e}
    targets = _qualifications(record)
    spans = {anchor["id"]: anchor["spans"] for anchor in record["document"]["evidence"]}
    qualified = {key for key, field in targets}
    dependencies = {}
    try:
        conditional = set()
        known = _native_bindings(record, measurements, evidence_text, errors, conditional)
        _check_quantities(record, known, evidence_text, errors, conditional)
        for key, m in measurements.items():
            recipe = m.get("derivation")
            if recipe:
                if not qualified.intersection({key, recipe["id"], recipe.get("membership_id")}):
                    errors.append(f"inference_reason {key}")
                dependencies[key] = recipe_inputs(recipe, memberships)
            try:
                _check_measurement(m, items, measurements, memberships, known, evidence_text,
                                   spans, targets, errors)
            except (ValueError, KeyError, ZeroDivisionError) as exc:
                errors.append(f"arithmetic {key}: {exc}")
        if cycles := cycle_nodes(dependencies):
            errors.append("numerical_cycle " + ", ".join(cycles))
        for key in sorted(_blocked(record, measurements, dependencies)):
            if measurements[key]["adopted"] is not None:
                errors.append(f"ambiguous_adopted {key}")
        _check_scope(measurements, memberships, record["relations"], dependencies, errors)
        _check_membership_axes(entries, measurements, errors)
        _check_order(record, measurements, memberships, errors)
        _check_repetition(record, items, measurements, targets, errors)
    except (ValueError, KeyError, ZeroDivisionError) as exc:
        errors.append(f"accounting_reference {exc}")
    return errors
