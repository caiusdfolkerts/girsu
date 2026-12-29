"""Connect written grain counterparts to their immediate recap classes."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("recap_counterparts", key="host", group="rows")


def binding(r, rows):
    ix = local_index(r)
    basis = []
    for p in rows:
        recaps = [ix[k] for k in p["scope"]]
        for e in [ix[p["host"]], *recaps]:
            basis.append([e["id"], e["part_id"], e["kind"], e["evidence"],
                          e.get("measurements"), e.get("membership")])
        if p["relation"]:
            basis.append(ix[p["relation"]])
        if p["claim"]:
            q = ix[p["claim"]]
            basis.extend([q, ix[q["reasoning_ref"]]])
    d = r["document"]
    return digest(encode([d["source_id"], d["source_version"], rows, basis]))


def _on_line(ix, entry, n):
    return any(s["line"] == n for k in entry["evidence"] for s in ix[k]["spans"])


def _check(r, p, ix, lines):
    k, n, scope = p["host"], p["line"], p["scope"]
    base, host = p["positions"], ix[k]
    require(scope and len(scope) == len(set(scope)) == len(base) and k not in scope
            and base == sorted(base) and 0 < min(base) <= max(base) < n <= len(lines)
            and p["reason"].strip() and all(0 < i <= len(lines) for i in p["context"]),
            "invalid counterpart positions")
    require(all(i in base or lines[i - 1].startswith("@column ")
                or (i in p["context"] and lines[i - 1].startswith("# sic "))
                for i in range(base[0], n)), "intervening account line")
    label = line_tokens(lines[n - 1])[0]
    require(label == p["caption"] and label in {"sze-bi", "sze#-bi", "[sze-bi]", "[sze-bi"}
            and host in r["entries"] and host["kind"] != "calculation"
            and not host.get("membership") and _on_line(ix, host, n)
            and len(host["measurements"]) == 1, "different grain caption")
    amount, = host["measurements"]
    require(amount["function"] == "amount" and "derivation" not in amount
            and (amount["adopted"] is None or amount["adopted"]["dimension"] == "capacity"),
            "different grain amount")
    for ref, pos in zip(scope, base, strict=True):
        e = ix[ref]
        tokens = line_tokens(lines[pos - 1])
        require(e in r["entries"] and e["part_id"] == host["part_id"]
                and e["kind"] in {"total", "subtotal"} and _on_line(ix, e, pos)
                and tokens[0].strip("[]").replace("#", "") in {"szunigin", "szu-nigin2"}
                and e["measurements"] and e["measurements"][0]["function"] == "amount"
                and not any("derivation" in m for m in e["measurements"]),
                "different recap class")
        require(p["axis"] in {"area", "count"}
                and ("GAN2" in " ".join(tokens)) == (p["axis"] == "area")
                and (e["measurements"][0]["adopted"] or {}).get("dimension") in (None, p["axis"]),
                "different recap dimension")
    paired = []
    keys = set(scope)
    for z in r["relations"]:
        a = z.get("subject_id")
        refs = set(z.get("scope_refs") or []) | {z.get("object_id")}
        require(not (a == k and refs & keys or a in keys and k in refs), "existing recap link")
        if a == k and z.get("native_label", "").split()[:1] in ([label], ["sze-bi"]):
            paired.append(z["id"])
    rid, qid = p["relation"], p["claim"]
    require(paired == ([rid] if rid else []), "changed grain relation")
    if rid:
        z = ix[rid]
        require(z["type"] == "unclassified" and z["scope_refs"] and _on_line(ix, z, n)
                and z["value"]["code"] == "unclassified", "different earlier scope")
        prior = [q for q in r["qualifications"] if any(t["record_id"] == rid for t in q["targets"])]
        require([q["id"] for q in prior] == ([qid] if qid else []), "different scope assessment")
    if qid:
        q = ix[qid]
        require(rid and q["targets"] == [dict(record_id=rid, field="/scope_refs")]
                and q["support"] == "well_supported" and "alternatives" not in q
                and "permitted_use" in q["impact"]
                and sum(z["reasoning_ref"] == q["reasoning_ref"] for z in r["qualifications"]) == 1,
                "disputed or shared assessment")


def repair(record, plan, original):
    rows = plan["rows"]
    require(rows and plan["pin"] == binding(record, rows)
            and len({p["host"] for p in rows}) == len(rows)
            and len({p["line"] for p in rows}) == len(rows), "changed counterpart plan")
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    for p in rows:
        _check(record, p, ix, lines)
    editor = RecordBuilder._for_edit(record, original, namespace="recap_grain")
    changes = []
    for p in rows:
        rid, qid = p["relation"], p["claim"]
        refs = [editor.anchor(n, 0, len(line_tokens(lines[n - 1])))
                for n in sorted({p["line"], *p["positions"], *p["context"]})]
        if rid:
            z = ix[rid]
            z["scope_refs"].extend(p["scope"])
            refs = list(dict.fromkeys(z["evidence"] + refs))
        else:
            label = p["caption"]
            anchor = editor.anchor(p["line"], 0, 1)
            rid = editor.add("relations", dict(type="unclassified", subject_id=p["host"],
                scope_refs=p["scope"].copy(), native_label=label, evidence=[anchor],
                value=dict(code="unclassified", native_term=label)), "rel")
            refs = list(dict.fromkeys([anchor, *refs]))
        if qid:
            reason = ix[ix[qid]["reasoning_ref"]]
            reason["text"] += " " + p["reason"]
            reason["evidence_refs"] = list(dict.fromkeys(reason["evidence_refs"] + refs))
        else:
            qid = editor.qualify([dict(record_id=rid, field="/scope_refs")], "well_supported",
                ["meaning", "evidence_dependence", "permitted_use"], p["reason"], refs)
        changes.append(dict(id=rid, assessment=qid, host=p["host"], recaps=p["scope"].copy()))
    return changes
