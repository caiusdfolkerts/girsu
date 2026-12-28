"""Preserve local roster comparisons without summing work grades or allowances."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    pins = decisions_for("roster_classes", key="target", group="steps")
    for sid, (prior, plan) in pins.items():
        require(prior == plan["prior"], f"{sid}: changed roster predecessor")
    return pins


def _basis(m, host, index, mode):
    item = index[m["subject_ref"]]
    amount = m["adopted"]
    require(item in host["items"] and amount and not m.get("derivation"),
            "missing written roster value")
    if mode in {"rate", "whole"}:
        person = index[amount["population_ref"]] if m["function"] == "rate" else None
        require(person and person in host["items"] and person["type_id"] == "personnel"
                and item["type_id"] == "barley" and amount["numerator"]["dimension"] == "capacity"
                and amount["denominator"]["components"] == ({"count": "1"} if mode == "rate" else {"atf:a2": "1"})
                and not amount.get("time_basis_ref"), "changed allowance or population")
        return [amount["numerator"], amount["denominator"]]
    require(mode == "grade" and item["type_id"] == "personnel"
            and m["function"] == "relative_work"
            and amount["dimension"] in {"relative_work", "ratio"}
            and len(amount["components"]) == 1
            and next(iter(amount["components"].values())) in {"1/2", "1/3"},
            "expected personnel work grade")
    return amount


def _prepare(step, index, owners, lines, literals, record):
    keys = [*step["details"], step["target"]]
    refs = step["refs"]
    require(len(keys) >= 2 and len(set(keys)) == len(keys) and set(keys) <= owners.keys()
            and step["count"] in owners and step["text"].strip() and refs
            and len(set(refs)) == len(refs) and set(refs) <= literals.keys(),
            "missing or repeated roster endpoint or evidence")
    end = owners[keys[-1]]
    count = index[step["count"]]
    require(end["kind"] in {"total", "subtotal"} and owners[count["id"]] is end
            and count["function"] == "amount" and (count["adopted"] or {}).get("dimension") == "count"
            and index[count["subject_ref"]]["type_id"] == "personnel"
            and (end.get("membership") or {}).get("state") in {None, "unresolved"},
            "expected separately counted personnel class")
    scoped = [owners[k]["id"] for k in keys[:-1]]
    require(len(set(scoped)) == len(scoped) and all(owners[k]["kind"] in {"detail", "group"}
            and owners[k]["part_id"] == end["part_id"] for k in keys[:-1])
            and not any(z.get("subject_id") == end["id"] and set(scoped) & set(z.get("scope_refs") or ())
                        for z in record["relations"]), "prior class link or changed scope")
    basis = _basis(index[keys[-1]], end, index, step["mode"])
    require(all(_basis(index[k], owners[k], index, step["mode"]) == basis for k in keys[:-1]),
            "mismatched allowance or work grade")
    positions = []
    for key in keys:
        m = index[key]
        terms = (m.get("expression") or {}).get("terms")
        require(terms and not any(t.get("deleted") for t in terms), "missing roster expression")
        rows = {span["line"] for t in terms for ev in t["evidence"] for span in index[ev]["spans"]}
        require(len(rows) == 1 and any(span["line"] in rows for ref in m["evidence"]
                    if ref in refs for span in index[ref]["spans"]), "missing roster evidence")
        positions.append(next(iter(rows)))
    require(positions == step["lines"] and positions == sorted(set(positions)),
            "changed physical roster order")
    n = positions[-1]
    words = line_tokens(lines[n - 1])
    a, b = step["span"]
    require(0 <= a < b <= len(words) and " ".join(words[a:b]) == step["label"]
            and words[0] in {"szunigin", "szunigin2", "szu-nigin2"}
            and any(literals[k] == " ".join(words) and index[k]["spans"][0]["line"] == n for k in refs)
            and all(a <= span["token_start"] < span["token_end"] <= b and span["line"] == n
                    for m in (count, index[keys[-1]]) for t in m["expression"]["terms"]
                    for ref in t["evidence"] for span in index[ref]["spans"]),
            "changed class label, count or caption")
    context = {i: line_tokens(lines[i - 1]) for i in step["context"] if 1 <= i <= len(lines)}
    require(set(context) == set(step["context"]) and all(any(
        index[k]["spans"][0]["line"] == i for k in refs) for i in context), "missing roster context")
    if step["mode"] == "rate":
        start, stop, close, duration = step["panel"]
        require(start <= positions[0] <= positions[-2] <= stop < close < n < duration
                and "ba-zal-ta" in context.get(close, []) and context.get(duration, [])[:1] == ["u4"]
                and "gurusz" in words, "wrong panel or allowance controls")
    elif step["mode"] == "whole":
        require("geme2" in words and "a2" not in words
                and context.get(n + 1, [])[0:1] == ["szunigin"]
                and "geme2" in context[n + 1] and "a2" in context[n + 1]
                and "1/2(disz)" in context[n + 1], "missing paired class")
        for key in keys[:-1]:
            require(any(v["function"] == "relative_work"
                        and v["subject_ref"] == index[key]["adopted"]["population_ref"]
                        and (v["adopted"] or {}).get("components") == {"atf:a2": "1"}
                        for v in owners[key]["measurements"]), "expected full-credit rate row")
    else:
        fraction = next(iter(basis["components"].values()))
        require(any(w.startswith(fraction + "(") for w in words[a:b])
                and ("a2" in words[a:b] or fraction == "1/3" and "a2" in context.get(n - 1, [])),
                "missing local work class")
    claims = [index[k] for k in step["grounds"] if k in index]
    require(claims and len(claims) == len(set(step["grounds"])) == len(step["grounds"])
            and all(q in record["qualifications"] and q["support"] == "well_supported"
                    and not q.get("alternatives")
                    and set(index[q["reasoning_ref"]]["evidence_refs"]) & set(refs) for q in claims),
            "missing prior class evidence")
    return end["id"], scoped, [q["reasoning_ref"] for q in claims]


def repair(record, plan, original):
    require(digest(encode(record)) == plan["prior"], "changed roster predecessor")
    literals, lines = _witness(record["document"], original)
    index = local_index(record)
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    steps = plan["steps"]
    keys = [k for p in steps for k in [*p["details"], p["target"], p["count"]]]
    require(steps and len(set(keys)) == len(keys), "overlapping roster claims")
    checks = [_prepare(p, index, owners, lines, literals, record) for p in steps]
    require(len({e for e, _, _ in checks}) == len(steps), "repeated roster recap")
    b = RecordBuilder._for_edit(record, original, namespace="roster_class")
    edits = []
    for step, (end, scoped, premises) in zip(steps, checks, strict=True):
        label = step["label"]
        anchor = b.anchor(step["lines"][-1], *step["span"])
        rel = b.add("relations", dict(subject_id=end, type="unclassified", native_label=label,
                    value=dict(code="unclassified", native_term=label), scope_refs=scoped,
                    evidence=[anchor]), "rel")
        targets = [dict(record_id=rel, field=f) for f in ("/subject_id", "/scope_refs")]
        targets.extend(dict(record_id=k, field="/adopted")
                       for k in [*step["details"], step["count"], step["target"]])
        if step["mode"] == "whole":
            targets.extend(dict(record_id=v["id"], field="/adopted") for key in step["details"]
                           for v in owners[key]["measurements"] if v["function"] == "relative_work"
                           and v["subject_ref"] == index[key]["adopted"]["population_ref"])
        claim = b.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                          step["text"], list(dict.fromkeys([*step["refs"], anchor])), premises)
        reason = record["qualifications"][-1]["reasoning_ref"]
        edits.append(dict(id=end, scope=scoped, added=[rel, claim, reason],
                          new_anchor=None if anchor in index else anchor))
    return edits
