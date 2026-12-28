"""Align action stages with the stated presence, stock or prior-account reading."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("stated_conditions", key="claim")


# Exact evidence tuples identify the reviewed readings, never a corpus-wide verb rule.
_READINGS = {
    (("other", "i3-gal2"),): ("documentary presence", "stated"),
    (("reference", "pisan-dub-ba", "i3-gal2"),
     ("reference", "ma2-u4-zal-la")): ("presence of field records", "stated"),
    (("status", "4(asz) 4(barig) sze nig2-gal2-la"),): ("stored grain", "stated"),
    (("status", "tusz-a"),): ("records his presence", "stated"),
    (("reference", "dub nig2-ka9-ak", "mu gu-za {d}en-lil2-la2 ba-dim2"),):
        ("earlier account behind the principal", "referenced"),
}


def binding(index, claim, entries):
    note = index[claim["reasoning_ref"]]
    anchors = sorted(set(note["evidence_refs"]).union(
        *(e["action"]["evidence"] for e in entries)))
    return digest(encode([claim, note, [(e["id"], e["action"]) for e in entries],
                          [index[k] for k in anchors]]))


def repair(record, plan, original):
    require(len(plan) == 1, "expected one assessment")
    step, = plan
    index = local_index(record)
    lit, _ = _witness(record["document"], original)
    claim = index[step["claim"]]
    entries = [index[k] for k in step["entries"]]
    require(claim in record["qualifications"] and claim["support"] == "well_supported"
            and "permitted_use" in claim["impact"] and "alternatives" not in claim
            and entries and all(e in record["entries"] and e.get("action") for e in entries)
            and step["pin"] == binding(index, claim, entries), "changed statement or reading")
    note = index[claim["reasoning_ref"]]
    words = tuple((e["action"]["type"], *(lit[k] for k in e["action"]["evidence"]))
                  for e in entries)
    require(words in _READINGS, "unexpected predicate")
    phrase, state = _READINGS[words]
    require(phrase in note["text"], "different interpretation")
    additions, changes = [], []
    for e in entries:
        a = e["action"]
        require(a["state"] == "source_asserts_completed"
                and all(k in note["evidence_refs"] or
                        (lit[k] == "tusz-a" and any(lit[x] == "udu ur4-de3 tusz-a"
                         and index[x]["spans"][0]["line"] == index[k]["spans"][0]["line"]
                         for x in note["evidence_refs"])) for k in a["evidence"]),
                "predicate no longer covered")
        target = dict(record_id=a["id"], field="/state")
        nested = dict(record_id=e["id"], field="/action/state")
        require(not any(t in (target, nested, dict(record_id=e["id"], field="/action"))
                        for q in record["qualifications"] if q != claim for t in q["targets"]),
                "competing stage assessment")
        if target not in claim["targets"] and nested not in claim["targets"]:
            additions.append(target)
        changes.append(dict(id=a["id"], prior=a["state"], result=state, claim=claim["id"]))
    claim["targets"].extend(additions)
    for e in entries:
        e["action"]["state"] = state
    return changes
