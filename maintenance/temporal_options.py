"""Keep a disputed day and duration in the same options as their date link."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("temporal_options", key="claim")


def repair(record, plan, original):
    text, _ = _witness(record["document"], original)
    index = local_index(record)
    require(len(plan) == 1, "expected one local day or duration choice")
    step, = plan
    q, carrier = (index[step[k]] for k in ("claim", "carrier"))
    link, calendar, duration, amount = (index[step[k]] for k in
                                        ("link", "calendar", "duration", "amount"))
    docs = record["document"]["dates"]
    ref = dict(record_id=link["id"], field="/ref")
    day = dict(record_id=calendar["id"], field="/day")
    value = dict(record_id=amount["id"], field="/adopted")
    require(calendar in docs and duration in docs and calendar["kind"] == "calendar"
            and calendar["day"] == step["day"] and duration["kind"] == "duration"
            and duration["measurement_ref"] == amount["id"] and amount["function"] == "duration"
            and amount["adopted"] == dict(components=dict(u4=str(step["day"])),
                                         dimension="time", standard_ref=None)
            and [text[k] for k in calendar["evidence"]] == [step["clause"]]
            and amount["evidence"] == duration["evidence"]
            and any(step["clause"] in text[k] for k in duration["evidence"]),
            "changed day or duration")
    require(q["targets"] == [ref] and q["support"] == q["null_reason"] == "unresolved"
            and link["ref"] is None and link["role"] == "reference_date"
            and carrier["support"] == "well_supported"
            and carrier["targets"] == [day, dict(record_id=amount["id"], field="/function")]
            and digest(encode([q, carrier, link, calendar, duration, amount])) == step["binding"]
            and all(encode(record).count(encode(obj["id"]).rstrip()) == count
                    for obj, count in ((calendar, 3), (duration, 2), (amount, 3))),
            "changed or shared temporal choice")
    options = q["alternatives"]["options"]
    require(len(options) == 2 and all(op["assignments"] == [dict(target=ref, value=obj["id"])]
            for op, obj in zip(options, (calendar, duration))), "changed temporal alternatives")

    # The standing assessment describes the two representations, not an adopted day.
    carrier["targets"][0]["field"] = "/kind"
    q["targets"].extend([day, value])
    for option, is_day in zip(options, (True, False)):
        option["assignments"].extend([
            dict(target=dict(day), value=calendar["day"] if is_day else None),
            dict(target=dict(value), value=None if is_day else amount["adopted"])])
    calendar["day"] = amount["adopted"] = None
    return [dict(step)]
