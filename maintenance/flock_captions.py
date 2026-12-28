"""Connect a closing designation to the written livestock recaps it accompanies."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("flock_captions", key="closing")


def binding(record, x, step):
    head = x[step["closing"]]
    links = head.get("participants", []) + head.get("places", [])
    keys = {head["id"]} | {k for a in links for k in (a["id"], a["ref"]) if k}
    claims = [q for q in record["qualifications"]
              if any(t["record_id"] in keys for t in q["targets"])]
    # Recap item designations are reviewed separately. Only the written rows
    # and their entry context are needed for the documentary relation.
    rows = [{k: v for k, v in x[row].items() if k != "items"} for row, ref in step["rows"]]
    return digest(encode([record["document"]["source_version"], rows,
                          [x[k] for k in sorted(keys)], claims, [x[q["reasoning_ref"]] for q in claims],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    step, = plan
    x = local_index(record)
    text, lines = _witness(record["document"], original)
    key, caption = step["closing"], step["caption"]
    entry = x[key]
    require(step["pin"] == binding(record, x, step) and step["text"].strip()
            and entry in record["entries"] and entry["kind"] in {"detail", "group"}
            and entry.get("action", {}).get("type", "reference") == "reference"
            and not entry.get("measurements") and caption and set(caption) <= set(entry["evidence"])
            and any(p["role"] in {"document_party", "associated_person"}
                    and x[p["ref"]]["kind"] == "person"
                    and any(span["line"] == x[caption[0]]["spans"][0]["line"]
                            for ref in p["evidence"] for span in x[ref]["spans"])
                    for p in entry["participants"]),
            "changed closing designation")

    def position(ref):
        span, = x[ref]["spans"]
        n = span["line"]
        require(text[ref] == " ".join(line_tokens(lines[n - 1])), "incomplete caption line")
        return n

    scope, refs = [], []
    for row, ref in step["rows"]:
        host = x[row]
        require(host in record["entries"] and host["part_id"] == entry["part_id"]
                and host["kind"] in {"total", "subtotal", "balance", "group"}
                and ref in host["evidence"] and row != key and row not in scope
                and text[ref].startswith(("szunigin ", "szu-nigin2 ")), "different recap entry")
        scope.append(row)
        refs.append(ref)
    start = position(refs[0])
    after = start + len(refs)
    at = [position(ref) for ref in caption]
    require(len(refs) >= 2 and text[refs[0]].endswith(" gub-ba")
            and [position(ref) for ref in refs] == list(range(start, after))
            and at == sorted(set(at)) and at[0] >= after
            and all(s.strip().startswith(("$ blank space", "#")) or i in at
                    for i, s in enumerate(lines[after - 1:at[-1]], after)),
            "changed recap sequence or intervening clause")

    prior = [r for r in record["relations"] if r.get("subject_id") == key
             and r["type"] == "unclassified"]
    label = "\n".join(text[ref] for ref in caption)
    relation = dict(type="unclassified", subject_id=key, evidence=list(caption), native_label=label,
                    value=dict(code="unclassified", native_term=label))
    rid = step["existing"]
    require(label == step["label"] and prior == ([dict(relation, id=rid)] if rid else [])
            and all(key not in (r.get("scope_refs") or []) for r in record["relations"]),
            "already scoped or changed native designation")
    editor = RecordBuilder._for_edit(record, original, namespace="flock_caption")
    if rid:
        x[rid]["scope_refs"] = scope
    else:
        rid = editor.add("relations", dict(relation, scope_refs=scope), "rel")
    qid = editor.qualify([dict(record_id=rid, field="/scope_refs")], "well_supported",
                         ["meaning", "permitted_use"], step["text"], refs + caption)
    return [dict(id=rid, assessment=qid, scope=scope)]
