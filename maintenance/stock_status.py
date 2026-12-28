"""Omit duplicate livestock statuses while retaining the written class and age."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("stock_status", key=0)


_HEADS = {"gu4": "ox", "ab2": "unclassified", "udu": "sheep", "ansze": "donkey",
          "dur3": "donkey", "eme3": "donkey"}
_AGES = {"1(disz)", "1(disz)!", "2(disz)", "amar ga", "mu 1(asz)", "mu 2(asz)",
         "mu 3(asz)", "mu 1(asz)+[2(asz)]", "[mu] 1(asz)", "[mu 3(asz)]",
         "mu [2(asz)]", "mu# 2(asz)"}
_STATUS = "/attributes/status/value"
_AGE = "/attributes/age_class/value"


def _assessment(record, index, key, claim):
    found = []
    for q in record["qualifications"]:
        options = [a["target"] for option in q.get("alternatives", {}).get("options", [])
                   for a in option["assignments"]]
        for target in q["targets"] + options:
            if target["record_id"] != key:
                continue
            field = target["field"]
            require(q["support"] == "well_supported" and "alternatives" not in q
                    and field in ("/type_id", _AGE, "/attributes/sex/value", _STATUS),
                    f"{key}: competing interpretation")
            if field == _STATUS:
                found.append(q["id"])
    require(found == ([claim] if claim else []), f"{key}: changed status assessment")
    if not claim:
        return None, None
    q = index[claim]
    reason = index[q["reasoning_ref"]]
    require(q["targets"] == [dict(record_id=key, field=f) for f in (_STATUS, "/type_id")]
            and not q.get("reading_marks") and not q.get("null_reason")
            and reason["evidence_refs"] == index[key]["designation"]
            and not reason.get("supporting_evidence_refs") and not reason["premise_refs"]
            and all(z["reasoning_ref"] != reason["id"] or z is q for z in record["qualifications"])
            and all(reason["id"] not in z["premise_refs"] for z in record["reasoning"]),
            f"{key}: shared animal interpretation")
    return q, reason


def _check(record, index, evidence, lines, step):
    key, n, start, label, claim, pin = step
    item = index[key]
    attrs = item["attributes"]
    status = attrs["status"]
    name, = item["designation"]
    ref, = status["evidence"]
    sid = record["document"]["source_id"]
    head, _, suffix = label.partition(" ")
    noun = head.strip("[]#")
    end = start + len(label.split())
    tokens = line_tokens(lines[n - 1])
    q, reason = _assessment(record, index, key, claim)
    require(pin == digest(encode([sid, step[:-1], tokens, item, q, reason])),
            f"{key}: changed livestock review")
    expected = "unclassified" if noun == "gu4" and suffix == "amar ga" else _HEADS.get(noun)
    require(1 <= n <= len(lines) and start >= 0 and expected and item["type_id"] == expected
            and set(attrs) <= {"age_class", "sex", "status"}
            and evidence[ref] == " ".join(tokens[start:end]) == label
            and index[ref]["spans"] == [dict(line=n, token_start=start, token_end=end)]
            and item["native_term_id"] == native_term_id([name], evidence)
            and status["value"] == native_term_id([ref], evidence),
            f"{key}: changed animal or descriptor")
    age = attrs.get("age_class")
    if suffix:
        require(suffix in _AGES and age and noun != "udu"
                and (end == len(tokens) or (sid == "P110858" and n == 217
                     and tokens[end:] == ["sag", "eme3-sze3"]))
                and (name == ref or (sid == "P204325" and suffix == "amar ga"
                     and evidence[name] == head and index[name]["spans"] == [
                         dict(line=n, token_start=start, token_end=start + 1)])),
                f"{key}: independent class or changed designation")
        age_ref, = age["evidence"]
        require(evidence[age_ref] == suffix and age["value"] == native_term_id([age_ref], evidence)
                and index[age_ref]["spans"] == [dict(line=n, token_start=start + 1, token_end=end)],
                f"{key}: missing independent age")
    else:
        require(not claim and name == ref and (head in {"udu", "[udu", "[udu]", "gu4", "ansze"}
                or (head == "dur3" and sid == "P362056" and n == 6 and attrs.get("sex") == status))
                and not (set(tokens[end:]) & {"su-ga", "su-su", "nu-su", "gesz-sze3", "hi-a"}),
                f"{key}: distinct animal class")
        if age:
            age_ref, = age["evidence"]
            require(age["value"] in ("1", "2", "3") and evidence[age_ref] == age["value"] + "(disz)"
                    and index[age_ref]["spans"] == [dict(line=n, token_start=end, token_end=end + 1)],
                    f"{key}: changed class ordinal")
    return item, q, reason, suffix


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    require(len({step[0] for step in plan}) == len(plan) > 0, "missing or repeated livestock status")
    checked = [_check(record, index, evidence, lines, step) for step in plan]
    edits = []
    for item, q, reason, suffix in checked:
        key = item["id"]
        prior = item["attributes"].pop("status")
        if not item["attributes"]:
            del item["attributes"]
        if q:
            marked_age = any(c in suffix for c in "[#!")
            if marked_age:
                q["targets"][0]["field"] = _AGE
            else:
                q["targets"].pop(0)
            label = evidence[prior["evidence"][0]]
            reason["text"] = (
                f"The marked wording {label} supports the recorded livestock classification. "
                "Keep the exact reading with its editorial marks. The separate age class "
                "does not establish an age in years or add animals to the count.")
        edits.append(dict(item=key, prior=prior["value"], retained=q["id"] if q else None))
    return edits
