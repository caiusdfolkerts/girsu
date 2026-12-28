"""Allocation within explicit, individually reviewed personnel schedules."""
from .author import RecordBuilder
from .classifications import personal_provisions
from .storage import decisions_for, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for('schedules', group=1)


def repair(record, changes, original):
    """Keep the repeated allowance controls beside the named posting evidence.

    A single schedule applies to this exact list of links only. It supports
    allocation without settling the status of payment, custody or identity.
    """
    header, links, basis = changes
    require(header and basis.strip() and links and len(set(links)) == len(links), "missing or mixed schedules")
    hosts = {p["id"]: (e, p) for e in record["entries"] for p in e.get("participants") or []}
    index = local_index(record)
    for key in links:
        entry, link = hosts[key]
        require(link["role"] == "associated_person"
                and index[link["ref"]]["kind"] == "person"
                and entry["kind"] in {"detail", "group"}
                and not any(p["role"] in {"recipient", "beneficiary"} for p in entry["participants"])
                and any(m["function"] == "amount" and
                        (m.get("adopted") or
                         (index.get(m["subject_ref"], {}).get("type_id") == "textile" and
                          m.get("expression") and m["expression"].get("terms")))
                        for m in entry["measurements"]),
                f"{key}: changed roster allocation")
    lines = original.decode("utf-8").splitlines()
    for number, words in header:
        require(words and 1 <= number <= len(lines)
                and words == " ".join(line_tokens(lines[number - 1])),
                "changed allowance schedule")
    roles = [["role", k, "associated_person", "beneficiary", "provision", basis] for k in links]
    edits = personal_provisions(record, roles, original)
    require(len({edit["assessment"] for edit in edits}) == 1, "expected one roster assessment")
    index = local_index(record)
    reason = index[index[edits[0]["assessment"]]["reasoning_ref"]]
    editor = RecordBuilder._for_edit(record, original, namespace="schedule")
    for number, words in header:
        anchor = editor.anchor(number, 0, len(line_tokens(lines[number - 1])))
        if anchor not in reason["evidence_refs"]:
            reason["evidence_refs"].append(anchor)
    return edits
