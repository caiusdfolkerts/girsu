"""Preserve local field references on specified hired-work postings."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("wage_fields", key="work")


def binding(doc, ix, row):
    basis = [ix[row[k]] for k in ("area", "work", "place", "purpose")]
    return digest(encode([doc["source_id"], doc["source_version"], basis,
                          [ix[k] for k in row["refs"] + row["context"]],
                          {k: v for k, v in row.items() if k != "pin"}]))


def _check(record, row, ix, lines):
    area, work, place, purpose = (ix[row[k]] for k in ("area", "work", "place", "purpose"))
    a, w, p = row["lines"]
    refs = row["refs"]
    require(w == a + 1 and (p == w + 1 or p == w + 2 and lines[w].strip() == "@column 2")
            and row["text"].strip() and binding(record["document"], ix, row) == row["pin"],
            "changed field panel")
    words = [line_tokens(lines[n - 1]) for n in (a, w, p)]
    require(len(refs) == 3 and all(tok and ix[k]["spans"] == [
        dict(line=n, token_start=0, token_end=len(tok))]
        for n, k, tok in zip((a, w, p), refs, words)), "incomplete field witnesses")
    phrase = " ".join(words[1]).replace("#", "")
    require("GAN2" in words[0] and any(x.endswith("-ta") for x in words[0])
            and (" a2 hun-ga2" in phrase or " a2 lu2 hun-ga2" in phrase)
            and words[2][0].replace("#", "") == "a-sza3"
            and area in record["entries"] and area["kind"] == "detail"
            and area["evidence"] == refs[:1] and any(
                m["function"] == "amount" and (m["adopted"] or {}).get("dimension") == "area"
                for m in area["measurements"]), "changed field or hire construction")
    require(place in record["mentions"] and place["kind"] == "place"
            and place["part_id"] == work["part_id"] == area["part_id"]
            and area.get("places") == [dict(id=row["link"], role="reference_location",
                                               ref=place["id"], evidence=refs[2:])]
            and all(s["line"] == p for k in place["evidence"] for s in ix[k]["spans"]),
            "changed local field assignment")
    require(work in record["entries"] and work["kind"] == "detail"
            and "places" not in work and work["evidence"] == refs[1:2]
            and len(work["measurements"]) == 1 and work["measurements"][0]["function"] == "amount"
            and purpose["category"] == "remuneration" and any(
                v["ref"] == purpose["id"] for v in work["purposes"])
            and not any(work["id"] in (z.get("scope_refs") or ())
                        and refs[2] in z["evidence"] for z in record["relations"]),
            "different or already assigned work")
    lid = "wage_field_" + work["id"]
    require(not {lid, "q_" + lid, "reason_" + lid}.intersection(ix), "duplicate field decision")
    return lid


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len({step["work"] for step in plan}) == len(plan), "missing or repeated wage")
    ids = [_check(record, step, ix, lines) for step in plan]
    events = []
    for lid, step in zip(ids, plan):
        key, place, refs = step["work"], step["place"], step["refs"]
        ix[key]["places"] = [dict(id=lid, role="reference_location", ref=place, evidence=refs[2:])]
        record["qualifications"].append(dict(id="q_" + lid, support="well_supported",
            targets=[dict(record_id=lid, field="/ref")], reasoning_ref="reason_" + lid,
            impact=["meaning", "evidence_dependence", "permitted_use"]))
        record["reasoning"].append(dict(id="reason_" + lid, text=step["text"],
                                          evidence_refs=refs + step["context"], premise_refs=[]))
        events.append(dict(id=lid, work=key, place=place))
    return events
