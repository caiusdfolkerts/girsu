"""Recognize written shortfall and surplus postings independently of arithmetic."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("registered_balances", key="source")


def binding(record, step):
    ix = local_index(record)
    keys = {k for e, m, z, _, _ in step["rows"] for k in (e, m, z)}
    keys.update(step["basis"])
    keys.update(ix[z]["object_id"] for _, _, z, _, _ in step["rows"]
                if ix[z].get("type") == "balance_of")
    claims = [q for q in record["qualifications"] if q["id"] in keys
              or any(t["record_id"] in keys for t in q["targets"])]
    keys.update(q["reasoning_ref"] for q in claims)
    return digest(encode([record["document"]["source_version"], [ix[k] for k in sorted(keys)],
                          claims, {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    step, = plan
    text, lines = _witness(record["document"], original)
    ix = local_index(record)
    rows = step["rows"]
    require(rows and step["source"] == record["document"]["source_id"]
            and len({row[0] for row in rows}) == len(rows) == len({row[3] for row in rows})
            and binding(record, step) == step["pin"], "changed balance posting or assessment")
    basis = [ix[k] for k in step["basis"]]
    require(basis and all(q in record["qualifications"] and q["support"] == "well_supported"
                          and "alternatives" not in q for q in basis), "unassessed register")
    protected = {t["record_id"] for q in record["qualifications"] for t in q["targets"]
                 if t["field"] == "/kind" or ("alternatives" in q or q["support"] != "well_supported")
                 and t["field"] in {"/function", "/value", "/subject_id", "/scope_refs"}}
    prior = step.get("prior", "detail")
    refs, targets = [], []
    for key, amount, marker, n, word in rows:
        e, m, z = ix[key], ix[amount], ix[marker]
        act = e.get("action") or {}
        if prior in {"total", "group"}:
            require(len(rows) == 1 and e in record["entries"] and e["kind"] == prior
                    and "membership" not in e and "group_members" not in e
                    and not {key, amount, marker} & protected and act.get("type") == "reference"
                    and act["state"] == "stated" and z in record["relations"]
                    and z["type"] == "balance_of" and z["subject_id"] == key
                    and ix[z["object_id"]]["kind"] == "group" and z["object_id"] != key
                    and e["measurements"][0] is m and m.get("expression")
                    and "derivation" not in m and n > 0, "changed closing balance")
            ev, = e["evidence"]
            first = m["expression"]["terms"][0]
            spans = [s for k in first["evidence"] for s in ix[k]["spans"]]
            words = line_tokens(lines[n - 1])
            require(text[ev].split() == words and first["op"] == "add"
                    and any(s["line"] == n and s["token_start"] == int(word != "si-i3-tum")
                            for s in spans), "changed balance amount")
            if word == "si-i3-tum":
                require(prior == "total" and [v["function"] for v in e["measurements"]]
                        == ["relative_work", "duration"] and words[-3:] == ["gurusz", "u4", "1(disz)-sze3"]
                        and any(text[k] == "si-i3-tum nig2-ka9-ak" and any(
                            sp["line"] == n + 1 for sp in ix[k]["spans"]) for k in z["evidence"]),
                        "changed labor account heading")
            else:
                require(e["measurements"] == [m] and m["function"] == "amount"
                        and ev in z["evidence"] and words[0] == word and word in {"la2-ia3", "diri"}
                        and not {"szunigin", "szu-nigin2"} & set(words), "ambiguous recap")
            refs.extend([ev, *z["evidence"]])
            targets.append(dict(record_id=key, field="/kind"))
            continue
        require(prior == "detail", "unexpected prior kind")
        inquiry = (act.get("type") == "other" and act.get("state") == "intended"
                   and act.get("native_label") == "en3-bi tar-re-dam"
                   and "q_portion2" in step["basis"] and word == "la2-ia3")
        require(e in record["entries"] and e["kind"] == "detail" and "membership" not in e
                and "group_members" not in e and not {key, amount, marker} & protected
                and ("action" not in e or inquiry or act.get("type") in {"reference", "status"}
                     and act["state"] == "stated")
                and e["measurements"] == [m] and m["function"] == "amount"
                and m.get("expression") and "derivation" not in m, "changed account function")
        words = line_tokens(lines[n - 1])
        first = m["expression"]["terms"][0]
        spans = [s for k in first["evidence"] for s in ix[k]["spans"]]
        anchors = [k for k in e["evidence"] if any(
            s["line"] == n and s["token_start"] == 0 for s in ix[k]["spans"])]
        require(n > 0 and word in {"la2-ia3", "diri"} and words[0] == word
                and len(words) > 1 and not first.get("deleted") and first["op"] == "add"
                and any(s["line"] == n and s["token_start"] <= 1 < s["token_end"] for s in spans)
                and anchors and z in record["relations"] and z["type"] == "unclassified"
                and z["subject_id"] == key, "changed amount or discrepancy heading")
        phrase = z["native_label"].split()[0]
        if phrase == "la2-ia3-am3":
            require(word == "la2-ia3" and any(text[k].startswith(phrase) and any(
                n < s["line"] <= n + 3 for s in ix[k]["spans"]) for k in z["evidence"]),
                "missing closing shortfall formula")
        else:
            require(phrase == word and any(word in text[k].split() and any(
                s["line"] == n and s["token_start"] == 0 for s in ix[k]["spans"])
                for k in z["evidence"]), "detached discrepancy relation")
        targets.append(dict(record_id=key, field="/kind"))
        refs.extend(anchors + z["evidence"])
    b = RecordBuilder._for_edit(record, original, namespace="register")
    qid = b.qualify(targets, "well_supported", ["meaning", "permitted_use"], step["text"],
                    list(dict.fromkeys(refs)), premise_refs=list(dict.fromkeys(
                        q["reasoning_ref"] for q in basis)))
    for key, *_ in rows:
        ix[key]["kind"] = "balance"
    return [dict(id=e, prior=prior, result="balance", assessment=qid) for e, *_ in rows]
