"""Preserve attested cow designations outside the V1 ox class."""

import re
from urllib.parse import quote

from .validator import _witness


# Restrict the rule to selected lexical heads. An ab2 in a following
# comparison or a gu4 compound is not the head of the counted posting.
_MARKS = str.maketrans("", "", "[]#!?<>")
_COW = re.compile(r"^(?:ab2(?:-mah2|-gesz)?|amar ab2|nu ab2(?:-mah2)?|sag ab2)(?: |$)")
_MIXED = re.compile(r"^ab2 gu4(?:-gesz)?(?: |$)")

# Earlier accounts explicitly described the V1 ox code as a catch-all.
# Repair only the reviewed clauses, retaining the rest of each assessment.
_WORDING = {
    "P108535": ("broad ox category preserves cattle, not assertion every cow is castrated male",
                "ab2 classes retain their native form under unclassified and gu4 retains its separate code"),
    "P110769": ("coarse ox/donkey follows source-local livestock context and proposed native word",
                "the local livestock designation determines the coarse class, with ab2 under unclassified"),
    "P113326": ("coarse ox/donkey indexing does not erase them or assert castration",
                "ab2 is indexed as unclassified and the other native classes retain their separate codes"),
    "P113380": ("retained within available coarse cattle/ox type with native female/maturity designation",
                "retained under unclassified with its native female and maturity designation"),
    "P128358": ("are bovines (coarse ox code, not an assertion all are castrated males)",
                "are bovines with ab2 forms under unclassified and gu4 forms indexed separately"),
    "P131294": ("coarse ox/cattle vocabulary does not erase cow designation or imply wood",
                "ab2 uses unclassified with its cow designation retained and gesz does not imply wood"),
    "P204318": ("Native AB2/MAH2 cow, GU4/GESH bull and calf classes remain exact under coarse ox",
                "Native AB2/MAH2 cow, GU4/GESH bull and calf classes remain distinct, with ab2 under unclassified"),
    "P204324": ("under the available coarse ox category, not an assertion all bovines are castrated males",
                "with ab2 forms under unclassified and gu4 forms indexed separately"),
    "P316129": ("Actual cow designation ab2 remains native female-cattle class under coarse ox",
                "The written ab2 remains a female-cattle designation under unclassified"),
    "P318013": ("support coarse bovine/ox topic while preserving native cow/male/suckling/nu2-a distinctions",
                "support a bovine topic with ab2 and amar ab2 under unclassified and distinct gu4 readings"),
    "P340533": ("Female cattle use broad ox code with explicit native ab2 sex facet, not forced male/castration",
                "The ab2 form preserves the native female class under unclassified"),
    "P374768": ("preserves cow class within coarse cattle/ox enum",
                "preserves the native cow class under unclassified"),
    "P374797": ("cow class preserved within broad cattle/ox type",
                "cow class preserved under unclassified"),
    "P416171": ("Use the frozen broad ox cattle class with the exact native female designation",
                "Use unclassified with the exact native female designation"),
    "P517473": ("or automatic castrated-male sense from broad ox enum",
                "or other biological inference from this unclassified native form"),
}


def _cow_head(item, evidence):
    anchors = item.get("designation")
    if not anchors:
        return False
    literal = " ".join(" ".join(evidence[key].split()) for key in anchors)
    if item.get("native_term_id") != "atf:" + quote(literal, safe=""):
        return False
    phrase = literal.translate(_MARKS)
    return bool(_COW.match(phrase) and not _MIXED.match(phrase))


def _matches(record, original):
    items = {x["id"]: (f"/entries/{ei}/items/{ii}", x)
             for ei, entry in enumerate(record["entries"])
             for ii, x in enumerate(entry.get("items") or [])
             if "ab2" in (x.get("native_term_id") or "")}
    if not items:
        return
    evidence, _ = _witness(record["document"], original)
    selected = {key for key, (_, item) in items.items() if _cow_head(item, evidence)}
    if not selected:
        return
    for key, (path, item) in items.items():
        if key in selected and item["type_id"] == "ox":
            yield path + "/type_id", key, item, "type_id"
    for qi, q in enumerate(record["qualifications"]):
        for oi, option in enumerate(q.get("alternatives", {}).get("options", [])):
            for ai, assignment in enumerate(option["assignments"]):
                target = assignment["target"]
                if (target["record_id"] in selected and target["field"] == "/type_id"
                        and assignment["value"] == "ox"):
                    path = f"/qualifications/{qi}/alternatives/options/{oi}/assignments/{ai}/value"
                    yield path, target["record_id"], assignment, "value"


def errors(record, original):
    """Report active and proposed ox codes on distinct cow or calf classes."""
    for path, key, _, _ in _matches(record, original):
        yield f"cattle_class {key}: ox on a native cow or calf designation ({path})"


def repair_cattle(record, original):
    """Repair known native classes, preserving qualifiers and conditional readings."""
    changes = []
    explanation = "The selected native cow or calf class has no dedicated V1 item code."
    for path, _, obj, field in _matches(record, original):
        obj[field] = "unclassified"
        changes.append((path, "ox", "unclassified", explanation))
    if not changes:
        return []
    document = record["document"]
    wording = _WORDING.get(document["source_id"])
    if wording:
        before, after = wording
        for ri, reason in enumerate(record["reasoning"]):
            text = reason["text"]
            if before in text:
                reason["text"] = text.replace(before, after)
                changes.append((f"/reasoning/{ri}/text", text, reason["text"],
                                "Correct the earlier description of the coarse classification."))
    return changes
