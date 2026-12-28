"""Reviewed future predicates on their own entries or beside a distinct posting."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("future_actions", key="line")


# The lexeme alone does not choose the reading. These checks constrain
# reviewed clauses whose complete local assertions are bound below.
READINGS = {
    "document": ("tum3-dam", "document_requirement", "intended"),
    "acknowledgment": ("tum3-dam", "document_requirement", "owed"),
    "bringing": ("tum3-dam", "obligation", "owed"),
    "repayment": ("su-su-dam", "return", "owed"),
    "term": ("su-su-dam", "obligation", "owed"),
    "charge": ("ga2-ga2-dam", "assessment", "intended"),
    "interest": ("ga2-ga2-dam", "obligation", "intended"),
    "inquiry": ("tar-re-dam", "assessment", "intended"),
    "assignment": ("du-dam", "other", "intended"),
}


def binding(doc, ix, step):
    q = ix[step["claim"]]
    note = ix[q["reasoning_ref"]]
    host = ix[step["entry"]]
    rel = ix.get(step.get("relation"))
    refs = set(step["evidence"] + note["evidence_refs"] + host["evidence"])
    if rel:
        refs.update(rel["evidence"])
    return digest(encode([doc["source_id"], doc["source_version"],
                          {k: v for k, v in step.items() if k != "pin"}, host, rel, q, note,
                          [ix[k] for k in sorted(refs)]]))


def _prepare(record, ix, literal, lines, step):
    n, key, family = step["line"], step["entry"], step["family"]
    e, q = ix[key], ix[step["claim"]]
    a, rel = e.get("action"), ix.get(step.get("relation"))
    token, typ, state = READINGS[family]
    refs = step["evidence"]
    words = line_tokens(lines[n - 1])
    require(n > 0 and words and " ".join(words) == step["words"] and step["reason"].strip()
            and e in record["entries"] and q in record["qualifications"]
            and q["support"] == "well_supported" and "alternatives" not in q
            and binding(record["document"], ix, step) == step["pin"],
            f"{n}: changed posting or reading")

    def covers(ids):
        return any(z["line"] == n and z["token_start"] < len(words) == z["token_end"]
                   and "character_start" not in z for ref in ids for z in ix[ref]["spans"])

    end = words[-1]
    require(end.translate(str.maketrans("", "", "#[]<>")) == token and covers(refs)
            and literal[refs[-1]].split()[-1] == end, f"{n}: changed predicate")
    prior = ix[q["reasoning_ref"]]["evidence_refs"]
    require(covers(prior) or (family == "repayment" and a and a.get("native_label") == token
            and any(literal[k] == "ur-mes nam-erim2" for k in prior)
            and "prospective su-su-dam" in ix[q["reasoning_ref"]]["text"]),
            f"{n}: no local assessment")
    if rel:
        require(rel in record["relations"] and rel["type"] == "unclassified"
                and (rel["subject_id"] == key or key in rel.get("scope_refs", []))
                and covers(rel["evidence"]), f"{n}: detached clause")
    else:
        require(a and covers(a["evidence"]), f"{n}: no native predicate")
    if family in {"document", "acknowledgment"}:
        require(any(literal[k].split()[0] in {"kiszib3", "kiszib3-bi"} for k in refs)
                and not e.get("measurements"), f"{n}: not a document clause")
    if family == "acknowledgment":
        require(a and a["type"] == "obligation" and a["state"] == "owed"
                and refs == e["evidence"] and literal[refs[0]] == "kiszib3-bi"
                and any(i.get("native_term_id") == "atf:kiszib3-bi" for i in e.get("items") or ()),
                f"{n}: changed documentary acknowledgment")
    if family == "bringing":
        require(e.get("measurements") and len(words) <= 2
                and any(p["ref"] and ix[p["ref"]].get("kind") == "person"
                        and any(k in refs for k in p["evidence"]) for p in e.get("participants") or ()),
                f"{n}: changed bringing party")
    if family == "repayment":
        require(a and ((step["separate"] and (
            (a["type"] == "receipt" and literal[a["evidence"][0]] == "szu ba-ti")
            or (e["kind"] == "balance" and literal[refs[0]] == "sza3-bi-ta")))
            or (not step["separate"] and a.get("native_label") == token and e.get("measurements"))),
            f"{n}: detached return predicate")
    if family == "charge":
        require({"ugu2", "ugu2-a", "ugu2#", "[ugu2]"} & set(words), f"{n}: missing charge")
    if family == "inquiry":
        require(words == ["en3-bi", token], f"{n}: changed inquiry")
    if family == "interest":
        require(any("masz2" in literal[k] or "ur5" in literal[k] for k in prior),
                f"{n}: missing interest context")
    if family == "term":
        require([m["function"] for m in e["measurements"]] == ["duration"],
                f"{n}: changed repayment term")
    if family == "assignment":
        require(a and a.get("native_label") == token, f"{n}: changed assignment")
    stage = step["separate"]
    require(not any((stage or other is not e) and other.get("action")
                and covers(other["action"]["evidence"]) for other in record["entries"]),
            f"{n}: predicate already indexed")
    if stage:
        require(rel and (not a or (a["type"], a["state"]) in {
                ("receipt", "source_asserts_completed"), ("reference", "stated"), ("other", "stated")}),
                f"{n}: competing stage")
    elif a:
        require((a["type"], a["state"]) in {("reference", "referenced"), ("reference", "stated"),
                    ("other", "stated"), ("other", "intended")}
                | ({("obligation", "owed")} if family == "acknowledgment" else set())
                and (covers(a["evidence"]) or rel and set(a["evidence"]) <= set(rel["evidence"])),
                f"{n}: changed native action")
    else:
        require(rel and rel["subject_id"] == key and "action" not in e, f"{n}: detached posting")
    protected = {rel["id"]} if rel else set()
    if not stage and a:
        protected.add(a["id"])
    for claim in record["qualifications"]:
        for target in claim["targets"]:
            if (target["record_id"] in protected or
                    (not stage and target == dict(record_id=key, field="/action"))):
                require(claim["support"] == "well_supported" and "alternatives" not in claim
                        and target["field"] != "/native_label", f"{n}: competing assessment")
        for opt in claim.get("alternatives", {}).get("options", []):
            require(all(t["target"]["record_id"] not in protected and
                        t["target"] != dict(record_id=key, field="/action") for t in opt["assignments"]),
                    f"{n}: competing action branch")
    uid = "future_" + key
    prior_action = None if stage else a
    aid = prior_action["id"] if prior_action else "act_" + uid
    require(not {uid, "act_" + uid, "date_" + uid} & ix.keys(), f"{n}: reserved identifiers")
    existing = (prior_action or {}).get("evidence", [])
    evidence = refs if set(existing) <= set(refs) else list(dict.fromkeys([*existing, *refs]))
    result = dict(id=aid, type=typ, state=state, evidence=evidence)
    if typ == "other":
        result["native_label"] = a["native_label"]
    added = None
    if stage:
        added = dict(id=uid, kind="group", part_id=e["part_id"], action=result, evidence=refs)
        if step.get("calendar"):
            date = ix[step["calendar"]]
            require(date in e["dates"] and date["role"] == "document_date" and date["ref"]
                    and ix[date["ref"]]["kind"] == "calendar"
                    and not any(t["record_id"] == date["id"] for q0 in record["qualifications"]
                                for t in q0["targets"]), f"{n}: changed closing date")
            added["dates"] = [dict(date, id="date_" + uid)]
    return e, added, result, rel, list(dict.fromkeys([*evidence, *prior, *(a or {}).get("evidence", [])]))


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["entry"] for s in plan}) == len({s["line"] for s in plan}),
            "empty or overlapping future predicates")
    pending = [_prepare(record, ix, text, lines, s) for s in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="future")
    changes = []
    for step, (e, added, result, rel, refs) in zip(plan, pending):
        prior = e.get("action")
        targets = []
        change = dict(id=e["id"], result=result)
        if added:
            record["entries"].append(added)
            before = rel.get("scope_refs")
            rel["scope_refs"] = [*(before or [e["id"]]), added["id"]]
            targets.append(dict(record_id=rel["id"], field="/scope_refs"))
            change.update(added=added["id"], relation=rel["id"], scope=before)
        else:
            e["action"] = result
            change["prior"] = prior
        targets.extend(dict(record_id=result["id"], field="/" + field)
                       for field in ("type", "state") if added or not prior or result[field] != prior[field])
        change["assessment"] = editor.qualify(targets, "well_supported",
            ["meaning", "evidence_dependence", "permitted_use"], step["reason"], refs,
            premise_refs=[step["claim"]])
        changes.append(change)
    return changes
