"""Reconcile a separately reviewed whole-tablet reading with the V1 index."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index, line_tokens


def decisions():
    return decisions_for("document_index", key="document")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def _receipt(record, index, anchors, lines, literal):
    entries = record["entries"]
    require(len(entries) == 1 and entries[0]["kind"] == "detail", "expected one detail entry")
    entry = entries[0]
    action = entry["action"]
    require(action["type"] == "receipt" and action["state"] == "source_asserts_completed"
            and len(entry["measurements"]) == 1 and len(entry["items"]) == 1, "changed receipt")
    require(len(record["document"]["parts"]) == 1 and
            [n for _, n, _ in anchors] == [n for n, line in enumerate(lines, 1) if line[:1].isdigit()],
            "missing whole-tablet context")
    refs = {ref for ref, _, _ in anchors}
    require(set(entry["measurements"][0]["evidence"]) <= refs, "changed measure")
    predicate, = action["evidence"]
    words = {ref: word for ref, _, word in anchors}
    require(literal[predicate] == "szu ba-ti"
            and any(n == index[predicate]["spans"][0]["line"] and word.endswith("szu ba-ti")
                    for _, n, word in anchors)
            and sum(word.endswith("szu ba-ti") for word in words.values()) == 1,
            "changed predicate")
    roles = {}
    for link in entry["participants"]:
        if link.get("ref") and index[link["ref"]]["kind"] == "person":
            roles.setdefault(link["role"], []).append(link)
    for role in ("source", "recipient"):
        require(len(roles.get(role, [])) == 1 and any(index[k]["spans"][0]["line"] in {n for _, n, _ in anchors}
                    for k in roles[role][0]["evidence"]),
                "missing named receipt party")
    source = roles["source"][0]
    require(any(words.get(ref, "").startswith("ki ") and words[ref].endswith("-ta")
                for ref in source["evidence"]), "missing source clause")


def _grounds(record, index, step, lines, literal):
    anchors = step["anchors"]
    words = [word for _, _, word in anchors]
    result = step["result"]
    if result == "receipt":
        _receipt(record, index, anchors, lines, literal)
    elif result == "letter":
        entry, = record["entries"]
        require(words[:2] == ["lu2-{d}nin-szubur-ra", "u3-na-a-du11"]
                and words[-2:] == ["3(asz) sze gur-a-bi", "szu ha-ab-bar-re"]
                and entry["action"]["state"] == "intended"
                and entry["action"]["evidence"] == [anchors[-1][0]]
                and any(p["role"] == "document_party" and p["evidence"] == [a[0] for a in anchors[:2]]
                        for p in entry["participants"]), "changed letter address or command")
    elif result == "account":
        require(len(record["entries"]) > 1 and (any(w.startswith("nig2-ka9") for w in words)
                or ("mu-kux(DU)" in words and "zi-ga" in words and
                    sum(w.startswith("szunigin ") for w in words) >= 2)), "missing account structure")
    else:
        require(result == "personnel_list" and len(record["entries"]) > 1
                and all(w.startswith("1(disz) ") for w in words[:4])
                and sum(w.startswith("szunigin ") and "gurusz" in w for w in words) >= 2
                and "gub-ba" in words[-1] and "kikken2" in words[-1], "changed personnel list")


def repair(record, plan, original):
    require(len(plan) == 1, "expected one genre decision")
    step, = plan
    doc = record["document"]
    require(doc["id"] == step["document"] and doc["document_type"] is None
            and doc["coverage"]["status"] == "complete", "expected complete unindexed document")
    literal, lines = _witness(doc, original)
    index = local_index(record)
    target = dict(record_id=doc["id"], field="/document_type")
    claim = index[step["claim"]]
    note = index[step["reason"]]
    require([q for q in record["qualifications"] if target in q["targets"]] == [claim]
            and claim["targets"] == [target] and claim["support"] == "unresolved"
            and claim["null_reason"] == "unresolved" and "alternatives" not in claim
            and claim["reasoning_ref"] == note["id"] and note["text"] == step["prior"]
            and not note["premise_refs"] and not note.get("supporting_evidence_refs")
            and claim["id"] in doc["important_uncertainty"], "changed genre hold")
    require(encode(record).count(encode(claim["id"]).rstrip()) == 2 and
            encode(record).count(encode(note["id"]).rstrip()) == 2, "shared genre assessment")
    refs = [key for key, _, _ in step["anchors"]]
    require(len(set(refs)) == len(refs) and set(note["evidence_refs"]) <= set(refs)
            and all(literal.get(key) == word and {s["line"] for s in index[key]["spans"]} == {n}
                    and " ".join(line_tokens(lines[n - 1])) == word
                    for key, n, word in step["anchors"]), "changed genre anchors")
    require(step["text"].strip() and step["text"] != step["prior"]
            and step["pin"] == binding(record, step), "changed reading or predecessor")
    _grounds(record, index, step, lines, literal)
    doc["document_type"] = step["result"]
    claim["support"] = "well_supported"
    del claim["null_reason"]
    note.update(text=step["text"], evidence_refs=refs)
    return [dict(id=doc["id"], prior=None, result=step["result"], assessment=claim["id"])]
