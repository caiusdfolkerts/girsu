"""Distinguish assessed account headings from independently completed actions."""

import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("stock_panels", key="cue")


def _questions(record, keys, hosts, links):
    entries = {hosts[k]["id"] for k in keys}
    items = {"action", "participants"} if links else {"action"}
    return [q for q in record["qualifications"] if any(
        t["record_id"] in keys or t["record_id"] in links or
        (t["record_id"] in entries and t["field"].split("/")[1] in items)
        for t in q["targets"])]


def _binding(record, step, hosts, index):
    keys = [k for k, _, _, _ in step["states"]]
    questions = _questions(record, keys, hosts, step["links"])
    notes = sorted({q["reasoning_ref"] for q in questions} | set(step["wording"]))
    related = [index[k] for _, _, _, k in step["states"] if k]
    return digest(encode([record["document"]["source_version"], questions, related,
                          [hosts[k] for k in keys + step["separate"]],
                          [index[k] for k in notes], [index[k] for k in sorted(step["refs"])]]))


def _panel(step, index, text, original):
    mode, cue, refs = step["mode"], step["cue"], step["refs"]
    require(mode in {"rubric", "intake", "phase"} and cue in refs
            and all(text[k] == phrase for k, phrase in refs.items()),
            "different account or supporting evidence")
    if mode == "phase":
        require(step["states"][0][2] == cue, "different opening caption")
        return
    require(text[cue] == "mu-kux(DU)", "different intake")
    if mode == "rubric":
        outlay = step["outlay"]
        start = index[cue]["spans"][0]["line"]
        end = index[outlay]["spans"][0]["line"]
        require(outlay in refs and text[outlay] in {"zi-ga", "zi#-ga#"}
                and start < end and any(index[k]["spans"][0]["line"] > end for k in refs)
                and original.count(b"mu-kux(DU)") == 1
                and not re.search(rb"szu ba-ti|i3-dab5|ba-an-ku|in-dab|kiszib3|ki [^\n]*-ta\b",
                                  original), "competing or reordered account headings")


def _posting(host, row, step, index, text, sid):
    key, kind, cue, relation = row
    act, mode = host["action"], step["mode"]
    require(act["type"] == kind and act["state"] == "source_asserts_completed"
            and cue in step["refs"], f"{key}: changed action or caption")
    checks = list(act["evidence"])
    pattern = r"ba-ti|dab5|in-de6|in-sum|kiszib3"
    if mode != "rubric":
        checks.extend(host["evidence"])
        pattern += r"|giri3|ba-an-|ki [^\n]*-ta\b" if mode == "phase" else r"|su-ga"
    require(not any(re.search(pattern, text[k]) for k in checks), f"{key}: independent predicate")
    if kind == "other":
        require(mode == "phase" and text[cue] == act.get("native_label") == "mu-kux(DU)"
                and host["kind"] in {"detail", "group"}, f"{key}: wrong native heading")
    elif kind == "receipt":
        require(mode != "phase" and cue == step["cue"], f"{key}: changed intake")
    else:
        label = re.sub(r"[\[\]#]", "", text[cue])
        require(kind == "issue" and (label in {"zi-ga", "zi-ga-am3"} or
                (host["kind"] in {"subtotal", "total"} and label.endswith(" zi-ga")) or
                (sid == "P248580" and host["kind"] == "subtotal"
                 and text[cue] == "zi#-ga# [...]" and "3(disz) gu4 ba-usz2#" in step["refs"].values())),
                f"{key}: wrong outlay caption")
    if relation:
        rel = index[relation]
        require(sid == "P204060" and rel["type"] == "unclassified"
                and rel["subject_id"] == host["id"] and rel["evidence"] == [cue]
                and rel["value"]["native_term"] == text[cue] == rel["native_label"]
                and act["evidence"] == host["evidence"] and cue not in act["evidence"],
                f"{key}: caption no longer local to this posting")
    else:
        require(cue in act["evidence"], f"{key}: changed caption")
    return act, "state", "stated", cue if relation else None


def repair(record, plan, original):
    require(len(plan) == 1, "one stock panel required")
    step = plan[0]
    sid = record["document"]["source_id"]
    hosts = {e["action"]["id"]: e for e in record["entries"] if e.get("action")}
    index = local_index(record)
    text, _ = _witness(record["document"], original)
    refs, links, notes = step["refs"], step["links"], step["wording"]
    keys = [k for k, _, _, _ in step["states"]]
    require(keys and len(keys) == len(set(keys)) and step["grounds"].strip()
            and step["binding"] == _binding(record, step, hosts, index),
            "different stock account, scope or prior assessment")
    _panel(step, index, text, original)
    require(not set(keys).intersection(step["separate"]) and all(
        hosts[k]["action"]["state"] == "source_asserts_completed"
        and (step["mode"] != "intake" or step["cue"] not in hosts[k]["action"]["evidence"])
        and set(hosts[k]["action"]["evidence"]).intersection(refs)
        for k in step["separate"]), "distinct predicate no longer separate")
    checked = _questions(record, keys, hosts, links)
    require(all(q["support"] == "well_supported" and not q.get("alternatives") for q in checked)
            and set(notes) <= {q["reasoning_ref"] for q in record["qualifications"]}
            and all(v.strip() for v in notes.values()), "competing or unattached assessment")
    if links:
        require(sid == "P207611" and len(links) == len(keys) == len(set(links)) == 8
                and "{kusz}ummu3" in " ".join(refs.values())
                and "2(gesz2) 1(u) 7(disz)" in " ".join(refs.values())
                and not re.search(rb"ba-ti|dab5|kiszib3|in-sum", original), "different attribution")
    allowed = {"associated_person", "document_party", "supervisor"}
    if ((sid == "P204778" and "da-a-mu na-gada" in refs.values())
            or (sid == "P378794" and "da-da dumu nam-ha-ni <na>-gada" in refs.values())):
        allowed.add("custodian")
    if sid == "P204078" and "i3-dab5" in refs.values():
        allowed.add("unclassified")
    anchors, changes = list(refs), []
    for pos, row in enumerate(step["states"]):
        host = hosts[row[0]]
        changes.append(_posting(host, row, step, index, text, sid))
        anchors.extend(host["evidence"] + host["action"]["evidence"])
        parties = host.get("participants") or []
        if links:
            require(row[1] == "receipt" and len(parties) == 1
                    and parties[0]["id"] == links[pos] and parties[0]["role"] == "recipient"
                    and set(parties[0]["evidence"]) <= set(host["evidence"]), "changed house label")
            changes.append((parties[0], "role", "associated_person", None))
        else:
            require(all(p["role"] in allowed for p in parties), "independent directional role")

    editor = RecordBuilder._for_edit(record, original, namespace=step["mode"])
    targets = [dict(record_id=obj["id"], field="/" + field) for obj, field, _, _ in changes]
    claim = editor.qualify(targets, "well_supported", ["meaning", "permitted_use"],
                           step["grounds"], list(dict.fromkeys(anchors)))
    for rid, replacement in notes.items():
        index[rid]["text"] = replacement
    edits = []
    for obj, field, result, ref in changes:
        edits.append(dict(id=obj["id"], field=field, prior=obj[field],
                          result=result, assessment=claim, anchor=ref))
        obj[field] = result
        if ref:
            obj["evidence"].append(ref)
    edits[0]["reasoning"] = list(notes)
    return edits
