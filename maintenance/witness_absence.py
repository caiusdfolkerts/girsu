"""Separate a failure to produce witnesses from the completed ruling that follows."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("witness_absence", key="entry")


def repair(record, plan, original):
    require(len(plan) == 1, "expected one witness clause")
    step, = plan
    ev, _ = _witness(record["document"], original)
    ix = local_index(record)
    entry, final, q = (ix[step[key]] for key in ("entry", "ruling", "claim"))
    action, ruling, reason = entry["action"], final["action"], ix[q["reasoning_ref"]]
    require(record["document"]["document_type"] == "legal_record"
            and entry in record["entries"] and final in record["entries"]
            and q in record["qualifications"] and q["support"] == "well_supported"
            and "permitted_use" in q["impact"] and "alternatives" not in q
            and digest(encode([entry, final, q, reason])) == step["pin"],
            "changed legal posting or assessment")
    refs = action["evidence"]
    words = [ev[k] for k in refs]
    require(action["type"] == ruling["type"] == "other"
            and action["state"] == ruling["state"] == "source_asserts_completed"
            and [ev[k] for k in ruling["evidence"]][-1] == "ba-ne-gi-in"
            and ix[refs[-1]]["spans"][0]["line"] == step["line"]
            < ix[ruling["evidence"][-1]]["spans"][0]["line"]
            and action["native_label"] == words[-1] and set(refs) <= set(reason["evidence_refs"]),
            "expected distinct witness statement and confirmation")
    state = dict(record_id=action["id"], field="/state")
    nested = dict(record_id=entry["id"], field="/action/state")
    require(not any(t in (state, nested, dict(record_id=entry["id"], field="/action"))
                    for claim in record["qualifications"] if claim != q for t in claim["targets"]),
            "competing stage assessment")
    if words == ["lu2-inim-ma-bi nu-mu-da-de6"]:
        require(q["targets"] == [dict(record_id=action["id"], field="/type"),
                                 dict(record_id=entry["id"], field="/participants")]
                and "mu-bi-sze3" in [ev[k] for k in reason["evidence_refs"]]
                and "did not bring" in reason["text"], "changed nonproduction clause")
        q["targets"].append(state)
    else:
        require(words == ["nin-ku3-zu# lu2-inim#-ma ama-gi4-gi8-ni# gar#-ra",
                          "nu-mu-da#-de6-ma-a-sze3"] and q["targets"] == [nested]
                and "failure to bring" in reason["text"]
                and "mu-kux(DU) nu-mu-kux(DU)" in [ev[k] for k in reason["evidence_refs"]],
                "changed conditional witness requirement")
    action["state"] = "stated"
    return [dict(id=action["id"], claim=q["id"], prior="source_asserts_completed",
                 result="stated", ruling=ruling["id"])]
