"""Supply the missing assessment of an existing local seal correspondence.

The hash dispatcher selects an individual predecessor. Only the assessment of
the existing member list changes. No identity, kinship or office is added.
"""

import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index
from .validator.common import NUMBERED


def decisions():
    return decisions_for("seal_correspondence", key="pair")


def _unmarked(ix, person, word):
    require(person["kind"] == "person" and person["search_form"] == person["literal"] == word
            and re.fullmatch(r"[a-zA-Z0-9{}-]+", word) and not re.search(r"\b[xn]\b", word),
            "different or marked name")
    anchor, = person["evidence"]
    sp, = ix[anchor]["spans"]
    require("character_start" not in sp and sp["token_end"] == sp["token_start"] + 1,
            "partial name")
    return sp["line"], sp["token_start"]


def _match(record, ix, lines):
    doc = record["document"]
    rels = record["relations"]
    require(doc["coverage"]["status"] == "complete", "partial witness")
    seals = [p for p in doc["parts"] if p["kind"] in {"seal", "composite_seal_legend"}]
    owners = [z for z in rels if z["type"] == "seal_owner"]
    require(len(seals) == len(owners) == 1 and seals[0]["kind"] == "seal"
            and owners[0]["object_id"] == seals[0]["id"] and owners[0]["subject_id"],
            "multiple, composite or unidentified seal")
    seal, ownership = seals[0], owners[0]
    owner = ix[ownership["subject_id"]]
    require(owner in record["mentions"] and owner["part_id"] == seal["id"], "wrong seal")
    rows = {n: line_tokens(line) for n, line in enumerate(lines, 1) if NUMBERED.match(line)}
    plain = " ".join(" ".join(row) for row in rows.values()).translate(str.maketrans("", "", "[]#!?<>"))
    require(plain.count("kiszib3") == 1 and not re.search(
        r"pisan[- ]dub|gaba-ri|tum3-dam|de6-dam|zi-re-dam|ib2-ra|i3-bi2-ra|ki-inim-ma|dub gid2-da|dub-szu|\bnu-ra\b",
        plain), "other documentary scope")
    basis = [owner, ownership]
    roles = []
    evidence = []
    changes = []
    positions = set()

    def compare(principal, other):
        matches = [z for z in rels if z["type"] == "local_coreference"
                   and {principal["id"], other["id"]} & set(z.get("members") or [])]
        require(len(matches) == 1 and set(matches[0]["members"]) == {principal["id"], other["id"]},
                "competing or absent local assignment")
        key = matches[0]["id"]
        basis.append(matches[0])
        if not any(t["record_id"] == key for q in record["qualifications"] for t in q["targets"]):
            changes.append(key)
        return key

    def occurrence(word, people):
        require({m["id"] for m in record["mentions"] if m["search_form"] == word}
                == {m["id"] for m in people}, "other same-name occurrence")
        for person in people:
            n, pos = _unmarked(ix, person, word)
            require(n in rows and rows[n][pos] == word, "unsupported name span")
            positions.add(n)

    name = owner["literal"]
    peers = [m for m in record["mentions"] if m["id"] != owner["id"] and m["search_form"] == name]
    require(len(peers) == 1, "competing or absent party")
    body = peers[0]
    occurrence(name, [body, owner])
    n, pos = _unmarked(ix, body, name)
    b, start = _unmarked(ix, owner, name)
    require(n < b and pos == 1 and start == 0 and rows[n][:2] == ["kiszib3", name]
            and ix[body["part_id"]]["kind"] in {"tablet", "envelope"}
            and seal["parent_id"] in (None, body["part_id"])
            and b == min(i for i in rows if any(r["start"] <= i < r["end"]
                                                 for r in seal["line_ranges"])),
            "changed attribution or legend")
    links = [(e, p) for e in record["entries"] for p in e.get("participants") or []
             if p["ref"] == body["id"]]
    require(links and all(e["part_id"] == body["part_id"] and p["role"] == "document_party"
                          for e, p in links), "different party or scope")
    roles.extend(p["id"] for e, p in links)
    basis.extend([body, *(p for e, p in links)])
    key = compare(body, owner)
    parents = [[z for z in rels if z["type"] == "child_of" and z["subject_id"] == m["id"]]
               for m in (body, owner)]
    require(all(len(group) <= 1 for group in parents), "multiple filiations")
    parent = None
    require(not parents[0] or parents[1], "unconfirmed parent in attribution")
    if all(parents):
        kin = [p[0] for p in parents]
        require(all(z["object_id"] for z in kin), "held parent")
        a, c = [ix[z["object_id"]] for z in kin]
        parent = a["literal"]
        require(a in record["mentions"] and c in record["mentions"] and parent != name,
                "unsuitable filiation endpoints")
        occurrence(parent, [a, c])
        for child, elder, start in ((body, a, n), (owner, c, b)):
            h, j = _unmarked(ix, elder, parent)
            require(child["part_id"] == elder["part_id"] and start <= h <= start + 3
                    and j > 0 and rows[h][j - 1] == "dumu", "missing parallel filiation")
        basis.extend([*kin, a, c])
        if any(z["type"] == "local_coreference" and {a["id"], c["id"]} & set(z.get("members") or [])
               for z in rels):
            compare(a, c)
    else:
        require("dumu" not in rows[n] and "u3" not in rows[n], "competing body scope")
        if len(rows[n]) > 2:
            title = rows[n][2:]
            require(title in (["nu-banda3-gu4"], ["sukkal", "kas4"], ["szandana"], ["dub-sar"], ["ma2-lah4"])
                    and rows.get(b + 1, [])[:len(title)] == title, "distinctive office not repeated")
            positions.add(b + 1)
    require(changes, "assessments already present")
    protected = {obj["id"] for obj in basis}
    for q in record["qualifications"]:
        for t in q["targets"]:
            if t["record_id"] in protected or (t["record_id"] in {e["id"] for e, p in links}
                                              and t["field"] == "/participants"):
                require(q["support"] == "well_supported" and "alternatives" not in q,
                        "held name, role or correspondence")
        for option in q.get("alternatives", {}).get("options", []):
            require(all(a["target"]["record_id"] not in protected for a in option["assignments"]),
                    "conditional assignment")
    for obj in basis:
        evidence.extend(obj["evidence"])
    context = [[i, " ".join(rows[i])] for i in sorted(positions)]
    refs = list(dict.fromkeys(evidence))
    pin = digest(encode([basis, [ix[k] for k in refs], context]))
    return dict(pair=key, party=body["id"], owner=owner["id"], authority=ownership["id"],
                name=name, parent=parent, lines=context, assess=changes, pin=pin), refs, roles


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    step, = plan
    actual, refs, roles = _match(record, ix, lines)
    require(actual == {k: v for k, v in step.items() if k != "reuse"}, "different seal comparison")
    targets = [dict(record_id=k, field="/members") for k in step["assess"]]
    if "reuse" in step:
        key, pin = step["reuse"]
        q = ix[key]
        reason = ix[q["reasoning_ref"]]
        covered = {(s["line"], pos) for ev in reason["evidence_refs"] for s in ix[ev]["spans"]
                   for pos in range(s["token_start"], s["token_end"])}
        names = {m for k in [step["pair"], *step["assess"]] for m in ix[k]["members"]}
        require(q in record["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q and digest(encode([q, reason])) == pin
                and all(_unmarked(ix, ix[k], ix[k]["literal"]) in covered for k in names)
                and any(t["record_id"] in names | {step["pair"]} for t in q["targets"]),
                "changed or detached assessment")
        q["targets"].extend(targets)
        return [dict(id=step["pair"], assessment=key, targets=targets)]
    editor = RecordBuilder._for_edit(record, original, namespace="seal_comparison")
    name = step["name"]
    body, owner = ix[step["party"]], ix[step["owner"]]
    n, _ = _unmarked(ix, body, name)
    b, _ = _unmarked(ix, owner, name)
    marker = editor.anchor(n, 0, 2)
    more = [marker]
    text = (f"The sole kiszib3 attribution names {name} on line {n}. "
            f"The attached seal names {name} as its owner on line {b}. ")
    if step["parent"]:
        parent = step["parent"]
        for h, row in step["lines"]:
            words = row.split()
            if "dumu" in words and words[words.index("dumu") + 1:][:1] == [parent]:
                j = words.index("dumu")
                more.append(editor.anchor(h, j, j + 2))
        require(len(more) == 3, "missing paired parent names")
        text += (f"The repeated dumu {parent} clause supports the correspondence "
                 "of the two parent references as well as that of the named principal. ")
    elif len(step["lines"]) == 3:
        suffix = step["lines"][0][1].split()[2:]
        more.append(editor.anchor(b + 1, 0, len(suffix)))
        more.append(editor.anchor(n, 2, 2 + len(suffix)))
        text += f"The designation {' '.join(suffix)} follows the name in both places. "
    text += ("The matching positions support identification within this document. "
             "Who impressed the seal and any identity across documents remain open.")
    claim = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           text, list(dict.fromkeys([*more, *refs])), premise_refs=[step["authority"], *roles])
    return [dict(id=step["pair"], assessment=claim, targets=targets)]
