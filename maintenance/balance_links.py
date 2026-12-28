"""Bind a written balance to its reviewed local account entry.

Matching a number or sharing a register never selects an endpoint. Membership,
recipes, quantities and the administration of the account stay independent.
"""

import re

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    pins = decisions_for("balance_links", key="balance", group="pairs")
    for sid, (prior, plan) in pins.items():
        require(plan["prior"] == prior, f"{sid}: changed balance predecessor")
    return pins


def _check_row(row, index, entries, refs, axis):
    entry, key, line, label, material = row
    e, m = entries[entry], index[key]
    item = index.get(m.get("subject_ref"), {})
    require(m in (e.get("measurements") or []) and m.get("expression") and not m.get("derivation")
            and m["function"] == ("relative_work" if axis == "relative_work" else "amount")
            and (m["adopted"] is None or m["adopted"]["dimension"] == axis)
            and item.get("type_id") == material and item.get("native_term_id") == label,
            f"{entry}: changed comparison row")
    terms = m["expression"].get("terms") or []
    require(terms and min(span["line"] for term in terms for k in term["evidence"]
                          for span in index[k]["spans"]) == line
            and any(span["line"] == line for k in m["evidence"] if k in refs
                    for span in index[k]["spans"]), f"{entry}: changed comparison evidence")


def _prepare(pair, entries, index, literals, lines):
    target, base = pair["balance"], pair["base"]
    rows, refs = pair["rows"], pair["refs"]
    require(len(rows) == 2 and [row[0] for row in rows] == [base, target]
            and base != target and base in entries and target in entries
            and entries[target]["kind"] == "balance"
            and (entries[base]["kind"] == "balance" if pair.get("carry") else
                 entries[base]["kind"] in {"detail", "subtotal", "total"})
            and entries[base]["part_id"] == entries[target]["part_id"]
            and pair["axis"] in {"count", "capacity", "mass", "relative_work"}
            and refs and len(refs) == len(set(refs)) and set(refs) <= literals.keys()
            and pair["text"].strip(), f"{target}: changed account endpoints")
    for row in rows:
        _check_row(row, index, entries, refs, pair["axis"])
    start, end = [row[2] for row in rows]
    positions = {span["line"] for k in refs for span in index[k]["spans"]}
    require(start < end and pair["context"] and set(pair["context"]) <= positions,
            f"{target}: missing context or reversed comparison")
    words = {n: re.sub(r"[<>#?!\[\]]", "", " ".join(line_tokens(lines[n - 1])))
             for n in {start, end, *pair["context"]}}
    marker, cue = pair["marker"]
    cue_tokens = [token for k in refs if index[k]["spans"][0]["line"] == cue
                  for token in re.sub(r"[<>#?!\[\]]", "", literals[k]).split()]
    require(cue in words and cue in positions and marker in {"la2-ia3", "diri", "nig2-gal2-la", "i3-dub", "i3-nun", "ga-ar3"}
            and marker in cue_tokens
            and marker in words[cue].split() and (cue == end or
                (marker == "nig2-gal2-la" and end < cue <= end + 2)),
            f"{target}: different balance heading")
    premises = []
    for qid in pair.get("grounds", []):
        q = index[qid]
        note = index[q["reasoning_ref"]]
        require(q["support"] == "well_supported" and not q.get("alternatives")
                and positions & {span["line"] for k in note["evidence_refs"] for span in index[k]["spans"]},
                f"{target}: changed supporting assessment")
        premises.append(note["id"])
    mode = pair["mode"]
    if pair.get("carry"):
        require(mode == "account" and marker == "la2-ia3" and words[start].startswith("la2-ia3 ")
                and words[start].endswith("sza3-bi-ta"), f"{target}: missing second partitive")
    if mode == "goats":
        closure = index[pair["closure"]]
        require(words[start].endswith("mu-kux(DU)") and start + 1 == end
                and words[end].startswith(marker + " ") and ("masz2" in words[end] or words[end] == "diri x ...")
                and all(row[4] == "goat" for row in rows)
                and closure.get("scope_refs") == [base, target] and set(closure["evidence"]) <= set(refs)
                and len(premises) == 1 and "closes this pair" in index[premises[0]]["text"]
                and index[pair["grounds"][0]]["targets"] == [dict(record_id=target, field="/kind")],
                f"{target}: changed local goat account")
    elif mode == "intake":
        require(any(start < n <= end + 1 and "mu-kux(DU)" in words[n] for n in pair["context"])
                and marker in {"la2-ia3", "diri"} and pair["axis"] == "capacity",
                f"{target}: missing intake context")
    elif mode == "workforce":
        require(marker == "la2-ia3" and words[end].startswith("la2-ia3 ")
                and rows[0][4] == "personnel" and "sza3-gu4" in words[start]
                and any(n > end and words[n].startswith("ugula ") for n in pair["context"]),
                f"{target}: changed workforce panel")
    elif mode == "paired":
        require(rows[0][3] and rows[0][3:] == rows[1][3:] and pair["axis"] == "capacity"
                and marker in {"nig2-gal2-la", "i3-nun", "ga-ar3"}
                and any(start < n < end and words[n] == "sza3-bi-ta" for n in pair["context"])
                and any(start < n < end and words[n] == "zi-ga" for n in pair["context"]),
                f"{target}: changed provision panel")
    elif mode == "textiles":
        require(rows[0][3] and rows[0][3:] == rows[1][3:] and marker == "nig2-gal2-la"
                and any(start < n < end and words[n] == "sza3-bi-ta" for n in pair["context"]),
                f"{target}: changed textile class or panel")
    else:
        require(mode == "account" and premises and any(
            "sza3-bi-ta" in words[n] or "zi-ga" in words[n] or "szunigin" in words[n]
            for n in pair["context"]), f"{target}: missing comparison basis")
    return premises


def repair(record, plan, original):
    require(digest(encode(record)) == plan["prior"], "changed balance predecessor")
    literals, lines = _witness(record["document"], original)
    entries = {e["id"]: e for e in record["entries"]}
    index = local_index(record)
    covered = {z["subject_id"] for z in record["relations"] if z["type"] == "balance_of"}
    pairs = plan["pairs"]
    subjects = {p["balance"] for p in pairs}
    require(pairs and len(subjects) == len(pairs) and not subjects & covered,
            "duplicate or competing balance relation")
    endpoints = subjects | {p["base"] for p in pairs}
    require(not any((q["support"] != "well_supported" or q.get("alternatives"))
                    and any(t["record_id"] in endpoints and t["field"] in {"/kind", "/measurements"}
                            for t in q["targets"]) for q in record["qualifications"]),
            "unresolved entry role in balance comparison")
    edits = []
    for p in pairs:
        premises = _prepare(p, entries, index, literals, lines)
        key = str(p["rows"][1][2])
        ids = ["rel_comparison" + key, "q_comparison" + key, "reason_comparison" + key]
        require(not set(ids) & (index.keys() | {k for edit in edits for k in edit["added"]}),
                "occupied balance identifiers")
        edits.append(dict(id=p["balance"], base=p["base"], added=ids, premises=premises))
    for edit, pair in zip(edits, pairs, strict=True):
        rel, claim, note = edit["added"]
        targets = [dict(record_id=rel, field=k) for k in ("/subject_id", "/object_id")]
        for _, key, *_ in pair["rows"]:
            field = "/adopted" if index[key]["adopted"] is not None else "/expression"
            targets.append(dict(record_id=key, field=field))
        record["relations"].append(dict(id=rel, type="balance_of", subject_id=pair["balance"],
                                        object_id=pair["base"], evidence=list(pair["refs"])))
        record["qualifications"].append(dict(id=claim, targets=targets, reasoning_ref=note,
                                             support="well_supported",
                                             impact=["meaning", "evidence_dependence", "permitted_use"]))
        record["reasoning"].append(dict(id=note, text=pair["text"], evidence_refs=list(pair["refs"]),
                                        premise_refs=edit["premises"]))
    return edits
