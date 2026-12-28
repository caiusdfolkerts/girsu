"""Reclassify only the reviewed subjects, preserving their native readings and amounts."""

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("item_codes", key="item")


def _oil(index, step, measure, term, words):
    key, mid = step["item"], measure["id"]
    hold = index[step["hold"]]
    note = index[hold["reasoning_ref"]]
    number = term["number"]
    require(step["literal"] == "id-gur2 i3" and words[1:3] == ["id-gur2", "i3"]
            and words[0] == f"{number}(disz)" and number in ("1", "2", "3")
            and term["unit"] == "atf:id-gur2"
            and measure["adopted"] == dict(components={"atf:id-gur2": number},
                                          dimension=None, standard_ref=None)
            and hold["support"] == "ambiguous"
            and hold["targets"] == [dict(record_id=mid, field="/adopted/dimension")]
            and "The oil designation identifies the material." in note["text"]
            and step["designation"][0] in note["evidence_refs"],
            f"{key}: changed oil provision or dimension hold")


def _beer(index, step, measure, term, words, lines):
    key = step["item"]
    hold = index[step["hold"]]
    targets = [dict(record_id=term["id"], field="/unit"),
               dict(record_id=measure["id"], field="/adopted")]
    following = line_tokens(lines[step["line"]])
    require(step["literal"] in ("kasz dida", "kasz dida du")
            and words[1:3] == ["kasz", "dida"] and words[0] in ("1(disz)", "1(asz)")
            and "dug" not in words and term["number"] == "1" and term["unit"] is None
            and measure["adopted"] is None and hold["support"] == "unresolved"
            and hold["targets"] == targets and "alternatives" not in hold,
            f"{key}: changed brewing product or denomination hold")
    travel = words + following
    require("sila3" in travel and ("zi3" in travel or "dabin" in travel)
            and ("kaskal-sze3" in travel or "kaskal-[sze3]" in travel),
            f"{key}: missing travel flour")


def _donkey(record, index, step, measure, term, words, lines):
    key = step["item"]
    require(record["document"]["source_id"] == "P108508" and 12 <= step["line"] <= 15
            and words[:2] == ["1(asz@c)", "ansze"] and term["number"] == "1"
            and term["unit"] is None
            and measure["adopted"] == dict(components={"count": "1"}, dimension="count", standard_ref=None)
            and index["item12"]["type_id"] == "unclassified"
            and index["item12"]["native_term_id"] == "atf:dur3"
            and index["measure11"]["subject_ref"] == "item12",
            f"{key}: changed equid class or count")
    for n, other in [(11, "item6"), (21, "item16")]:
        require(line_tokens(lines[n - 1])[1:4] == ["ansze", "3(asz@c)", "dur3"]
                and index[other]["native_term_id"] == "atf:ansze"
                and index[other]["type_id"] == "donkey",
                f"{key}: changed equid parallel")


def _check(record, index, evidence, lines, step):
    key, n, code = step["item"], step["line"], step["code"]
    item = index[key]
    measure = index[step["measure"]]
    words = line_tokens(lines[n - 1])
    refs = step["designation"]
    term, = measure["expression"]["terms"]
    require(item["type_id"] == "unclassified" and item["designation"] == refs
            and item["native_term_id"] == native_term_id(refs, evidence)
            and step["literal"] == " ".join(evidence[k] for k in refs)
            and step["clause"] == " ".join(words) and step["reason"].strip()
            and measure["subject_ref"] == key and measure["function"] == "amount"
            and term["op"] == "add" and not term.get("deleted")
            and any(item in (e.get("items") or []) and measure in (e.get("measurements") or [])
                    for e in record["entries"]), f"{key}: changed subject or posting")
    require(index[term["evidence"][0]]["spans"] == [dict(line=n, token_start=0, token_end=1)]
            and index[refs[0]]["spans"] == [dict(line=n, token_start=1, token_end=(
                1 + len(evidence[refs[0]].split())))]
            and all(a["line"] == n for ref in refs for a in index[ref]["spans"]),
            f"{key}: changed evidence spans")
    related = [q for q in record["qualifications"] if any(t["record_id"] == key for t in q["targets"])]
    support = step.get("support")
    if support:
        q = index[support]
        require(code == "oil" and related == [q] and q["support"] == "well_supported"
                and q["targets"] == [dict(record_id=key, field="/type_id")]
                and "alternatives" not in q and "Its oil is explicit" in index[q["reasoning_ref"]]["text"],
                f"{key}: changed prior oil assessment")
    else:
        require(not related and not any(k in index for k in ("q_code_" + key, "reason_code_" + key)),
                f"{key}: prior classification or duplicate assessment")
    if code == "oil":
        _oil(index, step, measure, term, words)
    elif code == "beer":
        _beer(index, step, measure, term, words, lines)
    else:
        require(code == "donkey", f"{key}: unexpected code")
        _donkey(record, index, step, measure, term, words, lines)


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    require(plan and len({s["item"] for s in plan}) == len(plan), "missing or repeated item decision")
    for step in plan:
        _check(record, index, evidence, lines, step)
    edits = []
    for step in plan:
        key, code = step["item"], step["code"]
        index[key]["type_id"] = code
        assessment = step.get("support")
        if not assessment:
            assessment, reason = "q_code_" + key, "reason_code_" + key
            record["reasoning"].append(dict(id=reason, evidence_refs=step["designation"],
                                            premise_refs=[], text=step["reason"]))
            record["qualifications"].append(dict(id=assessment, support="well_supported",
                targets=[dict(record_id=key, field="/type_id")],
                impact=["meaning", "evidence_dependence"], reasoning_ref=reason))
        edits.append(dict(id=key, prior="unclassified", result=code, assessment=assessment,
                          added=not bool(step.get("support")), line=step["line"], reason=step["reason"]))
    return edits
