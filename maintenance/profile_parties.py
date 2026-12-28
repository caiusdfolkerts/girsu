"""Index the explicit person served by paired, individually scoped allowance rates."""

import re
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("profile_parties", key="claim")


def repair(record, plan, original):
    ix = local_index(record)
    text, src = _witness(record["document"], original)
    step, = plan
    basis = ix[step["claim"]]
    reason = ix[basis["reasoning_ref"]]
    evidence = list(reason["evidence_refs"])
    require(basis["support"] == "well_supported" and step["reason"].strip()
            and any(text[k] == "sze-ba siki ba" for k in evidence)
            and any(text[k].startswith("sze-bi ") for k in evidence)
            and any(text[k].startswith("siki-bi ") for k in evidence),
            "Missing dual allowance controls")
    targets = {(t["record_id"], t["field"], q["id"]) for q in record["qualifications"]
               if q["support"] == "well_supported" for t in q["targets"]}
    qualified = {t["record_id"] for q in record["qualifications"] for t in q["targets"]}
    owners = {p["id"]: e for e in record["entries"] for p in e.get("participants", [])}
    links = []
    binding = [basis, reason]
    for key in step["links"]:
        e = owners[key]
        p = ix[key]
        name = ix[p["ref"]]
        purpose = ix[e["purposes"][0]["ref"]]
        row, = p["evidence"]
        span, = ix[row]["spans"]
        label = text[row]
        require(e["kind"] == "group" and e["participants"] == [p]
                and e["action"]["type"] == "reference" and p["role"] == "unclassified"
                and key not in qualified and p["native_label"] == label
                and name["kind"] == "person" and name["search_form"]
                and name["part_id"] == e["part_id"] and name["literal"] == text[name["evidence"][0]]
                and label == " ".join(line_tokens(src[span["line"] - 1]))
                and re.fullmatch(r"1\((?:asz@c|asz|disz)\) [1-4]\(ban2\) (?:5\(disz\) )?"
                                 r"[1-4]\(disz\) (?:1/2\(disz\) )?" + re.escape(name["literal"])
                                 + r"(?: dumu-ni)?", label), f"{key}: changed one-person posting")
        person, grain, wool = e["items"]
        count, capacity, mass = e["measurements"]
        require(person["type_id"] == "personnel" and person["designation"] == name["evidence"]
                and count["subject_ref"] == person["id"] and count["function"] == "amount"
                and count["adopted"]["components"] == {"count": "1"}
                and grain["type_id"] == "barley" and wool["native_term_id"] == "atf:siki-bi"
                and purpose["category"] == "subsistence" and purpose["entity_refs"] == [name["id"]]
                and purpose["native_term"] == "sze-ba siki ba"
                and e["purposes"][0]["evidence"] == [row, *purpose["evidence"]]
                and all(k in evidence for k in purpose["evidence"]), f"{key}: changed party or purpose")
        for item, rate, claim in [(grain, capacity, step["grain"]), (wool, mass, step["wool"])]:
            require(rate["function"] == "rate" and rate["subject_ref"] == item["id"]
                    and rate["adopted"]["population_ref"] == person["id"]
                    and rate["adopted"]["denominator"] == count["adopted"]
                    and (item["id"], "/type_id", basis["id"]) in targets
                    and (rate["id"], "/adopted", claim) in targets,
                    f"{key}: changed rate assignment")
        links.append(p)
        binding.append([p, name, purpose, e["items"], count["adopted"], capacity["adopted"], mass["adopted"]])
        evidence.append(row)
    require(links and len(links) == len(set(step["links"])) and digest(encode(binding)) == step["pin"],
            "Changed allowance profiles")
    editor = RecordBuilder._for_edit(record, original, namespace="profile_party")
    for p in links:
        p["role"] = "beneficiary"
        del p["native_label"]
    q = editor.qualify([dict(record_id=p["id"], field="/role") for p in links], "well_supported",
                       ["meaning", "evidence_dependence", "permitted_use"], step["reason"], evidence)
    return [dict(links=step["links"], role="beneficiary", assessment=q)]
