"""Show which local and carried commodity readings depend on a supplied word."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("restored_materials", key="panel")


def binding(record, plan):
    decisions = [{k: v for k, v in step.items() if k != "pin"} for step in plan]
    return digest(encode([record, decisions]))


_TYPES = {
    "barley": ("sze", "sze-bi", "[sze", "sze]", "[sze]", "[sze]-ta",
               "[sze]-ba#", "[sze]-bi", "[sze]-bi#"),
    "beer": ("kasz",),
    "bread": ("ninda", "ninda]"),
    "oil": ("i3", "i3]", "i3]-gesz#", "i3]-ta", "[i3-gesz-bi"),
}


def _check_head(ix, text, lines, head):
    ref, n, start, j, end = head
    words = line_tokens(lines[n - 1])
    require(0 <= start <= j < end <= len(words)
            and ix[ref]["spans"] == [dict(line=n, token_start=j, token_end=j + 1)]
            and text[ref] == words[j], "different commodity reference")
    # Match the entire bracket even if it starts inside the preceding word.
    phrase = " ".join(words[start:end])
    word = words[j]
    offset = sum(len(w) + 1 for w in words[start:j]) + int(word.startswith("["))
    material = next((name for name, forms in _TYPES.items() if word in forms), None)
    require("[" in words[start] and "]" in words[end - 1]
            and phrase.count("[") == phrase.count("]") == 1
            and material and phrase.index("[") < offset < phrase.index("]"),
            "commodity word outside the reviewed supply")
    return material


def _check(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    pin = binding(record, plan)
    require(plan and len({step["panel"] for step in plan}) == len(plan)
            and all(step["pin"] == pin for step in plan),
            "different account or supply decision")
    occupied = {(k["record_id"], k["field"]) for q in record["qualifications"] for k in q["targets"]}
    seen = set()
    for step in plan:
        panel = step["panel"]
        require(step["rows"] and step["context"] and step["heads"]
                and all(prefix + panel not in ix for prefix in ("q_supply_", "reason_supply_")),
                "repeat or empty commodity claim")
        heads = {ref: n for ref, n, *_ in step["heads"]}
        require(len(heads) == len(step["heads"]) and set(heads) == {row[-1] for row in step["rows"]},
                "wrong heading scope")
        types = {head[0]: _check_head(ix, text, lines, head) for head in step["heads"]}
        if step["peers"]:
            require(record["document"]["source_id"] == "P205557"
                    and [s["source_id"] for s in record["supporting_sources"]] == ["P108432", "P205559"]
                    and step["peers"] == [s["evidence"][0]["id"] for s in record["supporting_sources"]]
                    == ix["reason40"]["supporting_evidence_refs"], "different feed comparisons")
        for ek, mid, key, n, fn, positive, ref in step["rows"]:
            e, m, item = ix[ek], ix[mid], ix[key]
            require(key not in seen and item in e["items"] and m in e["measurements"]
                    and item["type_id"] == types[ref] and item["designation"] == [ref]
                    and item["native_term_id"] == native_term_id([ref], text)
                    and (key, "/type_id") not in occupied and (ek, "/items") not in occupied
                    and (mid, "/subject_ref") not in occupied, "different or already qualified item")
            seen.add(key)
            require(m["subject_ref"] == key and m["function"] == fn and bool(m["adopted"]) == positive
                    and "derivation" not in m and m.get("expression")
                    and {sp["line"] for term in m["expression"]["terms"] if not term.get("deleted")
                         for k in term["evidence"] for sp in ix[k]["spans"]} == {n},
                    "different written amount or rate")
        require(all(0 < n <= len(lines) and not lines[n - 1].startswith(("@", "$"))
                    and line_tokens(lines[n - 1]) for n in step["context"]),
                "missing local controls")
    return lines


def repair(record, plan, original):
    lines = _check(record, plan, original)
    editor = RecordBuilder._for_edit(record, original, namespace="supply")
    changes = []
    for step in plan:
        panel = step["panel"]
        qid, rid = "q_supply_" + panel, "reason_supply_" + panel
        heads = {ref: n for ref, n, *_ in step["heads"]}
        marks, targets = [], []
        for ref, n, start, j, end in step["heads"]:
            whole = editor.anchor(n, start, end)
            if dict(condition="restored", evidence_ref=whole) not in marks:
                marks.append(dict(condition="restored", evidence_ref=whole))
            if "#" in line_tokens(lines[n - 1])[j]:
                marks.append(dict(condition="damaged", evidence_ref=ref))
        for _, mid, key, n, _, _, ref in step["rows"]:
            targets.append(dict(record_id=key, field="/type_id"))
            if n != heads[ref]:
                targets.append(dict(record_id=mid, field="/subject_ref"))
        scope = sorted(set(step["context"]) | set(heads.values()) | {row[3] for row in step["rows"]})
        context = editor.anchors([dict(line=n, token_start=0, token_end=len(line_tokens(lines[n - 1])))
                                  for n in scope])
        refs = list(dict.fromkeys([*heads, *(mark["evidence_ref"] for mark in marks), context]))
        reason = dict(id=rid, text=step["reason"], evidence_refs=refs, premise_refs=[])
        if step["peers"]:
            reason["supporting_evidence_refs"] = list(step["peers"])
        record["reasoning"].append(reason)
        record["qualifications"].append(dict(id=qid, targets=targets, reasoning_ref=rid,
            support="well_supported", impact=["meaning", "evidence_dependence", "permitted_use"],
            reading_marks=marks))
        changes.append(dict(id=qid, panel=panel, reason=rid, subjects=len(step["rows"])))
    return changes
