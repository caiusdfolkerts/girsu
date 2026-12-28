"""Replay reviewed external endings on individual personal and office keys."""

from .storage import decisions_for, require
from .validator import _witness, conservative_search_form, line_tokens, local_index


def decisions():
    return decisions_for("personal_keys", key="mention")


def _links(record, key):
    links = []
    for entry in record["entries"]:
        for participant in entry.get("participants") or ():
            if participant.get("ref") == key:
                links.append([participant["id"], participant["role"], entry["id"]])
    for rel in record["relations"]:
        for field in ("subject_id", "object_id"):
            if rel.get(field) == key:
                links.append([rel["id"], rel["type"] + "/" + field, rel.get("subject_id")])
    return links


def _check_clause(step, words, span, index, evidence):
    key, old = step["mention"], step["old"]
    label = step["clause"]
    start, end = span["token_start"], span["token_end"]
    roles = {role for _, role, _ in step["links"]}
    suffix = old.rsplit("-", 1)[-1]
    require(" ".join(words[start:end]) == step["literal"], f"{key}: changed token interval")
    if label == "paired":
        prefix, role = {
            "e": ([], "document_party"),
            "ka": (["sze"], "document_party"),
            "ra": (["geme2"], "unclassified/object_id"),
            "sze3": (["sag"], "unclassified"),
        }[suffix]
        preceding = words[:start]
        require(role in roles and (preceding[-1:] if prefix else preceding) == prefix
                and len(step["peers"]) == 1 and step["peers"][0][1] == step["new"],
                f"{key}: changed paired spelling or context")
    elif label == "parallel":
        require(suffix == "me" and words == ["dumu", step["literal"]]
                and "child_of/object_id" in roles and len(step["peers"]) == 2
                and all(literal == old for _, literal, _ in step["peers"]),
                f"{key}: changed parallel dumu clause")
    elif label == "plural":
        require(suffix == "me" and start == 1 and end == len(words)
                and conservative_search_form(words[0]) == "dumu", f"{key}: changed dumu clause")
        children = []
        for rel_id, role, subject in step["links"]:
            if role != "child_of/object_id":
                continue
            require(any(evidence[ref] == " ".join(words) for ref in index[rel_id]["evidence"]),
                    f"{key}: missing caption evidence")
            child = index[subject]
            if child["kind"] == "group":
                children.extend(child["group_members"])
            else:
                children.append(subject)
        require(len(set(children)) == len(children) >= 2
                and all(index[c]["kind"] == "person" for c in children)
                and children == step["children"], f"{key}: changed plural group")
    elif label == "source":
        require(suffix == "ta" and "source" in roles and start == 1
                and conservative_search_form(words[0]) == "ki", f"{key}: missing ki source")
    elif label in {"ma2", "inim", "mu"}:
        require(suffix == ("sze3" if label == "mu" else "ta") and end == len(words)
                and label in [conservative_search_form(w) for w in words[:start]]
                and (start == len(words) - 1 or "child_of/object_id" in roles)
                and (label != "mu" or step["peers"]), f"{key}: missing enclosing phrase")
    elif label == "receipt":
        require(suffix == "ke4" and ("recipient" in roles or "child_of/object_id" in roles)
                and (words[end:] == ["szu", "ba-[ti]"] or words[end:] == []
                     and any(tokens == ["szu", "ba-ti"] for _, tokens in step["lines"])),
                f"{key}: changed receipt construction")
    elif label == "elam":
        require(suffix == "me" and start == 1 and end == len(words)
                and conservative_search_form(words[0]) == "elam" and step["peers"]
                and "unclassified/object_id" in roles, f"{key}: changed collective caption")
    elif label == "office":
        require(step["kind"] == "unnamed_role_holder"
                and suffix in {"e", "ra", "ka", "me", "ta"}
                and ("title/subject_id" in roles or "associated_person" in roles),
                f"{key}: changed office context")
    else:
        require(label == "actor" and suffix == "ke4" and step["peers"]
                and "associated_person" in roles, f"{key}: changed actor")


def repair(record, plan, original):
    """Keep the original literal, roles, readings and every prior assessment."""
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    selected = {step["mention"] for step in plan}
    require(plan and len(plan) == len(selected), "missing or repeated personal decision")
    pending = []
    for step in plan:
        key, old, new = step["mention"], step["old"], step["new"]
        mention = index[key]
        anchor, = mention["evidence"]
        span, = index[anchor]["spans"]
        n = span["line"]
        require(mention in record["mentions"] and mention["kind"] == step["kind"]
                and mention["kind"] in {"person", "unnamed_role_holder"}
                and mention["literal"] == step["literal"] == evidence[anchor]
                and anchor == step["anchor"] and n == step["line"]
                and "character_start" not in span and mention["search_form"] == old
                and conservative_search_form(mention["literal"]) == old
                and old.rpartition("-")[0] == new and new and old != "tul2-ta"
                and "er11-ra" not in old and step["basis"].strip(),
                f"{key}: changed personal spelling or boundary")
        require(step["links"] and step["links"] == _links(record, key),
                f"{key}: changed local links")
        require(n in {line for line, _ in step["lines"]}
                and all(line_tokens(lines[line - 1]) == tokens for line, tokens in step["lines"]),
                f"{key}: changed source context")
        _check_clause(step, line_tokens(lines[n - 1]), span, index, evidence)
        refs = [anchor]
        checked = {key}
        for link, _, _ in step["links"]:
            refs.extend(index[link]["evidence"])
            checked.add(link)
        require(len(step["peers"]) == len({p[0] for p in step["peers"]}),
                f"{key}: repeated control")
        for peer, literal, ref in step["peers"]:
            other = index[peer]
            require(peer not in selected and other in record["mentions"]
                    and other["kind"] == mention["kind"] and other["search_form"] == new
                    and other["literal"] == evidence[ref] == literal and other["evidence"] == [ref]
                    and conservative_search_form(literal) in {old, new},
                    f"{key}: changed local spelling control")
            if step["clause"] == "parallel":
                peer_line = index[ref]["spans"][0]["line"]
                require(line_tokens(lines[peer_line - 1]) == ["dumu", old]
                        and sum(rel["type"] == "child_of" and rel.get("object_id") == peer
                                for rel in record["relations"]) >= 2,
                        f"{key}: changed plural controls")
            refs.append(ref)
            checked.add(peer)
        for child in step["children"]:
            refs.extend(index[child]["evidence"])
        qualifications = [q for q in record["qualifications"]
                          if any(t["record_id"] in checked for t in q["targets"])]
        require([q["id"] for q in qualifications] == step["claims"]
                and all(q["support"] == "well_supported" and not q.get("alternatives")
                        for q in qualifications), f"{key}: changed assessment or live alternative")
        claim, reason = "q_personal_" + key, "reason_personal_" + key
        require(claim not in index and reason not in index, f"{key}: repeated decision")
        text = (f"L{n} {step['literal']}. {step['basis']} "
                f"Exclude only the outer -{old.rsplit('-', 1)[-1]} for retrieval as {new}. "
                "The written occurrence and its reading conditions remain.")
        pending.append((key, old, new, list(dict.fromkeys(refs)), claim, reason, text))
    edits = []
    for key, old, new, refs, claim, reason, text in pending:
        index[key]["search_form"] = new
        record["qualifications"].append(dict(
            id=claim, targets=[dict(record_id=key, field="/search_form")],
            support="well_supported", impact=["meaning", "evidence_dependence"],
            reasoning_ref=reason))
        record["reasoning"].append(dict(id=reason, evidence_refs=refs, premise_refs=[], text=text))
        edits.append(dict(id=key, prior=old, new=new, assessment=claim))
    return edits
