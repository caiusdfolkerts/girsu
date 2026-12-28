"""Preserve an explicit material word in weighed copper-tool clauses."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("copper_weights", key="item")


def repair(record, plan, original):
    doc = record["document"]
    ix = local_index(record)
    words, lines = _witness(doc, original)
    require(len(plan) == 1, "expected one collective weight")
    step, = plan
    key, mid, eid = step["item"], step["measure"], step["entry"]
    item, weight, entry = ix[key], ix[mid], ix[eid]
    n, caption = step["line"], step["caption"]
    require(0 < n <= len(lines) and lines[n - 1] == step["clause"],
            f"{key}: changed weight line")
    row = line_tokens(lines[n - 1])
    pos = len(row) - 1
    require(row[0] == "ki-la2-bi" and row[-1] == "uruda" and row.count("uruda") == 1
            and weight["evidence"] == [caption]
            and ix[caption]["spans"] == [dict(line=n, token_start=0, token_end=len(row))],
            f"{key}: changed material context")
    require(entry in record["entries"] and item in entry["items"]
            and not item.get("attributes") and item["type_id"] == "unclassified"
            and item["native_term_id"] == native_term_id(item["designation"], words)
            and item["designation"] == step["designation"]
            and [words[ref] for ref in item["designation"]] == step["names"]
            and all(name.startswith("{uruda}") for name in step["names"])
            and weight in entry["measurements"] and weight["subject_ref"] == key
            and weight["function"] == "amount" and weight["adopted"]["dimension"] == "mass"
            and digest(encode(weight)) == step["binding"], f"{key}: different item or quantity")
    counts = [m for m in entry["measurements"] if m["adopted"]["dimension"] == "count"]
    require([m["id"] for m in counts] == step["counts"] and len(counts) == len(item["designation"])
            and len(entry["measurements"]) == len(counts) + 1
            and all(set(m["evidence"]).intersection(entry["evidence"]) for m in counts)
            and all(m["subject_ref"] in {it["id"] for it in entry["items"]
                     if it["designation"] == [ref]} for m, ref in zip(counts, item["designation"])),
            f"{key}: changed counted class")
    require([s["line"] for ref in item["designation"] for s in ix[ref]["spans"]]
            == list(range(n - len(counts), n)), f"{key}: different tool lines")
    focus = {key, mid, eid, *(m["id"] for m in counts)}
    require(not any(focus.intersection(rel.get("members") or ())
                    for rel in record["relations"] if rel["type"] == "repeated_representation"),
            f"{key}: repeated representation")
    claims = [q for q in record["qualifications"] if any(t["record_id"] in focus for t in q["targets"])]
    require(all(q["support"] == "well_supported" and "alternatives" not in q for q in claims)
            and any(dict(record_id=mid, field="/subject_ref") in q["targets"] for q in claims),
            f"{key}: missing or disputed weight assignment")
    span = [dict(line=n, token_start=pos, token_end=pos + 1)]
    ref = "material_" + key
    require(ref not in ix and not any(ev["spans"] == span for ev in doc["evidence"])
            and step["reason"].strip(), f"{key}: unexpected anchor")
    doc["evidence"].append(dict(id=ref, spans=span))
    words[ref] = "uruda"
    material = dict(evidence=[ref], value=native_term_id([ref], words))
    item["attributes"] = dict(material=material)
    return [dict(id=key, prior=None, result=material, reason=step["reason"])]
