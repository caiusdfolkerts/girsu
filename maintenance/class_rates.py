"""Express the assessed norms on their own explicit personnel classes."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("class_rates", key="count")


def binding(doc, ix, step):
    rel = ix[step["caption"]]
    claims = [ix[key] for key in step["premises"]]
    refs = [*step["evidence"], *rel["evidence"]]
    return digest(encode([doc["source_id"], doc["source_version"],
                          {k: v for k, v in step.items() if k != "pin"},
                          rel, ix[rel["subject_id"]], claims,
                          [ix[q["reasoning_ref"]] for q in claims], [ix[k] for k in refs]]))


def _prepare(record, ix, literal, lines, step):
    rel = ix[step["caption"]]
    entry = ix[rel["subject_id"]]
    count = ix[step["count"]]
    pop = ix[count["subject_ref"]]
    rates = [ix[k] for k in step["rates"]]
    n = step["line"]
    words = line_tokens(lines[n - 1])
    head, = rel["evidence"]
    name, = pop["designation"]
    claims = [ix[k] for k in step["premises"]]
    require(n >= 1 and rates and step["reason"].strip() and step["evidence"]
            and binding(record["document"], ix, step) == step["pin"]
            and entry in record["entries"] and entry["kind"] == "total"
            and not entry.get("membership") and entry["evidence"] == [head]
            and rel in record["relations"] and rel["type"] == "unclassified"
            and rel["native_label"] == literal[head] == " ".join(words)
            and ix[head]["spans"] == [dict(line=n, token_start=0, token_end=len(words))]
            and entry["measurements"] == [count, *rates]
            and entry["items"] == [pop, *[ix[m["subject_ref"]] for m in rates]]
            and pop["type_id"] == "personnel" and literal[name] in {"dumu", "gurusz"}
            and pop["native_term_id"] == "atf:" + literal[name]
            and count["adopted"]["dimension"] == "count"
            and count["adopted"]["components"] == {"count": step["heads"]}
            and count["expression"]["rule"] == "entity_count",
            f"{n}: changed class or caption")
    require(len(claims) == 2 and all(q in record["qualifications"] and q["support"] == "well_supported"
            and "alternatives" not in q for q in claims)
            and dict(record_id=rel["id"], field="/scope_refs") in claims[0]["targets"]
            and all(dict(record_id=m["id"], field="/adopted") in claims[1]["targets"]
                    for m in [count, *rates]), f"{n}: changed norm or scope assessment")
    last = -1
    for m in [count, *rates]:
        require(m["function"] == "amount" and not m.get("derivation")
                and m["evidence"][0] == head and m["expression"]["terms"],
                f"{n}: changed written measurement")
        if m is not count:
            item = ix[m["subject_ref"]]
            require(m["expression"]["rule"] == "native_vector"
                    and (m["adopted"]["dimension"], item["type_id"], item["native_term_id"]) in {
                        ("mass", "unclassified", "atf:siki"), ("capacity", "barley", "atf:sze"),
                        ("capacity", "barley", "atf:sze%3E")}, f"{n}: changed norm subject")
        for term in m["expression"]["terms"]:
            sp, = [sp for k in term["evidence"] for sp in ix[k]["spans"]]
            require(sp["line"] == n and sp["token_start"] >= last,
                    f"{n}: out-of-order operand")
            last = sp["token_end"]
        if m is count:
            require(ix[name]["spans"] == [dict(line=n, token_start=last, token_end=last + 1)],
                    f"{n}: changed personnel designation")
            last += 1
    return [head, name, *step["evidence"]]


def repair(record, plan, original):
    ix = local_index(record)
    literal, lines = _witness(record["document"], original)
    refs = [_prepare(record, ix, literal, lines, step) for step in plan]
    ids = [k for step in plan for k in [step["count"], *step["rates"]]]
    rates = {k for step in plan for k in step["rates"]}
    require(ids and len(ids) == len(set(ids)), "empty or overlapping class schedules")
    for e in record["entries"]:
        mem = e.get("membership") or {}
        require(mem.get("target_measurement_ref") not in rates
                and not rates.intersection(mem.get("member_measurement_ids") or ())
                and not any(rates.intersection((m.get("derivation") or {}).get("input_measurement_ids") or ())
                            for m in e.get("measurements") or ()), "norm used as an additive operand")
    # contextual_units can already have carried the assessment of an
    # inherited mina to its component. That component moves with the vector.
    move = {}
    for q in record["qualifications"]:
        for target in q["targets"]:
            k = target["record_id"]
            if k not in ids:
                continue
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    f"{k}: competing assessment")
            if k in rates and target["field"] != "/adopted":
                require(k not in move and q["id"] == "q_context_unit_q329"
                        and q["reasoning_ref"] == ix["q329"]["reasoning_ref"]
                        and target["field"] == "/adopted/components/ma-na"
                        and "ma-na" in ix[k]["adopted"]["components"],
                        f"{k}: unexpected field assessment")
                move[k] = target
    editor = RecordBuilder._for_edit(record, original, namespace="classrate")
    edits = []
    for step, evidence in zip(plan, refs):
        population = ix[step["count"]]["subject_ref"]
        targets = [dict(record_id=k, field=path) for k in step["rates"]
                   for path in ["/function", "/adopted/denominator", "/adopted/population_ref"]]
        q = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           step["reason"], list(dict.fromkeys(evidence)), premise_refs=step["premises"])
        for k in step["rates"]:
            m = ix[k]
            m.update(function="rate", adopted=dict(numerator=m["adopted"], population_ref=population,
                     denominator=dict(dimension="count", components={"count": "1"}, standard_ref=None)))
            if k in move:
                move[k]["field"] = "/adopted/numerator/components/ma-na"
            edits.append(dict(id=k, population=population, count=step["count"], assessment=q,
                              moved_component=k in move))
    return edits
