"""Index the final, separately written quality within an intact product label.

The dispatcher verifies the exact predecessor. Keep the whole adopted label,
including any vessel wording. A quality is lexical and local to this item.
"""
import re

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id


_HEADS = {"kasz": {"beer"}, "ninda": {"bread"}, "zi3": {"flour"}, "zi3-gu": {"flour"},
          "nig2-ar3-ra": {"flour", "unclassified"}, "dida": {"beer", "unclassified"},
          "dug dida": {"beer", "unclassified"}, "kasz dida": {"beer", "unclassified"}}
_NUMERAL = re.compile(r"[0-9/]+\((?:asz|disz|barig|ban2|u|gesz2|gesz'u)\)")


def decisions():
    return decisions_for("food_qualities", key="item")


def _check(record, index, literals, lines, step):
    key, label = step["item"], step["label"]
    item = index[key]
    host = index[step["entry"]]
    measure = index[step["measure"]]
    head, word = label.rsplit(" ", 1)
    require(head in _HEADS and item["type_id"] == step["type"] and item["type_id"] in _HEADS[head]
            and word in ({"sig15"} if head == "zi3" else {"saga", "du"})
            and item.get("designation") == [step["ref"]] and "attributes" not in item
            and literals[step["ref"]] == label
            and item["native_term_id"] == native_term_id(item["designation"], literals),
            f"{key}: changed item or quality")
    require(host in record["entries"] and host["kind"] in {"detail", "group", "total", "subtotal"}
            and item in host["items"] and measure["function"] == "amount"
            and [m for m in host["measurements"] if m["subject_ref"] == key] == [measure],
            f"{key}: changed posting")
    n, j = step["at"]
    end = j + len(label.split())
    tokens = line_tokens(lines[n - 1])
    require(n >= 1 and j >= 1 and index[step["ref"]]["spans"] == [
                dict(line=n, token_start=j, token_end=end)]
            and tokens[j:end] == label.split()
            and (_NUMERAL.fullmatch(tokens[j - 1]) or tokens[j - 1] in {"dug", "sila3"})
            and (end == len(tokens) or _NUMERAL.fullmatch(tokens[end])
                 or tokens[end] in {"gur", "kaskal-sze3", "sza3-iri", "u4"}
                 or (record["document"]["source_id"] == "P209838" and n == 108
                     and key == "item62" and label == "kasz saga"
                     and tokens[end:] == ["sila3", "kasz", "du"])
                 or (record["document"]["source_id"] == "P135682" and n == 11
                     and label == "ninda saga" and tokens[end:] == ["gur#?"])),
            f"{key}: expected isolated descriptor in a provision line")
    positions = [p for term in measure["expression"]["terms"]
                 for ev in term["evidence"] for p in index[ev]["spans"]]
    require(positions and all(p["line"] == n and p["token_start"] < j for p in positions)
            and not re.search(r"[\[\]#?<>!*]|\bx\b",
                              " ".join(tokens[min(p["token_start"] for p in positions):end])),
            f"{key}: changed measure or editorial context")
    # The posting must own its immediately preceding numeral. One assessed
    # ellipsis has a local written unit and no numeral for the second beer.
    k = j - 2 if tokens[j - 1] in {"sila3", "dug"} else j - 1
    terms = measure["expression"]["terms"]
    if (record["document"]["source_id"], n, key) == ("P209838", 108, "item63"):
        require(tokens == "1(u) 5(disz) sila3 kasz saga sila3 kasz du".split()
                and positions == [dict(line=n, token_start=5, token_end=6)]
                and len(terms) == 1 and terms[0]["number"] is None
                and terms[0]["unit"] == "sila3" and measure["adopted"] is None,
                f"{key}: changed held second provision")
    else:
        require(k >= 0 and "(" in tokens[k] and not any(t.get("deleted") for t in terms)
                and any(p["token_start"] <= k < p["token_end"] for p in positions),
                f"{key}: shifted or deleted quantity")
    ids = {key, host["id"], measure["id"]}
    for q in record["qualifications"]:
        targets = q["targets"] + [a["target"] for option in q.get("alternatives", {}).get("options", [])
                                  for a in option["assignments"]]
        for target in targets:
            ref = target["record_id"]
            if ref in ids:
                require("alternatives" not in q and (ref != key or (
                        target["field"] == "/type_id" and q["support"] == "well_supported")),
                        f"{key}: competing interpretation")
    require(not any({z.get("subject_id"), z.get("object_id")} & {key, host["id"]}
                    and word in (z.get("value") or {}).get("native_term", "").split()
                    for z in record["relations"]), f"{key}: separate descriptor relation")
    return item, word, dict(line=n, token_start=end - 1, token_end=end)


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    require(len({step["item"] for step in plan}) == len(plan) > 0,
            "missing or repeated product review")
    checked = [_check(record, index, literals, lines, step) for step in plan]
    require(len({(p["line"], p["token_start"]) for _, _, p in checked}) == len(plan),
            "shared product quality occurrence")
    measures = {step["measure"] for step in plan}
    if record["document"]["source_id"] == "P209838" and measures & {"measure62", "measure63"}:
        require({"measure62", "measure63"} <= measures, "incomplete second beer review")
    for rel in record["relations"]:
        if rel["type"] == "repeated_representation" and measures.intersection(rel["members"]):
            require(set(rel["members"]) <= measures, "incomplete repeated quality decision")
    edits = []
    anchors = record["document"]["evidence"]
    for item, word, span in checked:
        key = item["id"]
        ref = next((e["id"] for e in anchors if e["spans"] == [span]), None)
        added = ref is None
        if added:
            ref = "quality_" + key
            require(ref not in index, f"{key}: quality evidence ID occupied")
            anchors.append(dict(id=ref, spans=[span]))
            literals[ref] = word
        value = native_term_id([ref], literals)
        require(value == "atf:" + word, f"{key}: changed quality reading")
        item["attributes"] = dict(quality=dict(evidence=[ref], value=value))
        edits.append(dict(id=key, quality=value, evidence=ref, added=added))
    return edits
