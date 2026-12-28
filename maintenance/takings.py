"""Refine the reviewed livestock takings without changing their receipt genre.

The caller checks the exact predecessor digest. Each decision specifies one
physical predicate and all its existing action and participant pairs.
"""

import re

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("takings", key="line")


_ANIMAL = re.compile(r"^(?:ab2|amar|ansze|dusu2|dur3|eme3|eme6|gu4|kir11|masz2|sila4|u8|ud5|udu)(?:-|$)")
_RECEIPT = re.compile(r"(?<!\S)szu (?:ba|in|mu)(?:-a[nb])?-ti(?:-a)?(?!\S)")


def _spans(index, refs):
    return [span for key in refs for span in index[key]["spans"]]


def _contains(index, refs, line, token):
    return any(s["line"] == line and s["token_start"] <= token < s["token_end"]
               and "character_start" not in s for s in _spans(index, refs))


def _check(record, index, literals, rows, step):
    line = step["line"]
    words = rows.get(line, [])
    require(words and " ".join(words) == step["clause"] and words.count("i3-dab5") == 1
            and (words[-1] == "i3-dab5" or words == ["i3-dab5", "x"]),
            f"line {line}: changed taking predicate")
    token = words.index("i3-dab5")
    entries = [e for e in record["entries"] if e.get("action")
               and _contains(index, e["action"]["evidence"], line, token)]
    require(entries and step["entries"] == [e["id"] for e in entries],
            f"line {line}: changed taking scope")
    name = index[step["actor"]]
    require(name["kind"] == "person" and name["search_form"]
            and not re.search(r"[?#<>!\[\]]", name["literal"])
            and len(name["evidence"]) == 1 and literals[name["evidence"][0]] == name["literal"],
            f"line {line}: changed named taker")
    spans = _spans(index, name["evidence"])
    require(len(spans) == 1 and line - 3 <= spans[0]["line"] <= line
            and (spans[0]["line"], spans[0]["token_end"]) <= (line, token),
            f"line {line}: taker no longer precedes the verb")
    pairs, refs, targets, sources = [], [], [], []
    for e in entries:
        action = e["action"]
        parties = e.get("participants") or []
        recipients = [p for p in parties if p["role"] == "recipient"]
        origin = [p for p in parties if p["role"] == "source"]
        require(e["part_id"] == name["part_id"] and e["kind"] == "detail"
                and action["type"] == "receipt" and action["state"] == "source_asserts_completed"
                and len(recipients) == 1 and recipients[0]["ref"] == name["id"]
                and origin and not any(p["role"] == "custodian" for p in parties),
                f"line {line}: changed actor, source or action")
        party = recipients[0]
        source_refs = [key for p in origin for key in p["evidence"]]
        require(any((s["line"], s["token_end"]) <= (spans[0]["line"], spans[0]["token_start"])
                    for s in _spans(index, source_refs))
                and any(word.strip("[]<>!?#").endswith("-ta") for key in source_refs
                        for word in literals[key].split()),
                f"line {line}: missing preceding ablative source")
        items, measures = e.get("items") or [], e.get("measurements") or []
        designations = [key for item in items for key in item.get("designation") or []]
        require(measures and designations and all(
            item["type_id"] in {"ox", "sheep", "goat", "lamb", "donkey"}
            or any(_ANIMAL.match(word.strip("[]<>!?#")) for key in item.get("designation") or []
                   for word in literals[key].split()) for item in items),
            f"line {line}: changed livestock posting")
        refs.extend(action["evidence"] + party["evidence"] + name["evidence"] + source_refs
                    + designations + [key for m in measures for key in m["evidence"]])
        sources.append([p["id"] for p in origin])
        pairs.append((action, party))
        targets.extend([dict(record_id=action["id"], field="/type"),
                        dict(record_id=party["id"], field="/role")])
    require(step["actions"] == [a["id"] for a, _ in pairs]
            and step["participants"] == [p["id"] for _, p in pairs]
            and step["sources"] == sources,
            f"line {line}: changed action or party bindings")
    affected = set(step["actions"] + step["participants"] + [name["id"]])
    for q in record["qualifications"]:
        alternatives = q.get("alternatives", {}).get("options", [])
        for option in alternatives:
            require(not any(a["target"]["record_id"] in affected or (
                a["target"]["record_id"] in step["entries"]
                and a["target"]["field"].startswith(("/action", "/participants")))
                for a in option["assignments"]), f"line {line}: competing reading")
        for target in q["targets"]:
            if target["record_id"] in affected or (target["record_id"] in step["entries"]
                    and target["field"].startswith(("/action", "/participants"))):
                require(q["support"] == "well_supported" and not alternatives,
                        f"line {line}: disputed taking or participant")
    require(step["text"].strip() and all(k not in index for k in (
            f"q_taking_{line}", f"reason_taking_{line}")), f"line {line}: occupied or empty assessment")
    return pairs, targets, list(dict.fromkeys(refs))


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    rows = {i: line_tokens(line) for i, line in enumerate(lines, 1)
            if re.match(r"^\s*\d+[A-Za-z'′?]*\.", line)}
    require(plan and len({step["line"] for step in plan}) == len(plan)
            and not any(_RECEIPT.search(" ".join(words)) for words in rows.values()),
            "missing or repeated taking, or independent receipt")
    require({step["line"] for step in plan} == {i for i, words in rows.items() if "i3-dab5" in words},
            "changed or incomplete taking witnesses")
    checked = [_check(record, index, literals, rows, step) for step in plan]
    edits = []
    for step, (pairs, targets, refs) in zip(plan, checked, strict=True):
        line = step["line"]
        claim, reason = f"q_taking_{line}", f"reason_taking_{line}"
        for action, participant in pairs:
            action["type"] = "custody"
            participant["role"] = "custodian"
            edits.append(dict(id=action["id"], participant=participant["id"], assessment=claim))
        record["reasoning"].append(dict(id=reason, evidence_refs=refs, premise_refs=[], text=step["text"]))
        record["qualifications"].append(dict(id=claim, targets=targets, reasoning_ref=reason,
                    support="well_supported", impact=["meaning", "evidence_dependence", "permitted_use"]))
    return edits
