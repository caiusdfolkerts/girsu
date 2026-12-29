"""Index the explicit contrasts in reviewed paired animal counts.

Each facet uses its own label. The partner demonstrates the local distinction
without supplying a missing animal, distributing a count or linking the rows.
"""
import re

from .accounts import expression_components
from .author import RecordBuilder
from .sex_attributes import _HEADS
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id

_PAIR = {"u8": "udu-nita2", "kir11": "sila4-nita2", "ud5": "masz2-nita2",
         "sila4 ba-ur4": "sila4 nu-ur4"}
_MIDDLE = {"u8": "udu-gal", "ud5": "{munus}asz2-gar3"}
_NUM = re.compile(r"[1-9][0-9]*\((?:disz|asz|u|gesz2|gesz'u|szar2)(?:@c)?\)")


def decisions():
    return decisions_for("flock_pairs", key="left")


def binding(ix, step):
    return digest(encode([[ix[k] for k in (step["left"], step["right"], *step["measures"])],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _sites(ix, refs):
    return {(sp["line"], pos) for k in refs for sp in ix[k]["spans"]
            if "character_start" not in sp for pos in range(sp["token_start"], sp["token_end"])}


def _posting(ix, literal, words, n, item, m, head, facet, pos):
    key, label = item["id"], head.split()
    end = pos + len(label)
    refs = item["designation"]
    require(refs and len(refs) == 1 and literal[refs[0]] == head
            and ix[refs[0]]["spans"] == [dict(line=n, token_start=pos, token_end=end)]
            and item["native_term_id"] == native_term_id(refs, literal)
            and item["type_id"] == ("lamb" if facet == "status" else _HEADS[head][0])
            and 0 < pos < len(words) and words[pos:end] == label
            and (end == len(words) or _NUM.fullmatch(words[end])),
            f"{key}: changed or combined animal label")
    require("attributes" not in item, f"{key}: independent descriptor or competing attribute")
    ex = m.get("expression") or {}
    require(m["subject_ref"] == key and m["function"] == "amount" and "derivation" not in m
            and ex.get("rule") == "entity_count" and ex["terms"]
            and m["adopted"] and m["adopted"]["dimension"] == "count"
            and set(m["adopted"]["components"]) == {"count"}
            and expression_components(ex) == m["adopted"]["components"]
            and all(not t.get("deleted") and t["number"] and t["unit"] in (None, "count")
                    for t in ex["terms"]), f"{key}: changed or unresolved count")
    start = pos
    while start and (words[start - 1] == "la2" or _NUM.fullmatch(words[start - 1])):
        start -= 1
    numbers = {(n, j) for j in range(start, pos) if _NUM.fullmatch(words[j])}
    refs = [k for t in ex["terms"] for k in t["evidence"]]
    require(all("character_start" not in sp for k in refs for sp in ix[k]["spans"]),
            f"{key}: partial numeral token")
    sites = _sites(ix, refs)
    require(numbers and (n, pos - 1) in numbers and numbers <= sites
            and sites <= {(n, j) for j in range(start, pos)}
            and numbers <= _sites(ix, m["evidence"]), f"{key}: no independent preceding count")
    return start, end


def check(ix, owners, claims, literal, lines, step):
    a, b = step["left"], step["right"]
    head = step["head"]
    require(a != b and head in _PAIR and step["pin"] == binding(ix, step),
            f"{a}: changed animal pair")
    require(not any(mid in claims for mid in step["measures"]),
            f"{a}: measurement in a repeated representation")
    x, y = owners[a], owners[b]
    require(x["part_id"] == y["part_id"] and x["kind"] == y["kind"]
            and [x["id"], y["id"]] == step["entries"], f"{a}: different panels")
    facet = "status" if head == "sila4 ba-ur4" else "sex"
    n = step["line"]
    panel = step["panel"]
    require(1 <= len(panel) <= 3 and n >= 1 and n + len(panel) - 1 <= len(lines)
            and [line_tokens(source_line) for source_line in lines[n - 1:n - 1 + len(panel)]] == panel,
            f"{a}: changed wording")
    positions = []
    for key, entry, word, row, pos, mid in zip(
            (a, b), (x, y), (head, _PAIR[head]), (0, len(panel) - 1),
            step["positions"], step["measures"], strict=True):
        m = ix[mid]
        require([z for z in entry["measurements"] if z["subject_ref"] == key] == [m],
                f"{key}: changed measurement owner")
        for claim in claims.get(key, ()):
            require(claim["support"] == "well_supported" and "alternatives" not in claim
                    and all(t["field"] == "/type_id" for t in claim["targets"] if t["record_id"] == key),
                    f"{key}: disputed or dependent animal")
        positions.append(_posting(ix, literal, panel[row], n + row, ix[key], m, word, facet, pos))
    _, stop = positions[0]
    next_start, _ = positions[1]
    between = (panel[0][stop:next_start] if len(panel) == 1 else
               panel[0][stop:] + (panel[1] if len(panel) == 3 else []) + panel[-1][:next_start])
    if between[:1] == ["szunigin"] and panel[0][:1] == ["szunigin"] and len(panel) == 2:
        between = between[1:]
    require((len(panel) > 1 or stop <= next_start) and
            ((not between and len(panel) < 3) or
             (between and between[-1] == _MIDDLE.get(head)
              and all(_NUM.fullmatch(w) for w in between[:-1]))),
            f"{a}: intervening context or overlapping counts")
    return facet


def context(record):
    owners = {x["id"]: e for e in record["entries"] for x in e.get("items") or []}
    claims = {k: [] for rel in record["relations"] if rel["type"] == "repeated_representation"
              for k in rel["members"]}
    for q in record["qualifications"]:
        for z in q["targets"]:
            if z["record_id"] in owners:
                claims.setdefault(z["record_id"], []).append(q)
    return owners, claims


def repair(record, plan, original):
    ix = local_index(record)
    literal, lines = _witness(record["document"], original)
    owners, claims = context(record)
    require(plan and len({step[k] for step in plan for k in ("left", "right")}) == 2 * len(plan),
            "empty or overlapping pairs")
    facets = [check(ix, owners, claims, literal, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="flock")
    edits = []
    for step, facet in zip(plan, facets, strict=True):
        for slot, pos, n in zip(("left", "right"), step["positions"],
                                (step["line"], step["line"] + len(step["panel"]) - 1), strict=True):
            item = ix[step[slot]]
            if facet == "sex":
                refs = item["designation"]
                reason = _HEADS[literal[refs[0]]][1]
            else:
                refs = [editor.anchor(n, pos + 1, pos + 2)]
                reason = "The paired ba-ur4 and nu-ur4 labels distinguish shearing status within the lamb class."
            item["attributes"] = {facet: dict(value=editor.native_unit(refs), evidence=list(refs))}
            edits.append(dict(id=item["id"], field=facet, reason=reason,
                              added=[k for k in refs if k not in ix]))
    return edits
