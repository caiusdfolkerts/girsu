"""Bind a written field class to its area subject in the reviewed land schedules."""
import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id

_CLASSES = {"bala-a", "bala-e", "bala-am3", "ki-gal2", "bar-ra", "{gesz}gaba-tab",
            "uru4-a", "uru4-a gu4", "uru4-a {gesz}gaba-tab", "bala-a {gesz}gaba-tab",
            "uru4-a egir", "uru4-a egir {gesz}gaba-tab"}
_TRAILING = {21: ["1(asz)", "4(barig)", "gur"], 24: ["1(asz)", "4(barig)-ta"],
             31: ["1(asz)", "4(barig)-ta"]}


def decisions():
    return decisions_for("field_classes", key="item")


def binding(ix, step):
    return digest(encode([ix[step[key]] for key in ("entry", "head", "relation", "caption")]))


def _span(n, a, b):
    return [dict(line=n, token_start=a, token_end=b)]


def _check(record, step, ix, text, lines):
    sid = record["document"]["source_id"]
    n, p, term = step["line"], step["offset"], step["term"]
    require(1 <= n <= len(lines) and term in _CLASSES and binding(ix, step) == step["pin"],
            "changed field class decision")
    words = line_tokens(lines[n - 1])
    end = p + len(term.split())
    head, cap = step["head"], step["caption"]
    entry, item, rel = (ix[step[key]] for key in ("entry", "item", "relation"))
    key = item["id"]
    doubled = (sid, n, key, p, term) == ("P108519", 10, "item7", 5, "bala-a")
    if doubled:
        require(words[3:5] == ["GAN2", "GAN2"] and ix["q19"]["support"] == "well_supported"
                and ix["q19"]["reasoning_ref"] == "reason19"
                and "Repeated GAN2 in oneclause doesnotdoublearea" in ix["reason19"]["text"],
                "changed doubled field sign")
    require(text[head] in {"GAN2", "GAN2#"} and words.count("GAN2") + words.count("GAN2#") == 1 + doubled
            and 0 < p < len(words) and words[p:end] == term.split()
            and " ".join(words[:p]).count("[") == " ".join(words[:p]).count("]"),
            "missing or supplied field descriptor")
    h = words.index(text[head])
    require(ix[head]["spans"] == _span(n, h, h + 1)
            and item == dict(id=key, type_id="land", native_term_id=native_term_id([head], text),
                             designation=[head])
            and entry in record["entries"] and entry["items"][0] == item,
            "changed land designation or existing attributes")
    ms = entry["measurements"]
    amount = ms[0]
    require(len(ms) == len(entry["items"]) and amount["subject_ref"] == key
            and amount["function"] == "amount" and not amount.get("derivation")
            and (amount["adopted"] is None or amount["adopted"]["dimension"] == "area")
            and any(s["line"] == n for ev in amount["evidence"] for s in ix[ev]["spans"]),
            "missing local area statement")
    if len(ms) == 1:
        require(sid == "P116081" and n in (8, 18) and term == "bala-a"
                and p == h + 1 and end == len(words), "unexpected standalone class")
    else:
        other = entry["items"][1]
        require(len(ms) == 2 and ms[1]["function"] in ("rate", None)
                and ms[1]["subject_ref"] == other["id"] != key
                and (other["type_id"] in ("barley", None) or
                     (other["type_id"] == "land" and term == "bala-a"
                      and sid in ("P115797", "P124735"))), "changed paired quantity")
        if p == h + 1 + doubled:
            tail = words[end:]
            if term == "{gesz}gaba-tab" and sid == "P108519" and n == 48:
                require(tail[:2] == ["gu4-ta", "bar-ra"], "changed companion caption")
                tail = tail[2:]
            require(tail and re.search(r"(?:[0-9]|n)\(", tail[0]), "changed descriptor boundary")
        else:
            require(sid == "P116081" and term == "bala-a" and end == len(words)
                    and words[h + 1:p] == _TRAILING.get(n), "unreviewed trailing descriptor")
    if step.get("reanchor"):
        require((sid, n, p, term, rel["id"], entry["id"]) ==
                ("P110301", 54, 4, "bala-a", "rel15", "entry37")
                and ix[cap]["spans"] == _span(33, 3, 4) and text[cap] == term
                and ix["rel12"]["evidence"] == [cap] and ix["rel12"]["subject_id"] == "entry27"
                and entry["kind"] == "subtotal", "changed borrowed caption")
    require(rel in record["relations"] and rel["type"] == "unclassified"
            and rel["subject_id"] == entry["id"] and rel.get("scope_refs", [entry["id"]]) == [entry["id"]]
            and rel["evidence"] == [cap] and rel["value"].get("code") == "unclassified"
            and rel["value"].get("native_term") in (text[cap], term)
            and rel["native_label"] in (term, term.replace("{gesz}", ""), text[cap])
            and (step.get("reanchor") or (text[cap] == term and ix[cap]["spans"] == _span(n, p, end))
                 or (text[cap] == " ".join(words) and ix[cap]["spans"] == _span(n, 0, len(words)))),
            "changed caption or attachment")
    guarded = {key, rel["id"]}
    require(not any(z["type"] == "repeated_representation"
                    and {entry["id"], key, amount["id"]}.intersection(z["members"])
                    for z in record["relations"]), "documentary counterpart")
    for q in record["qualifications"]:
        for target in q["targets"] + [a["target"] for option in q.get("alternatives", {}).get("options", [])
                                      for a in option["assignments"]]:
            if target["record_id"] in guarded:
                require(q["support"] == "well_supported" and "alternatives" not in q,
                        "disputed field class")


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and all(len({p[key] for p in plan}) == len(plan)
                         for key in ("entry", "line", "item", "relation")), "empty or duplicate field decision")
    for step in plan:
        _check(record, step, ix, text, lines)
    editor = RecordBuilder._for_edit(record, original, namespace="fieldclass")
    edits = []
    for step in plan:
        n, p, term = step["line"], step["offset"], step["term"]
        cue = editor.anchor(n, p, p + len(term.split()))
        if step.get("reanchor"):
            ix[step["relation"]]["evidence"] = [cue]
        key = step["item"]
        ix[key]["attributes"] = dict(status=dict(value=native_term_id([cue], {cue: term}), evidence=[cue]))
        edits.append(dict(id=key, line=n, cue=cue, term=term, relation=step["relation"]))
    return edits
