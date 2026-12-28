"""Preserve each written party in reviewed joint body attributions."""
from copy import deepcopy

from . import documentary
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("docket_parties", key="claim")


def _target(key, path):
    return {"record_id": key, "field": "/" + path}


def _person(ix, words, key, part, line, offset):
    m = ix[key]
    require(m["kind"] == "person" and m["part_id"] == part
            and m["literal"] == m["search_form"] == words[offset]
            and len(m["evidence"]) == 1 and ix[m["evidence"][0]]["spans"] == [
                dict(line=line, token_start=offset, token_end=offset + 1)],
            f"{key}: changed body party")


def _envelope(b, ix, text, lines, step, claim):
    keys = ["entry3", "entry4"]
    refs = ["ev38", "ev53"]
    require(b.record["document"]["source_id"] == "P116302"
            and [text[k] for k in refs] == ["kiszib3 sa12-ti-um", "u3 a2-sa6-ga ugula kisal-luh"]
            and "with u3, A-saga as documentary kiszib parties" in ix[claim["reasoning_ref"]]["text"]
            and ix["part2"]["kind"] == "envelope", "changed envelope attribution")
    for n, k, ref in [(36, "m10", "rel15"), (37, "m17", "rel16")]:
        _person(ix, line_tokens(lines[n - 1]), k, "part2", n, 1)
        rel = ix[ref]
        require(rel["type"] == "unclassified" and rel["native_label"] == "kiszib3"
                and rel["subject_id"] == k and rel["scope_refs"] == keys
                and rel["evidence"] == refs, "changed joint scope")
    links = []
    for key in keys:
        e = ix[key]
        require(e in b.record["entries"] and e["part_id"] == "part2"
                and e["action"]["type"] == "reference" and e["kind"] == "detail"
                and [(p["role"], p["evidence"]) for p in e["participants"]
                     if p["ref"] in ("m10", "m17")] == [("document_party", refs[:1])]
                and any(p["ref"] == "m10" for p in e["participants"]), "changed envelope entry")
        p = b.link("m17", "document_party", refs)
        e["participants"].append(p)
        links.append(p["id"])
    q = b.qualify([_target(k, field) for k in links for field in ("ref", "role")],
                  "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                  step["reason"], ["ev2", "ev16", "ev35", "ev45", "ev39", "ev37", *refs])
    return dict(added=links, assessment=q)


def _docket(b, ix, text, lines, step, claim):
    row = ix[step["entry"]]
    entry = row["id"]
    headers = step["header"]
    heading = " ".join(text[k] for k in headers)
    require(row in b.record["entries"] and ix[row["part_id"]]["kind"] == "tablet"
            and "{kusz}du10-gan" in heading and "sza3-bi" in heading
            and "su-ga" in heading.replace("#", "") and not row.get("measurements")
            and (row.get("action") or {}).get("type") in (None, "reference", "other", "status"),
            "changed contents docket")
    keys = [k for k, n in step["links"]]
    require(len(keys) >= 2 and keys == [p["id"] for p in row["participants"]
            if p.get("native_label", "").startswith("kiszib3")], "changed party set")
    roles = [_target(k, "role") for k in keys]
    claims = [q for q in b.record["qualifications"]
              if any(t["record_id"] in keys for t in q["targets"])]
    require(not claims or (claims == [claim] and claim["targets"] == roles),
            "different party assessment")
    refs, markers, prior = list(headers), [], []
    for j, (key, n) in enumerate(step["links"]):
        p = ix[key]
        m = p["ref"]
        words = line_tokens(lines[n - 1])
        prefix = words[:1] if words[:2] != ["u3", "kiszib3"] else words[:2]
        coordinated = j == len(keys) - 1 and "continuation" not in step
        require((prefix in (["u3"], ["u3", "kiszib3"]) if coordinated else prefix == ["kiszib3"])
                and p["role"] == "unclassified"
                and (p["native_label"] == "kiszib3" or
                     p["native_label"] == "\n".join(text[k] for k in p["evidence"]))
                and any(text[k] == " ".join(words) for k in p["evidence"])
                and any("kiszib3" in text[k].split() for k in p["evidence"]),
                f"{key}: changed marker or coordination")
        _person(ix, words, m, row["part_id"], n, len(prefix))
        refs.extend(p["evidence"])
        label = p.pop("native_label")
        prior.append(label)
        p["role"] = "document_party"
        if step.get("existing"):
            rel = ix[step["existing"][j]]
            require(rel["type"] == "unclassified" and rel["native_label"] == label
                    and rel["subject_id"] == m and rel["scope_refs"] == [entry]
                    and rel["evidence"] == p["evidence"], "changed earlier attribution")
        else:
            markers.append(b.add("relations", dict(
                type="unclassified", native_label="kiszib3", subject_id=m, scope_refs=[entry],
                evidence=list(p["evidence"]), value=dict(code="unclassified", native_term=label))))
    if "continuation" in step:
        key, n = step["continuation"]
        p = ix[key]
        words = line_tokens(lines[n - 1])
        require(p in row["participants"] and p["role"] == "document_party" and words[0] == "u3"
                and [text[k] for k in p["evidence"]] == [" ".join(words)], "changed continuation")
        _person(ix, words, p["ref"], row["part_id"], n, 1)
        refs.extend(p["evidence"])
    scopes = [_target(k, "scope_refs") for k in markers]
    if claims:
        claim["targets"].extend(scopes)
        q = claim["id"]
    else:
        q = b.qualify(roles + scopes, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                      step["reason"], list(dict.fromkeys(refs)))
    return dict(links=keys, prior=prior, markers=markers, assessment=q)


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(decisions().get(sid) == (digest(encode(record)), plan), f"{sid}: changed predecessor or plan")
    step, = plan
    work = deepcopy(record)
    text, lines = _witness(work["document"], original)
    ix = local_index(work)
    b = RecordBuilder._for_edit(work, original, namespace="docket")
    claim = ix[step["claim"]]
    require(claim in work["qualifications"] and claim["support"] == "well_supported"
            and "alternatives" not in claim, "changed party assessment")
    apply = _docket if "entry" in step else _envelope
    result = apply(b, ix, text, lines, step, claim)
    require(not list(documentary.errors(work, original)), "missing native marker")
    record.update(work)
    return [result]
