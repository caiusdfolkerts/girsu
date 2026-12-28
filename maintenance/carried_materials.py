"""Expose the local evidence for the material of specific rates and amounts.

A shared account label need not be repeated on the row. At the one change of
household, keep the marked material as an inferred attribute instead.
"""
from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("carried_materials", key="panel")


# Registration includes only the reviewed panels. The last tuple in each row
# fixes the count of distinct local subjects, including held quantities.
_PANELS = {
    "P109880": ("ev1", "siki", "unclassified", 6, {"wool": 55}),
    "P135735": ("ev12", "siki-bi", "unclassified", 331, {"grants": 221}),
    "P453060": ("ev5", "siki#-bi", "unclassified", 416, {"ninmar": 98, "amar": 1}),
    "P200606": ("ev2", "dabin", "flour", 5, {"flour": 19}),
    "P206022": ("ev3", "i3-gesz", "oil", 7, {"oil": 15}),
    "P207488": ("ev5", "i3-nun", "oil", 5, {"fat": 1}),
}

_GROUNDS = {
    "wool": (["ev3", "ev253", "ev4"],
        "L6 names siki beside ma-na. The following personal amounts occupy the same weight position. "
        "The five class rates at L116–120 lead to the gu2 and ma-na recap at L121. These are wool "
        "amounts and rates under the opening designation. The intervening losses do not supply roster "
        "members or prove that every amount enters the recap."),
    "grants": (["ev6", "ev24", "ev14", "ev15", "ev16", "ev1264", "ev1269",
                "ev1275", "ev11", "ev17", "ev1293"],
        "The weight follows the barley capacity in these paired allowances. The ma-na entries at "
        "L323–325, separate barley and wool recaps at L330–331 and closing sze-ba siki-ba at L335 "
        "identify the weight as wool. The material word siki-bi comes from L331. It does not occur "
        "in each personal entry. This comparison supplies neither missing coefficients nor a weight "
        "for the disputed half at L327."),
    "ninmar": (["ev11", "ev24", "ev766", "ev767", "ev768", "ev770", "ev769", "ev1072", "ev1080"],
        "The weight after the barley allowance is read as wool in the Ninmar roster. The paired "
        "child rates at L408–412 precede separate recaps for barley, wool and garments at L414–418. "
        "The damaged siki#-bi at L416 names the material for this series. It is a shared label, "
        "not a repeated word or evidence of receipt in every row. The broken roster does not "
        "establish complete membership of the recap."),
    "amar": (["ev1", "ev766", "ev769", "ev1080", "ev530", "ev608", "ev612", "ev773"],
        "At L513 the two ban2 and damaged two repeat the order of the capacity and wool figures "
        "at L9 and L408 and the restored pair at L511. The Ninmar household closes at L443. "
        "The later roster belongs to the house of Amar-Suen at L679. The earlier siki#-bi at "
        "L416 supports the inferred wool material by comparison only. Its recap does not include "
        "this posting. The gap after the two leaves the full amount open."),
    "flour": (["ev4", "ev25", "ev34", "ev40", "ev61", "ev62"],
        "The first named row at L5 gives dabin. The same quantity position precedes the names "
        "in the following groups. The capacity recap and ma2 zi3-da clause at L29 support a "
        "flour list. The designation belongs to the opening row. No individual unit, missing "
        "number or exact contribution to the recap follows from this material reading."),
    "oil": (["ev5", "ev91", "ev7", "ev35"],
        "L7 names i3-gesz. The damaged sza3-bi-ta at L9 introduces the allocations measured in "
        "sila3 through L30. Their oil designation depends on the opening supply and the recurring "
        "allocation formula across the broken rows. The opening two sila do not establish the "
        "total or sole source of these amounts. The posting after the blank at L31 is separate."),
    "fat": (["ev6", "ev29", "ev30", "ev13", "ev18", "ev14"],
        "The opening barig and sila3 quantity names i3-nun at L5. At L8 barig recurs with a "
        "supplied sila3 in the damaged rate. The balance at L20 names i3. This supports the oil "
        "classification and the opening dairy-fat context across the losses at L6–7. The native "
        "designation is borrowed from L5. L8 supplies no separate product name or complete rate. "
        "The next gin2 rate at L10 remains without an identified material."),
}


def _points(ix, m):
    return {(sp["line"], pos) for term in m["expression"]["terms"] if not term.get("deleted")
            for ref in term["evidence"] for sp in ix[ref]["spans"] if "character_start" not in sp
            for pos in range(sp["token_start"], sp["token_end"])}


def _paired(ix, e, m, n):
    grain = [z for z in e["measurements"] if ix.get(z["subject_ref"], {}).get("type_id") == "barley"]
    require(len(grain) == 1 and grain[0].get("expression"), f"{n}: missing barley counterpart")
    slots = _points(ix, grain[0])
    require(slots and {a for a, _ in slots} == {n} and max(slots) < min(_points(ix, m)),
            f"{n}: changed order of paired quantities")


def _row(ix, e, m, n, sid, lines):
    mid = m["id"]
    v = m["adopted"]
    terms = m["expression"]["terms"]

    def assessed(key, owner, field):
        q = ix[key]
        return (q["support"] == "well_supported" and "alternatives" not in q
                and dict(record_id=owner, field=field) in q["targets"])

    if sid == "P207488":
        require(n == 8 and mid == "measure2" and m["function"] == "rate" and v is None
                and ix["q2"]["support"] == "unresolved" and "alternatives" not in ix["q2"]
                and dict(record_id=mid, field="/adopted") in ix["q2"]["targets"]
                and "dairy-fat context" in ix[ix["q2"]["reasoning_ref"]]["text"]
                and line_tokens(lines[7]) == "1(barig) 2(disz) [... sila3 ...]-ta#-am3".split()
                and all("..." in lines[k - 1] for k in (6, 7))
                and line_tokens(lines[19])[-1] == "i3" and ix["item3"]["type_id"] is None,
                "changed oil context or rate hold")
        return "fat"
    if sid == "P200606":
        if n == 29:
            return None
        require(5 < n < 29 and v is None and m["function"] == "amount"
                and dict(record_id=mid, field="/adopted") in ix["q1"]["targets"]
                and "dabin flour" in ix[ix["q1"]["reasoning_ref"]]["text"]
                and "ma2 zi3-da" in lines[28], "changed flour roster")
        return "flour"
    if sid == "P206022":
        if not v:
            return None
        require(10 <= n <= 30 and m["function"] == "amount" and set(v["components"]) == {"sila3"}
                and assessed("q_portion1", mid, "/adopted")
                and line_tokens(lines[8]) == ["sza3-bi#-ta#"], "changed oil allocation")
        return "oil"
    if sid == "P135735" and mid == "measure658":
        require(n == 327 and v is None and ix["q185"]["support"] == "ambiguous"
                and "alternatives" in ix["q185"], "changed open half-mina candidate")
        return None
    if sid == "P453060" and n > 416:
        require(mid == "measure260" and n == 513 and v is None and len(terms) == 2
                and terms[0]["number"] == "2" and terms[1]["number"] is None
                and assessed("q91", terms[0]["id"], "/unit")
                and ix["q41"]["support"] == "unresolved"
                and dict(record_id=mid, field="/adopted") in ix["q41"]["targets"]
                and assessed("qlex_amar_wool", "item258", "/attributes/material/value")
                and ix["item258"]["attributes"]["material"] == dict(value="atf:siki%23-bi", evidence=["ev5"])
                and line_tokens(lines[512])[:3] == ["2(ban2)", "2(disz)#", "[...]"]
                and "nin-mar" in lines[442] and "amar-" in lines[678], "changed household comparison")
        _paired(ix, e, m, n)
        return "amar"
    amount = (v or {}).get("numerator", v)
    require(amount and amount["dimension"] == "mass"
            and expression_components(m["expression"]) == amount["components"],
            f"{mid}: changed wool amount")
    if sid == "P109880":
        require(6 < n <= 121 and set(amount["components"]) == ({"gu2", "ma-na"} if n == 121 else {"ma-na"})
                and "ma-na" in lines[5] and "ma-na" in lines[120], "changed wool schedule")
        return "wool"
    require(set(amount["components"]) == {"ma-na"}, "expected one mass denomination")
    _paired(ix, e, m, n)
    if sid == "P135735":
        require(6 <= n <= 328 and assessed("q191", mid, "/adopted")
                and "sze-ba siki-ba" in lines[334], "changed paired grants")
        return "grants"
    require(sid == "P453060" and n < 416 and all(
        assessed("q314" if m["function"] == "rate" else "q91", t["id"], "/unit") for t in terms),
        "changed Ninmar wool reading")
    return "ninmar"


def _plan(record, original):
    doc = record["document"]
    sid = doc["source_id"]
    require(sid in _PANELS, "unreviewed account")
    ix = local_index(record)
    text, lines = _witness(doc, original)
    ref, label, material, origin, counts = _PANELS[sid]
    require(text[ref] == label and {a["line"] for a in ix[ref]["spans"]} == {origin},
            "changed material anchor")
    occupied = {(t["record_id"], t["field"]) for q in record["qualifications"] for t in q["targets"]}
    rows = {key: [] for key in counts}
    seen = set()
    for e in record["entries"]:
        for m in e.get("measurements") or ():
            item = ix.get(m["subject_ref"], {})
            if item.get("designation") != [ref]:
                continue
            require(m.get("expression") and "derivation" not in m, "expected written operand")
            points = _points(ix, m)
            require(points and len({n for n, _ in points}) == 1, "expected a single posting")
            n = min(points)[0]
            if n == origin:
                continue
            panel = _row(ix, e, m, n, sid, lines)
            if panel is None:
                continue
            key, mid = item["id"], m["id"]
            require(item in e["items"] and key not in seen and item["type_id"] == material
                    and item["native_term_id"] == native_term_id([ref], text)
                    and (key, "/type_id") not in occupied and (mid, "/subject_ref") not in occupied
                    and (panel != "amar" or "attributes" not in item),
                    f"{key}: changed or already qualified subject")
            seen.add(key)
            rows[panel].append([e["id"], mid, key, n, m["function"]])
    pin = digest(encode(record))
    plan = []
    for panel, members in rows.items():
        refs, reason = _GROUNDS[panel]
        local = [k for entry, *_ in members for k in ix[entry]["evidence"]]
        refs = list(dict.fromkeys([ref, *refs, *local]))
        cited = {sp["line"] for k in refs for sp in ix[k]["spans"]}
        require(len(members) == counts[panel] and all(n in cited for _, _, _, n, _ in members)
                and all(prefix + panel not in ix for prefix in ("q_carried_", "reason_carried_")),
                f"{panel}: wrong account extent or prior claim")
        plan.append(dict(panel=panel, anchor=ref, origin=origin, rows=members, refs=refs,
                         reason=reason, pin=pin))
    return plan


def repair(record, plan, original):
    require(plan == _plan(record, original), "changed material decision")
    ix = local_index(record)
    changes = []
    for step in plan:
        panel = step["panel"]
        qid, rid = "q_carried_" + panel, "reason_carried_" + panel
        targets = []
        for _, mid, key, _, _ in step["rows"]:
            targets.extend([dict(record_id=key, field="/type_id"), dict(record_id=mid, field="/subject_ref")])
            if panel == "amar":
                item = ix[key]
                attr = dict(value=item["native_term_id"], evidence=item["designation"])
                item.update(attributes=dict(material=attr), designation=None, native_term_id=None)
                targets.append(dict(record_id=key, field="/attributes/material/value"))
        record["qualifications"].append(dict(id=qid, targets=targets, reasoning_ref=rid,
            support="well_supported", impact=["meaning", "evidence_dependence", "permitted_use"]))
        record["reasoning"].append(dict(id=rid, text=step["reason"], evidence_refs=step["refs"], premise_refs=[]))
        changes.append(dict(id=qid, panel=panel, reason=rid, subjects=len(step["rows"])))
    return changes
