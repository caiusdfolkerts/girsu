"""Separate cattle target clauses and sheep feeding categories from age classes."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("livestock_ages", key=0)


_FEED = {"gu4": None, "udu": None, "sag-udu": "sag-udu", "sag-udu#": "sag-udu#",
         "udu us2": "us2", "udu lu2-iri": "lu2-iri", "udu lu2-[iri]": "lu2-[iri]"}
_TARGETS = {"gu4-gesz sag [gu4 2(disz)]-sze3#": "rel102", "gu4-gesz sag-gu4 2(disz)-sze3": "rel294"}
_AGE = "/attributes/age_class/value"


def _binding(record, index, step, tokens):
    key, entry, n, start, label, status, claim, rel = step
    claims = [[q, index[q["reasoning_ref"]]] for q in record["qualifications"]
              if any(t["record_id"] in (key, rel) for t in q["targets"])]
    return digest(encode([record["document"]["source_id"], step, tokens, index[key],
                          index[rel] if rel else None, claims]))


def _check(record, index, evidence, lines, step):
    key, entry, n, start, label, status, claim, rel, pin = step
    sid = record["document"]["source_id"]
    item = index[key]
    attrs = item["attributes"]
    name, = item["designation"]
    end = start + len(label.split())
    tokens = line_tokens(lines[n - 1])
    require(1 <= n <= len(lines) and start > 0 and item in index[entry]["items"]
            and pin == _binding(record, index, step[:-1], tokens)
            and item["native_term_id"] == native_term_id([name], evidence)
            and attrs.get("age_class") == dict(value=item["native_term_id"], evidence=[name])
            and label == evidence[name] == " ".join(tokens[start:end])
            and index[name]["spans"] == [dict(line=n, token_start=start, token_end=end)],
            f"{key}: changed age, subject or source line")

    if sid == "P110741":
        require(item["type_id"] == "ox" and end == len(tokens) and status is None and not claim
                and (label == "gu4-gesz" or label in _TARGETS) and rel == _TARGETS.get(label)
                and (set(attrs) == {"age_class"} or attrs.get("status", {}).get("value") == "atf:ri-ri-ga"),
                f"{key}: unsupported ox class")
        if rel:
            target = index[rel]
            ref, = target["evidence"]
            require(target["subject_id"] == entry and target["type"] == "unclassified"
                    and target["value"]["native_term"] == target["native_label"] == evidence[ref]
                    and evidence[ref] == label.split(" ", 1)[1]
                    and index[ref]["spans"] == [dict(line=n, token_start=start + 1, token_end=end)],
                    f"{key}: detached target clause")
    else:
        require(sid == "P132763" and not rel and label in _FEED and status == _FEED[label]
                and set(attrs) == {"age_class"} and item["type_id"] == ("ox" if label == "gu4" else "sheep")
                and any(m["function"] == "rate" and (m.get("adopted") or {}).get("population_ref") == key
                        for m in index[entry]["measurements"]),
                f"{key}: changed animal or ration scope")

    fields, target_claims = [], []
    for q in record["qualifications"]:
        options = [a["target"] for option in q.get("alternatives", {}).get("options", [])
                   for a in option["assignments"]]
        for t in q["targets"] + options:
            if t["record_id"] not in (key, rel):
                continue
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    f"{key}: disputed classification")
            if t["record_id"] == rel:
                require(t["field"] == "/value", f"{key}: competing target interpretation")
                target_claims.append(q["id"])
            elif t["field"] == _AGE:
                require(status and q["targets"] == [dict(record_id=key, field=f)
                                                   for f in ("/type_id", _AGE)],
                        f"{key}: independent age assessment")
                fields.append(q["id"])
            else:
                require(t["field"] in ("/type_id", "/attributes/status"), f"{key}: shared scope")
    require(fields == ([claim] if claim else []) and len(target_claims) == int(bool(rel)),
            f"{key}: changed class support")
    return item, end


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    require(len({step[0] for step in plan}) == len(plan) > 0, "missing or repeated age review")
    checked = [_check(record, index, evidence, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="livestock_age")
    edits = []
    for step, (item, end) in zip(plan, checked, strict=True):
        key, entry, n, start, label, status, claim, rel, _ = step
        attrs = item["attributes"]
        old = attrs.pop("age_class")
        ref = None
        if status:
            ref = editor.anchor(n, end - 1, end)
            attrs["status"] = dict(value=editor.native_unit([ref]), evidence=[ref])
            if claim:
                index[claim]["targets"][1]["field"] = "/attributes/status/value"
        if not attrs:
            del item["attributes"]
        edits.append(dict(item=key, prior=old["value"], anchor=ref, assessment=claim))
    return edits
