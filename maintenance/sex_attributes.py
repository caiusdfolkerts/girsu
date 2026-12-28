"""Index sex-specific animal designations under the corresponding V1 facet.

Apply only to reviewed, unmarked animal heads. The exact designation, its
coarse class and any separate age, condition or status evidence survive.
"""

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id


_HEADS = {
    "u8": ("sheep", "The ewe designation distinguishes female sheep from the male class udu-nita2."),
    "udu-nita2": ("sheep", "The nita2 element identifies male sheep in the ovine register."),
    "kir11": ("lamb", "The female lamb class contrasts with sila4-nita2 and retains its lamb code."),
    "sila4-nita2": ("lamb", "The nita2 element identifies the male lamb class. The lamb code retains its age class."),
    "ud5": ("goat", "The female goat designation contrasts with the male class masz2-nita2."),
    "masz2-nita2": ("goat", "The nita2 element identifies male goats in contrast to ud5."),
    "eme3": ("donkey", "The female equid designation distinguishes the female donkey class within the posting."),
    "ab2": ("unclassified", "The cow designation identifies female cattle. V1 retains it outside the ox class."),
}

_GOAT_NOTE = (
    "Whole surviving account is goat-specific: ud5 female goats, female asz-gar kids, male goats, "
    "large goats and native sza3-du10 class preserved exactly in quality fields. The two recaps "
    "omit repeated species but inherit this bounded source-local goat context, not sheep from "
    "another ledger. No numeric amount inferred from class/sex/quality words."
)
_GOAT_REVISED = (
    "The surviving account concerns goats. The sex fields preserve ud5 female goats and "
    "masz2-nita2 male goats. The quality fields retain the female asz-gar kids, large goats "
    "and native sza3-du10 class. The two recaps omit repeated species but inherit this bounded "
    "source-local goat context, not sheep from another ledger. No numeric amount inferred from "
    "class/sex/quality words."
)


def decisions():
    return decisions_for("sex_attributes", key="item")


def _targets(record, key, old):
    """Allow only an exact, supported target on the prior attribute value."""
    prior = f"/attributes/{old}/value"
    refs = []
    for q in record["qualifications"]:
        targets = list(q["targets"])
        for opt in q.get("alternatives", {}).get("options", []):
            targets.extend(a["target"] for a in opt["assignments"])
        for target in targets:
            if target["record_id"] != key:
                continue
            field = target["field"]
            require(q["support"] == "well_supported" and "alternatives" not in q
                    and field in (prior, "/type_id", "/attributes/age_class/value", "/attributes/status/value"),
                    f"{key}: disputed or dependent attribute")
            if field == prior:
                refs.append(q["id"])
    return refs


def _goat_note(index, plan):
    """Keep the original assessment of all twelve classes and recaps."""
    claim = index["q4"]
    note = index["reason4"]
    require(claim["reasoning_ref"] == note["id"] and claim["support"] == "well_supported"
            and note["text"] == _GOAT_NOTE
            and claim["targets"] == [dict(record_id=f"item{i}", field="/type_id") for i in range(1, 13)]
            and {step["item"] for step in plan} == {"item1", "item3", "item4", "item7", "item9"},
            "P113384: changed goat assessment or class scope")
    for i, head in ((2, "%7Bmunus%7Dasz2-gar3"), (5, "%7Bmunus%7Dasz2-gar3"),
                    (6, "masz2-gal"), (8, "masz2%20sza3-du10"), (10, "masz2%20sza3-du10")):
        item = index[f"item{i}"]
        require(item["type_id"] == "goat" and item["native_term_id"] == "atf:" + head
                and item["attributes"]["quality"] == dict(value="atf:" + head, evidence=item["designation"]),
                f"P113384/item{i}: changed quality class")
    return note


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    require(len({step["item"] for step in plan}) == len(plan) > 0,
            "empty or duplicate livestock decisions")
    moves = []
    for step in plan:
        key, old, head = step["item"], step["prior"], step["head"]
        item = index[key]
        require(head in _HEADS, f"{key}: unsupported sex designation")
        cls, grounds = _HEADS[head]
        refs = step["refs"]
        require(old in ("status", "quality") and item["type_id"] == cls
                and step["reason"] == grounds and refs == item["designation"] and len(refs) == 1
                and evidence[refs[0]] == head and item["native_term_id"] == native_term_id(refs, evidence)
                and item["native_term_id"] == "atf:" + head,
                f"{key}: changed lexical head")
        n, pos = step["at"]
        require(index[refs[0]]["spans"] == [dict(line=n, token_start=pos, token_end=pos + 1)]
                and 1 <= n <= len(lines) and 0 <= pos
                and line_tokens(lines[n - 1]) == step["words"]
                and step["words"][pos] == head,
                f"{key}: changed source occurrence")
        entry = index[step["entry"]]
        measures = [m["id"] for m in entry.get("measurements") or () if m["subject_ref"] == key]
        require(entry in record["entries"] and item in entry["items"]
                and measures == step["measures"]
                and all(index[m]["function"] == "amount" for m in measures),
                f"{key}: changed posting")
        attrs = item["attributes"]
        require("sex" not in attrs and attrs[old] == dict(value=item["native_term_id"], evidence=refs)
                and attrs == step["attributes"], f"{key}: changed attribute or competing sex facet")
        assessed = _targets(record, key, old)
        require(assessed == step["assessments"], f"{key}: changed annotation")
        moves.append((attrs, step))
    note = _goat_note(index, plan) if record["document"]["source_id"] == "P113384" else None
    edits = []
    for attrs, step in moves:
        key, old = step["item"], step["prior"]
        attrs["sex"] = attrs.pop(old)
        for qid in step["assessments"]:
            for target in index[qid]["targets"]:
                if target == dict(record_id=key, field=f"/attributes/{old}/value"):
                    target["field"] = "/attributes/sex/value"
        edits.append(dict(id=key, prior=old, result="sex", assessments=step["assessments"],
                          reason=step["reason"]))
    if note is not None:
        note["text"] = _GOAT_REVISED
        edits[0]["note"] = note["id"]
    return edits
