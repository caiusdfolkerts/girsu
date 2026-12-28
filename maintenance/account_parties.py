"""Classify existing incidences of a named party in a closing account attribution."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("account_parties", key="person")


def membership(record, step):
    return [(e, p) for e in record["entries"] for p in (e.get("participants") or [])
            if p["ref"] == step["person"] and p["role"] == "unclassified"]


def binding(record, ix, step):
    pairs = membership(record, step)
    keys = {step["person"], *(p["id"] for e, p in pairs)}
    claims = [q for q in record["qualifications"] if any(t["record_id"] in keys for t in q["targets"])]
    refs = [(e["id"], e["part_id"], e["evidence"], p) for e, p in pairs]
    return digest(encode([ix[step["person"]], refs, claims, step["reason"]]))


def _check(record, ix, text, lines, step):
    person = ix[step["person"]]
    n, m = step["caption"], step["line"]
    words = list(line_tokens(lines[n - 1]))
    name, = person["evidence"]
    start = step["start"]
    require(record["document"]["document_type"] == "account"
            and 0 < n <= m <= n + 2 and step["reason"].strip()
            and step["label"] == " ".join(words)
            and (words[0] == "nig2-ka9-ak" or words[:2] == ["nig2-ka9", "ak"])
            and (m != n + 2 or lines[n].lstrip().startswith("#"))
            and person in record["mentions"] and person["kind"] == "person"
            and person["search_form"] and not text[name].endswith(("-ta", "-ka"))
            and ix[name]["spans"] == [dict(line=m, token_start=start, token_end=start + 1)]
            and line_tokens(lines[m - 1])[start] == text[name] == person["literal"]
            and ((m == n and start == (2 if words[0] == "nig2-ka9" else 1))
                 or (m > n and start == 0)
                 or (start > 0 and line_tokens(lines[m - 1])[start - 1] == "u3"
                     and step["joint"])), f"{n}: changed account attribution")
    pairs = membership(record, step)
    links = [p for e, p in pairs]
    require(links and [p["id"] for p in links] == step["links"]
            and len({e["id"] for e, p in pairs}) == len(links)
            and binding(record, ix, step) == step["pin"],
            f"{n}: changed parties or claims")
    protected = {person["id"], *step["links"]}
    require(all(q["support"] == "well_supported" and "alternatives" not in q
                for q in record["qualifications"]
                if any(t["record_id"] in protected for t in q["targets"])),
            f"{n}: unresolved party")
    evidence = []
    for entry, link in pairs:
        spans = [z for key in link["evidence"] for z in ix[key]["spans"]]
        require(entry["part_id"] == person["part_id"]
                and not any(p["ref"] == person["id"] and p != link for p in entry["participants"])
                and {z["line"] for z in spans} == {n, m}
                and any(z["line"] == n and z["token_start"] == 0
                        and z["token_end"] >= 1 + int(words[0] == "nig2-ka9") for z in spans)
                and any(z["line"] == m and z["token_start"] <= start < z["token_end"] for z in spans)
                and link["native_label"].startswith(("nig2-ka9-ak", "nig2-ka9 ak")),
                f"{link['id']}: changed clause or incidence")
        evidence.extend(link["evidence"])
    return links, list(dict.fromkeys([*evidence, name]))


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    pending = [_check(record, ix, text, lines, step) for step in plan]
    ids = [p["id"] for links, refs in pending for p in links]
    require(ids and len(ids) == len(set(ids)) and len(plan) in (1, 2)
            and all(step["joint"] == (len(plan) == 2) for step in plan)
            and len({step["caption"] for step in plan}) == 1, "Changed account party set")
    editor = RecordBuilder._for_edit(record, original, namespace="account_party")
    edits = []
    for step, (links, refs) in zip(plan, pending):
        q = editor.qualify([dict(record_id=p["id"], field="/role") for p in links],
                           "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           step["reason"], refs)
        for p in links:
            edits.append(dict(id=p["id"], prior=p.pop("native_label"),
                              result="document_party", assessment=q))
            p["role"] = "document_party"
    return edits
