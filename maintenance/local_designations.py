"""Bind the local noun on selected V1 amount and rate statements.

Each evidence row gives the source ID, exact pre-amendment digest (checked by
amendments.successor) and reviewed selections. Each selection gives the item,
amount, prior designation, word, line, zero-based token and digest of any
existing item assessments with their reasons. These pins do not license a
general rule about -bi, shared headings, or the denotation of a commodity.
"""

from collections import defaultdict
import re

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("local_designations", key=0)


def _tokens(index, references):
    for ref in references or ():
        for span in index[ref]["spans"]:
            for token in range(span["token_start"], span["token_end"]):
                yield span["line"], token


def _scope(record, index):
    items, amounts, occupied = {}, defaultdict(list), defaultdict(set)
    for i, entry in enumerate(record["entries"]):
        for j, item in enumerate(entry.get("items") or ()):
            key = item["id"]
            items[key] = entry, f"/entries/{i}/items/{j}"
            for pos in _tokens(index, item["designation"]):
                occupied[pos].add(key)
        for measure in entry.get("measurements") or ():
            amounts[measure["subject_ref"]].append((entry["id"], measure["id"]))
            for term in (measure.get("expression") or {}).get("terms", ()):
                for pos in _tokens(index, term["evidence"]):
                    occupied[pos].add(term["id"])
    return items, amounts, occupied


def _check_repetitions(record, plan, items):
    """Keep lexical changes symmetric, without deciding that the amounts agree."""
    grants = {}
    touched = set()
    for key, mid, _, word, *_ in plan:
        entry, _ = items[key]
        touched.update((key, mid, entry["id"]))
        grants[mid] = "measurement", word
        if len(entry.get("measurements") or ()) == 1:
            grants[entry["id"]] = "entry", word
    for rel in record["relations"]:
        members = rel.get("members") or ()
        if rel["type"] != "repeated_representation" or touched.isdisjoint(members):
            continue
        require("documentary_correspondence" not in rel and len(members) == 2
                and len(set(members)) == 2 and members[0] in grants
                and grants[members[0]] == grants.get(members[1]),
                f"{rel['id']}: asymmetric lexical scope on linked amounts")


def repair(record, plan, original):
    """Select a local lexical occurrence, preserving type, prior spans and quantities."""
    doc = record["document"]
    words, lines = _witness(doc, original)
    index = local_index(record)
    items, amounts, occupied = _scope(record, index)
    _check_repetitions(record, plan, items)
    assessments = defaultdict(list)
    blocked = set()
    for q in record["qualifications"]:
        keys = {t["record_id"] for t in q["targets"]}
        if q["support"] != "well_supported" or "alternatives" in q:
            blocked.update(keys)
        for key in keys & items.keys():
            if any(t["field"] != "/type_id" for t in q["targets"] if t["record_id"] == key):
                blocked.add(key)
            assessments[key].append([q, index[q["reasoning_ref"]]])

    # Check every selection before altering the record. Earlier amendments may
    # already have changed unrelated fields on this same source version.
    pending = []
    for key, mid, old, word, line, token, support in plan:
        entry, path = items[key]
        item, measure = index[key], index[mid]
        kind = {"sze": "barley", "sze-bi": "barley", "ninda-bi": "bread"}.get(word)
        require(kind and item["type_id"] == kind and
                set(item) == {"id", "designation", "native_term_id", "type_id"},
                f"{key}: changed or unsupported material")
        expr = measure.get("expression")
        require(expr and expr["terms"], f"{key}: missing local operands")
        targets = {key, entry["id"], mid, expr["id"], *(t["id"] for t in expr["terms"])}
        trailing = word == "sze"
        rate = measure["function"] == "rate"
        value = measure["adopted"] or {}
        if rate:
            value = value.get("numerator") or {}
        require(not blocked.intersection(targets) and amounts[key] == [(entry["id"], mid)]
                and (measure["function"] == "amount" or (rate and trailing))
                and (not trailing or old is None) and value.get("dimension") == "capacity",
                f"{key}: changed or uncertain amount scope")
        notes = assessments[key]
        require((digest(encode(notes)) if notes else None) == support and (old or notes),
                f"{key}: changed or missing material support")
        require(1 <= line <= len(lines) and token >= 0, f"{key}: invalid word position")
        pos = line, token
        tokens = line_tokens(lines[line - 1])
        operands = {p for term in expr["terms"] for p in _tokens(index, term["evidence"])}
        position = "after" if trailing else "before"
        adjacent = (max(operands, default=None) == (line, token - 1) if trailing else
                    min(operands, default=None) == (line, token + 1) and token + 1 < len(tokens)
                    and re.match(r"[0-9]+(?:/[0-9]+)?\(", tokens[token + 1]))
        require(not occupied[pos] - {key} and pos in _tokens(index, entry["evidence"])
                and {n for n, _ in operands} == {line} and adjacent
                and token < len(tokens) and tokens[token] == word and tokens.count(word) == 1,
                f"{key}: expected one local {word} immediately {position} the operands")
        occupied[pos].add(key)
        spans = [dict(line=line, token_start=token, token_end=token + 1)]
        ref = next((e["id"] for e in doc["evidence"] if e["spans"] == spans), None)
        if (ref and item["designation"] == [ref] and
                item["native_term_id"] == native_term_id([ref], words)):
            continue
        require(item["designation"] == old and
                item["native_term_id"] == (native_term_id(old, words) if old else None)
                and (old is None or (len(old) == 1 and words[old[0]] == word.removesuffix("-bi")
                                     and all(n != line for n, _ in _tokens(index, old)))),
                f"{key}: changed or qualified prior designation")
        if ref is None:
            ref = "local_word_" + key
            require(ref not in index, f"{key}: local evidence ID collision")
            words[ref] = word
        # A reviewed relocation to a counterpart can free the original
        # noun for a different subject on its own line.
        for previous in _tokens(index, old):
            occupied[previous].remove(key)
        pending.append((key, path, old, ref, spans, mid, word, line))

    changes = []
    for key, path, old, ref, spans, mid, word, line in pending:
        if ref not in index:
            doc["evidence"].append(dict(id=ref, spans=spans))
        index[key].update(designation=[ref], native_term_id=native_term_id([ref], words))
        reason = (f"L{line} writes {word} immediately before {mid}. "
                  "Use that local counterpart word and retain the existing classification.")
        if word == "sze":
            reason = (f"L{line} writes sze immediately after the operands of {mid}. "
                      "Attach the grain designation to that subject only.")
        changes.append(dict(id=key, path=path, prior=old, result=[ref], reason=reason))
    return changes
