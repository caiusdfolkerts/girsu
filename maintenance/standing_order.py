"""Restore physical order within partial standing lists with blank animal rows."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("standing_order", key="membership")


def _pin(record, ix, lines, step):
    host = ix[step["entry"]]
    group = host["membership"]
    old, ordered = step["prior"], step["ordered"]
    require(host in record["entries"] and host["kind"] == "total"
            and group == dict(id=step["membership"], state="partial",
                              target_measurement_ref=step["target"], member_measurement_ids=old)
            and len(old) == len(set(old)) == 6 and sorted(old) == sorted(ordered)
            and old != ordered, "changed standing list")
    claims = record["qualifications"]
    require(any(q["support"] == "well_supported" and "alternatives" not in q
                and dict(record_id=group["id"], field="/member_measurement_ids") in q["targets"]
                for q in claims), "changed membership assessment")
    require(not any("alternatives" in q for q in claims), "competing reading")
    rows = step["rows"]
    require(len(rows) == 7 and [n for n, _ in rows[:6]] == list(range(5, 11))
            and rows[-1][0] > 10, "changed extent")
    owner = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or []}
    blanks = []
    for key, (n, spelling) in zip(ordered + [step["target"]], rows):
        m, entry = ix[key], owner[key]
        tokens = line_tokens(lines[n - 1])
        spans = [a for k in m["evidence"] for a in ix[k]["spans"]]
        require(" ".join(tokens) == spelling and spans == [
            dict(line=n, token_start=0, token_end=len(tokens))]
            and m["function"] == "amount" and "derivation" not in m
            and entry["part_id"] == host["part_id"], "different source row")
        if key == step["target"]:
            require(entry is host and tokens[-1] == "gub-ba"
                    and tokens[0] in {"szunigin", "szu-nigin2"}, "different recap")
        else:
            require(entry["kind"] == "detail" and ix[m["subject_ref"]] in entry["items"],
                    "different animal position")
        if tokens[:2] == ["($", "blank"]:
            blanks.append(key)
            require(m["expression"] is None and m["adopted"] is None
                    and any(q.get("null_reason") == "not_written" and all(
                        dict(record_id=key, field=field) in q["targets"]
                        for field in ("/adopted", "/expression")) for q in claims),
                    "changed blank position")
        else:
            require(m["expression"] and (m["adopted"] or {}).get("dimension") == "count",
                    "different count")
    require(blanks and blanks == step["blanks"] and old == [
        k for k in ordered if k not in blanks] + blanks, "different displacement")
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original)
    ix = local_index(record)
    require(len(plan) == 1, "expected one standing list")
    step = plan[0]
    require(_pin(record, ix, editor.lines, step) == step["pin"], "changed standing assessment")
    ix[step["membership"]]["member_measurement_ids"] = step["ordered"][:]
    return [dict(id=step["membership"], prior=step["prior"], ordered=step["ordered"])]
