"""Typed rate populations for publication and exact predecessor repairs."""

from functools import cache
from pathlib import Path

from .storage import digest, encode, require
from .validator import _witness, local_index


def _untyped(record):
    entries = record["entries"]
    subjects = {entry["id"] for entry in entries if entry["kind"] == "group"}
    subjects.update(item["id"] for entry in entries for item in entry.get("items") or [])
    for i, entry in enumerate(entries):
        for j, measure in enumerate(entry.get("measurements") or []):
            ref = (measure["adopted"] or {}).get("population_ref")
            if ref is not None and ref not in subjects:
                yield i, j, ref


def errors(record):
    """The denominator dimension never relaxes the population endpoint type."""
    for i, j, ref in _untyped(record):
        key = record["entries"][i]["measurements"][j]["id"]
        yield f"{key}/adopted/population_ref: expected item or group, got {ref!r}"


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "populations.tsv"
    for line in path.read_text(encoding="utf-8").splitlines():
        sid, version, mode, count = line.split("\t")
        require(sid not in pins and mode in {"count", "mention"} and int(count) > 0,
                f"{sid}: invalid population decision")
        pins[sid] = version, mode, int(count)
    return pins


def repair(record, raw, original):
    """Rebind only the inspected rates in this exact pre-encoding record."""
    doc = record["document"]
    sid = doc["source_id"]
    plan = decisions().get(sid)
    if not plan or digest(raw) != plan[0]:
        return []
    require(encode(record) == raw, f"{sid}: population repair requires the unmodified predecessor")
    _witness(doc, original)
    _, mode, count = plan
    pending = list(_untyped(record))
    require(len(pending) == count, f"{sid}: unexpected rate population count")
    mentions = {m["id"]: m for m in record["mentions"]}
    ids = local_index(record)
    groups = {}
    edits = []
    for i, j, prior in pending:
        entry = record["entries"][i]
        rate = entry["measurements"][j]
        key = rate["id"]
        require(rate["function"] == "rate", f"{sid}/{key}: expected a rate")
        if prior in mentions:
            require(any(p["ref"] == prior for p in entry.get("participants", [])),
                    f"{sid}/{key}: missing local participant")
        people = {t["id"] for t in entry.get("items") or [] if t["type_id"] == "personnel"}
        if mode == "count":
            bases = [m for m in entry["measurements"] if m["subject_ref"] in people
                     and m["function"] == "amount" and m["expression"]["rule"] == "entity_count"]
            require(len(people) == len(bases) == 1 and (prior in mentions or prior == bases[0]["id"]),
                    f"{sid}/{key}: expected the local personnel count")
            result = bases[0]["subject_ref"]
        else:
            require(not people and prior in mentions, f"{sid}/{key}: expected a named population")
            # Reuse an occurrence across its provisions. Neither the spelling nor
            # the number of member references supplies a population count.
            result = "population_" + prior
            if prior not in groups:
                require(result not in ids, f"{sid}/{result}: occupied population ID")
                mention = mentions[prior]
                groups[prior] = dict(id=result, kind="group", part_id=mention["part_id"],
                                     evidence=mention["evidence"].copy(), group_members=[prior])
        rate["adopted"]["population_ref"] = result
        edits.append(dict(id=key, path=f"/entries/{i}/measurements/{j}/adopted/population_ref",
                          prior=prior, result=result))
    record["entries"].extend(groups.values())
    return edits
