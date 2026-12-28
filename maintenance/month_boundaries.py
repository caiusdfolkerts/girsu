"""Calendar month names with explicit outer markers, endpoints or an elapsed clause."""
import re

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("month_boundaries", key="id")


def repair(record, plan, original):
    doc = record["document"]
    index = local_index(record)
    text, _ = _witness(doc, original)
    ready = []
    for step in plan:
        key, old, name = step["id"], step["prior"], step["new"]
        date = index[key]
        ev = step["evidence"]
        source = text[ev]
        span, = index[ev]["spans"]
        precedent, control, binding = step["control"]
        require(date in doc["dates"] and date["kind"] == "calendar"
                and date["month_name"] == old and ev in date["evidence"]
                and source == step["clause"] and span["line"] == step["line"]
                and span["token_end"] - span["token_start"] == len(source.split())
                and re.fullmatch(r"(?:diri )?[a-zA-Z0-9{}-]+", name)
                and re.fullmatch(r"P[0-9]{6}", precedent) and precedent != doc["source_id"]
                and control and re.fullmatch(r"[a-f0-9]{64}", binding), "changed month or precedent")
        require(all(q["support"] == "well_supported" and "alternatives" not in q
                    for q in record["qualifications"] if any(t["record_id"] == key for t in q["targets"]))
                and all(a["target"]["record_id"] != key for q in record["qualifications"]
                        for op in q.get("alternatives", {}).get("options", [])
                        for a in op["assignments"]), "disputed month")
        refs = [d["id"] + ":" + k for d in doc["dates"]
                for k in ("start_ref", "base_ref", "end_ref") if d.get(k) == key]
        require(refs == step["refs"], "changed boundary role")
        bare = old.removeprefix("iti ")
        if bare.endswith(("-ta", "-sze3")):
            direction = "start_ref" if bare.endswith("-ta") else "end_ref"
            require(name == bare.removesuffix("-ta").removesuffix("-sze3")
                    and refs and all(ref.endswith(":" + direction) and
                                     index[ref.split(":")[0]]["kind"] == "interval"
                                     for ref in refs)
                    and (source == "iti " + bare or
                         source == "iti sze-sag11-ku5-sze3 tur-re-dam-ta"
                         and bare == "sze-sag11-ku5-sze3"), "missing interval endpoint")
        elif source == "iti szu-numun u4 3(disz) ba-zal":
            require(name == "szu-numun" and old == source.removeprefix("iti ")
                    and refs == ["date2:base_ref"] and "day" not in date
                    and index["date2"]["relation"] == "at_start" and index["date2"]["evidence"] == [ev]
                    and index["date3"]["relation"] == "after" and index["date3"]["base_ref"] == "date2"
                    and index["date3"]["offset"] == dict(unit="day", value="3")
                    and index["date3"]["evidence"] == [ev], "missing elapsed clause")
        else:
            require(old == "iti " + name and (source == old or
                    source == "iti ezem-{d}szul-gi u4 4(disz) ba-zal"
                    and old == "iti ezem-{d}szul-gi" and date["day"] == 4), "missing month marker")
        ready.append((date, step))
    require(ready and len({d["id"] for d, _ in ready}) == len(ready), "duplicate month")
    for date, step in ready:
        date["month_name"] = step["new"]
        if step["clause"] == "iti szu-numun u4 3(disz) ba-zal":
            b = RecordBuilder._for_edit(record, original, namespace="monthpart")
            span, = index[step["evidence"]]["spans"]
            first = span["token_start"]
            anchor = b.anchor(span["line"], first, first + 2)
            date["evidence"] = [anchor if k == step["evidence"] else k for k in date["evidence"]]
            b.qualify([dict(record_id=date["id"], field="/month_name")], "well_supported",
                      ["meaning", "evidence_dependence"],
                      "Iti szu-numun identifies the month. The following three elapsed days belong to the separate offset from its start.",
                      [anchor, step["evidence"]])
    return [dict(step) for _, step in ready]
