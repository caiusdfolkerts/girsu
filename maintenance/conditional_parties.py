"""Keep a contingent role with its exact clause and any dependent action."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("conditional_parties", key="actor")


def binding(doc, ix, step):
    claims = [ix[key] for key in step["claims"]]
    notes = [ix[q["reasoning_ref"]] for q in claims]
    refs = {ref for note in notes for ref in note["evidence_refs"]}
    links = [ix[k] for k in step["links"]]
    return digest(encode([doc["source_id"], doc["source_version"],
                         {k: v for k, v in step.items() if k != "pin"}, claims, notes, links,
                         [ix[k] for k in sorted(refs)], ix[step["actor"]],
                         [ix[k].get("action") for k in step["entries"]]]))


def repair(record, plan, original):
    step, = plan
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(step["claims"] and set(step["claims"]) <= ix.keys(), "missing role assessment")
    claims = [ix[k] for k in step["claims"]]
    q = claims[0]
    note = ix[q["reasoning_ref"]]
    mode, actor, n = step["mode"], ix[step["actor"]], step["line"]
    words = line_tokens(lines[n - 1])
    parties = [(e, p) for e in record["entries"] for p in (e.get("participants") or [])
               if p["ref"] == actor["id"]]
    role = "intermediary" if mode == "carrier" else "recipient"
    require(mode in {"carrier", "palace", "receipt"} and n >= 1 and step["reason"].strip()
            and " ".join(words) == step["words"] and actor in record["mentions"]
            and binding(record["document"], ix, step) == step["pin"]
            and parties and [e["id"] for e, p in parties] == step["entries"]
            and [p["id"] for e, p in parties] == step["links"]
            and all(p["role"] == role and actor["part_id"] == e["part_id"] for e, p in parties)
            and all(c in record["qualifications"] and "null_reason" not in c
                    and "alternatives" not in c and c["support"] in {"ambiguous", "unresolved"}
                    and "meaning" in c["impact"] for c in claims),
            f"{n}: changed reading, party or prior assessment")
    entry, party = parties[0]
    ref = party["evidence"][-1]
    require(ref in note["evidence_refs"] and literal[ref] == step["words"] and
            ix[ref]["spans"] == [dict(line=n, token_start=0, token_end=len(words))],
            f"{n}: changed predicate anchor")
    targets = [dict(record_id=p["id"], field="/role") for e, p in parties]
    values = [role] * len(targets)
    if mode == "carrier":
        require(actor["kind"] == "person" and words[0] in {"[giri3]", "[giri3?]"}
                and words[1] == actor["literal"] and len(claims) == len(parties)
                and all(p["evidence"] == [ref] and claim["targets"] == [target]
                        and claim["support"] == "ambiguous"
                        and dict(ix[claim["reasoning_ref"]], id=note["id"]) == note
                        and claim["impact"] == q["impact"]
                        for (e, p), claim, target in zip(parties, claims, targets))
                and not any(set(step["claims"]) & set(z["premise_refs"]) for z in record["reasoning"])
                and all(sum(k["reasoning_ref"] == c["reasoning_ref"] for k in record["qualifications"]) == 1
                        for c in claims), f"{n}: not one disputed carrier marker")
    else:
        action = entry["action"]
        require(len(parties) == len(claims) == 1 and action["type"] == "receipt"
                and action["state"] == "source_asserts_completed", f"{n}: changed receipt")
        if mode == "palace":
            require(words == ["e2-gal", "ba-an-ku4?"] and actor["kind"] == "institution"
                    and actor["literal"] == "e2-gal" and q["support"] == "ambiguous"
                    and q["targets"] == [targets[0], dict(record_id="rel1", field="/value")]
                    and ix["rel1"]["subject_id"] == entry["id"]
                    and ix["rel1"]["native_label"] == "ba-an-ku4?"
                    and [literal[k] for k in action["evidence"]] == ["i3-dab5"]
                    and any(p["role"] == "recipient" and ix[p["ref"]]["kind"] == "person"
                            and action["evidence"][0] in p["evidence"] for p in entry["participants"]),
                    f"{n}: separate personal receipt missing")
        else:
            require(words == ["[szu", "ba]-ti"] and q["support"] == "unresolved"
                    and q["targets"] == [dict(record_id=entry["id"], field="/action"),
                                         dict(record_id=actor["id"], field="/search_form")]
                    and actor["literal"] == "[x-x?]-mu" and actor["kind"] == "person"
                    and action["evidence"] == [ref] and party["evidence"] == [*actor["evidence"], ref]
                    and any(p["role"] == "source" and literal[p["evidence"][0]] == "[ki] lugal-im-ru-a-ta"
                            for p in entry["participants"]), f"{n}: different surviving formula")
            targets = [dict(record_id=action["id"], field="/" + field)
                       for field in ("type", "state")] + targets
            values = [action["type"], action["state"], *values]
    require(not any(t in targets for c in record["qualifications"] if c not in claims for t in c["targets"])
            and not any(a["target"] in targets for c in record["qualifications"]
                        for opt in c.get("alternatives", {}).get("options", []) for a in opt["assignments"])
            and "opt_contingent_party" not in ix, f"{n}: competing choice")
    assignments = [dict(target=t, value=v) for t, v in zip(targets, values)]
    option = dict(id="opt_contingent_party", assignments=assignments)
    alternatives = dict(exhaustive=False, options=[option])
    editor = RecordBuilder._for_edit(record, original, namespace="contingent")
    if mode == "carrier":
        # Two applications of one queried sign are one decision.
        for other in claims[1:]:
            record["qualifications"].remove(other)
            record["reasoning"].remove(ix[other["reasoning_ref"]])
        q.update(targets=targets, alternatives=alternatives, null_reason="unresolved")
        note["text"] = step["reason"]
        qid = q["id"]
    else:
        if mode == "palace":
            q["targets"] = q["targets"][1:]
        qid = editor.qualify(targets, "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
                             step["reason"], list(note["evidence_refs"]), null_reason="unresolved",
                             alternatives=alternatives)
    for t in targets:
        ix[t["record_id"]][t["field"][1:]] = None
    editor.refresh()
    return [dict(id=qid, prior=step["claims"], assignments=assignments, actor=actor["id"])]
