"""Select the descriptor inside a written item phrase without relabelling the item."""

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, extract_evidence, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("descriptor_fields")


def _span(row):
    fields = ("line", "token_start", "token_end", "character_start", "character_end")
    require(len(row) in (3, 5) and all(type(i) is int for i in row), "invalid descriptor span")
    return dict(zip(fields, row))


def _extent(spans, lines):
    for span in spans:
        n = span["line"]
        tokens = line_tokens(lines[n - 1])
        for i in range(span["token_start"], span["token_end"]):
            start = span.get("character_start", 0)
            end = span.get("character_end", len(tokens[i]))
            for c in range(start, end):
                yield n, i, c


def _check(item, field, target, refs, text, lines, index):
    attr = item["attributes"][field]
    evidence = attr["evidence"]
    require(item["designation"] and attr["value"] == native_term_id(evidence, text)
            and " ".join(text[k].replace("\n", " ") for k in evidence) == target,
            f"{item['id']}: different written attribute")
    selected = [_span(row) for row in refs]
    surface = extract_evidence({"spans": selected}, lines)
    old = [p for k in evidence for p in index[k]["spans"]]
    require(surface and set(_extent(selected, lines)) < set(_extent(old, lines)),
            f"{item['id']}: expected a proper subset of the descriptor evidence")
    return selected, surface


def repair(record, plan, original):
    text, lines = _witness(record["document"], original)
    index = local_index(record)
    held = {(t["record_id"], t["field"]) for q in record["qualifications"]
            if q["support"] != "well_supported" or "alternatives" in q for t in q["targets"]}
    items = {i["id"]: i for e in record["entries"] for i in e.get("items") or []}
    require(plan and len({(i, k) for i, k, *_ in plan}) == len(plan),
            "missing or repeated attribute decision")
    changes = []
    for key, field, previous, refs, label in plan:
        prefix = "/attributes/" + field
        require(key in items and not any(i == key and (path == "/attributes" or path == prefix
                    or path.startswith(prefix + "/")) for i, path in held),
                f"{key}: competing attribute interpretation")
        spans, surface = _check(items[key], field, previous, refs, text, lines, index)
        require(surface == label, f"{key}: changed descriptor text")
        changes.append((key, field, spans, label))

    editor = RecordBuilder._for_edit(record, original, namespace="descriptor")
    edits = []
    for key, field, spans, label in changes:
        evidence = editor.anchors(spans)
        value = native_term_id([evidence], {evidence: label})
        attr = items[key]["attributes"][field]
        edits.append(dict(id=key, field=field, previous=attr["value"], value=value, evidence=evidence))
        attr.update(value=value, evidence=[evidence])
    return edits
