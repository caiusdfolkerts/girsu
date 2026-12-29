"""Reassess local caption spellings from the ordered sheep and grain groups."""

from .author import RecordBuilder
from .key_conditions import _conditioned
from .registry import comparison_witnesses as _sources
from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, line_tokens, local_index, source_lines


_BRIEF = "mu en {d}inanna masz-e i3-pa3"
_LONG = "mu en {d}inanna unu{ki} masz-e i3-pa3"


def decisions():
    return decisions_for("feeding_panels", group="readings", key="claim")


def binding(record, index, plan):
    ids = [k for step in plan["readings"] for k in (step["claim"], *step.get("refs", {}))]
    claims = [index[k] for k in ids]
    notes = [index[q["reasoning_ref"]] for q in claims]
    anchors = sorted({ref for n in notes for ref in n["evidence_refs"]}
                     | {m["evidence"][0] for m in record["mentions"][:4]})
    links = [p for e in record["entries"] for p in e.get("participants") or []]
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], doc["dates"],
                          record["mentions"], links, claims, notes, [index[k] for k in anchors],
                          {k: v for k, v in plan.items() if k != "pin"}]))


def _panel(lines, ends):
    # Each endpoint is the last token of a grain line or its separate caption.
    marks, spans, previous = [], [], 4
    require(len(ends) in (4, 5) and previous < ends[0] and ends[-1] <= len(lines)
            and sorted(set(ends)) == ends, "changed caption boundaries")
    for end in ends[:-1]:
        body = [(i, line_tokens(lines[i - 1])) for i in range(previous + 1, end + 1)
                if lines[i - 1].strip()[:1].isdigit()]
        require(body and body[-1][0] == end and len(body) >= 2, "missing sheep group")
        grain = [i for i, words in body if conservative_search_form(words[0]) == "sze-bi"]
        require(grain in ([end - 1], [end]) and any(
            "udu" in [w.strip("#[]") for w in words] for i, words in body if i < grain[0]),
            "missing grain or sheep heading")
        words = body[-1][1]
        marks.append((words[-1], dict(line=end, token_start=len(words) - 1, token_end=len(words))))
        spans.extend(dict(line=i, token_start=0, token_end=len(tokens)) for i, tokens in body)
        previous = end
    year = line_tokens(lines[ends[-1] - 1])
    require(year and year[0] in {"mu", "[mu]"}, "missing year wording")
    spans.append(dict(line=ends[-1], token_start=0, token_end=len(year)))
    return marks, spans, conservative_search_form(" ".join(year))


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    doc = record["document"]
    require(plan["readings"] and plan["pin"] == binding(record, ix, plan)
            and len(plan["local"]) == 5, "changed panel or assessment")
    marks, spans, year = _panel(lines, plan["local"])
    names = record["mentions"][:4]
    new = {step["slot"]: step["adopt"] for step in plan["readings"] if "adopt" in step}
    keys = [new.get(i, m["search_form"]) for i, m in enumerate(names, 1)]
    # P104962 has only a proposed date. Check the surviving wording independently.
    if doc["source_id"] == "P104962":
        require(year == _BRIEF and lines[23].strip().endswith("mu en {d}[inanna] masz-e i3-pa3#")
                and ix["date1"]["year_formula"] is None, "changed held date")
    else:
        require(any(d.get("year_formula") == year for d in doc["dates"]), "changed year")
    require(len(names) == 4 and len(set(keys)) == 4 and all(keys), "changed series")
    for m, (word, span), key in zip(names, marks, keys, strict=True):
        require(m["kind"] == "person" and len(m["evidence"]) == 1
                and literal[m["evidence"][0]] == word == m["literal"]
                and ix[m["evidence"][0]]["spans"] == [span]
                and conservative_search_form(word) == key, "changed name span")
    peers = []
    used = {doc["source_id"], *(x["source_id"] for x in record.get("supporting_sources", []))}
    for sid, version, ends in plan["witnesses"]:
        raw = _sources().get((sid, version["sha256"]))
        require(sid not in used and raw and digest(raw) == version["sha256"]
                and version["encoding"] == "utf-8" and len(raw) == version["bytes"],
                "missing or duplicated comparison")
        used.add(sid)
        terms, context, date = _panel(source_lines(raw), ends)
        captions = [word for word, span in terms]
        if len(terms) == 4:
            require((date == year or (date == _LONG and year == _BRIEF))
                    and captions[1:] == keys[1:]
                    and captions[0] in (keys[0], keys[0] + "{ki}"), "different dated series")
        else:
            require(date == _BRIEF and year in (_BRIEF, _LONG)
                    and captions == keys[:3], "changed bare spelling comparison")
        peers.append((sid, version, raw, context, captions))
    pending, seen = [], set()
    for step in plan["readings"]:
        q = ix[step["claim"]]
        slot = step["slot"] - 1
        m = names[slot]
        k = m["id"]
        adopting = "adopt" in step
        require(adopting == (m["search_form"] is None), f"{k}: changed adoption")
        links = [p for e in record["entries"] for p in e.get("participants") or []
                 if p.get("ref") == k]
        related = step.get("refs", {})
        targets = [dict(record_id=k, field="/search_form")]
        extra = [dict(record_id=p["id"], field="/ref") for p in links]
        refs = [ix[r] for r in related]
        require(0 <= slot < 4 and k not in seen and links and step["text"].strip()
                and all(p["role"] == "associated_person" for p in links)
                and q["targets"] == (targets if refs or adopting else targets + extra)
                and (not refs or [c["targets"] for c in refs] == [[t] for t in extra])
                and any(slot < len(peer[-1]) and peer[-1][slot] == keys[slot] for peer in peers)
                and any(len(peer[-1]) == 4 for peer in peers), f"{k}: different panel association")
        seen.add(k)
        conditions = _conditioned(m["literal"], keys[slot])
        require(conditions, f"{k}: no marked lexical signs")
        if adopting:
            # Only a single matching proposal or the explicit P104952 raw holds.
            opts = q.get("alternatives", {}).get("options", [])
            require(not refs and all(mark["evidence_ref"] == m["evidence"][0]
                    and mark["condition"] in conditions for mark in q.get("reading_marks", []))
                    and ((q["support"] == "ambiguous" and q.get("null_reason") == "unresolved"
                          and len(opts) == 1 and q["alternatives"]["exhaustive"] is False
                          and opts[0] == dict(id=opts[0]["id"], assignments=[
                              dict(target=targets[0], value=keys[slot])]))
                         or (doc["source_id"] == "P104952" and "alternatives" not in q
                             and q["support"] == "unresolved" and q.get("null_reason") == "unreadable")),
                    f"{k}: different prior hold")
        for claim in [q, *refs]:
            note = ix[claim["reasoning_ref"]]
            require((adopting or (claim["support"] == "ambiguous" and not
                     ({"alternatives", "null_reason", "reading_marks"} & claim.keys())))
                    and not note["premise_refs"]
                    and not note.get("supporting_evidence_refs")
                    and [c for c in record["qualifications"] if c["reasoning_ref"] == note["id"]
                         or any(t in c["targets"] for t in claim["targets"])] == [claim],
                    f"{k}: competing claim")
        pending.append((m, q, conditions, step))
    editor = RecordBuilder._for_edit(record, original, namespace="feeding")
    context = editor.anchors(spans)
    witnesses = [editor.supporting_anchor(sid, v, group, original=raw)
                 for sid, v, raw, group, captions in peers]
    changes = []
    for m, q, conditions, step in pending:
        if "adopt" in step:
            m["search_form"] = step["adopt"]
            q.pop("alternatives", None)
            del q["null_reason"]
            if "evidence_dependence" not in q["impact"]:
                q["impact"].append("evidence_dependence")
        for key, text in [(q["id"], step["text"]), *step.get("refs", {}).items()]:
            claim = ix[key]
            note = ix[claim["reasoning_ref"]]
            claim["support"] = "well_supported"
            note["text"] = text
            note["evidence_refs"] = list(dict.fromkeys([*note["evidence_refs"], *m["evidence"], context]))
            if claim is q:
                note["supporting_evidence_refs"] = list(witnesses)
                claim["reading_marks"] = [dict(condition=c, evidence_ref=m["evidence"][0])
                                          for c in conditions]
        changes.append(dict(id=m["id"], claim=q["id"], spelling=m["search_form"],
                            witnesses=witnesses, attachments=list(step.get("refs", {}))))
    editor.refresh()
    return changes
