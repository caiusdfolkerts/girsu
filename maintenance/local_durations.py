"""Keep each written three-month caption on the entry that bears it."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("local_durations", key=0)


def repair(record, plan, original):
    doc = record["document"]
    index = local_index(record)
    text, _ = _witness(doc, original)
    old = index["date10"]
    measure = index["measure9"]
    require(doc["source_id"] == "P108623" and old in doc["dates"] and old["kind"] == "duration"
            and old["measurement_ref"] == measure["id"] and old["evidence"] == measure["evidence"] == ["ev66"]
            and measure in index["e9"]["measurements"] and measure["subject_ref"] == "e9"
            and measure["function"] == "duration"
            and measure["adopted"] == dict(components={"month": "3"}, dimension="time", standard_ref=None)
            and text["ev66"] == "iti 3(disz)-kam"
            and index["ev66"]["spans"] == [dict(line=82, token_start=0, token_end=2)]
            and all(index[lid] in index[host]["dates"]
                    and index[lid] == dict(id=lid, ref=old["id"], role="duration", evidence=["ev66"])
                    for host, lid in (("e9", "link16"), ("e8", "link19")))
            and len(plan) == 4 and len({step[0] for step in plan}) == 4,
            "changed closing duration")
    pending = []
    for host, lid, evidence, line, clause, reason, item, kind, amount in plan:
        entry, link = index[host], index[lid]
        require(entry in record["entries"] and link in entry["dates"]
                and link["role"] == "duration" and link["ref"] == old["id"]
                and link["evidence"] == [evidence] and text[evidence] == clause
                and clause in {"sze-ba iti 3(disz)-kam", "iti 3(disz)-kam", "sa2-du11 iti 3(disz)-kam"}
                and index[evidence]["spans"] == [dict(line=line, token_start=0, token_end=len(clause.split()))]
                and 0 < line < 82 and reason.strip()
                and len(entry["items"]) == len(entry["measurements"]) == 1
                and entry["items"][0]["id"] == item and entry["items"][0]["type_id"] == kind
                and entry["measurements"][0]["id"] == amount
                and entry["measurements"][0]["function"] == "amount"
                and entry["measurements"][0]["subject_ref"] == item
                and len(entry["evidence"]) == 1
                and index[entry["evidence"][0]]["spans"][0]["line"] == line - (3 if host == "entry11" else 1)
                and not any(t["record_id"] in {lid, old["id"], measure["id"]}
                            or t["record_id"] == host and t["field"] == "/dates"
                            for q in record["qualifications"] for t in q["targets"]),
                "changed local period")
        pending.append((entry, link, evidence, line, clause, reason))
    b = RecordBuilder._for_edit(record, original, namespace="localspan")
    edits = []
    for entry, link, evidence, line, clause, reason in pending:
        end = len(clause.split())
        anchor = b.anchor(line, end - 2, end)
        term = b.term([b.anchor(line, end - 1, end)], "month")
        subject, = entry["items"]
        duration = b.quantity(subject, [term], [anchor], rule="native_vector", dimension="time",
                              adopt=True, function="duration")
        require(duration["adopted"] == measure["adopted"], "changed duration reading")
        entry["measurements"].append(duration)
        new = b.add("dates", dict(kind="duration", evidence=[anchor], measurement_ref=duration["id"]))
        link["ref"] = new
        b.qualify([dict(record_id=link["id"], field="/ref"),
                   dict(record_id=duration["id"], field="/adopted")],
                  "well_supported", ["meaning", "evidence_dependence"], reason,
                  list(dict.fromkeys(entry["evidence"] + [evidence, anchor, "ev66"])))
        edits.append(dict(id=link["id"], prior=old["id"], result=new, measurement=duration["id"]))
    return edits
