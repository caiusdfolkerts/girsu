"""Replay assessed name boundaries on one exact reconciled version.

Each evidence row is [source ID, prior digest, selections]. A selection gives
the mention ID, prior key, lexical key, evidence IDs and the construction that
supports the boundary. The caller checks the prior digest before any pass.
"""

import re

from .storage import decisions_for, require
from .validator import _witness, conservative_search_form, line_tokens, local_index


def decisions():
    return decisions_for("case_endings", key=0)


# The non-source constructions require a separately written local stem. These
# phrases describe the inspected evidence, not a rule for parsing new names.
_CONTEXT = {
    "mu": ("sze3", "the enclosing mu ... -sze3 phrase"),
    "dumu": ("me", "the plural dumu statement with multiple child links"),
    "kin": ("ke4", "the kinship construction"),
    "szu": ("ke4", "the subject of szu ba-ti"),
    "tum3": ("ke4", "the actor expression with tum3-dam"),
    "gi": ("ra", "the dative phrase before confirmation"),
    "szum": ("ra", "the dative phrase with su-su-de3 ba-szum2"),
    "ki": ("ka", "the local ki ... -ka i3-gal2 construction"),
    "ARAD2": ("ka", "the possessive ARAD2 construction"),
}


def _personal(item, index, evidence, lines, links, blocked, qualified):
    key, old, new, refs, representative = item
    obj = index[key]
    anchor, = obj["evidence"]
    span, = index[anchor]["spans"]
    pos, line = span["token_start"], span["line"]
    words = line_tokens(lines[line - 1])
    tag, *ids = representative.split(":")
    stem, _, suffix = old.rpartition("-")
    require(obj["kind"] == "person" and key not in blocked | qualified
            and anchor == refs[0] and evidence[anchor] == obj["literal"] == conservative_search_form(old) == old
            and "character_start" not in span and span["token_end"] == pos + 1 and words[pos] == old
            and not re.search(r"\?|\.\.\.|(?:^|-)x(?:-|$)", old)
            and stem == new and new and old != "tul2-ta",
            f"{key}: changed or qualified personal name")
    expected = [anchor]
    if tag == "plural":
        require(suffix == "me" and words == ["dumu", old] and len(ids) >= 2
                and len(set(ids)) == len(ids), f"{key}: missing plural dumu clause")
        children = []
        for rel_id in ids:
            rel = index[rel_id]
            child = rel.get("subject_id")
            require(rel_id not in blocked and rel["type"] == "child_of"
                    and rel["object_id"] == key and child not in blocked
                    and index[child]["kind"] == "person" and child not in children
                    and any(evidence[ref] == "dumu " + old for ref in rel["evidence"]),
                    f"{key}: changed child of plural clause")
            children.append(child)
            expected.extend(rel["evidence"])
            expected.extend(index[child]["evidence"])
        preceding = [index[index[child]["evidence"][0]]["spans"][0]["line"] for child in children]
        require(sorted(preceding) == list(range(line - len(ids), line)),
                f"{key}: nonadjacent plural group")
        context = f"the plural dumu clause following {len(ids)} separately listed children"
    else:
        link_id, *kin = ids
        link = links[link_id]
        owner = link["ref"]
        require(link_id not in blocked and owner not in blocked and index[owner]["kind"] == "person",
                f"{key}: changed or held endpoint")
        if kin:
            rel_id, = kin
            rel = index[rel_id]
            require(rel_id not in blocked and rel["type"] in ("child_of", "sibling_of")
                    and {rel["subject_id"], rel["object_id"]} == {owner, key}
                    and (rel["type"] == "sibling_of" or rel["object_id"] == key)
                    and words[pos - 2:pos] == [index[owner]["literal"],
                                               "dumu" if rel["type"] == "child_of" else "szesz"]
                    and any(old in evidence[ref] for ref in rel["evidence"]),
                    f"{key}: changed kin phrase")
            expected.extend(rel["evidence"])
        else:
            require(owner == key, f"{key}: changed participant")
        expected.extend(link["evidence"])
        if tag == "kin_source":
            require(suffix == "ta" and link["role"] == "source" and kin and pos >= 3
                    and words[pos - 3] == "ki" and pos == len(words) - 1
                    and any(" ".join(words[pos - 3:pos + 1]) in evidence[ref] for ref in link["evidence"]),
                    f"{key}: changed source heading")
            context = f"the full source phrase on {link_id} ending with the kin designation"
        else:
            require(tag == "receiver" and suffix == "ke4" and link["role"] == "recipient"
                    and any(old in evidence[ref] for ref in link["evidence"])
                    and any("szu ba-ti" in evidence[ref] and any(
                        p["line"] in (line, line + 1, line + 2) for p in index[ref]["spans"])
                        for ref in link["evidence"]),
                    f"{key}: changed receipt")
            context = f"the subject of szu ba-ti on {link_id}"
    require(refs == list(dict.fromkeys(expected)), f"{key}: changed evidence")
    return (f"L{line} {old} occurs in {context}. The final -{suffix} belongs to that clause. "
            f"The personal key retains {new}.")


def _reason(item, index, evidence, lines, links, blocked):
    key, old, new, refs, scope = item
    mention = index[key]
    require(mention["kind"] == "person" and key not in blocked,
            f"{key}: uncertain or non-person mention")
    literal = mention["literal"]
    require(mention["evidence"] == refs[:1] and evidence[refs[0]] == literal,
            f"{key}: changed literal")
    span, = index[refs[0]]["spans"]
    line = span["line"]
    tokens = line_tokens(lines[line - 1])
    pos = span["token_start"]
    require(span["token_end"] == pos + 1 and tokens[pos] == literal
            and conservative_search_form(literal) == old
            and not re.search(r"\?|\.\.\.|(?:^|-)x(?:-|$)", literal),
            f"{key}: unsupported name boundary")
    if scope.startswith("source:"):
        link_id = scope.split(":", 1)[1]
        link = links[link_id]
        require(link_id not in blocked and link["role"] == "source" and link["ref"] == key
                and tokens[-2:] == ["ki", literal] and pos == len(tokens) - 1
                and any(ref in link["evidence"] and "ki " + literal in evidence[ref]
                        for ref in refs[1:]), f"{key}: changed source phrase")
        suffix = "ta"
        text = f"L{line} ki {literal} marks the source on {link_id}."
    else:
        suffix, context = _CONTEXT[scope]
        require(new in (evidence[ref] for ref in refs[1:]) and
                " ".join(tokens) in (evidence[ref] for ref in refs),
                f"{key}: missing local comparison")
        text = f"L{line} {literal} occurs in {context}. The separate spelling {new} supports the stem."
    require(new and old == new + "-" + suffix and old != "tul2-ta",
            f"{key}: changed ending or lexical -ta")
    return f"{text} Only the final -{suffix} falls outside the lexical key {new}."


def _place_context(item, index, evidence, lines, links, blocked, span, anchor):
    key, old, new, refs, representative = item
    suffix = old.rsplit("-", 1)[-1]
    label, _, bound = representative.partition(":")
    tokens = line_tokens(lines[span["line"] - 1])
    if label == "route":
        rel = index[bound]
        label = old + " du-ni"
        pos = span["token_start"]
        require(not links and new.endswith("{ki}") and " " not in new
                and suffix in ("sze3", "ta") and span["token_end"] == pos + 1
                and bound not in blocked and rel["type"] == "unclassified"
                and rel.get("object_id") == key and rel.get("native_label") == label
                and tokens[pos:pos + 2] == [old, "du-ni"]
                and refs == [anchor, *rel["evidence"]]
                and any(label in evidence[r] and any(
                    p["line"] == span["line"] and p["token_start"] <= pos
                    and p["token_end"] >= pos + 2 for p in index[r]["spans"])
                    for r in rel["evidence"]),
                f"{key}: changed route clause")
        direction = "destination" if suffix == "sze3" else "origin"
        return (f"L{span['line']} {label} identifies the {direction} in {bound}. "
                f"The outer -{suffix} marks direction. The place key retains {new}.")
    require(" ".join(tokens[span["token_start"]:span["token_end"]]) == old
            and span["token_end"] == len(tokens)
            and all(any(p["line"] == span["line"] for p in index[r]["spans"]) for r in refs),
            f"{key}: changed local phrase")
    if label == "office":
        rel = index[bound]
        require(suffix in ("ta", "sze3") and not links and bound not in blocked and rel["type"] == "affiliation"
                and rel["object_id"] == key and new.endswith("{ki}") and " " not in new
                and tokens[-2] in ("ensi2", "sanga", "aga3-us2")
                and tokens[0] == {"ta": "ki", "sze3": "mu"}[suffix]
                and set(refs) == {anchor, *rel["evidence"]}
                and any(" ".join(tokens[-2:]) in evidence[r] for r in rel["evidence"]),
                f"{key}: changed office or purpose phrase")
        context = "the enclosing " + tokens[0] + " clause of " + bound
    else:
        require(links and links[0]["id"] == bound
                and all(p["role"] in ("storage_location", "reference_location")
                        and p["id"] not in blocked and any(old in evidence[r] for r in p["evidence"])
                        for p in links)
                and set(refs) == {anchor, *links[0]["evidence"]},
                f"{key}: changed local reference")
        if label == "seed":
            require(suffix == "sze3" and new.startswith("a-sza3 ")
                    and tokens[:span["token_start"]] in (["sze-numun"], ["sze", "numun"]),
                    f"{key}: missing seed caption")
            context = "the seed field caption"
        else:
            require(label == "granary" and suffix == "ta"
                    and (tokens[0] == "i3-dub" and span["token_start"] in (0, 1)
                         or tokens[:2] == ["sze-numun-sze3", "i3-dub"] and span["token_start"] == 2),
                    f"{key}: missing granary caption")
            context = "the granary caption"
    return (f"L{span['line']} {' '.join(tokens)} retains {new} in {context}. "
            f"The outer -{suffix} belongs to that clause. The indexed place retains its written stem.")


def _direction(item, index, evidence, lines, endpoints, blocked, qualified, kind):
    key, old, new, refs, representative = item
    obj = index[key]
    anchor, = obj["evidence"]
    span, = index[anchor]["spans"]
    links = [p for p in endpoints if p["ref"] == key]
    require(obj["kind"] == kind and key not in blocked | qualified
            and evidence[anchor] == obj["literal"] == conservative_search_form(old) == old
            and "character_start" not in span and refs[0] == anchor,
            f"{key}: changed or qualified {kind}")
    stem, _, suffix = old.rpartition("-")
    excluded = ("-ta", "-sze3") if kind == "institution" else ("-ka", "-ma", "-ta", "-sze3")
    require(new and new == stem and not new.endswith(excluded),
            f"{key}: unsupported {kind} boundary")
    if kind == "place" and representative.startswith(("route:", "office:", "seed:", "granary:")):
        return _place_context(item, index, evidence, lines, links, blocked, span, anchor)
    roles = {"ta": "source"} if kind == "institution" else {"ta": "origin", "sze3": "destination"}
    role = roles.get(old.rsplit("-", 1)[-1])
    require(role and links and representative == links[0]["id"]
            and all(p["role"] == role and p["id"] not in blocked for p in links)
            and all(any(old in evidence[x] for x in p["evidence"]) for p in links)
            and set(refs) == {anchor, *(x for x in links[0]["evidence"] if old in evidence[x])},
            f"{key}: changed direction or scope")
    return (f"L{span['line']} {old} marks the {role} on {representative}. "
            f"The outer -{suffix} marks direction. The {kind} key retains {new}.")


def repair(record, plan, original, *, endpoint=None):
    """Retain literals, links and prior assessments. Add a narrow, positive boundary claim."""
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    links = {p["id"]: p for entry in record["entries"] for p in entry.get("participants", [])}
    blocked = {t["record_id"] for q in record["qualifications"]
               if q["support"] != "well_supported" or "alternatives" in q
               for t in q["targets"]}
    if endpoint:
        field = "participants" if endpoint == "institution" else "places"
        endpoints = [p for e in record["entries"] for p in e.get(field) or []]
    qualified = {t["record_id"] for q in record["qualifications"]
                 for t in q["targets"] if t["field"] == "/search_form"}
    pending = []
    for item in plan:
        key, old, new, refs, _ = item
        mention = index[key]
        claim, reason = "q_case_" + key, "reason_case_" + key
        if mention["search_form"] == new and claim in index and reason in index:
            continue
        require(mention["search_form"] == old and claim not in index and reason not in index,
                f"{key}: changed key or conflicting assessment ID")
        if endpoint:
            text = _direction(item, index, evidence, lines, endpoints, blocked, qualified, endpoint)
        elif item[-1].startswith(("kin_source:", "plural:", "receiver:")):
            text = _personal(item, index, evidence, lines, links, blocked, qualified)
        else:
            text = _reason(item, index, evidence, lines, links, blocked)
        pending.append((key, old, new, refs, claim, reason, text))

    return _publish(record, index, pending)


def exact(record, plan, original):
    """Separate an assessed case ending on a specifically bound spelling."""
    index = local_index(record)
    evidence, _ = _witness(record["document"], original)
    pending = []
    for key, old, new, anchor, literal, line, basis in plan:
        mention = index[key]
        claim, reason = "q_case_" + key, "reason_case_" + key
        slot = dict(record_id=key, field="/search_form")
        require(mention in record["mentions"] and mention["evidence"] == [anchor]
                and mention["literal"] == evidence[anchor] == literal
                and {p["line"] for p in index[anchor]["spans"]} == {line}
                and mention["search_form"] == old == conservative_search_form(literal),
                f"{key}: changed lexical evidence")
        stem, _, suffix = old.rpartition("-")
        require(new and new == stem and old != "tul2-ta"
                and suffix in {"ta", "sze3", "da", "ke4"} and basis.strip(),
                f"{key}: expected one grammatical ending")
        require(all(slot not in q["targets"] for q in record["qualifications"])
                and claim not in index and reason not in index, f"{key}: already assessed")
        refs = [anchor]
        if new == "ur-{d}ba-ba6" and not old.endswith("-ta"):
            refs.extend(ev for m in record["mentions"] if m["literal"] == new for ev in m["evidence"])
            require(len(refs) > 1, f"{key}: missing local stem")
        pending.append((key, old, new, refs, claim, reason, basis))
    return _publish(record, index, pending)


def _publish(record, index, pending):
    changes = []
    for key, old, new, refs, claim, reason, text in pending:
        index[key]["search_form"] = new
        record["qualifications"].append(dict(
            id=claim, targets=[dict(record_id=key, field="/search_form")],
            support="well_supported", impact=["meaning", "evidence_dependence"],
            reasoning_ref=reason))
        record["reasoning"].append(dict(id=reason, evidence_refs=refs, premise_refs=[], text=text))
        changes.append(dict(id=key, prior=old, new=new, assessment=claim))
    return changes


def field_name(record, plan, original):
    """Match the extent of a restored field key to its intact local parallels."""
    index = local_index(record)
    evidence, _ = _witness(record["document"], original)
    (key, claim, parallels, text), = plan
    mention, q = index[key], index[claim]
    reason = index[q["reasoning_ref"]]
    old = mention["search_form"]
    prefix, _, new = old.partition(" ")
    anchor, = mention["evidence"]
    require(prefix == "a-sza3" and new and mention["kind"] == "place"
            and mention["literal"] == evidence[anchor] and conservative_search_form(evidence[anchor]) == old
            and q["support"] == "well_supported" and "alternatives" not in q
            and q["targets"] == [dict(record_id=key, field="/search_form")]
            and any(m["condition"] == "restored" and m["evidence_ref"] == anchor
                    for m in q["reading_marks"])
            and reason["evidence_refs"] == [ref for _, ref in parallels] + [anchor] and text.strip(),
            f"{key}: changed field evidence")
    lines = set()
    for other, ref in parallels:
        exemplar = index[other]
        span, = index[ref]["spans"]
        part, = index[exemplar["evidence"][0]]["spans"]
        require(exemplar["kind"] == "place" and exemplar["search_form"] == exemplar["literal"] == new
                and evidence[ref] == old and part == dict(span, token_start=span["token_start"] + 1),
                f"{key}: changed intact field parallel")
        lines.add(span["line"])
    require(len(lines) >= 2, f"{key}: missing independent parallels")
    mention["search_form"] = new
    reason["text"] += " " + text
    return [dict(id=key, prior=old, new=new, assessment=claim, basis=text)]


def place_keys(record, plan, original):
    return repair(record, plan, original, endpoint="place")


def institutions(record, plan, original):
    return repair(record, plan, original, endpoint="institution")


def reviewed_keys(record, plan, original):
    """Apply assessed outer boundaries without weakening an earlier reading condition."""
    index = local_index(record)
    evidence, _ = _witness(record["document"], original)
    links = {p["id"]: p for e in record["entries"] for p in e.get("participants") or ()}
    require(plan and len({step[0] for step in plan}) == len(plan),
            "missing or repeated search key")
    pending, existing = [], []
    for key, old, new, literal, refs, roles, prior, text in plan:
        m = index[key]
        target = dict(record_id=key, field="/search_form")
        claims = [q for q in record["qualifications"] if target in q["targets"]]
        stem, _, ending = old.rpartition("-")
        genitive = ending == "ka" and m["kind"] in {"deity", "institution"}
        require(stem == new and new and old != "tul2-ta" and (genitive or ending in {"ta", "sze3", "ke4"})
                and m["search_form"] == conservative_search_form(literal) == old
                and m["literal"] == literal and m in record["mentions"]
                and set(m["evidence"]) <= set(refs) <= evidence.keys() and text.strip()
                and roles == [p for p, link in links.items() if link["ref"] == key]
                and (genitive or all(links[p]["role"] == "source" for p in roles))
                and (not genitive or (not prior and m["literal"] == old and
                                      (old.startswith("{d}") or old.startswith("e2 "))))
                and [q["id"] for q in claims] == ([prior] if prior else [])
                and not any(q.get("alternatives") for q in claims),
                f"{key}: changed name, source role or assessment")
        if prior:
            existing.append((key, old, new, refs, prior, text))
        else:
            claim, reason = "q_case_" + key, "reason_case_" + key
            require(claim not in index and reason not in index, f"{key}: existing decision")
            pending.append((key, old, new, refs, claim, reason, text))
    edits = _publish(record, index, pending)
    for key, old, new, refs, prior, text in existing:
        index[key]["search_form"] = new
        reason = index[index[prior]["reasoning_ref"]]
        reason["evidence_refs"] = list(dict.fromkeys(reason["evidence_refs"] + refs))
        reason["text"] += " " + text
        edits.append(dict(id=key, prior=old, new=new, assessment=prior, basis=text))
    return edits
