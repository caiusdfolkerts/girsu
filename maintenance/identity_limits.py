"""Withhold existing links across clauses supported only by a shared name.

A name reading, including a supported restoration, and the identity of its
bearer are distinct questions. Preserve the old lists as non-exhaustive
candidates, along with every attested mention, role and relationship.
"""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, walk


def decisions():
    return decisions_for("identity_limits", key="link")


# The two apparent references and their intervening clauses were read together.
_CASES = {
    "P110622": (
        "rel11", ["m3", "m8"], ["source", "document_party"], [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20],
        "The first E-iri-kibi, with supplied e2, is the cook in the ki clause of a "
        "confirmation. An oath clause intervenes before a new numbered E-iri-kibi "
        "posting and another oath context. The spelling is compatible. Neither the "
        "title nor the confirmation parties recur to identify this second bearer."),
    "P114753": (
        "rel1", ["m1", "m8"], ["intermediary", "associated_person"],
        [13, 16, 17, 20, 24, 26, 28, 30, 33, 34, 35, 36, 38],
        "Naba-saga at the close supports the supplied ending of na-ba-[sa6] "
        "in the first giri3 clause. Several other intermediaries follow. The "
        "closing name after the purchase and excess figures has no giri3 or "
        "identifying detail tying it specifically to that earlier intermediary. "
        "The shared reading leaves personal identity open."),
    "P131122": (
        "rel5", ["m3", "m5"], ["recipient"], [5, 6, 7, 8, 10, 11, 12, 13, 16, 19, 20, 21],
        "The tablet identifies the receiver Lu-Dumuzi as a child of Mani. "
        "The only surviving envelope line names Lu-Dumuzi with kiszib3, "
        "without a parent. The sole legend also names Lu-Dumuzi, there a "
        "child of Ur-Lamma. The envelope designation could correspond to the "
        "receiver or to the legend owner. The documentary connection survives "
        "without deciding that personal identification or equating the parents."),
    "P131530": (
        "rel5", ["m10", "m11"], [], [11, 12, 13, 14, 16, 17],
        "The intact Geme-gada supports the queried spelling in the preceding "
        "filiation. Each dumu clause names a different child. The first posting "
        "precedes the kikken-da gub-ba-me caption, while the other carries "
        "libir-am3. The same allocation also occurs for others. A common parent "
        "is possible, but no joint child designation or further identifier "
        "establishes that the two parent references denote one person."),
    "P133828": (
        "rel27", ["m4", "m11"], ["recipient", "document_party"], list(range(8, 19)),
        "The Ur-Gatumdu receipt with szu ba-ti has its own oath context. Three "
        "other repayment and oath pairs intervene before an Ur-Gatumdu occurs "
        "with a different amount and su-su. The adjacent oath repeats that "
        "repayment name. Nothing beyond the name links the liable party to "
        "the earlier receiver, so correspondence across the two sums remains open."),
}


def _review(record, ix):
    sid = record["document"]["source_id"]
    require(sid in _CASES, "unreviewed name coincidence")
    key, pair, roles, rows, text = _CASES[sid]
    group = ix[key]
    people = [ix[m] for m in pair]
    require(group in record["relations"] and group["type"] == "local_coreference"
            and group["members"] == pair and all(m["kind"] == "person" for m in people)
            and people[0]["search_form"] == people[1]["search_form"] and people[0]["search_form"],
            "different name pair")
    related = [z for z in record["relations"] if set(pair).intersection(
        [z.get("subject_id"), z.get("object_id"), *(z.get("members") or [])])]
    links = [(p, e.get("action")) for e in record["entries"]
             for p in e.get("participants") or [] if p["ref"] in pair]
    require(sorted({p["role"] for p, _ in links}) == sorted(roles),
            "different name context")
    if not roles:
        require([(a["subject_id"], a["object_id"]) for a in related if a["type"] == "child_of"]
                == [("m6", "m10"), ("m7", "m11")], "different child pair")
    for _, obj in walk(record):
        for field, value in obj.items():
            if field != "id":
                require(value != key and not (isinstance(value, list) and key in value),
                        "existing dependency or assessment")
    require(all(any(sp["line"] in rows for ref in m["evidence"] for sp in ix[ref]["spans"])
                for m in people), "different party evidence")
    pin = digest(encode([record["document"]["source_version"], people, related, links, rows, text]))
    return dict(link=key, pin=pin), rows, text


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    step, rows, text = _review(record, ix)
    require(plan == [step], "changed identity decision")
    editor = RecordBuilder._for_edit(record, original, namespace="local_limit")
    z = ix[step["link"]]
    target = dict(record_id=z["id"], field="/members")
    option = dict(id=editor.new_id("candidate"),
                  assignments=[dict(target=target.copy(), value=z["members"])])
    refs = [editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in rows]
    z["members"] = None
    key = editor.qualify([target], "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
                         text, refs, null_reason="unresolved",
                         alternatives=dict(exhaustive=False, options=[option]))
    return [dict(id=z["id"], assessment=key, targets=[target])]
