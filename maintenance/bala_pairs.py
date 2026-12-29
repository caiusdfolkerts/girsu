"""Keep reviewed bala-bi amounts with the product they concern."""
from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("bala_pairs", key="relation", group="rows")


def _check(record, ix, text, lines, step):
    base, host, rel = (ix[step[key]] for key in ("base", "host", "relation"))
    n, ids, refs = step["line"], step["measures"], step["evidence"]
    require(base["part_id"] == host["part_id"] and base != host and len(ids) == 2
            and 0 < n < len(lines) and set(refs) <= text.keys() and step["text"].strip(),
            "changed posting pair")
    first, second = map(line_tokens, lines[n - 1:n + 1])
    require(len(second) > 2 and second[1] == "bala-bi" and rel in record["relations"]
            and rel["type"] == "unclassified" and rel["subject_id"] == host["id"]
            and "scope_refs" not in rel and rel["value"]["code"] == "unclassified"
            and rel["native_label"] == rel["value"]["native_term"]
            and [text[k] for k in rel["evidence"]] == [rel["native_label"]]
            and rel["native_label"].split() in (second, second[:2])
            and all(z["line"] == n + 1 for k in rel["evidence"] for z in ix[k]["spans"]),
            "changed native counterpart")
    if second[0] == "sze":
        require(first[0] == "gig-bi" and any("gig sze bala-bi" in text[k] for k in refs),
                "missing local gig comparison")
    else:
        require(second[0].replace("#", "") in {"gu2-gal", "gu2-tur", "{u2}gamun2", "sze-lu2"}
                and second[0].replace("#", "") in first, "changed product")
    for j, entry in enumerate((base, host)):
        m = ix[ids[j]]
        amount = m["adopted"] or {}
        ref, = m["evidence"]
        material = "barley" if j and second[0] == "sze" else "unclassified"
        require(entry in record["entries"] and entry["kind"] == "detail"
                and entry["measurements"] == [m] and ix[m["subject_ref"]] in entry["items"]
                and ix[m["subject_ref"]]["type_id"] == material
                and m["function"] == "amount" and "derivation" not in m
                and amount.get("dimension") == "capacity" and m["expression"]
                and expression_components(m["expression"]) == amount["components"]
                and all(z["line"] == n + j for term in m["expression"]["terms"]
                        for k in term["evidence"] for z in ix[k]["spans"])
                and ref in refs and entry["evidence"] == [ref]
                and ix[ref]["spans"] == [dict(line=n + j, token_start=0,
                                             token_end=len((first, second)[j]))],
                "expected one written capacity per line")
    require(step["premises"] and all(ix[k] in record["qualifications"]
            and ix[k]["support"] == "well_supported" and "permitted_use" in ix[k]["impact"]
            for k in step["premises"]), "missing account assessment")
    require(not any(t["record_id"] in ids + [rel["id"]] for q in record["qualifications"]
                    for t in q["targets"]), "disputed or previously assessed posting")


def repair(record, plan, original):
    rows = plan["rows"]
    require(rows and plan["pin"] == digest(encode([record, rows]))
            and len({step["relation"] for step in rows}) == len(rows)
            and len({k for step in rows for k in step["measures"]}) == 2 * len(rows),
            "changed or repeated decision")
    text, lines = _witness(record["document"], original)
    ix = local_index(record)
    for step in rows:
        _check(record, ix, text, lines, step)
    editor = RecordBuilder._for_edit(record, original, namespace="bala")
    edits = []
    for step in rows:
        rid = step["relation"]
        ix[rid]["scope_refs"] = [step["base"]]
        targets = [dict(record_id=rid, field="/scope_refs")]
        targets.extend(dict(record_id=k, field="/adopted") for k in step["measures"])
        claim = editor.qualify(targets, "well_supported",
                               ["meaning", "evidence_dependence", "permitted_use"],
                               step["text"], step["evidence"], step["premises"])
        edits.append(dict(id=rid, assessment=claim, base=step["base"]))
    return edits
