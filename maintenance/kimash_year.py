"""Recover the written first mu in an assessed two-part Kimash year key."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("kimash_year", key="date")


def repair(record, plan, original):
    require(len(plan) == 1, "expected one year")
    step, = plan
    ix = local_index(record)
    doc = record["document"]
    ev, lines = _witness(doc, original)
    key, ref, n = step["date"], step["anchor"], step["line"]
    date, q = ix[key], ix[step["claim"]]
    note = ix[q["reasoning_ref"]]
    target = dict(record_id=key, field="/year_formula")
    label = "mu us2-sa ki-masz{ki} mu us2-sa-a-bi"
    require(date in doc["dates"] and date["kind"] == "calendar"
            and date["year_formula"] == label[3:] and "occurrence" not in date
            and ref in date["evidence"] and ref in note["evidence_refs"]
            and ix[ref]["spans"] == [dict(line=n, token_start=0, token_end=5)]
            and ev[ref] == " ".join(line_tokens(lines[n - 1])) == label,
            "changed Kimash clause")
    require([a for a in record["qualifications"] if target in a["targets"]] == [q]
            and q["support"] == "well_supported" and "alternatives" not in q
            and not any(key in (d.get("start_ref"), d.get("end_ref"), d.get("base_ref"))
                        for d in doc["dates"])
            and digest(encode([date, q, note])) == step["pin"], "changed year assessment")
    date["year_formula"] = label
    return [dict(id=key, line=n, prior=label[3:], result=label, claim=q["id"])]
