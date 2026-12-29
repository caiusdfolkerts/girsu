"""Preserve a reviewed local association independently of uncertain group extent."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("group_associations", key="group", group="rows")


def _prepare(record, ix, literals, step):
    key, qid = step["group"], step["claim"]
    group, claim = ix[key], ix[qid]
    members = step["members"]
    target = dict(record_id=key, field="/group_members")
    require(group in record["entries"] and group["kind"] == "group"
            and group["group_members"] == members and members
            and claim in record["qualifications"] and claim["support"] == "ambiguous"
            and target in claim["targets"] and claim["alternatives"]["exhaustive"] is False,
            f"{key}: changed group or assessment")
    # Compatibility only. The positive association needs its own source evidence.
    choices = [[a["value"] for a in opt["assignments"] if a["target"] == target]
               for opt in claim["alternatives"]["options"]]
    require(all(len(c) == 1 and c[0] and set(members) <= set(c[0]) for c in choices)
            and any(set(members) < set(c[0]) for c in choices),
            f"{key}: incompatible membership proposal")
    refs = step["evidence"]
    require(step["reason"].strip() and refs
            and set(refs) <= (set(ix[claim["reasoning_ref"]]["evidence_refs"])
                               | set(group.get("action", {}).get("evidence", [])))
            and all(literals[ref] == phrase and {s["line"] for s in ix[ref]["spans"]} == {line}
                    for ref, (line, phrase) in refs.items()), f"{key}: changed local evidence")
    parties = [p["person"] for p in step["links"]]
    require(parties and len(set(parties)) == len(parties)
            and all(a["ref"] not in parties for a in group.get("participants", []))
            and not any(t["record_id"] == key and t["field"] == "/participants"
                        for q in record["qualifications"] for t in q["targets"]),
            f"{key}: existing or disputed participant")
    if step["kind"] == "attendants":
        require(len(parties) == 1 and ix[parties[0]]["kind"] == "collective"
                and ix[parties[0]]["literal"] == "gab2-us2-me" and len(members) == 4
                and group["items"][0]["type_id"] == "sheep"
                and all(ix[m] in record["entries"] and ix[m]["part_id"] == group["part_id"]
                        and any(a["ref"] == parties[0] and a["role"] == "associated_person"
                                for a in ix[m]["participants"]) for m in members),
                f"{key}: changed collective or attendant rows")
    else:
        require(parties == members and all(ix[p]["kind"] == "person" for p in parties),
                f"{key}: different local occurrences")
        if step["kind"] == "journey":
            require(len(parties) == 1 and group["action"]["type"] in {"other", "reference"}
                    and set(group["action"]["evidence"]) & set(step["links"][0]["refs"])
                    and any(literals[k].split()[-1] in {"gen-na", "gen-na#", "gen-na-me", "du-ni"}
                            for k in group["action"]["evidence"] if k in step["links"][0]["refs"]), f"{key}: changed motion clause")
        else:
            require(step["kind"] == "roster" and len(parties) == 3
                    and [a["role"] for a in group["participants"]] == ["intermediary"] * 2
                    and [literals[k].split()[0] for k in group["evidence"]] == ["giri3", "u3"],
                    f"{key}: changed intermediary pair")
        role = "beneficiary" if step["kind"] == "journey" else "associated_person"
        require(all(any(e["part_id"] == group["part_id"] and e.get("measurements")
                        and any(a["ref"] == who and a["role"] == role
                                for a in e.get("participants") or [])
                        for e in record["entries"] if e["id"] != key) for who in parties),
                f"{key}: missing local posting")
    pending = []
    for link in step["links"]:
        who, evidence = ix[link["person"]], link["refs"]
        require(who in record["mentions"] and who["part_id"] == group["part_id"]
                and len(evidence) == len(set(evidence)) and set(evidence) <= set(refs)
                and set(evidence).intersection(group["evidence"])
                and all(any(span["line"] == refs[ref][0] and who["literal"] in literals[ref].split()
                            for ref in evidence)
                        for ev in who["evidence"] for span in ix[ev]["spans"]),
                f"{key}: detached association")
        pending.append(dict(id=f"link_local_{key}_{who['id']}", ref=who["id"],
                            role="associated_person", evidence=list(evidence)))
    require(all(k not in ix for k in ["q_local_" + key, "reason_local_" + key,
                                       *(p["id"] for p in pending)]), f"{key}: duplicate decision")
    return group, pending


def repair(record, plan, original):
    rows = plan["rows"]
    require(len(rows) == 1 and plan["pin"] == digest(encode([record, rows])),
            "changed group decision or predecessor")
    literals, _ = _witness(record["document"], original)
    step, = rows
    group, links = _prepare(record, local_index(record), literals, step)
    key = step["group"]
    why, qid = "reason_local_" + key, "q_local_" + key
    group.setdefault("participants", []).extend(links)
    anchors = sorted(step["evidence"], key=lambda k: (step["evidence"][k][0], k))
    record["reasoning"].append(dict(id=why, evidence_refs=anchors,
                                    premise_refs=[], text=step["reason"]))
    targets = [dict(record_id=p["id"], field=path) for p in links for path in ("/ref", "/role")]
    record["qualifications"].append(dict(
        id=qid, support="well_supported", reasoning_ref=why, targets=targets,
        impact=["meaning", "evidence_dependence", "permitted_use"]))
    return [dict(id=p["id"], group=key, person=p["ref"], assessment=qid) for p in links]
