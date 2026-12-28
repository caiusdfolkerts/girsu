"""Separate a damaged marginal addition from the supported reverse closure."""

from copy import deepcopy
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("marginal_scope", key="holder")


def _check(record, step, ix, literal, lines):
    sid = record["document"]["source_id"]
    require(sid == "P102266" and step["holder"] == "m9" and step["title"] == "rel22"
            and step["links"] == [
                ["entry19", "link67", "link68", "link69", "rel42", "q49"],
                ["entry20", "link70", "link71", "link72", "rel43", "q50"]],
            f"{sid}: changed marginal decision")
    require(step["words"] == [[i, line_tokens(lines[i - 1])] for i in [36, 37, 38, 39, 40, 41, 43]]
            and lines[41].strip() == "@left"
            and [ev for ev, _ in step["evidence"]] == ["ev128", "ev163", "ev168", "ev165",
                                                       "ev169", "ev171", "ev154"]
            and all(literal[e] == text for e, text in step["evidence"])
            and step["reason"].strip(), f"{sid}: changed marginal context")
    holder, title = ix[step["holder"]], ix[step["title"]]
    require(holder in record["mentions"] and holder["kind"] == "person"
            and holder["literal"] == "ur-{d}ig-alim"
            and title in record["relations"] and title["type"] == "title"
            and title["subject_id"] == holder["id"]
            and title["value"] == dict(code="overseer", native_term="ugula")
            and not title.get("scope_refs") and title["evidence"] == ["ev163"]
            and ix["m10"]["literal"] == "ku-li" and ix["m11"]["literal"] == "ur-{gesz}gigir-ke4"
            and ix["rel23"]["subject_id"] == "m10"
            and ix["rel45"]["subject_id"] == "entry22" and ix["rel45"]["evidence"] == ["ev168"]
            and ix["q48"]["support"] == ix["q52"]["support"] == ix["q58"]["support"] == "well_supported"
            and ix["q58"]["targets"] == [dict(record_id="item35", field="/type_id"),
                                         dict(record_id="rel45", field="/value")]
            and ix["reason58"]["text"] == step["prior_note"]
            and ix["q58"]["reasoning_ref"] == "reason58",
            f"{sid}: changed supervisor or context")
    protected = set()
    for entry, lead, first, second, relation, claim in step["links"]:
        e, p, a, b, ox, q = (ix[k] for k in (entry, lead, first, second, relation, claim))
        protected.update([lead, first, second, relation])
        require(e in record["entries"] and e["evidence"] == ["ev154"]
                and e["part_id"] == holder["part_id"] and e["participants"] == [p, a, b]
                and p["role"] == "supervisor" and p["ref"] == holder["id"] and p["evidence"] == ["ev163"]
                and all(part["ref"] == k and part["role"] == "unclassified"
                        and part["native_label"] == "ib2-[gid2]" and part["evidence"] == ["ev165", "ev169"]
                        for part, k in [(a, "m10"), (b, "m11")])
                and ox in record["relations"] and ox["type"] == "unclassified"
                and ox["subject_id"] == entry and not ox.get("scope_refs")
                and ox["native_label"] == ox["value"]["native_term"] == literal["ev168"]
                and ox["evidence"] == ["ev168"]
                and q in record["qualifications"] and q["support"] == "unresolved"
                and q["targets"] == [dict(record_id=e["measurements"][0]["id"], field="/adopted")]
                and "marginal line has lost context" in ix[q["reasoning_ref"]]["text"]
                and e["measurements"][0]["adopted"] is None
                and e["dates"] == [dict(id="link91" if entry == "entry19" else "link92",
                                       ref="date1", role="document_date", evidence=["ev171"])],
                f"{sid}/{entry}: changed marginal assignment")
    require(not any(a["record_id"] in protected for q in record["qualifications"] for a in q["targets"])
            and not any(a["target"]["record_id"] in protected for q in record["qualifications"]
                        for opt in q.get("alternatives", {}).get("options", []) for a in opt["assignments"])
            and all(encode(record).count(encode(k).strip()) == 1 for k in protected),
            f"{sid}: competing assessment or external dependency")


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(sid in decisions() and decisions()[sid] == (digest(encode(record)), plan),
            f"{sid}: expected reviewed predecessor and decision list")
    literal, lines = _witness(record["document"], original)
    step, = plan
    _check(record, step, local_index(record), literal, lines)
    updated = deepcopy(record)
    editor = RecordBuilder._for_edit(updated, original, namespace="margin_scope")
    ix = local_index(updated)
    targets, assignments, created = [], [], []
    prior = {}

    def hold(key, field, value):
        target = dict(record_id=key, field="/" + field)
        targets.append(target)
        assignments.append(dict(target=target, value=value))
        ix[key][field] = None

    for entry, lead, first, second, relation, _ in step["links"]:
        host = ix[entry]
        prior[entry] = deepcopy(host["participants"])
        hold(lead, "ref", ix[lead]["ref"])
        hold(lead, "role", ix[lead]["role"])
        hold(relation, "subject_id", entry)
        # One coordinated measuring clause per posting. Two unclassified links
        # with null refs would give a duplicate (role, ref) on the same entry.
        host["participants"] = [ix[lead]]
        ev = ix[first]["evidence"]
        label = "\n".join(literal[k] for k in ev)
        key = editor.add("relations", dict(type="unclassified", subject_id=None,
                         native_label=label, evidence=ev,
                         value=dict(code="unclassified", native_term=label)), "rel")
        created.append(key)
        ix[key] = updated["relations"][-1]
        hold(key, "subject_id", entry)
    ix["reason58"]["text"] = step["revised_note"]
    q = editor.qualify(targets, "unresolved", ["meaning", "evidence_dependence", "permitted_use"],
                       step["reason"], [ev for ev, _ in step["evidence"]],
                       premise_refs=["reason49", "reason50", "reason52", "reason58"],
                       null_reason="unresolved", alternatives=dict(exhaustive=False,
                            options=[dict(id=editor.new_id("option"), assignments=assignments)]))
    record.update(updated)
    return [dict(id=q, mode="margin", prior=prior, created=created, prior_note=step["prior_note"],
                 reason=step["reason"])]
