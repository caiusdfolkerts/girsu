"""Preserve local register labels and their assessed boundaries."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("register_heads", key="key")


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    editor = RecordBuilder._for_edit(record, original, namespace="registerheads")
    changes = []
    for step in plan:
        key, mode, n, words = (step[k] for k in ("key", "mode", "line", "words"))
        obj = ix[key]
        require(0 < n <= len(lines) and line_tokens(lines[n - 1]) == words and step["basis"].strip()
                and any(s["line"] == n for ref in obj["evidence"] for s in ix[ref]["spans"]),
                f"{key}: changed register line")
        if mode == "institution":
            old, new = step["old"], step["new"]
            anchor, = obj["evidence"]
            require(obj in record["mentions"] and obj["kind"] == "institution"
                    and obj["literal"] == text[anchor] == obj["search_form"] == old
                    and old == new + "-me" and old.startswith("e2") and words[-1].endswith("-me")
                    and not any(t["record_id"] == key and t["field"] == "/search_form"
                                for q in record["qualifications"] for t in q["targets"]),
                    f"{key}: changed or qualified institution")
            obj["search_form"] = new
            claim = editor.qualify([dict(record_id=key, field="/search_form")], "well_supported",
                                   ["meaning", "evidence_dependence"], step["basis"], [anchor])
            changes.append(dict(id=key, prior=old, new=new, assessment=claim))
        elif mode == "label":
            host = ix[step["host"]]
            start, end = step["span"]
            label = " ".join(words[start:end])
            require(host in record["entries"] and host["evidence"] == step["host_refs"]
                    and (obj == host or any(p["ref"] == key for p in host.get("participants", [])))
                    and label == step["label"] and label in {"u2-IL2", "HAR-szu"}
                    and not any(x.get("native_label") == label and x.get("subject_id") == key
                                for x in record["relations"]), f"{key}: changed native clause")
            ev = editor.anchor(n, start, end)
            rel = dict(type="unclassified", subject_id=key, evidence=[ev], native_label=label,
                       value=dict(code="unclassified", native_term=label))
            if obj != host:
                rel["scope_refs"] = [host["id"]]
            rid = editor.add("relations", rel, "rel")
            claim = editor.qualify([dict(record_id=rid, field="/value")], "well_supported",
                                   ["meaning", "permitted_use"], step["basis"],
                                   list(dict.fromkeys([ev, *host["evidence"]])))
            changes.append(dict(id=rid, label=label, assessment=claim))
        else:
            require(mode == "scope" and obj in record["relations"] and obj["type"] == "unclassified"
                    and obj["scope_refs"] == step["prior"] and obj["native_label"] == step["label"]
                    and step["new"] and set(step["new"]) < set(step["prior"])
                    and all(lines[k - 1].strip() == raw for k, raw in step["boundary"]),
                    f"{key}: changed heading or break")
            refs = list(obj["evidence"])
            for entry in step["prior"]:
                refs.extend(ix[entry]["evidence"])
            refs = list(dict.fromkeys(refs))
            target = dict(record_id=key, field="/scope_refs")
            claims = [q for q in record["qualifications"] if target in q["targets"]]
            require([q["id"] for q in claims] == step["claims"]
                    and all(q["support"] == "well_supported" and "alternatives" not in q
                            and q["targets"] == [target] for q in claims), f"{key}: disputed heading")
            obj["scope_refs"] = step["new"]
            if claims:
                claim = claims[0]["id"]
                reason = ix[claims[0]["reasoning_ref"]]
                reason["text"] = step["basis"]
                reason["evidence_refs"] = refs
            else:
                claim = editor.qualify([target], "well_supported",
                                       ["meaning", "evidence_dependence", "permitted_use"],
                                       step["basis"], refs)
            changes.append(dict(id=key, prior=step["prior"], new=step["new"], assessment=claim))
    return changes
