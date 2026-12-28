"""Closing dates for reviewed auxiliary statements of the same legal or account record."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index
from .validator.common import NUMBERED


def decisions():
    return decisions_for("contract_dates", key="statement")


def binding(r, step):
    return digest(encode([r, {k: v for k, v in step.items() if k != "pin"}]))


def _check(r, x, lines, s):
    statement, date, premise = (x[s[k]] for k in ("statement", "date", "premise"))
    part = x[statement["part_id"]]
    action = statement.get("action")
    doc = r["document"]

    def positions(refs):
        return {p["line"] for k in refs for p in x[k]["spans"]}

    def contains(p, n):
        return any(a["start"] <= n < a["end"] for a in p["line_ranges"])

    body = {i for i, line in enumerate(lines, 1)
            if NUMBERED.match(line) and contains(part, i)
            and not any(p["kind"] == "seal" and contains(p, i) for p in doc["parts"])}
    marks = [k for k in date["evidence"] if positions([k]) <= body]
    close = positions(marks)
    require((part["kind"] in {"tablet", "envelope"} or (part["kind"] == "block" and part["parent_id"] is None)) and date in doc["dates"]
            and date["kind"] == "calendar" and close and max(close) == max(body)
            and statement in r["entries"] and not statement.get("measurements")
            and isinstance(statement.get("dates", []), list)
            and action and [action["type"], action["state"]] == s["action"]
            and all(p["role"] in {"entry_date", "due_date", "reference_date"} and p["ref"]
                    and p["ref"] != date["id"] for p in statement.get("dates") or []),
            "different subscription, statement or date links")
    event = positions(action["evidence"])
    require(event and event <= body and max(event) < min(close)
            and s["lines"] == [[i, line_tokens(lines[i - 1])] for i in sorted(event | close)]
            and s["marks"] == marks and s["reason"].strip(), "different wording or close")
    documented, links = {}, set()
    for e in r["entries"]:
        if e["part_id"] != part["id"]:
            continue
        dd = [p for p in e.get("dates") or [] if p["role"] == "document_date"]
        require(not dd or (len(dd) == 1 and dd[0]["ref"] == date["id"]),
                "competing documentary dates in this part")
        if dd:
            documented[e["id"]] = e
            links.add(dd[0]["id"])
        elif e.get("measurements") and e["kind"] != "calculation":
            raise ValueError("undated measured posting in the same part")
    hosts = s["hosts"]
    require(hosts and len(hosts) == len(set(hosts)) and set(hosts) <= documented.keys(),
            "absent or cross-part dated statement")
    for q in r["qualifications"]:
        for t in q["targets"]:
            k, field = t["record_id"], t["field"].split("/")[1]
            require(not (k == statement["id"] and field == "dates"), "claimed date collection")
            if q["support"] != "well_supported" or "alternatives" in q:
                require(not (k in links or (k in documented and field == "dates")
                             or (k == date["id"] and field == "kind")
                             or (k == s["bridge"] and field in {"subject_id", "scope_refs", "base_ref"})),
                        "contested subscription or bridge")
    note = x[premise["reasoning_ref"]]
    proof = positions(note["evidence_refs"])
    require(premise in r["qualifications"] and premise["support"] == "well_supported"
            and "alternatives" not in premise and event & proof, "missing local assessment")
    refs = [*statement["evidence"], *action["evidence"]]
    mode = s["mode"]
    if mode == "scope":
        rel = x[s["bridge"]]
        scope = rel.get("scope_refs") or []
        require(rel in r["relations"] and rel["type"] == "unclassified"
                and rel["subject_id"] == statement["id"] and event & positions(rel["evidence"])
                and [k for k in scope if k in documented] == hosts
                and all(k == statement["id"] or k in documented or
                        (x[k] in r["entries"] and x[k]["part_id"] == part["id"]
                         and not x[k].get("measurements")) for k in scope), "different subject or scope")
        refs.extend(rel["evidence"])
    else:
        require(len(hosts) == 1, "expected one documentary anchor")
        host = documented[hosts[0]]
        host_action = host["action"]
        if mode == "shared":
            require(s["bridge"] is None and set(action["evidence"]) <= set(host["evidence"]),
                    "predicate absent from dated entry")
        elif mode == "confirmation":
            require(s["bridge"] is None and action.get("native_label") == "gi-ne2-dam"
                    and action["state"] == "intended" and host_action["type"] == "receipt"
                    and host_action["state"] == "source_asserts_completed"
                    and max(positions(host_action["evidence"])) < min(event)
                    and event | close | positions(host_action["evidence"]) <= proof
                    and {t["record_id"] for t in premise["targets"]} == {statement["id"], host["id"]},
                    "confirmation outside the reviewed receipt")
        elif mode == "undertaking":
            common = s["bridge"]
            require(host_action["type"] == "obligation" and host_action["state"] == "owed"
                    and action["state"] == "referenced" and x[common] in r["mentions"]
                    and all(any(p["ref"] == common and p["role"] == "associated_person"
                                for p in v["participants"]) for v in (statement, host))
                    and event | positions(host_action["evidence"]) <= proof
                    and any(p["role"] == "due_date" for p in host["dates"]), "different undertaking")
            refs.extend(x[common]["evidence"])
        else:
            d = x[s["bridge"]]
            require(mode == "harvest" and d in doc["dates"] and d["kind"] == "relative"
                    and d["base_ref"] == statement["id"] and d["relation"] == "during"
                    and event == positions(d["evidence"]) and host_action["state"] == "owed"
                    and any(p["role"] == "due_date" and p["ref"] == d["id"]
                            for p in host["dates"]), "different due reference")
            refs.extend(d["evidence"])
    for key in hosts:
        refs.extend(documented[key]["evidence"])
    refs.extend(marks)
    return statement, list(dict.fromkeys(refs)), note["id"]


def repair(record, plan, original):
    x = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["statement"] for s in plan})
            and all(s["pin"] == binding(record, s) for s in plan), "changed or repeated decision")
    pending = [_check(record, x, lines, s) for s in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="subscription")
    edits = []
    for s, (host, refs, premise) in zip(plan, pending, strict=True):
        link = editor.link(s["date"], "document_date", list(s["marks"]))
        host.setdefault("dates", []).append(link)
        targets = [dict(record_id=link["id"], field=f) for f in ("/ref", "/role")]
        qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                             s["reason"], refs, premise_refs=[premise])
        edits.append(dict(id=link["id"], assessment=qid, statement=host["id"], date=s["date"]))
    return edits
