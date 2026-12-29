"""Document the local basis for gur on undenominated tens."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .supplied import _marks
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("elided_gur", key="measure")


def binding(doc, index, step):
    m = index[step["measure"]]
    return digest(encode([doc["source_id"], doc["source_version"], m,
                          [index[ref] for ref, _, _ in step["anchors"]],
                          [index[ref] for ref in m["expression"]["terms"][0]["evidence"]],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    require(len(plan) == 1, "expected one bare numeral")
    step, = plan
    editor = RecordBuilder._for_edit(record, original, namespace="gur")
    index = local_index(record)
    key = step["measure"]
    m = index[key]
    expr = m["expression"]
    require(m["function"] == "amount" and "derivation" not in m and expr["rule"] == "native_vector"
            and len(expr["terms"]) == 1 and m["evidence"] == [step["anchors"][0][0]],
            f"{key}: changed capacity posting")
    term = expr["terms"][0]
    number = term["number"]
    require(term["id"] == step["term"] and number in {"10", "30"} and term["unit"] == "gur"
            and term["op"] == "add" and not term.get("deleted")
            and m["adopted"] == dict(components={"gur": number}, dimension="capacity", standard_ref=None),
            f"{key}: changed native quantity")
    protected = {key, expr["id"], term["id"]}
    require(not any(t["record_id"] in protected for q in record["qualifications"] for t in q["targets"]),
            f"{key}: already assessed")
    refs = []
    for ref, n, text in step["anchors"]:
        require(editor.literal([ref]) == text and line_tokens(editor.lines[n - 1]) == text.split()
                and {z["line"] for z in index[ref]["spans"]} == {n}, f"{key}: changed context")
        refs.append(ref)
    _, n, line = step["anchors"][0]
    token = str(int(number) // 10) + "(u)"
    require(line.split()[0] == token and editor.literal(term["evidence"]) == token
            and {z["line"] for k in term["evidence"] for z in index[k]["spans"]} == {n}
            and "gur" not in line.split() and any("gur" in row.split() for _, _, row in step["anchors"][1:])
            and step["pin"] == binding(record["document"], index, step), f"{key}: missing local gur basis")
    optional = {}
    if step.get("marks"):
        marks = _marks(editor, step["marks"])
        refs.extend(mark["evidence_ref"] for mark in marks)
        optional["reading_marks"] = marks
    targets = [dict(record_id=term["id"], field="/unit"), dict(record_id=key, field="/adopted/components/gur")]
    claim = editor.qualify(targets, "well_supported", ["evidence_dependence"], step["text"], refs, **optional)
    return [dict(measure=key, claim=claim)]
