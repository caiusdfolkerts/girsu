"""Narrow V1 lexical corrections on already adopted, unguarded title relations."""

from . import _witness
from .common import line_tokens


# Only complete office terms. The vocabulary does not make every compound
# containing an office sign equivalent to that office, or settle its bearer.
TITLE_CODES = {
    "dub-sar": "scribe",
    "sagi": "cupbearer",
    "engar": "farmer",
    "ugula": "overseer",
    "nu-banda3": "overseer",
    "nu-banda3-gu4": "overseer",
    "ensi2": "governor",
    "gudu4": "gudu_priest",
    "szabra": "administrator",
    "muhaldim": "cook",
    "aszgab": "leatherworker",
}


def _guarded(record):
    protected = set()
    for q in record["qualifications"]:
        targets = list(q["targets"])
        for option in q.get("alternatives", {}).get("options", []):
            targets.extend(a["target"] for a in option["assignments"])
        for target in targets:
            if target["field"] != "/search_form":
                protected.add(target["record_id"])
    return protected


def repair_titles(record, original: bytes) -> list[tuple[str, str, str, str]]:
    """Correct an exact native office's catchall code and return the changes.

    The existing relation supplies the interpretation and attachment. The
    caller must validate the successor and preserve the returned audit trail.
    """
    candidates = []
    for i, relation in enumerate(record["relations"]):
        if relation["type"] != "title":
            continue
        value = relation["value"]
        if value and value["code"] == "unclassified" and value["native_term"] in TITLE_CODES:
            candidates.append((i, relation))
    if not candidates:
        return []

    _, lines = _witness(record["document"], original)
    anchors = {a["id"]: a["spans"] for a in record["document"]["evidence"]}
    subjects = {m["id"] for m in record["mentions"]
                if m["kind"] in {"person", "unnamed_role_holder", "collective"}}
    protected = _guarded(record)
    changes = []
    for i, relation in candidates:
        subject = relation["subject_id"]
        if subject not in subjects or subject in protected or relation["id"] in protected:
            continue
        value = relation["value"]
        word = value["native_term"]
        matches = set()
        for key in relation["evidence"]:
            for span in anchors[key]:
                if "character_start" in span:
                    continue
                line = span["line"]
                tokens = line_tokens(lines[line - 1])
                for pos in range(span["token_start"], span["token_end"]):
                    if tokens[pos] == word:
                        matches.add((line, pos))
        if len(matches) != 1:
            continue
        code = TITLE_CODES[word]
        why = (f"The adopted title has the exact native office term {word}. "
               f"Use the V1 {code} category at its existing attachment.")
        changes.append((f"/relations/{i}/value/code", value["code"], code, why))
        value["code"] = code
    return changes
