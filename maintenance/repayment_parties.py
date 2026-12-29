"""Preserve the named party to an explicit repayment clause at its adopted scope."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("repayment_parties", key="cue")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def _correspondence(record, step, ix, lines):
    """Keep the repeated designation without deciding the disputed dumu reading."""
    plan = step["correspondence"]
    q, note, rel = ix["q_local_basis1"], ix["reason_local_basis1"], ix["rel3"]
    require(record["document"]["source_id"] == "P108448"
            and step["actor"] == "m1" and "q_local_basis1" in step["basis"]
            and q in record["qualifications"] and q["reasoning_ref"] == note["id"]
            and q["targets"] == [dict(record_id="rel3", field="/members")]
            and note in record["reasoning"] and note["text"] == plan["prior"]
            and note["evidence_refs"] == ["ev10", "ev24", "ev15", "ev12"]
            and note["premise_refs"] == [] and plan["revised"].strip()
            and rel in record["relations"] and rel == dict(id="rel3", type="local_coreference",
                    members=["m1", "m5"], evidence=["ev10", "ev12"]),
            "changed correspondence or reasoning")
    require(lines[8].strip() == "@reverse" and [" ".join(line_tokens(lines[i]))
            for i in (7, 9, 10, 11)] == ["ur-{d}lamma dumu me-luh-ha", "su-su-dam",
            "kiszib3 ur-e2-ninnu dumu du-du", "mu ur-{d}lamma dumu me-luh-ha-sze3"]
            and ix["rel4"] == dict(id="rel4", type="on_behalf_of", subject_id="m3",
                    object_id="m5", evidence=["ev15", "ev12"], scope_refs=["entry1"]),
            "different obligation or agency clause")
    for qid, rid, person, complement in (("q4", "rel1", "m1", "m2"),
                                          ("q7", "rel5", "m5", "m6")):
        held = ix[qid]
        relation = ix[rid]
        require(held in record["qualifications"] and held["support"] == "ambiguous"
                and held["targets"] == [dict(record_id=rid, field="/type")]
                and relation in record["relations"] and relation["type"] == "unclassified"
                and relation["native_label"] == "dumu" and relation["subject_id"] == person
                and relation["object_id"] == complement and ix[complement]["kind"] is None,
                "changed uncertainty of the dumu phrase")
    return note


def _check(record, step, original):
    doc = record["document"]
    require(step["pin"] == binding(record, step)
            and doc["source_version"]["sha256"] == digest(original)
            and step["reason"].strip(), "changed witness, predecessor or decision")
    ix = local_index(record)
    text, lines = _witness(doc, original)
    name, cue, actor = step["name"], step["cue"], step["actor"]
    first, last = step["lines"]
    words = line_tokens(lines[first - 1])
    require(first > 0 and last in (first + 1, first + 2)
            and (last == first + 1 or lines[first].strip() == "@reverse")
            and line_tokens(lines[last - 1]) == ["su-su-dam"]
            and text[cue] == "su-su-dam" and text[name] == " ".join(words)
            and ix[cue]["spans"] == [dict(line=last, token_start=0, token_end=1)]
            and ix[name]["spans"] == [dict(line=first, token_start=0, token_end=len(words))]
            and sum(line_tokens(row).count("su-su-dam") for row in lines) == 1
            and not set(text[name]) & set("?#!*[]<>")
            and words[0] not in {"kiszib3", "giri3", "ki", "mu", "dumu"},
            "different or contested repayment formula")
    party = ix[actor]
    part = ix[party["part_id"]]
    require(part["kind"] in {"tablet", "block"}
            and any(a["start"] <= first < last < a["end"] for a in part["line_ranges"]),
            "different part or crossing a witness boundary")
    if party in record["mentions"]:
        require(party["kind"] == "person" and party["literal"] in {words[0], words[0].removesuffix("-ke4")}
                and party["search_form"] and len(words) in {1, 3}
                and (len(words) == 1 or words[1] == "dumu"), "different person or filiation")
        members = [party]
    else:
        require(party in record["entries"] and party["kind"] == "group"
                and party["evidence"] == [name] and len(words) == 3 and words[1] == "u3"
                and len(party["group_members"]) == 2, "different joint party")
        members = [ix[k] for k in party["group_members"]]
        require([m["literal"] for m in members] == [words[0], words[2]], "changed group order")
    for m in members:
        require(m in record["mentions"] and m["kind"] == "person" and m["part_id"] == party["part_id"]
                and {z["line"] for k in m["evidence"] for z in ix[k]["spans"]} == {first},
                "different party occurrence")
    entries = [e for e in record["entries"] if cue in (e.get("action") or {}).get("evidence", [])]
    require(entries and [e["id"] for e in entries] == step["entries"], "changed scope")
    links = []
    for e in entries:
        a = e["action"]
        require(e["part_id"] == party["part_id"] and a["type"] in {"return", "obligation"}
                and a["state"] in {"owed", "intended"} and set(a["evidence"]) <= {name, cue},
                "changed stage or extent")
        primary = [p for p in e["participants"] if p["ref"] == actor]
        require(len(primary) == 1 and primary[0]["role"] == "document_party"
                and "native_label" not in primary[0]
                and not any("kiszib" in text[k] for k in primary[0]["evidence"]),
                "missing or different role")
        links.extend(primary)
    require([p["id"] for p in links] == step["links"], "changed participant set")
    basis = [ix[k] for k in step["basis"]]
    require(basis or words[-1].endswith("-ke4"), "no prior reading or explicit agent ending")
    for q in basis:
        note = ix[q["reasoning_ref"]]
        require(q in record["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q and {name, cue} <= set(note["evidence_refs"]),
                "detached or disputed basis")
    if not words[-1].endswith("-ke4"):
        require(any(step["phrase"] in ix[q["reasoning_ref"]]["text"] for q in basis)
                and step["phrase"], "unsupported named repayment party")
    if step.get("panel"):
        rel = ix[step["panel"]]
        require(rel in record["relations"] and rel["type"] == "unclassified"
                and {name, cue} <= set(rel["evidence"])
                and {e["id"] for e in entries} <= {rel["subject_id"], *rel["scope_refs"]},
                "changed account panel")
    protected = {actor, *(m["id"] for m in members), *step["links"], *(e["action"]["id"] for e in entries)}
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["record_id"] in protected:
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and target["field"] not in {"/role", "/native_label"},
                        "competing assessment")
            require(target["record_id"] not in step["entries"]
                    or not target["field"].startswith(("/participants", "/action")),
                    "prior host assessment")
        for opt in q.get("alternatives", {}).get("options", []):
            require(not any(a["target"]["record_id"] in protected for a in opt["assignments"]),
                    "competing branch")
    refs = list(dict.fromkeys([*step["context"], name, cue]))
    require(all(k in text for k in refs), "missing local evidence")
    require(("correspondence" in step) == (doc["source_id"] == "P108448"),
            "missing or extraneous correspondence")
    note = _correspondence(record, step, ix, lines) if "correspondence" in step else None
    return links, refs, note


def repair(record, plan, original):
    require(len(plan) == 1, "one repayment clause per source")
    step, = plan
    links, refs, note = _check(record, step, original)
    editor = RecordBuilder._for_edit(record, original, namespace="repayment_party")
    targets = []
    for link in links:
        link.update(role="unclassified", native_label="su-su-dam")
        link["evidence"] = list(dict.fromkeys([*link["evidence"], step["name"], step["cue"]]))
        targets.extend(dict(record_id=link["id"], field=f) for f in ("/role", "/native_label"))
    claim = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           step["reason"], refs, premise_refs=step["basis"])
    event = dict(id=step["cue"], links=step["links"], assessment=claim)
    if note is not None:
        note["text"] = step["correspondence"]["revised"]
        event["correspondence"] = note["id"]
    return [event]
