"""Restrict a receipt to the barley posting paired with workforce figures.

Decisions name the existing receipt and the count or rate entries to which
that same predicate was copied. Neither equal evidence nor a common recipient
alone warrants merging two statements.
"""

from collections import Counter
from functools import cache
from pathlib import Path

from .storage import canonical, encode, require
from .validator import _witness, local_index


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "receipt_scopes.jsonl"
    with path.open("rb") as stream:
        for raw in stream:
            row = canonical(raw)
            sid, panels = row["source_id"], row["panels"]
            hosts = [k for p in panels for k in [p["grain"], *p["workers"]]]
            require(sid not in pins and panels and len(set(hosts)) == len(hosts)
                    and all(p["workers"] and p["reason"].strip() for p in panels),
                    f"{sid}: missing or overlapping receipt decision")
            pins[sid] = row["version_hash"], panels
    return pins


def _receipt(entry, plan, index, literals):
    key = entry["id"]
    action = entry["action"]
    require(action["id"] == plan["action"] and action["type"] == "receipt"
            and action["state"] == "source_asserts_completed"
            and [literals[k] for k in action["evidence"]] == plan["words"]
            and any(span["line"] == plan["line"] for k in action["evidence"] for span in index[k]["spans"]),
            f"{key}: changed receipt predicate")
    ev = plan["caption"]
    require(entry["evidence"] == [ev] and literals[ev] == plan["clause"]
            and plan["clause"].split()[0] in {"sze-bi", "sze#-[bi", "[sze]-bi"}
            and [it["type_id"] for it in entry["items"]] == ["barley"]
            and any(m["function"] == "amount" for m in entry["measurements"]),
            f"{key}: expected the written grain counterpart")
    return action


def _duplicates(entries, plan, action):
    grain = entries[plan["grain"]]
    parties = {p["id"]: p for p in grain["participants"]}
    copies = {}
    for key in plan["workers"]:
        entry = entries[key]
        old = entry["action"]
        require(entry["part_id"] == grain["part_id"] and entry["kind"] == "detail"
                and any(i["type_id"] == "personnel" for i in entry["items"])
                and dict(old, id=action["id"]) == action,
                f"{key}: receipt not identical within the same workforce panel")
        copies[old["id"]] = action["id"]
        for p in entry["participants"]:
            pid = p["id"]
            if pid not in plan["roles"]:
                require(p["role"] not in {"recipient", "intermediary"},
                        f"{pid}: unsupported residual receipt role")
                continue
            other = plan["roles"][pid]
            require(p["role"] in {"recipient", "source", "intermediary"} and p.get("ref")
                    and dict(p, id=other) == parties.get(other),
                    f"{pid}: distinct role, evidence or party")
            copies[pid] = other
    require(copies == plan["roles"], "changed receipt links")
    return copies


def _references(record, plan, copies):
    # A supported joint target may be shortened only if the surviving exact
    # counterpart is already assessed by this same qualification.
    counts = Counter()
    removed = {}
    surviving = set(copies.values())
    for q in record["qualifications"]:
        used = []
        for t in q["targets"]:
            key, field = t["record_id"], t["field"]
            require(not (key in plan["workers"] and field.split("/")[1] in {"action", "participants"}),
                    f"{key}: qualification on the entry's action or participants")
            if key not in copies and key not in surviving:
                continue
            require(q["support"] == "well_supported" and "alternatives" not in q
                    and "null_reason" not in q,
                    f"{key}: branch-dependent receipt qualification")
            if key in surviving:
                continue
            require(field in {"/type", "/state", "/ref"}
                    and dict(t, record_id=copies[key]) in q["targets"],
                    f"{key}: unmatched receipt qualification")
            counts[key] += 1
            used.append([key, field])
        if used:
            removed[q["id"]] = used
    require(removed == plan["targets"], "changed receipt qualification scope")
    raw = encode(record)
    for key in copies:
        require(raw.count(encode(key).rstrip()) == 1 + counts[key],
                f"{key}: additional reference to the receipt action or participant")


def _scope(record, plan, index, literals):
    host, workers = plan["grain"], plan["workers"]
    links = [rel for rel in record["relations"] if rel.get("subject_id") == host
             and rel["type"] == "unclassified" and set(workers).issubset(rel.get("scope_refs", []))]
    if "scope" in plan:
        require(any(link["id"] == plan["scope"] and "sze-bi" in link.get("native_label", "")
                    for link in links), f"{host}: missing workforce association")
        return plan["scope"]
    require(not links, f"{host}: existing workforce link")
    relation, note, claim = "workforce_" + host, "basis_" + host, "scope_" + host
    require(not {relation, note, claim}.intersection(index), f"{host}: scope ID collision")
    # Keep the actual lexical cue including restoration marks. The reference
    # links a grain posting to its basis without adding an arithmetic recipe.
    spans = index[plan["caption"]]["spans"]
    require(len(spans) == 1 and "character_start" not in spans[0],
            f"{host}: expected one barley line")
    marker = dict(spans[0], token_end=spans[0]["token_start"] + 1)
    label = literals[plan["caption"]].split()[0]
    anchors = record["document"]["evidence"]
    key = next((e["id"] for e in anchors if e["spans"] == [marker]), None)
    if key is None:
        key = "grain_caption_" + host
        require(key not in index, f"{key}: evidence ID collision")
        anchors.append(dict(id=key, spans=[marker]))
    value = dict(code="unclassified", native_term=label)
    record["relations"].append(dict(id=relation, type="unclassified", subject_id=host,
                                    scope_refs=workers, native_label=label, value=value, evidence=[key]))
    record["reasoning"].append(dict(id=note, evidence_refs=plan["evidence"],
                                    premise_refs=[], text=plan["reason"]))
    targets = [dict(record_id=relation, field=f) for f in ("/scope_refs", "/value")]
    record["qualifications"].append(dict(id=claim, targets=targets, reasoning_ref=note,
                                         support="well_supported", impact=["meaning", "evidence_dependence"]))
    return relation


def repair(record, plan, original):
    literals, _ = _witness(record["document"], original)
    entries = {entry["id"]: entry for entry in record["entries"]}
    index = local_index(record)
    edits = []
    for panel in plan:
        action = _receipt(entries[panel["grain"]], panel, index, literals)
        copies = _duplicates(entries, panel, action)
        _references(record, panel, copies)
        scope = _scope(record, panel, index, literals)
        for key in panel["workers"]:
            entry = entries[key]
            entry.pop("action")
            keep = [p for p in entry.pop("participants") if p["id"] not in copies]
            if keep:
                entry["participants"] = keep
        for claim in panel["targets"]:
            q = index[claim]
            q["targets"] = [t for t in q["targets"] if t["record_id"] not in copies]
        edits.append(dict(id=action["id"], scope=scope, panel=panel))
    return edits
