"""Calendar position or duration for a single return provision."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("return_days", key="id")


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    step, = plan
    q, host, link, day = ix[step["id"]], ix["e3"], ix["link9"], ix["date2"]
    note = ix[q["reasoning_ref"]]
    day_target = dict(record_id="date2", field="/day")
    calendar = dict(record_id="date2", field="/kind")
    require(record["document"]["source_id"] == "P128491" and day in record["document"]["dates"]
            and digest(encode([q, note, host, day, ix["date1"], ix["sea_back"]])) == step["binding"]
            and link in host["dates"] and link["role"] == "entry_date" and link["ref"] == day["id"]
            and ix["link8"] in host["dates"] and ix["link8"]["role"] == "document_date"
            and ix["link8"]["ref"] == "date1" and ix["sea_back"]["scope_refs"] == ["e3"]
            and text["ev37"] == "u4 2(disz)-kam" and text["ev30"] == "4(disz) sila3 zi3-gu"
            and text["ev41"] == "a-ab-ba-ta [du]-ni" and text["ev3"] == "iti sze-sag11-ku5"
            and q["support"] == "ambiguous" and q["targets"] == [day_target, calendar]
            and q["alternatives"] == dict(exhaustive=False, options=[
                dict(id="option1", assignments=[dict(target=day_target, value=2)])])
            and not any(t["record_id"] in {"link9", "date2"} for other in record["qualifications"]
                        if other != q for t in other["targets"]), "changed return provision or day proposal")
    editor = RecordBuilder._for_edit(record, original, namespace="return")
    term = dict(id=editor.new_id("term"), evidence=["ev37"], number="2", op="add", unit="u4")
    mid = editor.new_id("measure")
    host["measurements"].append(dict(id=mid, evidence=["ev37"], adopted=None, function="duration",
                                     expression=dict(id=editor.new_id("expr"), rule="native_vector", terms=[term]),
                                     subject_ref="item3"))
    duration = editor.add("dates", dict(evidence=["ev37"], kind="duration", measurement_ref=mid), "date")
    q["targets"] = [day_target, dict(record_id=mid, field="/adopted"),
                    dict(record_id="link9", field="/role"), dict(record_id="link9", field="/ref")]

    def option(key, values):
        return dict(id=key, assignments=[dict(target=dict(t), value=v) for t, v in zip(q["targets"], values, strict=True)])

    amount = dict(components=dict(u4="2"), dimension="time", standard_ref=None)
    q["alternatives"]["options"] = [
        option("option1", (2, None, link["role"], link["ref"])),
        option(editor.new_id("option"), (None, amount, "duration", duration)),
    ]
    link.update(role=None, ref=None)
    claim = editor.qualify([calendar, dict(record_id=duration, field="/kind"),
                            dict(record_id=mid, field="/function")],
                           "ambiguous", ["meaning", "permitted_use"], step["text"],
                           ["ev30", "ev37", "ev41", "ev3"])
    return [dict(id=q["id"], claim=claim, measurement=mid, duration=duration, link="link9")]
