"""Keep distinct directions and stages in the reviewed source clauses."""
from copy import deepcopy
import re

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, walk


def decisions():
    return decisions_for("reciprocal_roles", key="mode")


def _alone(record, keys):
    """No other references to removed IDs, including options and premises."""
    for _, obj in walk(record):
        for key, value in obj.items():
            if key == "id":
                continue
            if isinstance(value, str):
                require(value not in keys, "dependent removed assertion")
            if isinstance(value, list):
                require(not any(isinstance(v, str) and v in keys for v in value),
                        "dependent removed assertion")


def _coref(record, ix, text, step):
    rel, q, note = (ix[k] for k in ("rel1", "q4", "reason4"))
    entry = ix["entry1"]
    require(record["document"]["source_id"] == "P374237"
            and rel == dict(id="rel1", type="local_coreference", members=["m1", "m2"],
                            evidence=["ev4", "ev5"])
            and q["support"] == "well_supported" and "alternatives" not in q
            and q["targets"] == [dict(record_id="rel1", field="/members")]
            and q["reasoning_ref"] == note["id"] and note["evidence_refs"] == rel["evidence"]
            and note["text"].startswith("Exact repeated Ur-Nanshe in source and recipient slots")
            and [text[k] for k in ("ev4", "ev5", "ev12", "ev13")] ==
            ["ki ur-{d}nansze-ta", "ur-{d}nansze", "u3# ur-{d}ig-alim", "szu ba-ti"]
            and [ix[k]["search_form"] for k in rel["members"]] == ["ur-{d}nansze"] * 2
            and [(p["id"], p["role"], p["ref"]) for p in entry["participants"]] ==
            [("link1", "source", "m1"), ("link2", "recipient", "m2"), ("link3", "recipient", "m3")]
            and entry["action"]["type"] == "receipt"
            and entry["action"]["state"] == "source_asserts_completed"
            and not any(r is not rel and r["type"] == "local_coreference"
                        and set(r.get("members") or []) & set(rel["members"]) for r in record["relations"]),
            "changed opposing occurrences")
    require(not record["document"]["important_uncertainty"] and "pair1" not in ix
            and not any(t["record_id"] == rel["id"] for claim in record["qualifications"]
                        if claim is not q for t in claim["targets"]),
            "changed identity assessment")
    members = rel["members"]
    rel["members"] = None
    q.update(support="ambiguous", null_reason="unresolved",
             alternatives=dict(exhaustive=False, options=[dict(id="pair1", assignments=[
                 dict(target=q["targets"][0].copy(), value=members)])]))
    record["document"]["important_uncertainty"] = ["q4"]
    note["evidence_refs"] += ["ev12", "ev13"]
    note["text"] = ("The ki ... -ta clause names Ur-Nanshe as source. A separate Ur-Nanshe "
                    "stands with Ur-Igalim before szu ba-ti as one of the two recipients. "
                    "The matching names support possible correspondence. The opposed roles "
                    "and absence of an independent identifying detail leave that question open.")


def _proxy(record, ix, text, step):
    links = set()
    for relid, ref, cue, pids in step["clauses"]:
        rel = ix[relid]
        require(rel in record["relations"] and rel["type"] == "on_behalf_of"
                and rel["subject_id"] and rel["object_id"] == ref
                and rel["subject_id"] != ref and cue in rel["evidence"]
                and re.fullmatch(r"mu [A-Za-z0-9{} -]+-sze3", text[cue])
                and any("szu ba-ti" in text[k] for k in rel["evidence"]),
                "changed representation clause")
        hosts = [ix[eid] for eid in rel["scope_refs"]]
        pairs = [(e, p) for e in hosts for p in e["participants"] if p["ref"] == ref]
        require([p["id"] for e, p in pairs] == pids and len(pairs) == len(hosts)
                and all(p["role"] == "beneficiary" and p["evidence"] == [cue]
                        and e["action"]["type"] == "receipt"
                        and e["action"]["state"] == "source_asserts_completed"
                        and any(k["role"] == "recipient" and k["ref"] == rel["subject_id"]
                                and set(k["evidence"]) <= set(rel["evidence"])
                                for k in e["participants"]) for e, p in pairs),
                "different party or independently supported benefit")
        require(not links.intersection(pids), "repeated represented party")
        links.update(pids)
        for e, p in pairs:
            e["participants"].remove(p)
    if record["document"]["source_id"] == "P132861":
        a, b = ix["q5"], ix["q6"]
        rel = ix["rel1"]
        left, right = ix[a["reasoning_ref"]], ix[b["reasoning_ref"]]
        require(links == {"link3", "link7"} and a["support"] == b["support"] == "well_supported"
                and "alternatives" not in a and "alternatives" not in b
                and a["targets"] == [dict(record_id="link3", field="/role"),
                                     dict(record_id="rel1", field="/type")]
                and b["targets"] == [dict(record_id="link7", field="/role")]
                and a["impact"] == b["impact"]
                and dict(left, id=right["id"]) == right and left["evidence_refs"] == rel["evidence"],
                "changed repeated assessment")
        a["targets"] = [dict(record_id="rel1", field=field) for field in ("/type", "/scope_refs")]
        record["qualifications"].remove(b)
        record["reasoning"].remove(right)
        links.update((b["id"], right["id"]))
    _alone(record, links)


def _repayment(record, ix, text, lines, step):
    receipt, = record["entries"]
    action = receipt["action"]
    cue, verb = step["cue"], step["verb"]
    n = step["line"]
    words = line_tokens(lines[n - 1])
    span = ix[cue]["spans"]
    require(receipt["id"] == step["entry"] and receipt["kind"] == "detail"
            and action["type"] == "receipt" and action["state"] == "source_asserts_completed"
            and action["evidence"] == [verb] and text[cue] == "su-su-dam"
            and words in (["su-su-dam"], ["szu", "ba-ti", "su-su-dam"])
            and span == [dict(line=n, token_start=len(words) - 1, token_end=len(words))]
            and sum(line_tokens(row).count("su-su-dam") for row in lines) == 1
            and any(p["role"] == "source" for p in receipt["participants"])
            and any(p["role"] == "recipient" for p in receipt["participants"])
            and len([m for m in receipt["measurements"] if m["function"] == "amount"]) == 1,
            "changed receipt or return predicate")
    prior = n if len(words) == 3 else max(i for i, row in enumerate(lines[:n - 1], 1)
                                            if re.match(r"\s*\d+\.", row))
    require(text[verb] == ("szu ba-ti su-su-dam" if prior == n else "szu ba-ti")
            and ix[verb]["spans"] == [dict(line=prior, token_start=0,
                                           token_end=len(text[verb].split()))]
            and line_tokens(lines[prior - 1]) == text[verb].split(), "interrupted receipt")
    refs = [r for r in record["relations"] if r.get("native_label") == "su-su-dam"]
    require([r["id"] for r in refs] == step["markers"]
            and not any(r["type"] in ("balance_of", "discharges") for r in record["relations"]),
            "changed obligation scope")
    entry_id = "return_stage"
    aid = "action_return_stage"
    qid = "q_return_stage"
    rid = "reason_return_stage"
    require(not {entry_id, aid, qid, rid, "link_return_stage", "marker_return_stage"} & ix.keys(),
            "reserved return stage identifiers")
    date, = receipt["dates"]
    require(date["role"] == "document_date" and date["ref"] and ix[date["ref"]]["kind"] == "calendar"
            and not any(t["record_id"] == date["id"] for q in record["qualifications"]
                        for t in q["targets"]), "changed documentary caption")
    appended = dict(id=entry_id, part_id=receipt["part_id"], kind="group", evidence=[cue],
                    action=dict(id=aid, type="return", state="owed", evidence=[cue]),
                    dates=[dict(date, id="link_return_stage")])
    record["entries"].append(appended)
    if refs:
        rel, = refs
        require(rel["subject_id"] == receipt["id"] and rel["evidence"] == [cue]
                and "scope_refs" not in rel and rel["value"]["native_term"] == text[cue],
                "changed native predicate")
    else:
        require(any(cue in x["evidence_refs"] and "repayment" in x["text"]
                    for x in record["reasoning"]), "unassessed repayment")
        rel = dict(id="marker_return_stage", type="unclassified", native_label=text[cue],
                   subject_id=receipt["id"], evidence=[cue],
                   value=dict(code="unclassified", native_term=text[cue]))
        record["relations"].append(rel)
    rel["scope_refs"] = [receipt["id"], entry_id]
    record["qualifications"].append(dict(id=qid, support="well_supported",
        impact=["meaning", "permitted_use"], reasoning_ref=rid,
        targets=[dict(record_id=aid, field="/type"), dict(record_id=aid, field="/state"),
                 dict(record_id=rel["id"], field="/scope_refs")]))
    record["reasoning"].append(dict(id=rid, evidence_refs=[verb, cue],
        premise_refs=[], text="The written szu ba-ti records receipt. The immediately following "
                             "su-su-dam makes return due on that same posting. This is one "
                             "amount, with no stated settlement or dated repayment."))


def repair(record, plan, original):
    step, = plan
    working = deepcopy(record)
    text, lines = _witness(working["document"], original)
    ix = local_index(working)
    mode = step["mode"]
    require(mode in ("proxy", "coref", "repayment") and step["source"] == record["document"]["source_id"]
            and step["binding"] == digest(encode([record["document"]["source_version"],
                         record["entries"], record["relations"], record["qualifications"],
                         record["reasoning"], {k: v for k, v in step.items() if k != "binding"}])),
            "changed assertions or reviewed scope")
    if mode == "coref":
        _coref(working, ix, text, step)
    elif mode == "proxy":
        _proxy(working, ix, text, step)
    else:
        _repayment(working, ix, text, lines, step)
    record.update(working)
    return [dict(step)]
