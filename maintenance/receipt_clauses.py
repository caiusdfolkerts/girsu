"""Restrict event counts when material postings cite the same receipt clause."""
from .author import RecordBuilder
from .consistency import numbered_lines
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("receipt_clauses", key="line")


def _panel(record, original):
    doc = record["document"]
    literals, _ = _witness(doc, original)
    ix = local_index(record)
    lines = dict(numbered_lines(original.decode()))
    entries = record["entries"]
    part_ids = {e["part_id"] for e in entries}
    require(doc["coverage"]["status"] == "complete" and len(entries) >= 2
            and len(part_ids) == 1 and ix[entries[0]["part_id"]]["kind"] == "tablet"
            and not any(rel["type"] in {"discharges", "balance_of", "repeated_representation"}
                        or rel.get("scope_refs") and rel.get("subject_id") in {e["id"] for e in entries}
                        for rel in record["relations"]), "changed receipt panel")
    verbs = [n for n, words in lines.items() if "ba-ti" in words]
    require(len(verbs) == 1 and lines[verbs[0]][-2:] == ("szu", "ba-ti"),
            "missing or repeated szu ba-ti")
    n = verbs[0]
    width = len(lines[n])
    predicate = (entries[0].get("action") or {}).get("evidence") or []
    require(len(predicate) == 1 and literals[predicate[0]] == "szu ba-ti"
            and ix[predicate[0]]["spans"] == [dict(line=n, token_start=width - 2, token_end=width)],
            "detached receipt predicate")

    def extent(obj):
        return {span["line"] for ref in obj["evidence"] for span in ix[ref]["spans"]}

    actions, starts, anchors = [], [], []
    protected = set()
    parties = {}
    dates = set()
    for entry in entries:
        act = entry.get("action") or {}
        measures = entry.get("measurements") or []
        require(entry["kind"] == "detail" and not entry.get("membership") and len(measures) == 1
                and act.get("type") == "receipt" and act.get("state") == "source_asserts_completed"
                and act["evidence"] == predicate, "changed amount or receipt")
        amount = measures[0]
        require(amount["function"] == "amount" and (amount.get("adopted") or {}).get("components")
                and any(item["id"] == amount["subject_ref"] and item["type_id"] not in (None, "personnel")
                        for item in entry.get("items") or []), "expected measured material")
        starts.append(min(extent(amount)))
        anchors.extend(amount["evidence"])
        actions.append(act["id"])
        protected.update([entry["id"], act["id"]])
        dates.add(tuple((z["role"], z["ref"]) for z in entry.get("dates") or []))
        for role in ("source", "recipient"):
            links = [p for p in entry.get("participants") or [] if p["role"] == role]
            require(len(links) == 1 and links[0]["ref"], "missing or multiple parties")
            link = links[0]
            m = ix[link["ref"]]
            require(m in record["mentions"] and m["kind"] == "person"
                    and m["part_id"] == entry["part_id"] and len(extent(m)) == 1
                    and extent(m) <= extent(link) and parties.setdefault(role, m) == m,
                    "changed source or recipient")
            protected.update([link["id"], m["id"]])
            anchors.extend(link["evidence"])
    source, recipient = parties["source"], parties["recipient"]
    start, = extent(source)
    finish, = extent(recipient)
    require(len(dates) == 1, "different date scopes")
    shared, = dates
    require(starts == sorted(set(starts)) and starts[-1] < start < finish <= n
            and lines[start][0] == "ki" and lines[start][-1].endswith("-ta")
            and len(shared) == 1 and shared[0][0] == "document_date" and shared[0][1], "changed panel order or date scope")
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["record_id"] in protected:
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and target["record_id"] not in actions
                        and target["field"] != "/action/state", "competing receipt qualification")
    plan = dict(line=n, source=start, recipient=finish, amounts=starts, actions=actions,
                pin=digest(encode(record)))
    return plan, list(dict.fromkeys(anchors + predicate))


def repair(record, plan, original):
    step, refs = _panel(record, original)
    require(plan == [step], "changed receipt evidence or plan")
    targets = [dict(record_id=key, field="/state") for key in step["actions"]]
    note = (f"The amounts on lines {', '.join(map(str, step['amounts']))} share the source on "
            f"line {step['source']} and the recipient on line {step['recipient']}. The single "
            f"szu ba-ti on line {step['line']} supplies the completed receipt assertion for all "
            "of them. Keep the quantities separate. Counting the repeated action fields would "
            "overstate the number of written receipts. The number of physical deliveries is unknown.")
    editor = RecordBuilder._for_edit(record, original, namespace="receipt_clause")
    claim = editor.qualify(targets, "well_supported", ["permitted_use"], note, refs)
    return [dict(id=step["actions"][0], assessment=claim, targets=targets)]
