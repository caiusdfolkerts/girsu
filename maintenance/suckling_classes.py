"""Attach an explicit amar ga caption to its sole cattle or equid item."""

import re

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


_HEADS = {"ab2": {"unclassified"}, "gu4": {"unclassified"}, "ansze": {"donkey"},
          "dur3": {"donkey", "unclassified"}, "eme3": {"donkey"}, "ansze-nita2": {"donkey"}}
_NOTE = ("The separate amar ga caption identifies the suckling class of this animal posting. "
         "It specifies neither another animal nor a precise age in years.")


def decisions():
    return decisions_for("suckling_classes", key="item")


def binding(ix, step):
    return digest(encode([ix[step[k]] for k in ("item", "measure", "relation", "head", "caption")]))


def _check(record, ix, literals, lines, step):
    item, entry, m, rel = (ix[step[k]] for k in ("item", "entry", "measure", "relation"))
    key, n, noun, cap = step["item"], step["line"], step["head"], step["caption"]
    require(1 <= n <= len(lines) and binding(ix, step) == step["pin"]
            and entry in record["entries"] and entry["items"] == [item]
            and entry["measurements"] == [m] and m["subject_ref"] == key
            and m["function"] == "amount" and not m.get("derivation"),
            f"{key}: changed animal posting")
    words = line_tokens(lines[n - 1])
    pos = len(words) - 3
    name = literals[noun]
    require(item.get("type_id") in _HEADS.get(name, ()) and "attributes" not in item
            and item["designation"] == [noun] and item["native_term_id"] == native_term_id([noun], literals)
            and pos in (1, 2) and words[pos:] == [name, "amar", "ga"]
            and ix[noun]["spans"] == [dict(line=n, token_start=pos, token_end=pos + 1)]
            and ix[cap]["spans"] == [dict(line=n, token_start=pos + 1, token_end=pos + 3)]
            and literals[cap] == "amar ga" and rel in record["relations"]
            and rel["subject_id"] == entry["id"] and rel["type"] == "unclassified"
            and rel["evidence"] == [cap] and rel["native_label"] == "amar ga"
            and rel["value"] == dict(code="unclassified", native_term="amar ga"),
            f"{key}: missing local suckling class")
    expr = m["expression"]
    start = int(words[0] == "szunigin")
    require(entry["kind"] == ("total" if start else "detail")
            and all(re.fullmatch(r"[1-9]\((?:asz@c|disz)\)", w) for w in words[start:pos])
            and [sp for term in expr["terms"] for ref in term["evidence"] for sp in ix[ref]["spans"]]
            == [dict(line=n, token_start=j, token_end=j + 1) for j in range(start, pos)]
            and all(not term.get("deleted") and term["op"] == "add" for term in expr["terms"]),
            f"{key}: changed quantity evidence")
    if m["adopted"] is None:
        require(record["document"]["source_id"] == "P131520" and n in (21, 27)
                and words[:pos] == ["1(asz@c)", "2(disz)" if n == 21 else "1(disz)"]
                and expr["rule"] == "native_vector"
                and any(q["support"] == "unresolved" and dict(record_id=m["id"], field="/adopted")
                        in q["targets"] for q in record["qualifications"]),
                f"{key}: changed check column hold")
    else:
        require(pos == start + 1 and expr["rule"] == "entity_count"
                and m["adopted"]["dimension"] == "count"
                and m["adopted"]["components"] == {"count": words[start][0]},
                f"{key}: expected one independent count")
    ids = {key, rel["id"], entry["id"], m["id"]}
    require(not any(a["type"] == "repeated_representation" and ids.intersection(a["members"])
                    for a in record["relations"]), f"{key}: documentary counterpart")
    for q in record["qualifications"]:
        for target in q["targets"] + [a["target"] for option in q.get("alternatives", {}).get("options", [])
                                      for a in option["assignments"]]:
            ref = target["record_id"]
            if ref in ids:
                require("alternatives" not in q and (ref not in (key, rel["id"]) or (
                        q["support"] == "well_supported" and
                        target["field"] == ("/type_id" if ref == key else "/value"))),
                        f"{key}: competing class or attachment")


def repair(record, plan, original):
    ix = local_index(record)
    literals, lines = _witness(record["document"], original)
    require(plan and all(len({step[k] for step in plan}) == len(plan)
                         for k in ("item", "line", "caption")), "empty or duplicate animal decision")
    for step in plan:
        _check(record, ix, literals, lines, step)
    edits = []
    for step in plan:
        key, cap = step["item"], step["caption"]
        ix[key]["attributes"] = dict(age_class=dict(value=native_term_id([cap], literals), evidence=[cap]))
        edits.append(dict(id=key, line=step["line"], caption=cap, reason=_NOTE))
    return edits
