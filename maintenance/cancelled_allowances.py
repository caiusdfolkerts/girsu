"""Withhold operative amounts for a wholly deleted ration line."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("cancelled_allowances", key="entry")


def repair(record, plan, original):
    require(len(plan) == 1, "expected one cancelled posting")
    step, = plan
    ev, lines = _witness(record["document"], original)
    ix = local_index(record)
    entry, claim, basis = (ix[step[key]] for key in ("entry", "claim", "basis"))
    reason, note = ix[claim["reasoning_ref"]], ix[basis["reasoning_ref"]]
    require(entry in record["entries"] and claim in record["qualifications"]
            and basis in record["qualifications"]
            and digest(encode([entry, claim, reason, basis, note])) == step["pin"],
            "changed posting or assessment")
    anchor, = entry["evidence"]
    n = step["line"]
    words = "<<2(disz) sila3 kasz 2(disz) sila3 ninda 2(disz) gin2 i3>>"
    require(ix[anchor]["spans"] == [dict(line=n, token_start=0, token_end=9)]
            and ev[anchor] == " ".join(line_tokens(lines[n - 1])) == words
            and lines[n].strip() == "#atfclean (#erased#)"
            and basis["targets"] == [dict(record_id=entry["id"], field="/action")]
            and basis["support"] == "well_supported" and anchor in note["evidence_refs"]
            and "cancelled reference" in note["text"] and entry["action"]["type"] == "reference",
            "expected whole-line deletion and existing cancellation assessment")
    amounts = entry["measurements"]
    ids = [m["id"] for m in amounts]
    require(len(ids) == 3 and claim["support"] == "unresolved"
            and claim["targets"] == [dict(record_id=ids[-1], field="/adopted/dimension")]
            and [q for q in record["qualifications"] if any(t["record_id"] in ids
                 for t in q["targets"])] == [claim]
            and sum(q["reasoning_ref"] == reason["id"] for q in record["qualifications"]) == 1
            and not any(reason["id"] in r["premise_refs"] for r in record["reasoning"]),
            "competing or shared assessment")
    edits = []
    for m, unit in zip(amounts, ("sila3", "sila3", "atf:gin2"), strict=True):
        term, = m["expression"]["terms"]
        require(m["evidence"] == [anchor] and m["adopted"]["components"] == {unit: "2"}
                and term["unit"] == unit and term["number"] == "2" and not term.get("deleted")
                and ev[term["evidence"][0]] == "2(disz)", "changed operand")
        edits.append(dict(id=m["id"], prior=m["adopted"], term=term["id"], claim=claim["id"]))
    for m in amounts:
        term, = m["expression"]["terms"]
        term["evidence"].append(anchor)
        term["deleted"] = True
        m["adopted"] = None
    claim["targets"] = [dict(record_id=key, field="/adopted") for key in ids]
    claim["reading_marks"] = [dict(evidence_ref=anchor, condition="editorial_deletion")]
    reason.update(evidence_refs=note["evidence_refs"].copy(), premise_refs=[note["id"]],
                  text="The deletion encloses all three provisions on this line. The written "
                       "two sila3 of beer, two sila3 of bread and two gin2 of oil survive only "
                       "as cancelled terms. None contributes to the expenditure. The physical "
                       "dimension of the oil denomination remains open.")
    return edits
