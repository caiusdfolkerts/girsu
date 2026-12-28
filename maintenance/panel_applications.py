"""Restrict a shared caption to the secure posting and preserve wider options."""
from copy import deepcopy

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("panel_applications", key="claim")


def _target(key, field="ref"):
    return dict(record_id=key, field="/" + field)


def _split(record, ix, text, step, editor):
    entry = ix["entry5"]
    require(record["entries"][4] == entry and entry["kind"] == "detail"
            and set(entry) == {"id", "kind", "part_id", "evidence", "participants",
                               "items", "measurements", "dates"}
            and entry["evidence"] == ["ev50", "ev53", "ev54", "ev55", "ev56"]
            and [text[k] for k in entry["evidence"]] == [
                "1(disz)# [x]", "2(disz) gu4-gesz#", "su-ga nu-banda3-gu4",
                "lugal-da?-e engar#", "ugula ur-mes nu-banda3-gu4"]
            and entry["participants"] == [ix["link13"], ix["link14"]]
            and entry["dates"] == [ix["link15"]] and ix["link15"]["role"] == "document_date"
            and ix["link13"]["role"] == "associated_person" and ix["link13"]["ref"] == "m8"
            and ix["link14"]["role"] == "supervisor" and ix["link14"]["ref"] == "m3",
            "changed cattle posting or governing captions")
    require(entry["items"] == [ix["item7"], ix["item8"]]
            and ix["item7"]["type_id"] is None and ix["item8"]["type_id"] == "ox"
            and entry["measurements"] == [ix["measure7"], ix["measure8"]]
            and all(m["subject_ref"] == item and m["function"] == "amount"
                    and m["adopted"]["components"] == {"count": n}
                    for m, item, n in zip(entry["measurements"], ("item7", "item8"), ("1", "2"), strict=True)),
            "changed head counts or item links")
    scope = ["entry" + str(i) for i in range(1, 8)]
    require(ix["rel15"]["subject_id"] == "entry5" and ix["rel15"]["evidence"] == ["ev54"]
            and "scope_refs" not in ix["rel15"]
            and ix["rel24"]["scope_refs"] == ix["rel25"]["scope_refs"] == scope
            and ix["q12"]["targets"] == [_target("link14")]
            and ix["q12"]["support"] == "well_supported" and ix["q12"]["reasoning_ref"] == "reason12"
            and ix["q15"]["targets"] == [_target("link13")], "changed cattle panel scope")

    # The lost designation is still one counted head in the same supervisory block.
    split = editor.new_id("entry")
    farmer, officer, date = [editor.new_id("link") for _ in range(3)]
    def copy_link(key, new, **fields):
        return dict(deepcopy(ix[key]), id=new, **fields)
    first = dict(id=split, part_id=entry["part_id"], kind="detail",
                 evidence=[entry["evidence"].pop(0), "ev56"], items=[entry["items"].pop(0)],
                 measurements=[entry["measurements"].pop(0)],
                 participants=[copy_link("link13", farmer, ref=None, role=None),
                               copy_link("link14", officer)],
                 dates=[copy_link("link15", date)])
    record["entries"].insert(4, first)
    for k in ("rel24", "rel25"):
        ix[k]["scope_refs"].insert(4, split)
    ix["q12"]["targets"].append(_target(officer))
    ix["reason12"].update(text=step["block"], evidence_refs=["ev6", "ev50", "ev53", "ev55", "ev56"])
    ix["rel15"]["scope_refs"] = ["entry5"]
    support = editor.qualify([_target("link13")], "well_supported",
                             ["meaning", "evidence_dependence", "permitted_use"],
                             step["support"], ["ev53", "ev54", "ev55"])
    targets = [_target(farmer), _target(farmer, "role"), _target("rel15", "scope_refs")]
    values = ["m8", "associated_person", [split, "entry5"]]
    return targets, values, dict(split=split, links=[farmer, officer, date], support=support)


def _earlier(record, ix, q, step, editor):
    near, earlier = step["near"], step["extensions"]
    keys = earlier + near
    prior = keys if "support" in step else earlier
    require(earlier and near and q["targets"] == [_target(k, "role") for k in prior]
            and [z["id"] for e in record["entries"] for z in e.get("participants") or []
                 if z["id"] in keys] == keys
            and all(ix[k] == dict(ix[near[0]], id=k) for k in keys)
            and ix[near[0]]["role"] == step["role"] and ix[near[0]]["ref"] == step["ref"]
            and step["role"] in ("source", "intermediary") and step["ref"] is not None
            and not any(t["record_id"] in earlier for other in record["qualifications"]
                        if other != q for t in other["targets"]), "changed common caption")
    event = {}
    if "support" in step:
        event["support"] = editor.qualify([_target(k) for k in near], "well_supported",
                                         ["meaning", "evidence_dependence", "permitted_use"],
                                         step["support"], step["anchors"])
    for k in earlier:
        ix[k]["ref"] = None
    return [_target(k) for k in earlier], [step["ref"]] * len(earlier), event


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(decisions().get(sid) == (digest(encode(record)), plan), "changed predecessor or panel plan")
    text, lines = _witness(record["document"], original)
    step, = plan
    ix = local_index(record)
    q = ix[step["claim"]]
    reason = ix[q["reasoning_ref"]]
    require(digest(encode([q, reason])) == step["prior"] and q["support"] in {"ambiguous", "unresolved"}
            and "alternatives" not in q and step["reason"].strip() and step["lines"]
            and all(line_tokens(lines[n - 1]) == words for n, words in step["lines"])
            and set(reason["evidence_refs"]) <= set(step["anchors"]) <= text.keys(),
            "changed caption evidence or alternative")
    editor = RecordBuilder._for_edit(record, original, namespace="panel")
    if sid == "P110305":
        targets, values, event = _split(record, ix, text, step, editor)
    else:
        targets, values, event = _earlier(record, ix, q, step, editor)
    assignments = [dict(target=t.copy(), value=v) for t, v in zip(targets, values, strict=True)]
    option = dict(id=editor.new_id("option"), assignments=assignments)
    q.update(targets=targets, support="ambiguous", null_reason="unresolved",
             alternatives=dict(exhaustive=False, options=[option]))
    reason.update(text=step["reason"], evidence_refs=list(step["anchors"]))
    return [dict(id=q["id"], option=option["id"], **event)]
