"""Remove a single sex attribution from a total explicitly combining both classes."""

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("mixed_stock", key="item")


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    step, = plan
    key, entry = step["item"], index[step["entry"]]
    item, amount = index[key], index[step["measure"]]
    ref, first, n = step["designation"], step["first"], step["line"]
    words = line_tokens(lines[n - 1])
    require(n > 0 and words == step["words"] and words[0] == "szunigin-ba"
            and words[4:] == ["ab2", "gu4", "hi-a"]
            and index[ref]["spans"] == [dict(line=n, token_start=4, token_end=7)]
            and index[first]["spans"] == [dict(line=n, token_start=4, token_end=5)]
            and evidence[ref] == "ab2 gu4 hi-a" and evidence[first] == "ab2",
            f"{key}: changed mixed caption")
    require(entry in record["entries"] and entry["kind"] == "total"
            and entry["items"] == [item] and item["type_id"] == "unclassified"
            and item["designation"] == [ref] and item["native_term_id"] == "atf:ab2%20gu4%20hi-a"
            and item.get("attributes") == dict(sex=dict(value="atf:ab2", evidence=[first]))
            and entry["measurements"] == [amount] and amount["subject_ref"] == key
            and amount["function"] == "amount" and amount["adopted"]["components"] == {"count": "196"},
            f"{key}: changed total or attribute")
    group = entry["membership"]
    require(group["state"] == "complete" and group["target_measurement_ref"] == amount["id"]
            and group["member_measurement_ids"] == step["members"] and len(step["members"]) == 7
            and len(set(step["members"])) == 7, f"{key}: changed membership")
    for mid, count, head in zip(step["members"], ("113", "18", "10", "9", "12", "18", "16"),
                                ("ab2", "ab2", "ab2", "ab2", "gu4", "ab2", "gu4"), strict=True):
        m = index[mid]
        child = index[m["subject_ref"]]
        sex = child["attributes"]["sex"]
        require(m["function"] == "amount" and m["adopted"]["components"] == {"count": count}
                and sex["value"] == "atf:" + head and len(sex["evidence"]) == 1
                and evidence[sex["evidence"][0]] == head,
                f"{key}: changed constituent class")
    claims = []
    for q in record["qualifications"]:
        targets = list(q["targets"])
        for opt in q.get("alternatives", {}).get("options", []):
            targets.extend(a["target"] for a in opt["assignments"])
        for target in targets:
            if target["record_id"] in (key, group["id"]):
                expected = "/type_id" if target["record_id"] == key else "/member_measurement_ids"
                require(target["field"] == expected and q["support"] == "well_supported"
                        and "alternatives" not in q, f"{key}: dependent or disputed field")
                claims.append(q["id"])
    require(claims == step["claims"] and len(claims) == 2 and step["reason"].strip(),
            f"{key}: changed assessments")
    prior = item.pop("attributes")["sex"]
    return [dict(id=key, prior=prior, reason=step["reason"])]
