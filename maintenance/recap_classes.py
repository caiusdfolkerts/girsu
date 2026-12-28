"""Bind reviewed source-written class recaps, including partial lists and held values."""

import re
from urllib.parse import unquote

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import extract_evidence, line_tokens, local_index


def decisions():
    pins = decisions_for("recap_classes", key="target", group="steps")
    for sid, (prior, plan) in pins.items():
        require(prior == plan["prior"], f"{sid}: mismatched prior")
    return pins


def _class(item):
    return unquote(item["native_term_id"]).removeprefix("atf:").translate(
        str.maketrans("", "", "[]<>#!?*")).strip()


def _amount(key, index, host):
    measure = index[key]
    terms = (measure.get("expression") or {}).get("terms")
    require(terms and measure["function"] == "amount" and not measure.get("derivation"),
            f"{key}: expected a written amount")
    item = index[measure["subject_ref"]]
    require(item in host["items"], f"{key}: changed amount subject")
    line = min(span["line"] for term in terms for ev in term["evidence"]
               for span in index[ev]["spans"])
    rates = [m for m in host["measurements"] if m["function"] == "rate"
             and (m.get("adopted") or {}).get("population_ref") == item["id"]]
    require(len(rates) <= 1, f"{key}: competing class rates")
    rate = rates[0]["adopted"] if rates else None
    basis = (rate["numerator"], rate["denominator"]) if rate else None
    return line, item, basis


def _marks(index, lines, refs):
    marks = []
    for key in refs:
        literal = extract_evidence(index[key], lines)
        literal = re.sub(r"\[(?:[xn]|\.\.\.)\]", "", literal)
        for token, condition in (("[", "restored"), ("#", "damaged"), ("?", "queried")):
            if token in literal:
                marks.append(dict(evidence_ref=key, condition=condition))
    return marks


def _prepare(step, index, owners, claimed, evidence, lines):
    target, members = step["target"], step["members"]
    keys = [*members, target]
    require(members and len(set(keys)) == len(keys) and set(keys) <= owners.keys()
            and step["state"] in {"complete", "partial"}, f"{target}: invalid operand list")
    host = owners[target]
    reclass = step.get("reclass", False)
    kinds = {"detail"} if reclass else {"total", "subtotal"}
    require(host["kind"] in kinds and "membership" not in host and target not in claimed
            and all(owners[key]["kind"] in {"detail", "group"}
                    and owners[key]["part_id"] == host["part_id"] for key in members),
            f"{target}: prior membership or changed entry scope")
    positions, items, rates = zip(*(_amount(k, index, owners[k]) for k in keys), strict=True)
    require(list(positions) == step["lines"] and list(positions) == sorted(set(positions))
            and line_tokens(lines[positions[-1] - 1])[:1] == [step["marker"]],
            f"{target}: changed written order or recap caption")
    require(len({item["type_id"] for item in items}) == 1
            and {_class(item) for item in items} == set(step["classes"]),
            f"{target}: changed class")
    if step.get("mixed_rates"):
        require(rates[-1] is None and all(rates[:-1]) and len(members) == 2
                and rates[0] != rates[1] and step["state"] == "complete",
                f"{target}: expected two different rates and an ungraded control")
    else:
        require(all(rate == rates[-1] for rate in rates[:-1]), f"{target}: changed rate")
    dimensions = {index[k]["adopted"]["dimension"] for k in keys if index[k]["adopted"]}
    require(len(dimensions) <= 1, f"{target}: incompatible amount dimensions")
    guard = index[step["guard"]]
    covered = {t["record_id"] for t in guard["targets"]
               if t["field"] in {"/adopted", "/expression"}}
    require(guard["support"] == "well_supported" and "permitted_use" in guard["impact"]
            and target in covered and covered.intersection(members),
            f"{target}: missing account restriction")
    reason = index[guard["reasoning_ref"]]
    reuse = step.get("reuse", False)
    if reclass:
        require(step["marker"] == "sze-bi" and step.get("scope") and not reuse,
                f"{target}: unexpected reclassification")
    if reuse:
        require(step["state"] == "partial" and covered == set(keys)
                and "evidence_dependence" in guard["impact"] and not guard.get("alternatives"),
                f"{target}: insufficient existing class assessment")
        refs = reason["evidence_refs"]
    else:
        require(step["text"].strip(), f"{target}: missing class assessment")
        refs = step["refs"]
    require(refs and len(set(refs)) == len(refs) and set(refs) <= evidence
            and all(set(index[k]["evidence"]).intersection(refs) for k in keys),
            f"{target}: incomplete source evidence")
    cited = {span["line"] for ref in refs for span in index[ref]["spans"]}
    require(set(positions) <= cited, f"{target}: missing row evidence")
    if step.get("scope"):
        rel = index[step["scope"]]
        require(rel.get("subject_id") == host["id"]
                and rel.get("scope_refs") == [owners[k]["id"] for k in keys]
                and set(rel["evidence"]).intersection(refs), f"{target}: changed account scope")
    marks = [] if reuse else _marks(index, lines, refs)
    return host, guard, {"reading_marks": marks} if marks else {}


def repair(record, plan, original):
    """Apply the exact reviewed list, never a sum or an inferred missing figure."""
    require(digest(encode(record)) == plan["prior"], "changed recap predecessor")
    editor = RecordBuilder._for_edit(record, original, namespace="recap_class")
    evidence = {ev["id"] for ev in record["document"]["evidence"]}
    index = local_index(record)
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    claimed = {e["membership"]["target_measurement_ref"] for e in record["entries"]
               if e.get("membership")}
    steps = plan["steps"]
    require(steps and len({step["target"] for step in steps}) == len(steps),
            "missing or repeated recap decision")
    prepared = [_prepare(step, index, owners, claimed, evidence, editor.lines) for step in steps]
    members_all = [key for step in steps for key in step["members"]]
    require(len({host["id"] for host, _, _ in prepared}) == len(steps)
            and len(set(members_all)) == len(members_all), "overlapping recap assignments")
    edits = []
    for step, (host, guard, marks) in zip(steps, prepared, strict=True):
        target, members = step["target"], step["members"]
        membership = editor.new_id("membership")
        host["membership"] = dict(id=membership, target_measurement_ref=target,
                                  state=step["state"], member_measurement_ids=list(members))
        targets = [dict(record_id=membership, field=path) for path in ('/state', '/member_measurement_ids')]
        edit = dict(id=host["id"], target=target, membership=membership,
                    line=step["lines"][-1], members=members, state=step["state"])
        if step.get("reclass"):
            host["kind"] = "total"
            targets.append(dict(record_id=host["id"], field="/kind"))
            edit.update(prior="detail", result="total")
        if step.get("reuse"):
            guard["targets"].extend(targets)
            edit.update(assessment=guard["id"], extended=True)
        else:
            targets.extend(dict(record_id=k, field="/adopted") for k in [*members, target])
            claim = editor.qualify(targets, "well_supported",
                                   ["meaning", "evidence_dependence", "permitted_use"],
                                   step["text"], step["refs"], [guard["reasoning_ref"]], **marks)
            edit.update(assessment=claim)
        edits.append(edit)
    return edits
