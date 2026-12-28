"""Preserve the local noun in a silver contribution or a wool document clause."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("mass_captions", key="item")


def repair(record, plan, original):
    doc = record["document"]
    ix = local_index(record)
    words, lines = _witness(doc, original)
    require(len(plan) == 1, "expected one mass clause")
    step, = plan
    key, mid, eid = step["item"], step["measure"], step["entry"]
    item, measure, entry = ix[key], ix[mid], ix[eid]
    n, caption = step["line"], step["caption"]
    require(0 < n <= len(lines) and lines[n - 1] == step["clause"],
            f"{key}: changed numbered line")
    row = line_tokens(lines[n - 1])
    require(entry in record["entries"] and item in entry["items"]
            and measure in entry["measurements"] and measure["subject_ref"] == key
            and measure["function"] == "amount" and measure["adopted"]["dimension"] == "mass"
            and digest(encode(measure)) == step["binding"]
            and [m["id"] for e in record["entries"] for m in e.get("measurements") or ()
                 if m["subject_ref"] == key] == [mid], f"{key}: changed posting")
    focus = {key, mid, eid, measure["expression"]["id"]}
    require(not any(focus.intersection(rel.get("members") or ())
                    for rel in record["relations"] if rel["type"] == "repeated_representation"),
            f"{key}: repeated representation")
    claims = [q for q in record["qualifications"] if any(t["record_id"] in focus for t in q["targets"])]
    require(all(q["support"] == "well_supported" and "alternatives" not in q for q in claims)
            and any(dict(record_id=key, field="/type_id") in q["targets"] for q in claims),
            f"{key}: missing or disputed classification")
    old = step["prior"]
    if step["word"] == "siki":
        require(item == dict(id=key, type_id="unclassified", designation=old, native_term_id="atf:siki")
                and len(old) == 1 and words[old[0]] == "siki"
                and ix[old[0]]["spans"] == step["prior_spans"]
                and ix[old[0]]["spans"][0]["line"] < n
                and row == ["2(u)", "gu2", "kiszib3", "lu2-sa6-ga", "dub-sar", "siki"]
                and caption in entry["evidence"] and caption in measure["evidence"]
                and words[caption] == " ".join(row), f"{key}: changed wool clause")
        pos, line = 5, n
    else:
        require(step["word"] == "ku3" and item == dict(id=key, type_id="silver",
                    designation=None, native_term_id=None) and old is None
                and row == ["1(u)", "8(disz)", "1/2(disz)", "gin2"]
                and lines[n - 1].startswith("1. ") and lines[n].startswith("2. ")
                and line_tokens(lines[n]) == ["ku3", "bala-sze3"]
                and words[caption] == "ku3 bala-sze3" and any(rel["type"] == "unclassified"
                    and rel.get("subject_id") == eid and rel["evidence"] == [caption]
                    and rel["native_label"] == words[caption] for rel in record["relations"]),
                f"{key}: changed silver clause")
        pos, line = 0, n + 1
    span = [dict(line=line, token_start=pos, token_end=pos + 1)]
    ref = "mass_word_" + key
    require(ref not in ix and not any(ev["spans"] == span for ev in doc["evidence"])
            and step["reason"].strip(), f"{key}: unexpected anchor")
    for e in record["entries"]:
        for it in e.get("items") or ():
            require(not any(s["line"] == line and s["token_start"] <= pos < s["token_end"]
                            for k in it["designation"] or () for s in ix[k]["spans"]),
                    f"{key}: occupied noun")
    doc["evidence"].append(dict(id=ref, spans=span))
    words[ref] = step["word"]
    item.update(designation=[ref], native_term_id=native_term_id([ref], words))
    return [dict(id=key, prior=old, result=[ref], reason=step["reason"])]
