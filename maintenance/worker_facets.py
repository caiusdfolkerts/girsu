"""Index locally attested personnel classes at their actual counted items."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("worker_facets", key="item")


def _binding(ix, step):
    return digest(encode([ix[step["item"]], ix[step["measure"]], ix[step["anchor"]]]))


def repair(record, plan, original):
    ix = local_index(record)
    ev, lines = _witness(record["document"], original)
    require(plan and len({step["item"] for step in plan}) == len(plan),
            "empty or repeated worker decisions")
    locked = {target["record_id"] for q in record["qualifications"] for target in q["targets"]}
    checked = []
    for step in plan:
        key, ref, word = step["item"], step["anchor"], step["term"]
        entry, item, m = ix[step["entry"]], ix[key], ix[step["measure"]]
        n, pos = step["at"]
        require(_binding(ix, step) == step["binding"] and key not in locked
                and entry in record["entries"] and item in entry["items"]
                and m in entry["measurements"] and m["subject_ref"] == key
                and item["type_id"] == "personnel" and item["designation"] == [ref]
                and item["native_term_id"] == native_term_id([ref], ev) == "atf:" + word
                and ev[ref] == word and ix[ref]["spans"] == [
                    dict(line=n, token_start=pos, token_end=pos + 1)]
                and 1 <= n <= len(lines) and 0 <= pos
                and line_tokens(lines[n - 1]) == step["words"] and step["words"][pos] == word
                and step["reason"].strip() and step["context"]
                and all(1 <= row <= len(lines) and lines[row - 1].strip() == text
                        for row, text in step["context"]),
                f"{key}: changed workforce evidence or assessment")
        a = item.get("attributes", {})
        require(not {"age_class", "sex"} & a.keys() and not m.get("derivation"),
                f"{key}: existing classification or computation")
        count = (m.get("adopted") or {}).get("dimension") == "count" and m["function"] == "amount"
        work = (m.get("adopted") or {}).get("dimension") == "relative_work" and m["function"] == "relative_work"
        if word in ("dumu-nita2", "dumu-munus"):
            require(count, f"{key}: expected counted class")
            fields = ("age_class", "sex")
        elif word == "dumu":
            require(count and (not a or a.get("status") == dict(value="atf:dumu", evidence=[ref])),
                    f"{key}: expected child cohort")
            fields = ("age_class",)
        else:
            require(word in ("gurusz", "geme2") and (count or work and entry["kind"] == "total")
                    and not a, f"{key}: expected worker cohort")
            fields = ("sex",)
        checked.append((item, step, fields))
    editor = RecordBuilder._for_edit(record, original, namespace="worker_facet")
    edits = []
    for item, step, fields in checked:
        ref, word = step["anchor"], step["term"]
        n, pos = step["at"]
        refs = [ref]
        if len(fields) == 2:
            refs = [editor.anchor(n, pos, pos + 1, 0, 4),
                    editor.anchor(n, pos, pos + 1, 5, len(word))]
        attrs = item.setdefault("attributes", {})
        for field, anchor in zip(fields, refs, strict=True):
            attrs[field] = dict(value=editor.native_unit([anchor]), evidence=[anchor])
        edits.append(dict(id=item["id"], fields=list(fields), added=[k for k in refs if k not in ix],
                          reason=step["reason"]))
    return edits
