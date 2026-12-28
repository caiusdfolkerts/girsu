"""Replay directly attached giri3 roles on specific, reviewed occurrences.

The caller verifies the exact predecessor digest independently. No role is
inferred from a free-standing token, and no new entry membership is inferred.
"""

import re

from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("intermediaries", key="mention")


def _step(record, index, literals, ref):
    name = index[ref]
    key, = name["evidence"]
    span, = index[key]["spans"]
    word = name["literal"]
    require(name["kind"] == "person" and literals[key] == word
            and span["token_end"] == span["token_start"] + 1
            and not any(k.startswith("character_") for k in span),
            f"{ref}: changed person or name span")
    broken = word.endswith("-[...]") and name["search_form"] is None
    require(broken or (word == name["search_form"] and not re.search(r"[?#<>!\[\]]", word)),
            f"{ref}: check the spelling or name hold")
    pairs = [(e, p) for e in record["entries"] for p in e.get("participants") or []
             if p["ref"] == ref]
    entries = [e["id"] for e, _ in pairs]
    links = [p["id"] for _, p in pairs]
    require(pairs and len(entries) == len(set(entries)) and len(links) == len(set(links)),
            f"{ref}: absent or duplicated party")
    evidence = pairs[0][1]["evidence"]
    require(all(e["part_id"] == name["part_id"] and p["role"] == "unclassified"
                and p.get("native_label") == "giri3" and p["evidence"] == evidence
                and not any(v["role"] == "intermediary" for v in e["participants"])
                for e, p in pairs), f"{ref}: changed or competing participant")
    spans = [s for k in evidence for s in index[k]["spans"]]
    require(len(spans) == len(evidence) and all(s["token_start"] == 0 for s in spans),
            f"{ref}: changed caption bounds")
    caption = [literals[k] for k in evidence]
    words = caption[0].split()
    if words[:1] == ["u3"]:
        words = words[1:]
    require(words[:1] == ["giri3"] and not re.search(r"[?#<>!]", " ".join(caption)),
            f"{ref}: missing or qualified marker")
    if spans[0]["line"] == span["line"]:
        require(words[1:2] == [word]
                and span["token_start"] == caption[0].split().index("giri3") + 1,
                f"{ref}: name no longer follows marker")
        require(len(caption) == 1 or (len(caption) == 2 and words[-1] == "u3"),
                f"{ref}: changed joint clause")
    else:
        # A second person is linked through u3, either at the end of the
        # first line or at the start of the second, even across a face break.
        require(len(caption) == 2, f"{ref}: missing second name")
        following = caption[1].split()
        joined = ((words[-1] == "u3" and following == [word])
                  or (len(words) == 2 and following[:2] == ["u3", word]))
        require(joined and spans[1]["line"] == span["line"]
                and span["token_start"] == following.index(word),
                f"{ref}: changed coordination")
    held = False
    for q in record["qualifications"]:
        for option in q.get("alternatives", {}).get("options", []):
            for assignment in option["assignments"]:
                target = assignment["target"]
                k, field = target["record_id"], target["field"]
                require(k not in links and k != ref
                        and not (k in entries and field.startswith("/participants")),
                        f"{ref}: competing party assignment")
        for target in q["targets"]:
            k, field = target["record_id"], target["field"]
            require(k not in links and not (k in entries and field.startswith("/participants")),
                    f"{ref}: participant already assessed")
            if k == ref:
                require(broken and field == "/search_form" and q["support"] == "unresolved"
                        and not q.get("alternatives"), f"{ref}: contested person")
                held = True
    require(not broken or held, f"{ref}: missing name hold")
    require(not any(rel.get("subject_id") == ref and rel.get("native_label") == "giri3"
                    for rel in record["relations"]), f"{ref}: duplicate native relation")
    return dict(mention=ref, name=word, line=spans[0]["line"], caption=caption,
                evidence=evidence, entries=entries, links=links,
                hosts=[e["evidence"] for e, _ in pairs])


def repair(record, plan, original):
    index = local_index(record)
    literals, _ = _witness(record["document"], original)
    require(plan and len({step["mention"] for step in plan}) == len(plan),
            "missing or repeated intermediary decision")
    refs = {step["mention"] for step in plan}
    require(refs == {p["ref"] for e in record["entries"] for p in e.get("participants") or []
                     if p.get("native_label") == "giri3"}, "changed intermediary set")
    # Complete all checks before changing a party, including in joint clauses.
    for step in plan:
        ref = step["mention"]
        require(step["reason"].strip() and
                {k: v for k, v in step.items() if k != "reason"}
                == _step(record, index, literals, ref), f"{ref}: changed intermediary evidence")
        require("giri_" + ref not in index, f"{ref}: occupied relation ID")
    require("reason_giri" not in index and "q_giri" not in index, "occupied assessment ID")
    edits, targets, evidence = [], [], []
    for step in plan:
        for key in step["links"]:
            party = index[key]
            edits.append(dict(id=key, prior=party.copy(), role="intermediary",
                              line=step["line"], reason=step["reason"]))
            del party["native_label"]
            party["role"] = "intermediary"
            targets.append(dict(record_id=key, field="/role"))
        rel = dict(id="giri_" + step["mention"], type="unclassified", subject_id=step["mention"],
                   scope_refs=list(step["entries"]), evidence=list(step["evidence"]),
                   native_label="giri3", value=dict(code="unclassified", native_term="giri3"))
        record["relations"].append(rel)
        edits.append(dict(id=rel["id"], prior=None, scope=rel["scope_refs"], reason=step["reason"]))
        targets.append(dict(record_id=rel["id"], field="/scope_refs"))
        evidence.extend(step["evidence"])
    reason = dict(id="reason_giri", text=" ".join(dict.fromkeys(step["reason"] for step in plan)),
                  premise_refs=[], evidence_refs=list(dict.fromkeys(evidence)))
    record["reasoning"].append(reason)
    record["qualifications"].append(dict(id="q_giri", reasoning_ref=reason["id"], targets=targets,
                                        impact=["meaning", "permitted_use"], support="well_supported"))
    return edits
