"""Bind reviewed a2-bi statements to their local quantitative bases."""
from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("work_counterparts", key="work", group="rows")


def binding(record, rows):
    return digest(encode([record, rows]))


def _check(record, index, literals, lines, step):
    work, basis, source = step["work"], step["basis"], step["line"]
    hosts = [index[k] for k in basis + [work]]
    target = hosts[-1]
    require(basis and len(set(basis + [work])) == len(hosts) and all(
            e in record["entries"] and e["part_id"] == target["part_id"] for e in hosts),
            "changed work panel")
    words = line_tokens(lines[source - 1])
    ref = step["anchor"]
    require(source > 1 and words[0] == "a2-bi" and ref in target["evidence"]
            and literals[ref] == " ".join(words)
            and index[ref]["spans"] == [dict(line=source, token_start=0, token_end=len(words))],
            "changed a2-bi statement")
    rid = step["relation"]
    labels = [r for r in record["relations"] if r.get("subject_id") == work
              and "a2-bi" in (r.get("native_label") or "").split()]
    if rid in index:
        z = index[rid]
        require(labels == [z] and z["type"] == "unclassified"
                and z.get("scope_refs") in (None, [work]) and "object_id" not in z
                and z["native_label"] in ("a2-bi", literals[ref])
                and [literals[k] for k in z["evidence"]] == [z["native_label"]]
                and all(s["line"] == source for k in z["evidence"] for s in index[k]["spans"]),
                "changed existing work caption")
    else:
        require(not labels and rid == "work_for_" + work, "duplicate work caption")
    require(step["claims"] and step["reason"].strip() and all(
            index[k] in record["qualifications"] and index[k]["support"] == "well_supported"
            and "alternatives" not in index[k] for k in step["claims"]),
            "changed work assessment")
    require(not any(t["record_id"] == rid and t["field"] == "/scope_refs"
                    for q in record["qualifications"] for t in q["targets"]),
            "prior assessment of work scope")
    ids = step["amounts"]
    require(len(ids) == len(hosts) and len(ids) == len(set(ids)), "missing work operands")
    earlier = []
    for m, e in zip(map(index.get, ids), hosts, strict=True):
        require(m and m in e["measurements"] and m["adopted"] and m["expression"]
                and "derivation" not in m and expression_components(m["expression"]) == m["adopted"]["components"],
                "changed written work operand")
        ns = {s["line"] for term in m["expression"]["terms"]
              for k in term["evidence"] for s in index[k]["spans"]}
        if e is target:
            require(ns == {source} and (m["function"] == "relative_work"
                    or m["function"] == "amount" and set(m["adopted"]["components"]) == {"worker-day"}),
                    "changed labour equivalent")
        else:
            require(m["function"] == "amount" and len(ns) == 1 and max(ns) < source,
                    "changed workforce, stock or extent")
            earlier.append(next(iter(ns)))
    require(earlier == sorted(set(earlier)) and all(
            k in literals for k in step["evidence"]) and all(
            n in {s["line"] for k in step["evidence"] for s in index[k]["spans"]}
            for n in earlier + [source]), "missing work evidence")
    for q in record["qualifications"]:
        if q["support"] == "well_supported":
            continue
        for t in q["targets"]:
            if t["record_id"] in ids:
                require(t["field"] == "/adopted/dimension" and t["record_id"] in ids[:-1]
                        and "sar" in index[t["record_id"]]["adopted"]["components"],
                        "disputed work or basis amount")


def repair(record, plan, original):
    rows = plan["rows"]
    require(rows and plan["pin"] == binding(record, rows)
            and all(len({s[k] for s in rows}) == len(rows) for k in ("work", "relation", "line")),
            "changed work plan or predecessor")
    literals, lines = _witness(record["document"], original)
    index = local_index(record)
    for step in rows:
        _check(record, index, literals, lines, step)
    editor = RecordBuilder._for_edit(record, original, namespace="work_scope")
    edits = []
    for step in rows:
        rid, host, ref = step["relation"], step["work"], step["anchor"]
        if rid in index:
            index[rid]["scope_refs"] = step["basis"]
        else:
            label = literals[ref]
            record["relations"].append(dict(id=rid, type="unclassified", subject_id=host,
                native_label=label, value=dict(code="unclassified", native_term=label),
                scope_refs=step["basis"], evidence=[ref]))
        qid = editor.qualify([dict(record_id=rid, field="/scope_refs")], "well_supported",
                ["meaning", "evidence_dependence", "permitted_use"], step["reason"], step["evidence"],
                premise_refs=step["amounts"] + step["claims"])
        edits.append(dict(id=rid, work=host, basis=step["basis"], assessment=qid))
    return edits
