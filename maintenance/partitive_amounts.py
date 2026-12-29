"""Keep opening quantities and documented subdivisions apart in stock sums."""
from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("partitive_amounts", group="rows")


def _position(index, amount):
    return min((span["line"], span["token_start"])
               for term in amount["expression"]["terms"] for key in term["evidence"]
               for span in index[key]["spans"])


def _check(record, step, index, hosts, literals, lines):
    cue, token, line = step["cue"], step["token"], step["line"]
    before, after = step["basis"], step["following"]
    keys, refs = before + after, step["refs"]
    require(before and after and set(keys) <= hosts.keys()
            and len({hosts[k]["part_id"] for k in keys}) == 1
            and len({hosts[k]["id"] for k in keys}) == len(keys)
            and step["text"].strip() and cue in refs and set(refs) <= literals.keys(),
            "changed or detached account panel")
    span, = index[cue]["spans"]
    pos = span["token_start"]
    require(token in {"sza3-bi-ta", "sza3#-bi-ta", "sza3-bi-ta#", "sza3-ba"}
            and literals[cue] == token and span["line"] == line
            and span["token_end"] == pos + 1 and line_tokens(lines[line - 1])[pos] == token,
            "changed partition marker")
    require(step["grounds"] and all(index[k] in record["qualifications"]
            and index[k]["support"] == "well_supported" and "alternatives" not in index[k]
            for k in step["grounds"]), "changed supporting review")
    for k in keys:
        m = index[k]
        require(m["adopted"] and m.get("expression") and "derivation" not in m
                and m["evidence"] and set(m["evidence"]) <= set(refs)
                and expression_components(m["expression"]) == m["adopted"]["components"],
                "expected an adopted written quantity")
    axes = {(index[k]["function"], index[k]["adopted"]["dimension"]) for k in keys}
    require(len(axes) == 1 and axes <= {("amount", "capacity"), ("amount", "area"),
                                       ("relative_work", "count")}, "different numerical roles")
    positions = [_position(index, index[k]) for k in keys]
    require(positions == sorted(positions) and positions[len(before) - 1] < (line, pos)
            < positions[len(before)], "changed order at partition")
    left = [hosts[k]["id"] for k in before]
    right = [hosts[k]["id"] for k in after]
    for claim in record["qualifications"]:
        if "permitted_use" not in claim["impact"]:
            continue
        touched = {t["record_id"] for t in claim["targets"]
                   if t["field"] in {"/adopted", "/adopted/components", "/measurements", "/expression"}}
        require(not (touched.intersection(before + left) and touched.intersection(after + right)),
                "existing joint amount restriction")
    links = step["relations"]
    require(links and set(step["scope"]) <= set(links), "missing partition relation")
    for rid in links:
        rel = index[rid]
        subject = rel["subject_id"]
        require(rel in record["relations"] and rel["type"] == "unclassified"
                and cue in rel["evidence"] and set(rel["evidence"]) <= set(refs)
                and token in rel["native_label"].split()
                and {subject, *(rel.get("scope_refs") or [])}.intersection(left + right),
                "different native relation")
        if rid in step["scope"]:
            targets = step["scope"][rid]
            require("scope_refs" not in rel and "object_id" not in rel
                    and len(left) == 1 and index[left[0]]["kind"] in {"detail", "group"}
                    and ((subject in right and targets == left and index[subject]["kind"] == "detail")
                         or (subject == left[0] and targets == right
                             and all(index[k]["kind"] == "detail" for k in right)))
                    and len({index[index[k]["subject_ref"]]["type_id"] for k in keys}) == 1,
                    "competing or unrelated partition scope")
    if step["paired"]:
        rel, = [index[k] for k in links]
        require(rel["subject_id"] == left[-1] and rel["scope_refs"] == right[:-1]
                and not step["scope"], "changed transition between lists")
        for panel in (before, after):
            e = hosts[panel[-1]]
            group = e["membership"]
            require(e["kind"] == "total" and group["state"] == "complete"
                    and group["target_measurement_ref"] == panel[-1]
                    and group["member_measurement_ids"] == panel[:-1]
                    and any(t["record_id"] == group["id"] for k in step["grounds"]
                            for t in index[k]["targets"]), "changed recap coverage")


def repair(record, plan, original):
    rows = plan["rows"]
    ids = [k for p in rows for k in p["basis"] + p["following"]]
    links = [k for p in rows for k in p["relations"]]
    require(rows and plan["pin"] == digest(encode([record, rows]))
            and len(ids) == len(set(ids)) and len(links) == len(set(links)),
            "changed or repeated decision")
    literals, lines = _witness(record["document"], original)
    index = local_index(record)
    hosts = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    for step in rows:
        _check(record, step, index, hosts, literals, lines)
    editor = RecordBuilder._for_edit(record, original, namespace="partition")
    edits = []
    for step in rows:
        targets = []
        for rid, refs in step["scope"].items():
            index[rid]["scope_refs"] = list(refs)
            targets.append(dict(record_id=rid, field="/scope_refs"))
        ids = step["basis"] + step["following"]
        targets.extend(dict(record_id=k, field="/adopted") for k in ids)
        impact = ["meaning", "evidence_dependence", "permitted_use"] if step["scope"] else ["permitted_use"]
        qid = editor.qualify(targets, "well_supported", impact, step["text"], list(step["refs"]),
                             premise_refs=[index[k]["reasoning_ref"] for k in step["grounds"]])
        edits.append(dict(id=step["relations"][0], assessment=qid, measurements=ids,
                          scoped=list(step["scope"])))
    return edits
