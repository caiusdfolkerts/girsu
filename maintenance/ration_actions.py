"""One grain issue or return for each separately reviewed personnel basis.

The written total has complete membership through the single count-times-
rate calculation. Keep that chain, all metadata and both documentary rows.
Only the identical completed action and copied source link on the personnel
row are withdrawn. The dispatcher checks the entire predecessor hash.
"""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("ration_actions", key="id")


# Reviewed order, rate text, counterpart, completed predicate and source clause.
_PANELS = {
    "P128570": (["2(u) 6(disz) gurusz 2(asz) sze gur lugal-ta"], "sze-bi 5(u) 2(asz) gur",
                9, "bi2-ib2-gi4-me", "return", "ki a-tu-ta", "26", "52"),
    "P133094": (["2(gesz'u) erin2 2(ban2) sze-ta"], "sze-bi 1(gesz2) 2(u) gur",
                10, "ba-zi", "issue", "ki lu2-usz-gi-na-ta", "1200", "80"),
    "P133759": (["4(gesz2) 1(u) 6(disz) erin2", "2(barig) 3(ban2) sze-ta"], "sze-bi 2(gesz2) 8(asz) gur",
                14, "ba-zi", "issue", "[...]-ta", "256", "128"),
}


def _plan(record, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    sid = record["document"]["source_id"]
    require(sid in _PANELS and record["document"]["coverage"]["status"] == "complete", "different source")
    words, caption, line, verb, kind, source, number, gur = _PANELS[sid]
    basis, grain = record["entries"][:2]
    require(basis["id"] == "e1" and basis["kind"] == "detail" and grain["id"] == "e2"
            and grain["kind"] == "total" and basis["part_id"] == grain["part_id"]
            and [i["type_id"] for i in basis["items"]] == ["personnel", "barley"]
            and [i["type_id"] for i in grain["items"]] == ["barley"]
            and [literal[k] for k in basis["evidence"]] == words
            and [literal[k] for k in grain["evidence"]] == [caption]
            and [" ".join(line_tokens(x)) for x in lines[4:5 + len(words)]] == words + [caption],
            "changed workforce or grain statement")
    count, rate = basis["measurements"]
    total, = grain["measurements"]
    result = ix["measure4"]
    require(count["function"] == total["function"] == result["function"] == "amount"
            and count["subject_ref"] == basis["items"][0]["id"]
            and count["adopted"]["components"] == {"count": number}
            and rate["function"] == "rate" and rate["subject_ref"] == basis["items"][1]["id"]
            and rate["adopted"]["population_ref"] == count["subject_ref"]
            and rate["adopted"]["denominator"]["components"] == {"count": "1"}
            and total["subject_ref"] == grain["items"][0]["id"]
            and total["adopted"]["components"] == {"gur": gur}
            and result["subject_ref"] == rate["subject_ref"]
            and result["derivation"] == dict(id="calc1", mode="calculate", operation="multiply",
                                               input_measurement_ids=[count["id"], rate["id"]])
            and [e["kind"] for e in record["entries"] if result in (e.get("measurements") or [])]
            == ["calculation"]
            and grain["membership"] == dict(id="membership1", state="complete",
                                             member_measurement_ids=["measure4"],
                                             target_measurement_ref=total["id"]),
            "changed count, rate or complete membership")
    economic = {count["id"], rate["id"], total["id"], result["id"], "membership1"}
    supports = [q for q in record["qualifications"] if any(t["record_id"] in economic
                for t in q["targets"])]
    require(all(q["support"] == "well_supported" and "alternatives" not in q for q in supports)
            and {(rate["id"], "/adopted/population_ref"), (rate["id"], "/adopted/denominator"),
                 (result["id"], "/derivation"), ("membership1", "/member_measurement_ids")}
            <= {(t["record_id"], t["field"]) for q in supports for t in q["targets"]},
            "held or unassessed economic premise")
    keep = grain.get("action")
    drop = basis.get("action")
    require(keep and keep["type"] == kind and keep["state"] == "source_asserts_completed"
            and drop == dict(keep, id="action1") and keep["id"] == "action2"
            and [e["id"] for e in record["entries"] if e.get("action")] == ["e1", "e2"]
            and [literal[k] for k in keep["evidence"]] == [verb]
            and [z["line"] for k in keep["evidence"] for z in ix[k]["spans"]] == [line],
            "different completed predicate")

    def sources(entry):
        return [p for p in entry.get("participants") or [] if p["role"] == "source"]

    require(len(sources(basis)) == len(sources(grain)) == 1, "changed source role")
    old, new = sources(basis)[0], sources(grain)[0]
    require(old == dict(new, id=old["id"]) and old["ref"]
            and [literal[k] for k in old["evidence"]] == [source], "different source")
    prior = "q2" if kind == "return" else None
    relevant = {old["id"], new["id"], drop["id"], keep["id"]}
    matched = [q for q in record["qualifications"] if any(t["record_id"] in relevant or
               (t["record_id"] in ("e1", "e2") and t["field"].split("/")[1] in ("action", "participants"))
               for t in q["targets"])]
    require([q["id"] for q in matched] == ([prior] if prior else []) and
            all(q["support"] == "well_supported" and "alternatives" not in q and
                q["targets"] == [dict(record_id=k, field="/type") for k in ("action1", "action2")]
                for q in matched), "competing or changed role or action assessment")
    raw = encode(record)
    require(raw.count(encode(old["id"]).rstrip()) == 1
            and raw.count(encode(drop["id"]).rstrip()) == 1 + len(matched), "other reference")
    refs = basis["evidence"] + grain["evidence"] + keep["evidence"] + new["evidence"]
    claims = matched + supports
    binding = digest(encode([basis, grain, result, claims, [ix[q["reasoning_ref"]] for q in claims],
                             [ix[k] for k in refs]]))
    return dict(id=keep["id"], copied=drop["id"], role=old["id"], source=new["id"], prior=prior,
                evidence=refs, binding=binding)


def repair(record, plan, original):
    require(plan and len(plan) == 1 and plan[0] == _plan(record, original), "changed grain scope")
    step, = plan
    basis = record["entries"][0]
    ix = local_index(record)
    basis.pop("action")
    basis["participants"].remove(ix[step["role"]])
    if not basis["participants"]:
        del basis["participants"]
    if step["prior"]:
        ix[step["prior"]]["targets"].remove(dict(record_id=step["copied"], field="/type"))
    sid = record["document"]["source_id"]
    text = {
        "P128570": ("The 26 workers and their two-gur portions supply the basis of the written 52 gur. "
                    "The palace return follows the allotment. Keep one return of grain with the A-tu source. "
                    "The workforce line records no further return of workers or grain."),
        "P133094": ("The 1,200 erin2 and the two-ban portion are the basis of the written 80 gur. "
                    "One ba-zi follows the grain and its ki source. Keep that issue on the grain total. "
                    "The personnel count and rate give the basis for this amount and create no second issue."),
        "P133759": ("The 256 erin2 and the stated portion precede a single 128-gur grain total. "
                    "The one ba-zi applies to this grain. The workforce and its rate supply the basis, "
                    "with no separate issue of workers. The source name remains lost."),
    }[sid]
    editor = RecordBuilder._for_edit(record, original, namespace="ration_action")
    target = dict(record_id=step["id"], field="/state")
    claim = editor.qualify([target], "well_supported", ["meaning", "permitted_use"], text,
                           step["evidence"], premise_refs=["membership1", "measure4"])
    return [dict(id=step["id"], assessment=claim, copied=step["copied"], role=step["role"])]
