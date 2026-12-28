"""Reconcile reviewed letter and legal genres with the V1 document index."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("document_genres", key="document")


_LETTERS = {
    "P111272": ("q9", 11, "he2-eb2-la2-e"),
    "P111420": ("q9", 12, "[ugu2]-ba ha-na-a-ga2-ga2"),
    "P112517": ("q7", 10, "he2-na-ab-szum2-mu"),
    "P134206": ("q5", 11, "he2-na-ab-szum2-mu"),
    "P135179": ("q7", 12, "he2-na-ab-szum2-mu"),
    "P145595": ("q10", 9, "he2-na-ab-szum2#-mu"),
    "P145598": ("q8", 9, "he2-na-szum2-mu"),
    "P145603": ("q13", 13, "szu ha-bar-re"),
    "P145606": ("q7", 12, "na-ba-an-du3"),
    "P332307": ("q10", 12, "he2-na-ab-szum2-mu"),
    "P340484": ("q9", 13, "he2-na-ab-szum2-mu"),
    "P493331": ("q7", 8, "szu he2-bar-re"),
}
_LEGAL = {
    "P111301": ("q15", "is legal record", {9: "in-szi-sa10", 12: "nu-u3-gi4-gi4#-[da]",
                  15: "mu lugal-bi in-pa3", 16: "igi lu2-{d}dumu-zi-da dumu in-na-na"}),
    "P128445": ("q4", "Whole completed legal-case/confirmation", {5: "di til-la", 10: "ba-na-gi-in"}),
    "P355978": ("q13", "Whole legal guarantee", {7: "szu-du8-a-ni in-<gub>", 9: "tukum-bi nu-mu-de6",
                                                  13: "mu lugal-bi in-pa3"}),
}
_AGREEMENTS = {
    "P129801": ({"q1": "connected loan and repayment", "q7": "silver as loan principal",
                 "q10": "witness role"},
                ["ev1", "ev2", "ev4", "ev6", "ev7", "ev18", "ev21", "ev24", "ev26"],
                [5, 6, 9, 11, 13, 14, 15, 17, 18],
                "The silver loan at L5–6 sets an addition for ten gin2. L9 records receipt. "
                "The separate return undertaking at L11 is followed by the royal oath at L13 "
                "and four witness clauses at L14–18. Together these record the terms of a sworn "
                "loan agreement. Its legal classification leaves the damaged names, offices and "
                "closing lines open. The return remains prospective."),
    "P142559": ({"q2": "spoken agreement", "q4": "witness list authenticate the agreement",
                 "q5": "spoken repayment undertaking"},
                ["ev4", "ev5", "ev8", "ev17", "ev18", "ev23", "ev24", "ev25", "ev26", "ev27",
                 "ev30", "ev31", "ev32", "ev33", "ev34"],
                [5, 6, 9, 10, 11, 12, 14, 15, 16, 17, 18, 19, 20, 21, 22],
                "The silver receipt and grant of land for cultivation at L5–11 precede an "
                "undertaking to pay at the threshing floor and a separate condition for nonpayment. "
                "The royal oath at L18 and witnesses at L19–22 authenticate this agreement. "
                "Its legal character does not settle a finer form of tenure or establish performance "
                "of either prospective clause."),
}


def _plan(record, original):
    doc = record["document"]
    sid = doc["source_id"]
    require(doc["document_type"] == "other" and doc["coverage"]["status"] == "complete"
            and sid in _LETTERS.keys() | _LEGAL.keys() | _AGREEMENTS.keys(), "wrong document or genre")
    ix = local_index(record)
    text, lines = _witness(doc, original)
    target = dict(record_id=doc["id"], field="/document_type")
    claims = [q for q in record["qualifications"] if target in q["targets"]]
    result = "letter" if sid in _LETTERS else "legal_record"
    step = dict(document=doc["id"], result=result, pin=digest(encode(record)))
    if sid in _AGREEMENTS:
        checks, refs, positions, note = _AGREEMENTS[sid]
        require(not claims and [span["line"] for k in refs for span in ix[k]["spans"]] == positions
                and all(text[k] == " ".join(line_tokens(lines[n - 1])) for k, n in zip(refs, positions)),
                "changed clauses or prior genre assessment")
        for key, phrase in checks.items():
            q = ix[key]
            require(q in record["qualifications"] and q["support"] == "well_supported"
                    and "alternatives" not in q and phrase in ix[q["reasoning_ref"]]["text"],
                    "changed agreement assessment")
        actions = [(e["action"]["type"], e["action"]["state"]) for e in record["entries"]]
        expected = [("receipt", "source_asserts_completed")]
        if sid == "P129801":
            expected += [("obligation", "owed")]
            require(text["ev2"].startswith("ku3 ur5-ra masz-bi ") and text["ev6"] == "su-su-dam"
                    and text["ev7"] == "mu lugal i3-pa3"
                    and ix["rel2"]["scope_refs"] == ["e1", "e2"], "changed sworn loan")
        else:
            expected += [("allocation", "source_asserts_completed"), ("obligation", "stated"),
                         ("obligation", "intended"), ("obligation", "stated")]
            require(text["ev17"].endswith("GAN2 nam-apin-la2-sze3") and text["ev18"] == "in-na-an-szum2"
                    and text["ev23"] == "ku3-bi ki-su7-ta szum2-mu-da"
                    and text["ev25"] == "tukum-bi ku3-[bi] la#-ba-an-szum2"
                    and text["ev30"] == "mu lugal-bi in-pa3", "changed grant or repayment clauses")
        require(actions == expected and sum(p["role"] == "witness" for e in record["entries"]
                                           for p in e.get("participants") or []) == 4,
                "changed agreement or witness list")
        return dict(step, premises=list(checks), evidence=refs, reason=note)
    if sid in _LETTERS:
        key, n, command = _LETTERS[sid]
        phrase = "Actual letter address/formula and prospective commands"
        cues = {6: "u3-na-du11" if sid == "P135179" else "u3-na-a-du11", n: command}
        require(any((e.get("action") or {}).get("state") == "intended" for e in record["entries"]),
                "missing prospective command")
    else:
        key, phrase, cues = _LEGAL[sid]
    require(len(claims) == 1 and claims[0]["id"] == key and claims[0]["targets"] == [target]
            and claims[0]["support"] == "well_supported" and "alternatives" not in claims[0],
            "changed or competing genre assessment")
    reason = ix[claims[0]["reasoning_ref"]]
    refs = reason["evidence_refs"]
    require(phrase in reason["text"] and all(
        " ".join(line_tokens(lines[n - 1])) == word and
        any(text[k] == word and [span["line"] for span in ix[k]["spans"]] == [n] for k in refs)
        for n, word in cues.items()), "changed genre grounds or anchor")
    return dict(step, claim=key, evidence=refs)


def repair(record, plan, original):
    require(plan == [_plan(record, original)], "changed genre decision")
    step, = plan
    doc = record["document"]
    qid = step.get("claim")
    if qid is None:
        editor = RecordBuilder._for_edit(record, original, namespace="document_genre")
        target = dict(record_id=doc["id"], field="/document_type")
        qid = editor.qualify([target], "well_supported", ["meaning", "evidence_dependence"],
                             step["reason"], step["evidence"])
    doc["document_type"] = step["result"]
    return [dict(id=doc["id"], prior="other", result=step["result"], assessment=qid)]
