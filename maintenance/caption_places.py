"""Recover the place occurrences in reviewed, already attached native captions."""
import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("caption_places", key="line")


# Only independently selected captions. Do not treat every {ki} as a place,
# especially in personal names, compounds and year formulae.
READINGS = {
    "district": r"(?:sza3 (?:gir2-su|gu2-ab-ba)\{ki\}|(?:sza3|u3) ki-nu-nir\{ki\} nigin6\{ki\})",
    "boundary": r"ki-sur-ra (?:ki )?(?:umma|gir2-su)\{ki\}",
    "grain": r"(?:sze (?:uru11|iri-sa12-rig7|szuszin)|zi3 gu2-ab-ba)\{ki\}",
    "flour": r"zi3 ma2-a si-ga u3 nig2-gal2-la sza3 nibru\{ki\}",
    "roster": (r"(?:geme2 amar-ra nigin6\{ki\}-me|(?:geme2 )?usz-bar (?:nigin6|uru11)\{ki\}|"
               r"geme2 ki-nu-nir\{ki\}|geme2#? kikken2#? ugnim\{ki\}|"
               r"(?:esz3 didli|e2-kas4) gu2-ab-ba\{ki\}|sza3 gir2-su\{ki\}|lagasz\{ki\})"),
    "provenance": r"(?:gu2-ab-ba|uri5|sag-ub3|sahar|akszak2|geme2# \{d\}inanna hu-rim3)\{ki\}-ta",
}


def binding(r, step):
    ix = local_index(r)
    keys = [step["cue"], *step["relations"], *step["entries"]]
    claims = [[q, ix[q["reasoning_ref"]]] for q in r["qualifications"]
              if any(t["record_id"] in keys for t in q["targets"])]
    return digest(encode([r["document"]["source_version"], [ix[k] for k in keys], claims,
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(r, ix, text, lines, step):
    cue, phrase, family = step["cue"], step["phrase"], step["family"]
    n, start = step["line"], step["start"]
    require(family in READINGS and re.fullmatch(READINGS[family], phrase)
            and step["reason"].strip() and binding(r, step) == step["pin"],
            "changed geographic caption or assessment")
    require(1 <= n <= len(lines) and start >= 0 and text[cue] == phrase
            and line_tokens(lines[n - 1])[start:] == phrase.split()
            and ix[cue]["spans"] == [dict(line=n, token_start=start, token_end=start + len(phrase.split()))],
            "misaligned native caption")
    entries, relations = step["entries"], step["relations"]
    require(entries and len(set(entries)) == len(entries) == len(relations)
            and len({ix[k]["part_id"] for k in entries}) == 1, "invalid caption hosts")
    for k, rid in zip(entries, relations):
        e, rel = ix[k], ix[rid]
        require(e in r["entries"] and e["kind"] in {"detail", "group", "balance"}
                and rel in r["relations"] and rel["type"] == "unclassified"
                and rel["subject_id"] == k and rel["native_label"] == phrase
                and rel["value"] == dict(code="unclassified", native_term=phrase)
                and rel["evidence"] == [cue], "changed native attachment")
    for q in r["qualifications"]:
        for target in q["targets"]:
            k, field = target["record_id"], target["field"]
            if k in entries and field == "/places":
                raise ValueError("existing place assessment")
            if k in relations and field != "/scope_refs":
                require(q["support"] == "well_supported" and "alternatives" not in q,
                        "disputed caption or host")
    positions = [start + j for j, w in enumerate(phrase.split()) if "{ki}" in w]
    require(not any(sp["line"] == n and any(sp["token_start"] <= p < sp["token_end"] for p in positions)
                    for m in r["mentions"] for key in m["evidence"] for sp in ix[key]["spans"]),
            "already represented occurrence")
    return positions


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["line"] for s in plan}), "empty or duplicate place plan")
    pending = [_check(record, ix, text, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="captionplace")
    edits = []
    for step, positions in zip(plan, pending):
        n, cue, keys = step["line"], step["cue"], step["entries"]
        targets, refs, mentions, links = [], [cue], [], []
        for pos in positions:
            word = line_tokens(lines[n - 1])[pos]
            stem = word.removesuffix("-ta").removesuffix("-me")
            anchor = editor.anchor(n, pos, pos + 1)
            if anchor not in refs:
                refs.append(anchor)
            mid = editor.mention("place", [anchor], ix[keys[0]]["part_id"], stem)
            mentions.append(mid)
            if stem != word:
                targets.append(dict(record_id=mid, field="/search_form"))
            role = "origin" if step["family"] == "provenance" else "reference_location"
            for key in keys:
                link = editor.link(mid, role, [cue])
                ix[key].setdefault("places", []).append(link)
                links.append(link["id"])
                targets.extend(dict(record_id=link["id"], field=f) for f in ("/ref", "/role"))
        q = editor.qualify(targets, "well_supported", ["meaning", "permitted_use"],
                           step["reason"], refs)
        edits.append(dict(id=mentions[0], mentions=mentions, links=links, line=n, assessment=q))
    return edits
