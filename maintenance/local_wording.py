"""Contradictions between copied explanations and their local witnesses."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("local_wording", key="reason")


def binding(record, index, step):
    claim = index[step["claim"]]
    keys = [step["reason"], *step["entries"], *(t["record_id"] for t in claim["targets"])]
    return digest(encode([record["document"]["source_version"], claim, [index[k] for k in keys],
                          [index[ref] for ref, _, _ in step["anchors"]],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _animal(entry, claim, line, text):
    item, grain = entry["items"]
    count, rate = entry["measurements"]
    require(claim["targets"] == [dict(record_id=item["id"], field="/type_id")]
            and item["type_id"] in {"sheep", "lamb", "ox", "unclassified"}
            and entry["action"]["type"] == "assessment"
            and count["subject_ref"] == item["id"] and count["function"] == "amount"
            and count["expression"]["rule"] == "entity_count"
            and rate["function"] == "rate" and rate["subject_ref"] == grain["id"]
            and rate["adopted"]["population_ref"] == item["id"]
            and "la2" not in line and "Ten-minus" not in text, "changed animal scope")
    terms = count["expression"]["terms"]
    require(all(t["op"] == "add" for t in terms), "unexpected signed count")
    if count["adopted"] is None:
        require([t["number"] for t in terms] == ["120", None] and "[...]" in line
                and "full count remains unknown" in text, "lost count must stay open")
    else:
        require(len(terms) == 1 and terms[0]["number"] == count["adopted"]["components"]["count"]
                and terms[0]["number"] is not None, "changed count")


def _textile(entries, claim, lines):
    items = [i for e in entries for i in e["items"]]
    require({t["record_id"] for t in claim["targets"]} == {i["id"] for i in items}
            and all("tug2" in line and "3(disz)-kam" not in line for line in lines),
            "changed textile references")
    if len(entries) == 2:
        require(all(e["measurements"][0]["adopted"]["components"] == {"count": "1"}
                    and e["items"][0]["type_id"] == "textile"
                    and "grade" not in e["items"][0]["attributes"] for e in entries)
                and all("[...]" in line and "-kam" not in line for line in lines),
                "expected two incomplete garment descriptions")
    else:
        wool, garment = items
        mass, = entries[0]["measurements"]
        require(wool["native_term_id"] == "atf:siki" and garment["type_id"] == "textile"
                and mass["subject_ref"] == wool["id"] and mass["adopted"]["dimension"] == "mass"
                and ("grade" in garment["attributes"]) == ("4(disz)-kam" in lines[0]),
                "changed wool mass or grade")


def _rate(entries, claim, lines):
    posting, counterpart = entries
    count, rate = posting["measurements"]
    other, = counterpart["measurements"]
    require(claim["targets"] == [dict(record_id=rate["id"], field="/adopted")]
            and rate["function"] == "rate" and rate["adopted"]["population_ref"] == count["subject_ref"]
            and rate["adopted"]["denominator"]["components"] == {"count": "1"}
            and other["function"] == "amount" and "sila3" not in lines[1],
            "changed rate or counterpart")
    recap, detail = (posting, counterpart) if posting["kind"] == "total" else (counterpart, posting)
    require(recap["kind"] == "total" and detail["kind"] == "detail"
            and detail["measurements"][0]["id"] in recap["membership"]["member_measurement_ids"],
            "changed account membership")


def _check(record, index, literal, step):
    key = step["reason"]
    reason, claim = index[key], index[step["claim"]]
    refs = [ref for ref, _, _ in step["anchors"]]
    require(reason in record["reasoning"] and reason["text"] == step["prior"]
            and not reason["premise_refs"] and not reason.get("supporting_evidence_refs")
            and [q for q in record["qualifications"] if q["reasoning_ref"] == key] == [claim]
            and claim["support"] == "well_supported" and "alternatives" not in claim,
            f"{key}: changed or shared assessment")
    require(refs and len(set(refs)) == len(refs) and refs[:len(reason["evidence_refs"])] == reason["evidence_refs"]
            and all(literal.get(ref) == word and {s["line"] for s in index[ref]["spans"]} == {n}
                    for ref, n, word in step["anchors"]), f"{key}: changed original witness")
    require(step["text"].strip() and step["text"] != step["prior"]
            and step["pin"] == binding(record, index, step), f"{key}: changed explanation or context")
    entries = [index[k] for k in step["entries"]]
    require(all(e in record["entries"] and e["evidence"][0] in refs for e in entries),
            f"{key}: changed posting")
    if "recap rate overlaps" in step["prior"]:
        require(len(refs) == 2 and refs == [e["evidence"][0] for e in entries],
                f"{key}: changed rate witnesses")
        _rate(entries, claim, [literal[k] for k in refs])
        return reason, refs
    require(refs == reason["evidence_refs"], f"{key}: extra evidence")
    if "Ten-minus1" in step["prior"]:
        require(len(entries) == len(refs) == 1, f"{key}: unexpected animal witness")
        _animal(entries[0], claim, literal[refs[0]], step["text"])
    else:
        require("ordinal3/4" in step["prior"] and "ordinal3/4" not in step["text"],
                f"{key}: unexpected textile explanation")
        _textile(entries, claim, [literal[e["evidence"][0]] for e in entries])
    return reason, refs


def repair(record, plan, original):
    literal, _ = _witness(record["document"], original)
    index = local_index(record)
    require(plan and len(plan) == len({step["reason"] for step in plan}), "empty or duplicate notes")
    checked = [_check(record, index, literal, step) for step in plan]
    edits = []
    for (reason, refs), step in zip(checked, plan, strict=True):
        edits.append(dict(id=reason["id"], claim=step["claim"]))
        reason.update(text=step["text"], evidence_refs=refs)
    return edits
