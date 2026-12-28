"""Mechanical checks for a Girsu V1 evidence record against its exact witnesses.

Canonical serialization and external version selection are release-level checks.
A mechanically valid record still needs a scientific reading.
"""

from collections import defaultdict
from hashlib import sha256
import re
from urllib.parse import quote

from .common import (
    conservative_search_form, exact_rational, extract_evidence, line_tokens, local_index,
    native_term_id, reference_errors, resolve_target, schema, source_lines, walk,
    written_coefficient,
)


def _witness(source, raw):
    sid = source["source_id"]
    binding = source["source_version"]
    if not isinstance(raw, bytes):
        raise ValueError(f"{sid}: missing original bytes")
    if len(raw) != binding["bytes"] or sha256(raw).hexdigest() != binding["sha256"]:
        raise ValueError(f"{sid}: original byte count or SHA-256 mismatch")
    lines = source_lines(raw)
    if not any(re.match(r"^&" + re.escape(sid) + r"(?:\s|=|$)", line) for line in lines):
        raise ValueError(f"{sid}: original header mismatch")
    literals = {}
    for anchor in source["evidence"]:
        try:
            literals[anchor["id"]] = extract_evidence(anchor, lines)
        except ValueError as exc:
            raise ValueError(f"{sid}/{anchor['id']}: {exc}") from exc
    return literals, lines


def _predecessor(doc, raw):
    prior = doc["supersedes"]
    if not prior:
        if raw is not None:
            raise ValueError("unexpected predecessor for revision 1")
        return
    if prior["source_id"] != doc["source_id"] or prior["revision"] + 1 != doc["revision"]:
        raise ValueError("predecessor source or revision mismatch")
    if raw is None:
        # Some historical payloads are absent. The release checker accounts
        # separately for availability. Authoring must supply the actual bytes.
        return
    if not isinstance(raw, bytes) or len(raw) != prior["bytes"] or sha256(raw).hexdigest() != prior["sha256"]:
        raise ValueError("predecessor byte count or SHA-256 mismatch")
    from ..storage import canonical

    old = canonical(raw)["document"]
    if old["source_id"] != prior["source_id"] or old["revision"] != prior["revision"]:
        raise ValueError("predecessor content disagrees with binding")


def _parts(record, lines, index):
    errors = []
    parts = {p["id"]: p for p in record["document"]["parts"]}
    for key, part in parts.items():
        end = 0
        for interval in part["line_ranges"]:
            start, stop = interval["start"], interval["end"]
            if not 1 <= start < stop <= len(lines) + 1 or start < end:
                errors.append(f"part range {key}: invalid or overlapping physical lines")
            end = stop
            if part["parent_id"] is not None:
                parent = parts[part["parent_id"]]
                if not any(r["start"] <= start and stop <= r["end"] for r in parent["line_ranges"]):
                    errors.append(f"part containment {key}: outside {parent['id']}")
    for obj in record["entries"] + record["mentions"]:
        intervals = parts[obj["part_id"]]["line_ranges"]
        for key in obj["evidence"]:
            for span in index[key]["spans"]:
                if not any(r["start"] <= span["line"] < r["end"] for r in intervals):
                    errors.append(f"evidence part {obj['id']}: {key} outside {obj['part_id']}")
    return errors


# Exact editorial directives in the operating corpus, in addition to unknown
# signs. A prose fragment containing the word 'broken' is insufficient.
_LOSS = re.compile(
    r"\s*(?:\$illegible|\$\(rest broken\)|"
    r"\$\s+(?:(?:(?:beginning|end|rest)\s+)?broken|illegible|erased line|"
    r"[1-9]\d*\s+lines?\s+(?:broken|illegible|erased)|"
    r"\(\s*(?:rest broken|legend broken|one erased line)\s*\)))\s*"
)
_MARKS = {
    "damaged": r"#", "restored": r"\[", "queried": r"\?",
    "editorial_correction": r"!|(?<!<)<(?!<)", "editorial_deletion": r"<<.*?>>",
}


def _notation(condition, evidence, text, lines):
    if condition != "unreadable":
        return bool(re.search(_MARKS[condition], text, re.S))
    signs = text.replace("[", "").replace("]", "")
    if re.search(r"(?<![A-Za-z0-9_])(?:n|x)(?![A-Za-z0-9_])|\.\.\.", signs):
        return True
    if re.fullmatch(r"\(\$\s*(?:traces|illegible)\s*\$\)", text):
        return True
    for span, part in zip(evidence["spans"], text.split("\n")):
        if _LOSS.fullmatch(part) and part == " ".join(line_tokens(lines[span["line"] - 1])):
            return True
    return False


_IMMUTABLE = {
    "id", "literal", "source_version", "source_id", "revision", "supersedes", "schema",
    "evidence", "spans", "native_term_id", "designation", "important_uncertainty",
}


def _qualifications(record, index, evidence, lines):
    errors = []
    targets = defaultdict(list)
    important = []
    conditional = {obj["id"] for q in record["qualifications"] if "alternatives" in q
                   for _, obj in walk(q["alternatives"]) if "id" in obj}
    for q in record["qualifications"]:
        if q["support"] in {"ambiguous", "unresolved"} and q["impact"]:
            important.append(q["id"])
        for target in q["targets"]:
            key, pointer = target["record_id"], target["field"]
            if key in conditional:
                errors.append(f"candidate-only target {q['id']}: {key}{pointer}")
                continue
            try:
                resolve_target(index, target)
            except (KeyError, ValueError) as exc:
                errors.append(f"target {q['id']}: {key}{pointer}: {exc}")
                continue
            # Runtime V1 allows qualifying a quantity's standard identity.
            # Item designations and all literal candidate replacements stay immutable.
            standard = pointer.endswith("/native_standard/native_term_id")
            if not standard and _IMMUTABLE.intersection(pointer[1:].split("/")):
                errors.append(f"immutable target {q['id']}: {key}{pointer}")
            targets[key, pointer].append(q)
        for mark in q.get("reading_marks", []):
            key, condition = mark["evidence_ref"], mark["condition"]
            if not _notation(condition, index[key], evidence[key], lines):
                errors.append(f"reading mark {q['id']}: {condition} unsupported at {key}")
    if sorted(important) != record["document"]["important_uncertainty"]:
        errors.append("important_uncertainty differs from sorted support/impact list")
    return targets, errors


def _null_errors(record, targets):
    """Distinguish missing interpretation from permitted structural absence."""
    errors = []
    coverage = record["document"]["coverage"]
    unassessed = coverage["status"] == "partial" and any(
        gap["reason"] == "unprocessed" for gap in coverage["gaps"]
    )
    owners = {}
    for path, obj in walk(record):
        if "alternatives" in path:
            continue
        if "id" in obj:
            owners[path] = obj["id"]
        for field, value in obj.items():
            if value is not None or field in {"parent_id", "supersedes", "edition", "standard_ref", "unit"}:
                continue
            if field == "document_type" and unassessed and ("d1", "/document_type") not in targets:
                continue
            if field == "expression" and "derivation" in obj:
                continue
            if field in {"designation", "native_term_id"} and "designation" in obj:
                continue  # implicit item is checked at /type_id below
            parent = path
            while parent and parent not in owners:
                parent = parent[:-1]
            owner = owners[parent]
            relative = path[len(parent):] + (field,)
            pointer = "/" + "/".join(map(str, relative))
            claims = targets.get((owner, pointer))
            # A geometric rate may have no applicable population. Preserve
            # qualification requirements for any explicitly disputed endpoint.
            if (field == "population_ref" and not claims
                    and obj["denominator"]["dimension"] in {"length", "area", "volume"}):
                continue
            if not claims and len(relative) > 1:
                claims = targets.get((owner, "/" + relative[0]))
            # Historical V1 allows a withheld measurement to qualify a missing
            # term operand when the entire amount is unreadable or unresolved.
            if not claims and field in {"number", "op"}:
                measurement = owners[path[:path.index("expression")]]
                claims = targets.get((measurement, "/adopted"))
            if not claims or not any(q.get("null_reason") for q in claims):
                errors.append(f"missing null qualification {owner}{pointer}")
            elif field in {"items", "measurements"} and not any(
                q.get("null_reason") == "unreadable" and
                any(mark["condition"] == "unreadable" for mark in q.get("reading_marks", []))
                for q in claims
            ):
                errors.append(f"lost content {owner}{pointer}: missing unreadable reason and mark")
    return errors


def _inferred_attribute(owner, claims, value, index, evidence, supporting):
    """Check the cited comparison for a qualified, elided lexical descriptor."""
    for q in claims:
        if q["support"] != "well_supported":
            continue
        reason = index[q["reasoning_ref"]]
        # A local material inferred from another clause has no written
        # designation here. Explicit parallels have separate bound witnesses.
        literals = []
        if index[owner].get("designation") is None:
            literals.extend(evidence[key] for key in reason["evidence_refs"])
        literals += [supporting[key] for key in reason.get("supporting_evidence_refs", [])]
        for literal in literals:
            if any(value == "atf:" + quote(token, safe="-._~") for token in literal.split()):
                return True
    return False


def _lexical_errors(record, targets, evidence, supporting, index):
    errors = []
    for mention in record["mentions"]:
        key = mention["id"]
        literal = "\n".join(evidence[ref] for ref in mention["evidence"])
        if mention["literal"] != literal:
            errors.append(f"literal {key}: does not reproduce evidence")
        if mention["search_form"] is not None and (key, "/search_form") not in targets:
            try:
                normalized = conservative_search_form(literal)
            except ValueError:
                normalized = None
            if mention["search_form"] != normalized:
                errors.append(f"search_form {key}: reading requires a qualification")

    def attribute(owner, field, obj):
        value = obj["value"]
        if value and value.startswith("atf:") and value != native_term_id(obj["evidence"], evidence):
            claims = targets.get((owner, "/" + field + "/value"), [])
            if field == "attributes/material" and _inferred_attribute(
                owner, claims, value, index, evidence, supporting
            ):
                return
            errors.append(f"native attribute {owner}/{field}: differs from evidence")

    for entry in record["entries"]:
        for item in entry.get("items") or []:
            key = item["id"]
            if item["designation"] is None:
                claims = targets.get((key, "/type_id"))
                inferred = item["type_id"] not in (None, "unclassified")
                if not claims or (inferred and not any(q["support"] == "well_supported" for q in claims)):
                    errors.append(f"inferred item {key}: unsupported /type_id")
            elif item["native_term_id"] != native_term_id(item["designation"], evidence):
                errors.append(f"native term {key}: differs from evidence")
            for name, obj in item.get("attributes", {}).items():
                attribute(key, "attributes/" + name, obj)
    for obj in record["entries"] + record["document"]["dates"]:
        if "occurrence" in obj:
            attribute(obj["id"], "occurrence", obj["occurrence"])
        if "offset" in obj:
            try:
                exact_rational(obj["offset"]["value"])
            except ValueError as exc:
                errors.append(f"offset {obj['id']}: {exc}")
    return errors


def _validate_core(record, original, witnesses, predecessor):
    errors = [f"schema /{'/'.join(map(str, issue.instance_path))}: {issue.message[:300]}"
              for issue in schema().iter_errors(record)]
    if errors:
        return {}, errors
    doc = record["document"]
    _predecessor(doc, predecessor)
    index = local_index(record)
    evidence, lines = _witness(doc, original)
    supporting = {}
    seen = set()
    for source in record.get("supporting_sources", []):
        key = source["source_id"], source["source_version"]["sha256"]
        if key[0] == doc["source_id"] or key in seen:
            errors.append(f"duplicate or local supporting source {key[0]}")
        seen.add(key)
        texts, _ = _witness(source, witnesses.get(key))
        supporting.update(texts)
    errors.extend(reference_errors(record))
    if errors:
        return evidence, errors
    errors.extend(_parts(record, lines, index))
    targets, issues = _qualifications(record, index, evidence, lines)
    errors.extend(issues)
    errors.extend(_null_errors(record, targets))
    errors.extend(_lexical_errors(record, targets, evidence, supporting, index))
    return evidence, errors


def validate(record: dict, original: bytes, *, witnesses=None, predecessor=None) -> list[str]:
    """Return all detected defects. Stop at invalid structural prerequisites."""
    from ..accounts import validate_accounting
    from ..alternatives import validate_alternatives

    try:
        evidence, errors = _validate_core(record, original, witnesses or {}, predecessor)
        if not errors:
            errors.extend(validate_accounting(record, evidence))
            errors.extend(f"candidate {issue['pointer']}: {issue['reason']} {issue['detail']}"
                          for issue in validate_alternatives(record, evidence))
        return sorted(set(errors))
    except (ValueError, KeyError, TypeError, IndexError, RecursionError, ArithmeticError) as exc:
        return [f"invalid input: {exc}"]
