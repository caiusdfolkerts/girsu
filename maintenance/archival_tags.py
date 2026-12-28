"""Reconcile reviewed tablet-basket labels with the V1 document index."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("archival_tags", key="document")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def _grounds(record, original, step):
    doc = record["document"]
    require(doc["id"] == step["document"] and doc["coverage"]["status"] == "complete"
            and doc["document_type"] == step["prior"] and step["prior"] in (None, "legal_record")
            and step["result"] == "other", "changed genre or coverage")
    literal, lines = _witness(doc, original)
    require(lines[2].strip() == "@object tag" and lines[4].strip() == "1. pisan-dub-ba",
            "expected original tag and basket heading")
    index = local_index(record)
    anchors = step["anchors"]
    refs = [key for key, _, _ in anchors]
    words = [word for _, _, word in anchors]
    require(len(set(refs)) == len(refs) and all(
        literal.get(key) == word and {s["line"] for s in index[key]["spans"]} == {n}
        and " ".join(line_tokens(lines[n - 1])) == word for key, n, word in anchors),
        "changed tag anchors")
    require("pisan-dub-ba" in words and ("i3-gal2" in words or "di til-la i3-gal2" in words),
            "missing heading or documentary presence")
    target = dict(record_id=doc["id"], field="/document_type")
    claims = [q for q in record["qualifications"] if target in q["targets"]]
    require(step["pin"] == binding(record, step) and step["text"].strip(),
            "changed tag assessment or predecessor")
    if step["prior"] == "legal_record":
        assessment = index[step["basis"]]
        reason = index[assessment["reasoning_ref"]]
        require(not claims and assessment["support"] == "well_supported"
                and assessment["targets"] == [dict(record_id=record["entries"][0]["id"], field="/kind")]
                and step["phrase"] in reason["text"] and "di til-la i3-gal2" in words
                and "di-ku5-bi-me" in words, "changed archival judgment label")
        return target, refs
    claim = index[step["claim"]]
    note = index[step["reason"]]
    require(claims == [claim] and claim["targets"] == [target] and claim["support"] == "unresolved"
            and claim["null_reason"] == "unresolved" and "alternatives" not in claim
            and claim["reasoning_ref"] == note["id"] and note["text"] == step["previous_text"]
            and not note["premise_refs"] and not note.get("supporting_evidence_refs")
            and set(note["evidence_refs"]) <= set(refs) and claim["id"] in doc["important_uncertainty"],
            "changed or competing tag assessment")
    require(encode(record).count(encode(claim["id"]).rstrip()) == 2 and
            encode(record).count(encode(note["id"]).rstrip()) == 2, "shared tag assessment")
    return target, refs


def repair(record, plan, original):
    require(len(plan) == 1, "expected one tag decision")
    step, = plan
    target, refs = _grounds(record, original, step)
    doc = record["document"]
    if step["prior"] is None:
        index = local_index(record)
        key = step["claim"]
        claim = index[key]
        claim["support"] = "well_supported"
        del claim["null_reason"]
        index[step["reason"]].update(text=step["text"], evidence_refs=refs)
    else:
        editor = RecordBuilder._for_edit(record, original, namespace="archival_tag")
        key = editor.qualify([target], "well_supported", ["meaning", "evidence_dependence"],
                             step["text"], refs)
    doc["document_type"] = "other"
    return [dict(id=doc["id"], prior=step["prior"], result="other", assessment=key)]
