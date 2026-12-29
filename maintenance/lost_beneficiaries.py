"""Locate a recorded party loss on the allowance link, preserving the posting."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("lost_beneficiaries", key=1, group="rows")


def binding(record, plan):
    return digest(encode([record, {k: v for k, v in plan.items() if k != "pin"}]))


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    x = local_index(record)
    rows, peers = plan["rows"], plan["peers"]
    require(plan["pin"] == binding(record, plan) and plan["basis"].strip()
            and rows and len(peers) >= 2 and plan["mode"] in ("allowance", "ration")
            and all(len(set(column)) == len(rows) for column in zip(*rows, strict=True))
            and len({key for _, key in peers}) == len(peers), "changed allowance review")
    ration = plan["mode"] == "ration"
    expected = ["3(barig)", "4(ban2)", "sza3-gal", "[...]"] if ration else ["1(barig)", "[...]"]
    part = x[rows[0][1]]["part_id"]
    context = {}

    def posting(line, key):
        e = x[key]
        ref, = e["evidence"]
        words = line_tokens(lines[line - 1])
        require(e in record["entries"] and e["part_id"] == part and e["kind"] == "detail"
                and x[ref]["spans"] == [dict(line=line, token_start=0, token_end=len(words))]
                and line not in context and len(e.get("measurements", [])) == 1
                and len(e.get("items", [])) == 1 and e["items"][0]["type_id"] == "barley",
                f"{key}: changed posting or anchor")
        m, = e["measurements"]
        require(m["function"] == "amount" and m["subject_ref"] == e["items"][0]["id"]
                and m["adopted"] and m["adopted"]["dimension"] == "capacity",
                f"{key}: no adopted barley quantity")
        context[line] = ref
        return e, words

    neighbor = {}
    for line, key in peers:
        e, words = posting(line, key)
        beneficiaries = [p for p in e.get("participants", []) if p["role"] == "beneficiary"]
        require(len(beneficiaries) == 1 and beneficiaries[0]["ref"]
                and (("sza3-gal" in words) if ration else words[:1] == ["1(barig)"]),
                f"{key}: lost parallel")
        p, = beneficiaries
        m = x[p["ref"]]
        suffix = words[words.index("sza3-gal") + 1:] if ration else words[1:]
        neighbor[line] = [(z["role"], z["ref"]) for z in e["participants"] if z != p]
        require(m in record["mentions"] and m["kind"] == ("collective" if ration else "person")
                and m["part_id"] == part and m["literal"] == " ".join(suffix)
                and len(m["evidence"]) == 1
                and x[m["evidence"][0]]["spans"] == [dict(line=line, token_start=len(words) - len(suffix),
                                                         token_end=len(words))]
                and p["evidence"] == e["evidence"]
                and not any(t["record_id"] == p["id"] for q in record["qualifications"]
                            if q["support"] != "well_supported" for t in q["targets"]),
                f"{key}: changed beneficiary comparison")

    for line, key, claim in rows:
        e, words = posting(line, key)
        if ration:
            require(neighbor.get(line + 1) == [(p["role"], p["ref"]) for p in e.get("participants", [])],
                    f"{key}: changed farmer or supervisor panel")
        else:
            require(min(neighbor) < line < max(neighbor), f"{key}: outside the allowance series")
        q = x[claim]
        note = x[q["reasoning_ref"]]
        require(words == expected and e["measurements"][0]["adopted"]["components"]
                == ({"barig": "3", "ban2": "4"} if ration else {"barig": "1"})
                and [p["role"] for p in e.get("participants", [])]
                == (["associated_person", "supervisor"] if ration else [])
                and not any(t["record_id"] == key and t["field"] in ("/participants", "/kind")
                            for other in record["qualifications"] if other != q for t in other["targets"]),
                f"{key}: changed allowance or participant scope")
        require(q in record["qualifications"] and note in record["reasoning"]
                and q == dict(id=claim, targets=[dict(record_id=key, field="/kind")],
                              support="unresolved", reasoning_ref=note["id"],
                              impact=["meaning", "permitted_use"])
                and note["evidence_refs"] == e["evidence"] and not note["premise_refs"]
                and ("provisioned group after sza3-gal is lost" if ration else "lost party name") in note["text"]
                and sum(z["reasoning_ref"] == note["id"] for z in record["qualifications"]) == 1,
                f"{key}: changed assessment or basis")

    for line, literal in plan["context"]:
        require(line not in context and literal and " ".join(line_tokens(lines[line - 1])) == literal,
                "changed contextual clause")
        context[line] = None

    editor = RecordBuilder._for_edit(record, original, namespace="allowance")
    edits = []
    for line, key, claim in rows:
        link = editor.new_id("link")
        loss = editor.anchor(line, len(expected) - 1, len(expected))
        e, q = x[key], x[claim]
        e.setdefault("participants", []).append(dict(id=link, role="beneficiary", ref=None,
                                                      evidence=[context[line]]))
        q.update(targets=[dict(record_id=link, field="/ref")], null_reason="unreadable",
                 reading_marks=[dict(condition="unreadable", evidence_ref=loss)])
        x[q["reasoning_ref"]]["evidence_refs"].append(loss)
        edits.append(dict(entry=key, claim=claim, link=link, loss=loss))

    refs = [ref or editor.anchor(line, 0, len(line_tokens(lines[line - 1])))
            for line, ref in sorted(context.items())]
    role = editor.qualify([dict(record_id=z["link"], field="/role") for z in edits],
                          "well_supported", ["meaning", "evidence_dependence"], plan["basis"], refs)
    return [dict(z, role_claim=role) for z in edits]
