"""Narrow V1 lexical corrections on already adopted, unguarded title relations."""

import re

from . import _witness
from .common import line_tokens


# Only complete office terms. The vocabulary does not make every compound
# containing an office sign equivalent to that office, or settle its bearer.
TITLE_CODES = {
    "dub-sar": "scribe",
    "dub-sar lugal": "scribe",
    "sagi": "cupbearer",
    "engar": "farmer",
    "ugula": "overseer",
    "ugula-me": "overseer",
    "ugula kikken": "overseer",
    "ugula kikken2": "overseer",
    "ugula usz-bar": "overseer",
    "nu-banda3": "overseer",
    "nu-banda3-ta": "overseer",
    "nu-banda3-gu4": "overseer",
    "nu-banda3-gu4-me": "overseer",
    "ensi2": "governor",
    "gudu4": "gudu_priest",
    "szabra": "administrator",
    "szabra-e2": "administrator",
    "szabra-ta": "administrator",
    "szabra-ne": "administrator",
    "muhaldim": "cook",
    "aszgab": "leatherworker",
    "lu2 kas4": "messenger",
    "lu2-kas4": "messenger",
    "lu2 kin-gi4-a": "messenger",
    "lu2 kin-gi4-a lugal": "messenger",
    "sukkal kas4": "messenger",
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


def _mentioned_in_reasons(record, words):
    """Reserve native terms discussed in reasons outside formal title targets.

    Earlier records sometimes discuss the whole posting rather than the title
    field. An exact native reference is enough to defer. Do not select a
    meaning by parsing the author's prose.
    """
    def compact(text):
        return re.sub(r"[^a-z0-9]", "", text.lower()).replace("sz", "sh")

    reasons = [compact(reason["text"]) for reason in record.get("reasoning", ())]
    # A discussion can use the stem alone, or omit the sign index in prose.
    # These spelling variants are exclusion tests only.
    stems = {
        "nu-banda3": "nubanda",
        "nu-banda3-ta": "nubanda",
        "nu-banda3-gu4": "nubanda",
        "nu-banda3-gu4-me": "nubanda",
        "szabra-e2": "shabra",
        "szabra-ta": "shabra",
        "szabra-ne": "shabra",
        "ugula-me": "ugula",
        "lu2 kas4": "lu2kas4",
        "lu2 kin-gi4-a": "lu2kingi4a",
        "lu2 kin-gi4-a lugal": "lu2kingi4a",
    }
    return {word for word in words
            if any(stems.get(word, compact(word.split()[0])) in text for text in reasons)}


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
    discussed = _mentioned_in_reasons(record, {rel["value"]["native_term"] for _, rel in candidates})
    changes = []
    for i, relation in candidates:
        subject = relation["subject_id"]
        if subject not in subjects or subject in protected or relation["id"] in protected:
            continue
        value = relation["value"]
        word = value["native_term"]
        if word in discussed:
            continue
        phrase = word.split()
        matches = set()
        for key in relation["evidence"]:
            for span in anchors[key]:
                if "character_start" in span:
                    continue
                line = span["line"]
                tokens = line_tokens(lines[line - 1])
                stop = span["token_end"] - len(phrase) + 1
                for pos in range(span["token_start"], stop):
                    if tokens[pos:pos + len(phrase)] == phrase:
                        matches.add((line, pos))
        if len(matches) != 1:
            continue
        code = TITLE_CODES[word]
        why = (f"The adopted title has the exact native office term {word}. "
               f"Use the V1 {code} category at its existing attachment.")
        changes.append((f"/relations/{i}/value/code", value["code"], code, why))
        value["code"] = code
    return changes
