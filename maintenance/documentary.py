"""Distinguish composite legends, physical parts and named documentary attributions."""

from collections import defaultdict
from functools import cache
import re

from .storage import decisions_for, require
from .validator import _witness
from .validator.common import line_tokens


_ROLES = {"document_party", "referenced_document_party"}
_MARKS = str.maketrans("", "", "[]#!?<>")

# The second party follows u3 in a single attribution, on the same line
# or its continuation. Retain the distinct mention and original entry role.
_JOINT = {
    ("P101907", 7): "ur-e2-an-na",
    ("P131193", 17): "lu2-{d}nin-gir2-su",
    ("P204147", 10): "lugal-iri-mu",
    ("P209832", 11): "ur-gu2-edin-na",
}


def _markers(record, original):
    doc = record["document"]
    if b"kiszib" not in original:
        return
    parties = [(e["id"], p) for e in record["entries"] for p in e.get("participants", [])
               if p["role"] in _ROLES and p["ref"]]
    if not parties:
        return
    text, lines = _witness(doc, original)
    tokens = {n: line_tokens(line) for n, line in enumerate(lines, 1) if "kiszib" in line}
    anchors = {ev["id"]: ev["spans"] for ev in doc["evidence"]}
    mentions = {m["id"]: m for m in record["mentions"]}
    for entry, link in parties:
        mention = mentions.get(link["ref"])
        if not mention:
            continue
        # The marker immediately precedes this occurrence, including when
        # the link evidence selects only the name. Do not match by spelling.
        span = anchors[mention["evidence"][0]][0]
        n, i = span["line"], span["token_start"]
        if span.get("character_start", 0):
            continue
        if n in tokens and i and tokens[n][i - 1].translate(_MARKS) == "kiszib3":
            yield (n, i - 1, tokens[n][i - 1]), entry, link, mention
            continue
        if not any(sid == doc["source_id"] for sid, _ in _JOINT):
            continue
        phrase = " ".join(text[k] for k in link["evidence"]).replace("\n", " ")
        if "u3 " + mention["literal"] not in phrase:
            continue
        for line in (n - 1, n):
            if (line in tokens and tokens[line][0] == "kiszib3"
                    and _JOINT.get((doc["source_id"], line)) == mention["literal"]):
                yield (line, 0, "kiszib3"), entry, link, mention
                break


def _missing(record, original):
    groups = defaultdict(list)
    for cue, entry, link, mention in _markers(record, original):
        groups[cue, link["ref"], link["role"]].append((entry, link, mention))
    if not groups:
        return
    entries = {e["id"] for e in record["entries"]}
    anchors = {a["id"]: a["spans"] for a in record["document"]["evidence"]}
    captions = defaultdict(list)
    for rel in record["relations"]:
        if rel["type"] == "unclassified" and "kiszib" in rel["native_label"]:
            for key in rel["evidence"]:
                for s in anchors[key]:
                    captions[s["line"]].append((s, rel))
    native = {(e["id"], p["ref"]) for e in record["entries"] for p in e.get("participants", [])
              if p["role"] == "unclassified" and "kiszib" in p["native_label"]}
    for ((line, start, word), ref, _), links in groups.items():
        if all((e, ref) in native for e, _, _ in links):
            continue
        nearby = {rel["id"]: rel for s, rel in captions[line]
                  if s["token_start"] <= start < s["token_end"]}
        for rel in nearby.values():
            ends = {rel["subject_id"], rel.get("object_id")}
            if ref in ends and entries.intersection(ends.union(rel.get("scope_refs", []))):
                break
        else:
            yield word, line, start, ref, links, nearby


def _composite(record, original):
    """The object directive alone does not distinguish an edited CDLI composite."""
    doc = record["document"]
    parts = doc.get("parts", [])
    if len(parts) != 1 or parts[0]["kind"] == "composite_seal_legend":
        return None
    header = original.split(b"\n", 1)[0].decode().strip()
    if (re.fullmatch(r"&P[0-9]{6} = CDLI Seals [0-9]{6} \(composite\)", header)
            and header == f'&{doc["source_id"]} = {doc["edition"].strip()}'
            and any(line.strip() == b"@object seal" for line in original.splitlines())):
        return parts[0]
    return None


def composite(record, original):
    part = _composite(record, original)
    if not part:
        return None
    require(part["kind"] == "seal" and part["parent_id"] is None,
            f"{part['id']}: inspect the part structure of the edited seal legend")
    part["kind"] = "composite_seal_legend"
    return dict(id=part["id"], prior="seal", kind=part["kind"])


def errors(record, original):
    part = _composite(record, original)
    if part:
        yield f"{part['id']}: CDLI composite seal requires composite_seal_legend"
    for _, line, _, ref, links, _ in _missing(record, original):
        yield f"{links[0][1]['id']}: kiszib3 at L{line} lacks scoped attribution to {ref}"


@cache
def _dependencies():
    return decisions_for("marker_dependencies")


def check_dependencies(record, version, changes):
    """An entry-level qualification may concern a different party on the same row.

    Replay the assessed historical transfers. New indirect links require review
    against the actual qualification and the named parties, even on a known ID.
    """
    if not changes:
        return
    targets = {q["id"]: q["targets"] for q in record["qualifications"]}
    for change in changes:
        if not change.get("inherited"):
            continue
        key = change["id"]
        for q in set(change["inherited"]):
            if (dict(record_id=key, field="/scope_refs") in targets[q]
                    and not any(t["field"] == "/role" and t["record_id"] in change["links"]
                                for t in targets[q])):
                sid = record["document"]["source_id"]
                prior, pairs = _dependencies().get(sid, (None, ()))
                require(prior == version and [q, key] in pairs,
                        f"{sid}: inspect indirect documentary attribution from {q} to {key}")


def attribute(record, original):
    """Preserve the documentary role and stage. This never supplies a sealing act."""
    changes = []
    for word, line, start, ref, links, nearby in _missing(record, original):
        scopes = list(dict.fromkeys(e for e, _, _ in links))
        ids = [p["id"] for _, p, _ in links]
        label = links[0][2]["literal"]
        existing = [r for r in nearby.values()
                    if "value" in r and set(r.get("scope_refs", [])).issubset(scopes)
                    and (r["subject_id"] == ref or
                         (r["subject_id"] in scopes and r["value"]
                          and r["value"]["code"] == "unclassified"
                          and r["value"]["native_term"] in (word, word + " " + label)))]
        if len(existing) == 1 and (len(links) == 1 or existing[0]["subject_id"] == ref):
            rel = existing[0]
            before = rel.copy()
            rel.update(subject_id=ref, scope_refs=scopes)
        else:
            before = None
            evidence = list(dict.fromkeys(k for _, p, _ in links for k in p["evidence"]))
            anchors = record["document"]["evidence"]
            span = dict(line=line, token_start=start, token_end=start + 1)
            if not any(a["id"] in evidence and any(
                    s["line"] == line and s["token_start"] <= start < s["token_end"]
                    for s in a["spans"]) for a in anchors):
                key = next((a["id"] for a in anchors if a["spans"] == [span]), None)
                if not key:
                    key = "cue_" + ids[0]
                    anchors.append(dict(id=key, spans=[span]))
                evidence.insert(0, key)
            rel = dict(id="marker_" + ids[0], type="unclassified", native_label=word,
                       subject_id=ref, scope_refs=scopes, evidence=evidence,
                       value=dict(code="unclassified", native_term=word))
            record["relations"].append(rel)
        inherited = []
        for q in record["qualifications"]:
            fields = {t["field"] for t in q["targets"] if t["record_id"] in ids}
            if any(t["record_id"] in scopes and t["field"] == "/participants"
                   for t in q["targets"]):
                fields.add("/role")
            if fields:
                require("alternatives" not in q, f"{ids}: inspect conditional attribution")
                for field, path in (("/role", "/scope_refs"), ("/ref", "/subject_id")):
                    target = dict(record_id=rel["id"], field=path)
                    if field in fields and target not in q["targets"]:
                        q["targets"].append(target)
                        inherited.append(q["id"])
        changes.append(dict(id=rel["id"], prior=before, links=ids, inherited=inherited,
                            cue=[line, start, word]))
    return changes
