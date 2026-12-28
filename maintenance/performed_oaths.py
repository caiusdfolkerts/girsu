"""Separate reported oath performance from the undertaking it secures."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("performed_oaths", key="entry")


def binding(record, index, step):
    e = index[step["entry"]]
    action = e["action"]
    related = [z for z in record["relations"] if z.get("subject_id") == e["id"]]
    ids = {e["id"], action["id"], *(z["id"] for z in related)}
    claims = [q for q in record["qualifications"]
              if any(t["record_id"] in ids for t in q["targets"])]
    return digest(encode([record["document"]["source_version"], e, related, claims,
                          [index[q["reasoning_ref"]] for q in claims],
                          [index[k] for k in action["evidence"]],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    require(len(plan) == 1, "expected one oath clause")
    step, = plan
    text, lines = _witness(record["document"], original)
    ix = local_index(record)
    e = ix[step["entry"]]
    a = e["action"]
    n, phrase = step["line"], step["phrase"]
    ref = a["evidence"][-1]
    require(e in record["entries"] and e["kind"] == "detail"
            and phrase in {"nam-erim2-bi ba-ku5", "mu lugal-bi in-pa3"}
            and text[ref] == phrase and {z["line"] for z in ix[ref]["spans"]} == {n}
            and " ".join(line_tokens(lines[n - 1])) in {
                phrase, "e2 {d}nin-mar{ki}-ka nam-erim2-bi ba-ku5"}
            and a["state"] == "stated" and step["reason"].strip(),
            "expected the intact finite oath predicate")
    prior = a["type"]
    if prior == "other":
        require(a["native_label"] == phrase, "different native assertion")
    else:
        require(prior in {"reference", "obligation"} and not e.get("measurements")
                and a["evidence"] == [ref] and any(
                    z.get("subject_id") == e["id"] and z.get("native_label") == phrase
                    and z["evidence"] == [ref] for z in record["relations"]),
                "missing separate native oath")
        if prior == "obligation":
            require(phrase == "mu lugal-bi in-pa3" and any(
                y.get("action", {}).get("type") == "obligation"
                and y["action"]["state"] == "intended" and y["part_id"] == e["part_id"]
                and not set(y["action"]["evidence"]).intersection(a["evidence"])
                for y in record["entries"]), "missing independent conditional terms")
    for q in record["qualifications"]:
        for target in q["targets"]:
            k, field = target["record_id"], target["field"]
            if k == a["id"] or (k == e["id"] and field.startswith("/action")):
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and "null_reason" not in q and field in {"/action", "/type"},
                        "competing oath assessment")
    require(step["pin"] == binding(record, ix, step), "changed oath context")
    editor = RecordBuilder._for_edit(record, original, namespace="performed_oath")
    fields = ["/state"] if prior == "other" else ["/type", "/state", "/native_label"]
    a.update(type="other", native_label=phrase, state="source_asserts_completed")
    targets = [dict(record_id=a["id"], field=field) for field in fields]
    claim = editor.qualify(targets, "well_supported", ["meaning", "permitted_use"],
                           step["reason"], list(a["evidence"]))
    return [dict(id=a["id"], prior=[prior, "stated"], result=[a["type"], a["state"]],
                 line=n, assessment=claim)]
