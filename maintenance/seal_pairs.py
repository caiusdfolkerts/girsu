"""Join the two occurrences in a documented name and filiation or office pair."""

import re
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("seal_pairs", group="names")


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)

    def at(obj):
        return sorted({s["line"] for ref in obj["evidence"] for s in index[ref]["spans"]})

    def words(n):
        return line_tokens(lines[n - 1])

    body, owner, *parents = [index[k] for k in plan["names"]]
    name, other = plan["words"]
    parts = {p["id"]: p["kind"] for p in record["document"]["parts"]}
    require(len(parents) in {0, 2} and len(set(plan["names"])) == len(plan["names"])
            and parts[body["part_id"]] in {"tablet", "envelope", "block"}
            and parts[owner["part_id"]] == "seal", "expected a body and an attached seal")
    require(name != other and not re.search(r"[<>!#?\[\]]", name + other), "marked or competing readings")
    labels = [name, name] + [other] * len(parents)
    people = [body, owner, *parents]
    for person, label in zip(people, labels):
        require(person in record["mentions"] and person["kind"] == "person"
                and person["literal"] == person["search_form"] == label and len(at(person)) == 1,
                "changed documentary name")
    require(all(m in people or m["search_form"] not in labels for m in record["mentions"]),
            "competing mention")

    seal, *kin = [index[k] for k in plan["relations"]]
    require([z for z in record["relations"] if z["type"] == "seal_owner"] == [seal]
            and seal["subject_id"] == owner["id"] and seal["object_id"] == owner["part_id"],
            "changed or competing seal owner")
    party = index[plan["party"]]
    require(party["role"] == "document_party" and party["ref"] == body["id"]
            and any(party in (e.get("participants") or ()) for e in record["entries"]),
            "changed documentary attribution")
    a, b = at(body)[0], at(owner)[0]
    require(words(a)[:2] == ["kiszib3", name] and words(b)[0] == name
            and sum("kiszib3" in line for line in lines) == 1, "changed documentary wording")

    basis = [*people, seal, party, *kin]
    if plan["title"]:
        title = index[plan["title"]]
        require(title["type"] == "title" and title["subject_id"] == owner["id"]
                and title["value"] == plan["title_value"], "changed seal title")
        basis.append(title)
    groups = [["local_seal_owner", body, owner]]
    if parents:
        for rel, child, parent in zip(kin, [body, owner], parents, strict=True):
            require(rel in record["relations"] and rel["type"] == "child_of"
                    and rel["subject_id"] == child["id"] and rel["object_id"] == parent["id"]
                    and child["part_id"] == parent["part_id"], "changed filiation")
        c, d = (at(p)[0] for p in parents)
        require((a <= c <= a + 1 or c == a + 2 and lines[a].strip() == "@reverse")
                and b < d <= b + 2 and words(d)[:2] == ["dumu", other]
                and "dumu " + other in " ".join(words(a) + ([] if a == c else words(c))),
                "missing repeated filiation")
        groups.append(["local_seal_parent", *parents])
    else:
        require(not kin and plan["title"] and other != "dub-sar", "missing distinguishing office")
        office = index[plan["body_title"]]
        require(office["type"] == "title" and office["subject_id"] == body["id"]
                and office["value"] == title["value"] and office["value"]["native_term"] == other
                and other in " ".join(words(a))
                and any(other in " ".join(words(n)) for n in at(title) if b < n <= b + 2),
                "missing repeated office")
        basis.append(office)
    refs = plan["refs"]
    require(set(refs) == {ref for z in basis for ref in z["evidence"]} and plan["basis"].strip()
            and [[n, lines[n - 1]] for n in sorted({p for z in basis for p in at(z)})] == plan["lines"],
            "changed name or documentary context")
    keys = {z["id"] for z in basis if not parents or z.get("type") != "title"}
    require(all(q["support"] == "well_supported" or not any(t["record_id"] in keys for t in q["targets"])
                for q in record["qualifications"]), "disputed attachment")
    existing = [z for z in record["relations"] if z["type"] == "local_coreference"
                and set(z.get("members") or ()) & keys]
    targets, edits = [], []
    prior = plan["prior"]
    if prior:
        require(parents and existing == [index[prior]]
                and set(index[prior]["members"]) == {body["id"], owner["id"]}, "changed owner group")
        groups.pop(0)
        target = dict(record_id=prior, field="/members")
        if not any(target in q["targets"] for q in record["qualifications"]):
            targets.append(target)
    else:
        require(not existing, "existing local group")
    qid, reason = "q_local_seal_pair", "reason_local_seal_pair"
    require(qid not in index and reason not in index, "existing seal comparison")
    for key, left, right in groups:
        require(key not in index, "existing correspondence")
        members = [left["id"], right["id"]]
        record["relations"].append(dict(id=key, type="local_coreference", members=members, evidence=refs))
        targets.append(dict(record_id=key, field="/members"))
        edits.append(dict(id=key, members=members, assessment=qid))
    record["qualifications"].append(dict(id=qid, targets=targets, reasoning_ref=reason,
                                         support="well_supported", impact=["meaning", "evidence_dependence"]))
    record["reasoning"].append(dict(id=reason, text=plan["basis"], evidence_refs=refs, premise_refs=[]))
    return edits
