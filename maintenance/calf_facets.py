"""Preserve the written sex distinction of paired suckling cattle classes."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("calf_facets", key="item")


def _binding(ix, step):
    return digest(encode([ix[step[key]] for key in ("item", "measure", "anchor")]
                         + [ix[qid] for qid in step["claims"]]))


def repair(record, plan, original):
    ix = local_index(record)
    ev, lines = _witness(record["document"], original)
    require(plan and len({step["item"] for step in plan}) == len(plan),
            "empty or duplicate calf decisions")
    checked = []
    for step in plan:
        key, ref, word = step["item"], step["anchor"], step["word"]
        entry, item, m = ix[step["entry"]], ix[key], ix[step["measure"]]
        n, pos = step["at"]
        require(_binding(ix, step) == step["binding"] and word in ("ab2", "gu4")
                and entry in record["entries"] and item in entry["items"]
                and m in entry["measurements"] and m["subject_ref"] == key
                and m["function"] == "amount" and not m.get("derivation")
                and (m.get("adopted") or {}).get("dimension") == "count"
                and item["type_id"] == "unclassified" and item["designation"] == [ref]
                and item["native_term_id"] == native_term_id([ref], ev)
                and ev[ref] == word + " amar ga" and ix[ref]["spans"] == [
                    dict(line=n, token_start=pos, token_end=pos + 3)]
                and 1 <= n <= len(lines) and 0 <= pos
                and line_tokens(lines[n - 1]) == step["words"]
                and step["words"][pos:pos + 3] == [word, "amar", "ga"],
                f"{key}: changed calf posting")
        claims = []
        for q in record["qualifications"]:
            for target in q["targets"]:
                if target["record_id"] == key:
                    require(q["support"] == "well_supported" and "alternatives" not in q
                            and target["field"] == "/type_id", f"{key}: disputed classification")
                    claims.append(q["id"])
        require(claims == step["claims"], f"{key}: changed support")
        attrs = item["attributes"]
        require(set(attrs) in ({"age_class"}, {"status"})
                and next(iter(attrs.values()))["value"] == "atf:amar%20ga",
                f"{key}: missing suckling category or competing attribute")
        pairs = step["pair"]
        require(step["reason"].strip() and len(pairs) == 2 and all(
            1 <= row <= len(lines) and line_tokens(lines[row - 1]) == words and
            words[-3:] == [head, "amar", "ga"]
            for (row, words), head in zip(pairs, ("ab2", "gu4"), strict=True)),
            f"{key}: changed class contrast")
        checked.append((attrs, step))
    editor = RecordBuilder._for_edit(record, original, namespace="calf_facet")
    edits = []
    for attrs, step in checked:
        n, pos = step["at"]
        ref = editor.anchor(n, pos, pos + 1)
        attrs["sex"] = dict(value=editor.native_unit([ref]), evidence=[ref])
        edits.append(dict(id=step["item"], fields=["sex"], added=[] if ref in ix else [ref],
                          reason=step["reason"]))
    return edits
