"""Recover the workforce's receipt role within four tablet-basket labels."""

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("basket_receipts")


def repair(record, plan, original):
    """Keep the archival statement separate from the receipt it describes."""
    editor = RecordBuilder._for_edit(record, original, namespace="basket")
    ix = local_index(record)
    step, = plan
    mode, line, link_id, text = step
    origin = ix["entry1"]
    host = ix["entry2"] if mode in {"role", "state"} else origin
    link = ix[link_id]
    holder = ix[link["ref"]]
    clause = line_tokens(editor.lines[line - 1])
    require(editor.lines[2].strip() == "@object tag"
            and line_tokens(editor.lines[4]) == ["pisan-dub-ba"]
            and clause in (["sze", "erin2-e", "szu", "ti-a"],
                           ["mu", "didli", "sze", "erin2-e", "szu", "ti-a"])
            and holder["literal"] == "erin2-e" and holder["kind"] == "collective"
            and holder["part_id"] == host["part_id"] and link in host["participants"]
            and any(s["line"] == line for ref in link["evidence"] for s in ix[ref]["spans"])
            and text.strip(), "changed tablet-basket workforce clause")
    expected = {"role": "referenced_document_party", "state": "recipient",
                "separate": "unclassified", "period": "referenced_document_party"}
    require(mode in expected and link["role"] == expected[mode]
            and not any(q["support"] != "well_supported" and any(
                t["record_id"] in {host["id"], holder["id"], link_id} for t in q["targets"])
                for q in record["qualifications"]), "changed or disputed basket role")
    if mode in {"role", "state"}:
        require(host["action"]["type"] == "receipt" and host["action"]["state"] ==
                ("stated" if mode == "state" else "referenced")
                and host["items"][0]["native_term_id"] == "atf:sze", "changed receipt scope")
    elif mode == "separate":
        rel = ix["rel1"]
        require(host["action"]["type"] == "reference" and link.get("native_label") == "szu ti-a"
                and len(host["items"]) == 1 and host["items"][0]["native_term_id"] == "atf:sze"
                and rel["subject_id"] == host["id"] and "scope_refs" not in rel
                and "pisan-dub-ba" in rel["native_label"], "changed archive reference")
    else:
        period = ix["entry2"]
        require(host["action"]["type"] == "custody" and host["participants"] == [link]
                and not ({"items", "action", "participants"} & period.keys())
                and ix["rel2"]["subject_id"] == period["id"] and "sze erin2-e szu ti-a" in ix["rel2"]["native_label"]
                and ix["measure1"] in period["measurements"]
                and ix["measure1"]["adopted"]["components"] == {"atf:mu": "4"},
                "changed four-year subject")
    header = editor.anchor(5, 0, 1)
    body = editor.anchor(line, len(clause) - 4, len(clause))
    refs = list(dict.fromkeys([header, body] + ix["reason1"]["evidence_refs"]))
    targets = []
    if mode == "separate":
        host["participants"].remove(link)
        link.pop("native_label")
        host = dict(id=editor.new_id("entry"), part_id=origin["part_id"], kind="group",
                    evidence=[body], items=origin.pop("items"), participants=[link])
        record["entries"].append(host)
        rel["scope_refs"] = [host["id"]]
        targets.append(dict(record_id=rel["id"], field="/scope_refs"))
    if mode == "period":
        host = period
        host["participants"] = origin.pop("participants")
        host["items"] = [editor.item("barley", [editor.anchor(line, 0, 1)])]
        host["evidence"].insert(0, body)
    link["role"] = "recipient"
    if mode != "state":
        targets.append(dict(record_id=link_id, field="/role"))
    if mode in {"period", "separate"}:
        host["action"] = dict(id=editor.new_id("action"), type="receipt", state="referenced", evidence=[body])
        targets.append(dict(record_id=host["id"], field="/action"))
    if mode == "state":
        host["action"]["state"] = "referenced"
        targets.append(dict(record_id=host["action"]["id"], field="/state"))
    q = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                       text, refs)
    return [dict(id=host["id"], role=link_id, assessment=q)]
