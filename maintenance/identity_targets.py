"""Attach existing source-local explanations to the member lists they justify.

Each joint assessment was reviewed against the whole witness. The checks
below bind those choices to the original reasons and the distinct written
occurrences. They never decide identity from a repeated search form.
"""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("identity_targets", key="assessment")


def _pin(record, ix, key, assess):
    q = ix[key]
    reason = ix[q["reasoning_ref"]]
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and not {"alternatives", "null_reason"}.intersection(q)
            and {"meaning", "evidence_dependence"}.intersection(q["impact"])
            and reason in record["reasoning"] and reason["text"].strip(),
            "absent or conditional assessment")
    require(assess and len(set(assess)) == len(assess), "empty or duplicate targets")
    links = [ix[k] for k in assess]
    names = []
    for z in links:
        require(z in record["relations"] and z["type"] == "local_coreference"
                and len(set(z["members"] or [])) >= 2, "absent or held local group")
        names.extend(z["members"])
    require(len(names) == len(set(names)), "overlapping groups in one assessment")
    members = [ix[k] for k in names]
    require(all(m in record["mentions"] and m["kind"] and m["search_form"] for m in members),
            "held designation")
    protected = set(assess + names)
    for other in record["qualifications"]:
        for target in other["targets"]:
            if target["record_id"] in protected:
                require(other["support"] == "well_supported" and "alternatives" not in other
                        and target["field"] != "/members", "held or already assessed")
    def points(refs):
        return {(sp["line"], pos) for ref in refs for sp in ix[ref]["spans"]
                for pos in range(sp["token_start"], sp["token_end"])}
    covered = points(reason["evidence_refs"])
    require(all(m["evidence"] and points(m["evidence"]) <= covered for m in members),
            "reason misses an occurrence")
    refs = {ref for obj in links + members for ref in obj["evidence"]}
    refs.update(reason["evidence_refs"])
    return digest(encode([record["document"]["source_version"], q, reason, links,
                          members, [ix[k] for k in sorted(refs)]]))


def repair(record, plan, original):
    _witness(record["document"], original)
    ix = local_index(record)
    changes = []
    seen = set()
    for step in plan:
        key, assess = step["assessment"], step["assess"]
        require(key not in seen and seen.isdisjoint(assess)
                and _pin(record, ix, key, assess) == step["pin"],
                "different joint identity assessment")
        seen.update([key, *assess])
        targets = [dict(record_id=k, field="/members") for k in assess]
        changes.append(dict(id=assess[0], assessment=key, targets=targets))
    for edit in changes:
        ix[edit["assessment"]]["targets"].extend(edit["targets"])
    return changes
