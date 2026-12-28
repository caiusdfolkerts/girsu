"""Expose a field-work panel's existing restriction on its written labour component."""
from fractions import Fraction

from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, written_coefficient


def decisions():
    return decisions_for("work_amounts", key="claim")


def binding(doc, index, step):
    q = index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    rel = index[step["relation"]]
    posting = index[rel["subject_id"]]
    task = index[rel["scope_refs"][0]]
    refs = set(reason["evidence_refs"] + rel["evidence"])
    for m in posting["measurements"] + task["measurements"]:
        refs.update(m["evidence"])
        for term in m["expression"]["terms"]:
            refs.update(term["evidence"])
    return digest(encode([doc["source_id"], doc["source_version"], q, reason, rel, posting, task,
                          [index[k] for k in sorted(refs)]]))


def repair(record, plan, original):
    doc = record["document"]
    ix = local_index(record)
    text, lines = _witness(doc, original)
    require(doc["source_id"] == "P208751" and len(plan) == 11
            and [step["line"] for step in plan] == [6, 8, 11, 13, 15, 17, 21, 24, 26, 28, 30]
            and len({step["claim"] for step in plan}) == 11
            and len({step["measurement"] for step in plan}) == 11, "changed field-work schedule")
    claims = []
    for step in plan:
        q = ix[step["claim"]]
        reason = ix[q["reasoning_ref"]]
        rel = ix[step["relation"]]
        m = ix[step["measurement"]]
        n = step["line"]
        heading = rel["native_label"]
        label = "a2 erin2-na-bi" if n <= 11 else "a2#-bi" if n == 13 else "a2-bi"
        prior = n - 2 if n in {11, 24} else n - 1
        source = line_tokens(lines[n - 1])
        task = ix[rel["scope_refs"][0]]
        posting = ix[rel["subject_id"]]
        require(q in record["qualifications"] and q["support"] == "well_supported"
                and q["targets"] == [dict(record_id=rel["id"], field="/scope_refs")]
                and "permitted_use" in q["impact"] and not {"alternatives", "null_reason"} & q.keys()
                and step["pin"] == binding(doc, ix, step) and rel in record["relations"]
                and heading == label and rel["value"]["native_term"] == label
                and rel["scope_refs"] == [task["id"]] and posting["measurements"] == [m]
                and task in record["entries"] and posting in record["entries"]
                and any(x["function"] == "rate" for x in task["measurements"])
                and reason["evidence_refs"] == [task["measurements"][0]["evidence"][0], m["evidence"][0]]
                and ix[reason["evidence_refs"][0]]["spans"][0]["line"] == prior
                and (n != 11 or line_tokens(lines[9]) ==
                     ["gesz", "ur3-ra", "a-ra2", "3(disz)", "1(esze3)", "1/2(iku)", "GAN2-ta"])
                and (n != 24 or lines[22].strip() == "@reverse")
                and ix[m["evidence"][0]]["spans"][0]["line"] == n
                and " ".join(source[:len(label.split())]) == label
                and source[len(label.split())] in {"u4", "u4#"}
                and ("No arithmetic equality" if n <= 11 else "do not substitute calculated quotients")
                in reason["text"], f"{m['id']}: changed task, scope or restriction")
        expr = m["expression"]
        terms = expr["terms"]
        value = m["adopted"]
        item = ix[m["subject_ref"]]
        require(item in posting["items"] and item["type_id"] == "service"
                and m["function"] == "amount" and "derivation" not in m
                and expr["rule"] == "native_vector" and value["dimension"] == "time"
                and set(value["components"]) == {"worker-day"} and value["standard_ref"] is None
                and expression_components(expr) == value["components"]
                and all(term["unit"] == "worker-day" and term["op"] == "add" and not term.get("deleted")
                        and written_coefficient(" ".join(text[r] for r in term["evidence"]), term["unit"])
                        == Fraction(term["number"]) for term in terms)
                and all(span["line"] == n for term in terms for ref in term["evidence"]
                        for span in ix[ref]["spans"]), f"{m['id']}: changed written labour figure")
        affected = {m["id"], expr["id"], *(term["id"] for term in terms)}
        new = "q_work_amount_" + q["id"]
        require(new not in ix and all(t["record_id"] not in affected
                for other in record["qualifications"] for t in other["targets"]),
                f"{m['id']}: existing labour assessment")
        claims.append(dict(id=new, support="well_supported", impact=["permitted_use"],
                           reasoning_ref=reason["id"], targets=[dict(
                               record_id=m["id"], field="/adopted/components/worker-day")]))
    record["qualifications"].extend(claims)
    return [dict(id=claim["id"], premise=step["claim"], targets=claim["targets"])
            for step, claim in zip(plan, claims, strict=True)]
