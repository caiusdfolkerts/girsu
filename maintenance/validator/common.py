"""Shared implementations of the Girsu V1 source and pointer conventions."""

import json
import re
import unicodedata
from fractions import Fraction
from functools import cache
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from urllib.parse import quote, unquote

import jsonschema_rs


@cache
def schema():
    path = Path(__file__).resolve().parents[2] / "docs/schema/SOURCE_RECORD_SCHEMA_V1.proposed.json"
    return jsonschema_rs.Draft202012Validator(json.loads(path.read_bytes()))


def walk(value, path=()):
    """Yield (path, object) pairs in source array order."""
    if isinstance(value, dict):
        yield path, value
        children = value.items()
    elif isinstance(value, list):
        children = enumerate(value)
    else:
        return
    for key, child in children:
        if isinstance(child, float):
            raise ValueError(f"floating-point value at {path + (key,)}")
        if isinstance(child, (dict, list)):
            yield from walk(child, path + (key,))


def local_index(record):
    index = {}
    for _, obj in walk(record):
        if "id" in obj:
            key = obj["id"]
            if not isinstance(key, str) or key in index:
                raise ValueError(f"duplicate or invalid local ID {key!r}")
            index[key] = obj
    return index


def cycle_nodes(graph):
    """Report one cycle witness. An empty list means the graph is acyclic."""
    try:
        stable = {key: sorted(graph[key]) for key in sorted(graph)}
        TopologicalSorter(stable).prepare()
    except CycleError as exc:
        return sorted(set(exc.args[1]))
    return []


def resolve_target(index, target):
    pointer = target["field"]
    if not re.fullmatch(r"/(?:[^~/]|~[01])+(?:/(?:[^~/]|~[01])+)*", pointer):
        raise ValueError("invalid field pointer")
    obj = index[target["record_id"]]
    for part in pointer[1:].split("/"):
        key = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(obj, dict) or key not in obj:
            raise ValueError("field missing or path traverses array")
        obj = obj[key]
    return obj


def source_lines(data):
    """Physical ATF lines. Count headers, directives, comments and blanks."""
    text = data.decode("utf-8").replace("\r\n", "\n")
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return lines


NUMBERED = re.compile(r"^[ \t]*[0-9]+[A-Za-z'′?]*\.[ \t]*")


def line_tokens(line):
    content = NUMBERED.sub("", line)
    return re.findall(r"[^ \t]+", content)


def extract_evidence(evidence, lines):
    """Decode ordered half-open spans, with optional strict one-token slices."""
    pieces = []
    previous_end = previous_whole = None
    for span in evidence["spans"]:
        line = span["line"]
        first, stop = span["token_start"], span["token_end"]
        if not 1 <= line <= len(lines):
            raise ValueError("line out of bounds")
        tokens = line_tokens(lines[line - 1])
        if not 0 <= first < stop <= len(tokens):
            raise ValueError("token out of bounds")
        left, right = span.get("character_start"), span.get("character_end")
        if (left is None) != (right is None):
            raise ValueError("unpaired character bounds")
        if left is not None:
            token = tokens[first]
            if (stop != first + 1 or not 0 <= left < right <= len(token)
                    or (left == 0 and right == len(token))):
                raise ValueError("expected strict substring of one token")
            piece = token[left:right]
        else:
            if previous_whole == (line, first):
                raise ValueError("adjacent whole-token spans must merge")
            piece = " ".join(tokens[first:stop])
            left, right = 0, len(tokens[stop - 1])
        if previous_end and (line, first, left) < previous_end:
            raise ValueError("overlapping or unordered spans")
        previous_end = line, stop - 1, right
        previous_whole = (line, stop) if "character_start" not in span else None
        pieces.append(piece)
    return "\n".join(pieces)


def native_term_id(evidence_ids, evidence_text):
    literal = " ".join(evidence_text[key].replace("\n", " ") for key in evidence_ids)
    return "atf:" + quote(literal, safe="-._~")


def exact_rational(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|-?[1-9][0-9]*)(?:/[1-9][0-9]*)?", value):
        raise ValueError(f"invalid rational {value!r}")
    result = Fraction(value)
    if str(result) != value:
        raise ValueError(f"nonreduced rational {value}")
    return result


def conservative_search_form(literal):
    if any(mark in literal for mark in ("<<", ">>", "⸢", "⸣", "⌈", "⌉")):
        raise ValueError("unsupported or deletion notation requires reviewed reading")
    cleaned = re.sub(r"[\[\]<>#?!]", "", unicodedata.normalize("NFC", literal))
    return " ".join(cleaned.split())


# Multipliers for written numeral signs in the V1 runtime. They do not convert
# between units. An exact native unit designation takes priority over a sign.
NUMERAL_SIGNS = {
    "disz": 1, "dis": 1, "asz": 1, "u": 10, "gesz2": 60,
    "gesz'u": 600, "szar2": 3600, "szar'u": 36000, "szargal": 216000,
}
_NUMERAL = re.compile(
    r"(\d+(?:/\d+)?)\(([^()]*|\|[^|]+\|)\)"
    r"(?:-ta|-sze3|-kam|-am3|-a(?:-kam|-bi)?|-bi)?"
)


def _sign(sign):
    if sign.endswith(("@c", "@t", "@v")) and sign[:-2] in NUMERAL_SIGNS:
        return sign[:-2]
    return sign


def _reciprocal(token, tokens):
    """Read an explicit igi ... -gal2 sequence, consuming its denominator."""
    part = token[4:]
    denominator = 0
    while True:
        if part:
            match = re.fullmatch(r"(\d+)\(([^()]*)\)(-gal2(?:-(?:bi|la))?)?", part)
            if not match:
                return None
            sign = _sign(match[2])
            if sign not in NUMERAL_SIGNS:
                return None
            denominator += int(match[1]) * NUMERAL_SIGNS[sign]
            if match[3]:
                return Fraction(1, denominator) if denominator else None
        part = next(tokens, None)
        if part is None:
            return None


def written_coefficient(text, unit=None):
    """Decode V1 explicit coefficients. None means undetermined, never zero."""
    native = isinstance(unit, str) and unit.startswith("atf:")
    literal_unit = unquote(unit[4:]) if native else unit
    cleaned = re.sub(r"[\[\]#?!]", "", text)
    # A '+' inside a sign such as |...+...| is part of that sign.
    cleaned = re.sub(r"(?<=\+)\((\d+\([^()]+\))\)(?=\+|$)", r"\1", cleaned)
    tokens = iter(re.sub(r"(?<=\))\+(?=\d)", " ", cleaned).split())
    values = []
    subtract_at = None
    for token in tokens:
        if token.startswith("<<") or token.endswith(">>"):
            continue
        token = token.replace("<", "").replace(">", "")
        if token == "la2":
            # Initial/final operators can also be attached as separate term ops.
            if values:
                if subtract_at is not None:
                    return None
                subtract_at = len(values)
            continue
        if token == "igi" or token.startswith("igi-"):
            value = _reciprocal(token, tokens)
            if value is None:
                return None
            values.append(value)
            continue
        # Without an igi prefix, -gal2 may be a coefficient or reciprocal.
        # P105290 and P114483 preserve distinct, individually qualified uses.
        if token.endswith("-gal2"):
            return None
        if re.fullmatch(r"\d+(?:/\d+)?", token):
            values.append(Fraction(token))
            continue
        if unit is None:
            token = re.sub(r"^(\d+/\d+\((?:disz|dis|asz)\))\{[A-Za-z0-9_-]+\}$", r"\1", token)
        if token.endswith("(szargal){gal}"):
            token = token[:-5]
        match = _NUMERAL.fullmatch(token)
        if not match:
            if re.search(r"(?:^|[^a-z])(?:n|x)(?:\(|$)", token):
                return None
            continue
        coefficient, sign = Fraction(match[1]), _sign(match[2])
        if native and sign == literal_unit:
            values.append(coefficient)
        elif sign in NUMERAL_SIGNS:
            values.append(coefficient * NUMERAL_SIGNS[sign])
        elif sign == literal_unit:
            values.append(coefficient)
        else:
            return None
    if not values:
        return None
    if subtract_at is None:
        return sum(values, Fraction())
    return sum(values[:subtract_at], Fraction()) - sum(values[subtract_at:], Fraction())


def _roster(endpoint, entries):
    """Follow explicit group membership only. Names do not identify people."""
    seen = set()
    pending = [endpoint]
    while pending:
        key = pending.pop()
        if key not in seen:
            seen.add(key)
            pending.extend(entries.get(key, {}).get("group_members") or [])
    return seen


def reference_errors(record: dict) -> list[str]:
    """Check ID-valued fields on one schema-valid record or projected bundle."""
    doc = record["document"]
    parts = {obj["id"]: obj for obj in doc["parts"]}
    mentions = {obj["id"]: obj for obj in record["mentions"]}
    places = {key for key, obj in mentions.items() if obj["kind"] == "place"}
    seals = {key for key, obj in parts.items() if obj["kind"] in {"seal", "composite_seal_legend"}}
    dates = {obj["id"]: obj for obj in doc["dates"]}
    purposes = {obj["id"] for obj in doc["purposes"]}
    entries = {obj["id"]: obj for obj in record["entries"]}
    groups = {key for key, obj in entries.items() if obj["kind"] == "group"}
    actors = set(mentions) | groups
    items = {obj["id"] for e in entries.values() for obj in e.get("items") or []}
    measures = {obj["id"]: obj for e in entries.values() for obj in e.get("measurements") or []}
    durations = {key for key, obj in measures.items() if obj["function"] == "duration"}
    memberships = {e["membership"]["id"]: e for e in entries.values() if "membership" in e}
    relations = {obj["id"]: obj for obj in record["relations"]}
    titles = {key for key, obj in relations.items() if obj["type"] == "title"}
    evidence = {obj["id"] for obj in doc["evidence"]}
    supporting = {obj["id"] for src in record.get("supporting_sources", []) for obj in src["evidence"]}
    reasons = {obj["id"] for obj in record["reasoning"]}
    errors = []

    def check(owner, field, target, allowed):
        if target is not None and target not in allowed:
            errors.append(f"reference {owner}/{field}: invalid endpoint {target!r}")

    def cycles(name, graph):
        if any(graph.values()):
            nodes = cycle_nodes(graph)
            if nodes:
                errors.append(f"cycle {name}: {', '.join(nodes)}")

    local = set()
    for path, obj in walk(record):
        if "alternatives" in path or "supporting_sources" in path:
            continue
        owner = obj.get("id")
        if owner is None:
            owner = "/" + "/".join(map(str, path))
        else:
            if owner in local:
                errors.append(f"duplicate ID {owner}")
            local.add(owner)
        if "spans" in obj or obj is doc:
            continue
        for field in ("evidence", "designation", "evidence_refs", "unit_evidence"):
            refs = obj.get(field) or []
            if isinstance(refs, dict):
                refs = [key for group in refs.values() for key in group]
            for ref in refs:
                check(owner, field, ref, evidence)
    for reason in record["reasoning"]:
        for ref in reason["premise_refs"]:
            check(reason["id"], "premise_refs", ref, local)
        for ref in reason.get("supporting_evidence_refs", []):
            check(reason["id"], "supporting_evidence_refs", ref, supporting)
    for q in record["qualifications"]:
        check(q["id"], "reasoning_ref", q["reasoning_ref"], reasons)
        for mark in q.get("reading_marks", []):
            check(q["id"], "evidence_ref", mark["evidence_ref"], evidence)
        for option in q.get("alternatives", {}).get("options", []):
            check(option["id"], "reasoning_ref", option.get("reasoning_ref"), reasons)

    for key, part in parts.items():
        check(key, "parent_id", part["parent_id"], parts)
    cycles("parts", {k: [p["parent_id"]] if p["parent_id"] else [] for k, p in parts.items()})
    for key, mention in mentions.items():
        check(key, "part_id", mention["part_id"], parts)
    for purpose in doc["purposes"]:
        for ref in purpose["entity_refs"]:
            check(purpose["id"], "entity_refs", ref, actors)
    time = {}
    bases = set(entries) | set(dates)
    for key, date in dates.items():
        check(key, "base_ref", date.get("base_ref"), bases)
        check(key, "start_ref", date.get("start_ref"), dates)
        check(key, "end_ref", date.get("end_ref"), dates)
        check(key, "measurement_ref", date.get("measurement_ref"), durations)
        time[key] = [date[k] for k in ("base_ref", "start_ref", "end_ref") if date.get(k) in dates]
    cycles("temporal", time)

    links = {"participants": actors, "places": places, "dates": dates, "purposes": purposes}
    for key, entry in entries.items():
        check(key, "part_id", entry["part_id"], parts)
        for field, allowed in links.items():
            seen = set()
            for link in entry.get(field, []):
                check(link["id"], "ref", link["ref"], allowed)
                pair = link["role"], link["ref"]
                if pair in seen:
                    errors.append(f"duplicate attachment {key}/{field}: {pair}")
                seen.add(pair)
        for ref in entry.get("group_members") or []:
            check(key, "group_members", ref, actors)
        if "membership" in entry:
            membership = entry["membership"]
            check(membership["id"], "target_measurement_ref", membership["target_measurement_ref"], measures)
            for ref in membership["member_measurement_ids"] or []:
                check(membership["id"], "member_measurement_ids", ref, measures)
    cycles("groups", {k: e.get("group_members") or [] for k, e in entries.items() if k in groups})

    subjects = items | groups
    # Historical records, including reviewed predecessors, used mention and
    # measurement IDs here. Keep their references resolvable for replay.
    # Publication and assigned candidate values require items or groups.
    populations = subjects | set(mentions) | set(measures)
    periods = set(dates) | durations | {
        key for key, obj in measures.items() if (obj["adopted"] or {}).get("dimension") == "time"
    }
    for key, measure in measures.items():
        check(key, "subject_ref", measure["subject_ref"], subjects)
        value = measure["adopted"] or {}
        check(key, "adopted/population_ref", value.get("population_ref"), populations)
        check(key, "adopted/time_basis_ref", value.get("time_basis_ref"), periods)
        recipe = measure.get("derivation")
        if recipe:
            check(recipe["id"], "membership_id", recipe.get("membership_id"), memberships)
            for ref in recipe.get("input_measurement_ids", []):
                check(recipe["id"], "input_measurement_ids", ref, measures)

    all_subjects = actors | set(entries)
    scopes = set(entries) | titles
    participants_or_items = actors | items
    for key, relation in relations.items():
        kind = relation["type"]
        if kind == "on_behalf_of" and not any(ref in entries for ref in relation.get("scope_refs", [])):
            errors.append(f"missing scope {key}: on_behalf_of requires an entry")
        for ref in relation.get("scope_refs", []):
            check(key, "scope_refs", ref, scopes)
        if "members" in relation:
            members = relation["members"] or []
            allowed = mentions if kind == "local_coreference" else entries
            if kind == "repeated_representation" and any(ref in measures for ref in members):
                allowed = measures
            for ref in members:
                check(key, "members", ref, allowed)
            correspondence = relation.get("documentary_correspondence", {})
            for ref in correspondence.get("context_relation_refs", []):
                check(key, "context_relation_refs", ref, relations)
            for pair in correspondence.get("item_pairs", []):
                for field, ref in pair.items():
                    check(key, field, ref, items)
            continue
        subject, obj = relation["subject_id"], relation.get("object_id")
        left = right = actors
        if kind in {"balance_of", "discharges"}:
            left = right = entries
        elif kind == "summarizes":
            left, right = entries, memberships
            # Multiple decompositions may occupy separate entries and target
            # the same independently written recap (e.g. P316507).
            if obj in memberships and subject in entries:
                target = memberships[obj]["membership"]["target_measurement_ref"]
                # A membership-only holder may itself be the stated subject.
                owned = memberships[obj]["id"] == subject
                if not owned and not any(m["id"] == target for m in entries[subject].get("measurements") or []):
                    errors.append(f"summarizes {key}: membership targets another recap")
        elif kind == "seal_owner":
            left, right = mentions, seals
        elif kind == "unclassified" and "value" in relation:
            left = all_subjects
        elif kind in {"unclassified", "nominal_association"}:
            right = participants_or_items
        elif kind == "spouse_of":
            left = right = mentions
        check(key, "subject_id", subject, left)
        check(key, "object_id", obj, right)
        if kind == "child_of" and subject and obj:
            shared = _roster(subject, entries) & _roster(obj, entries)
            if shared:
                errors.append(f"self-parentage {key}: {', '.join(sorted(shared))}")
        if kind in {"spouse_of", "sibling_of"} and subject and obj and subject >= obj:
            errors.append(f"symmetric order {key}: expected subject_id < object_id")
    return errors
