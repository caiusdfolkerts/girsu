"""Expose a consequential denomination reading at its precise evaluated component.

Retain only the reviewed dependence or lexical meaning. Reuse its original reason
and all of that reason's source references. Never change a unit or value.
"""

from fractions import Fraction
import re
from urllib.parse import unquote

from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id, written_coefficient


def decisions():
    return decisions_for("unit_readings", key="claim")


def _positions(index, refs):
    return {(sp["line"], i) for ref in refs for sp in index[ref]["spans"]
            if "character_start" not in sp for i in range(sp["token_start"], sp["token_end"])}


def _plain(token):
    return token.translate(str.maketrans("", "", "[]#!?<>"))


def binding(record, index, step):
    q = index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    refs = set(reason["evidence_refs"])
    scopes = []
    for row in step["readings"]:
        m = index[row["measurement"]]
        scopes.append([m["expression"], m["adopted"], m["function"], m["evidence"]])
        refs.update(m["evidence"])
        for t in m["expression"]["terms"]:
            refs.update(t["evidence"])
            refs.update(t.get("unit_evidence", []))
    doc = record["document"]
    external = record.get("supporting_sources") if reason.get("supporting_evidence_refs") else None
    return digest(encode([doc["source_id"], doc["source_version"], q, reason, external,
                          step["readings"], scopes, [index[k] for k in sorted(refs)]]))


def _lexical(index, text, lines, term, value, reason, n, words, numbers, cited, rate):
    refs = term["unit_evidence"]
    unit = term["unit"]
    require(native_term_id(refs, text) == unit, "Detached lexical unit")
    sign = _plain(unquote(unit[4:]))
    dim = value["dimension"]
    phrase = reason["text"].lower()
    if rate:
        return (sign == "sar" and dim == "area" and "land-allocation" in phrase
                and words[-1] == "sar-ta" and (n, len(words) - 1) in cited
                and any(token in ("gurusz", "aga3-us2") for token in words[:numbers[0]])
                and any(s["line"] == n and s["token_start"] == len(words) - 1
                        for ref in refs for s in index[ref]["spans"]))
    if sign in ("szar2", "szar'u"):
        return (dim == "area" and "GAN2" in [_plain(w) for w in words]
                and re.fullmatch(r"\d+\(" + sign + r"\)", _plain(words[numbers[0]]))
                and any(k in value["components"] for k in ("bur'u", "bur3", "esze3", "iku", "atf:bur%27u", "atf:bur3"))
                and (n, numbers[0]) in cited and ("area" in phrase or "land" in phrase))
    sites = _positions(index, refs)
    if len(sites) != 1 or not sites <= cited:
        return False
    (line, j), = sites
    tokens = line_tokens(lines[line - 1])
    if _plain(tokens[j]) != sign:
        return False
    if sign in ("har", "HAR"):
        return (dim is None and line == n and numbers[-1] < j
                and re.fullmatch(r"(?:la2 |[0-9]+\([a-z0-9@]+\) )+", " ".join(words[:j]) + " ")
                and len(words) > j + 1 and ("{gesz}" in words[j + 1] or words[j + 1] == "szinig")
                and "tree" in phrase and "har" in phrase)
    if sign == "gu2":
        return (dim == "count" and line <= n and tokens[j:j + 2] == ["gu2", "gi-zi"]
                and "bundle" in phrase and (n, numbers[0]) in cited)
    if sign == "gin2" and dim is None and line != n:
        return (words[numbers[0]].startswith("igi-") and "contextual gin" in phrase
                and (n, numbers[0]) in cited and line != n)
    if line != n or not numbers[-1] < j <= numbers[-1] + 2:
        return False
    if sign == "gin2" and dim is None:
        if "paired provision" in phrase:
            return ("gin2 component" in phrase and ("ban2" in value["components"]
                                                    or "sila3" in value["components"]))
        return ("oil-provision" in phrase and "weighing" in phrase and len(words) > j + 1
                and words[j + 1] in ("i3", "i3-gesz") and set(value["components"]) == {unit})
    if sign == "gin2" and dim == "area":
        return ("sar" in value["components"] and "a-sza3" in words and "area" in phrase
                and "sar" in map(_plain, words[:numbers[0]]))
    if sign == "gin2":
        return (dim == "capacity" and "sila3" in value["components"]
                and any(_plain(w) == "sila3" for w in words[:numbers[0]])
                and "gin" in phrase and "capacity" in phrase)
    if sign == "id-gur2":
        return (dim in (None, "capacity") and any(_plain(w) in ("i3", "i3-gesz")
                for w in words[numbers[-1] + 1:j] + words[j + 1:j + 2])
                and ("id-gur2" in _plain(phrase))
                and ("vessel" in phrase or "denomination" in phrase or tokens[j] != "id-gur2"))
    return False


def _check(record, index, text, lines, q, row):
    key, operand, n = row["measurement"], row["term"], row["line"]
    m, term = index[key], index[operand]
    unit, expr = term["unit"], m["expression"]
    require(m["function"] in ("amount", "rate") and m["adopted"] and "derivation" not in m
            and any(m in (e.get("measurements") or []) for e in record["entries"])
            and expr and expr["rule"] == "native_vector" and term in expr["terms"]
            and not term.get("deleted") and term["op"] in ("add", "subtract")
            and dict(record_id=operand, field="/unit") in q["targets"],
            f"{operand}: missing positive unit reading")
    rate = m["function"] == "rate"
    value = m["adopted"]["numerator"] if rate else m["adopted"]
    field = ("/adopted/numerator/components/" if rate else "/adopted/components/") + unit
    raw = " ".join(text[ref] for ref in term["evidence"])
    require(unit in value["components"] and "/" not in unit and "~" not in unit
            and expression_components(expr) == value["components"]
            and written_coefficient(raw, unit) == Fraction(term["number"]) > 0,
            f"{key}: changed or inactive operand")
    related = {key, expr["id"], *(t["id"] for t in expr["terms"])}
    for prior in record["qualifications"]:
        for target in prior["targets"]:
            k, path = target["record_id"], target["field"]
            if k not in related:
                continue
            if k == key and (path == field or field.startswith(path + "/")):
                impact = "meaning" if row["mode"] == "meaning" else "evidence_dependence"
                require(impact not in prior["impact"]
                        and prior["reasoning_ref"] != q["reasoning_ref"], f"{key}: already exposed")
            require("alternatives" not in prior and (prior["support"] == "well_supported" or
                    (k == key and not rate and prior["support"] == "unresolved" and
                     ((path == "/adopted/dimension" and value["dimension"] is None) or
                      (path == "/subject_ref" and row["mode"] == "ban" and not m["subject_ref"])))),
                    f"{key}: disputed operand")
        for opt in prior.get("alternatives", {}).get("options", []):
            require(all(a["target"]["record_id"] not in related for a in opt["assignments"]),
                    f"{key}: conditional assignment")
    pts = _positions(index, term["evidence"])
    reason = index[q["reasoning_ref"]]
    cited = _positions(index, reason["evidence_refs"])
    require(0 < n <= len(lines) and {a for a, _ in pts} == {n}, f"{key}: split posting")
    words = line_tokens(lines[n - 1])
    numbers = sorted(j for a, j in pts if re.search(r"\d+\(", words[j]))
    require(numbers and " ".join(words) == row["wording"], f"{key}: changed source")
    last = numbers[-1]
    phrase = reason["text"].lower()
    mode = row["mode"]
    if mode in ("lexical", "meaning"):
        if mode == "meaning":
            # A register-wide lexical decision may cite examples. Every reviewed
            # target still needs its own directly written sign and numeral.
            cited = _positions(index, m["evidence"])
            require((n, last) in cited and (not rate or
                    m["adopted"]["denominator"]["components"] == {"count": "1"}),
                    f"{key}: missing local occurrence")
        require(unit.startswith("atf:") and _lexical(
                index, text, lines, term, value, reason, n, words, numbers, cited, rate),
                f"{key}: unsupported lexical reading")
    elif mode == "field":
        ranks = expr["terms"][1:]
        require(rate and unit == "gur" and value["dimension"] == "capacity"
                and m["adopted"]["denominator"]["dimension"] == "area"
                and term is expr["terms"][0] and raw == "1(asz)" and "omitted gur" in phrase
                and "GAN2" in [_plain(w) for w in words[:last]]
                and not any(_plain(w) in {"gur", "gur-ta"} for w in words)
                and ranks and [t["unit"] for t in ranks] in (["barig"], ["barig", "ban2"], ["ban2"])
                and last + len(ranks) == len(words) - 1 and _plain(words[-1]).endswith("-ta")
                and (n, last) in cited and all((n, j) in _positions(index, t["evidence"]) & cited
                    and not t.get("deleted") and t["op"] == "add"
                    and "(" + t["unit"] + ")" in _plain(words[j])
                    for j, t in enumerate(ranks, last + 1)), f"{key}: detached land-rate rank")
    elif mode == "ban":
        supplied = reason.get("supporting_evidence_refs", [])
        local = words[last + 1:]
        require(unit == "ban2" and not rate and value["dimension"] == "capacity"
                and (n, last) in cited and "ban" in phrase and ("disz)" in words[last])
                and (local[:1] == ["ba-an"] or
                     (local in [["zi3", "sig15"], ["zi3-gu"]] and
                      any("1(ban2) zi3 sig15" in text[z] for z in reason["evidence_refs"])) or
                     (supplied and (local[:2] == ["kasz", "saga"] or local == ["zi3-gu"])
                      and any(src["source_id"] == "P110827" and
                        set(supplied) <= {ev["id"] for ev in src["evidence"]}
                        for src in record["supporting_sources"]))), f"{key}: missing ban basis")
    else:
        j = row["position"]
        require(0 <= j < len(words), f"{key}: missing unit sign")
        word = words[j]
        core = re.split(r"-[<!?#\[]*ta", word)[0]
        require(mode == "marked" and unit in {"gur", "sila3", "ma-na", "gin2", "sar"}
                and _plain(word) in {unit, unit + "-ta"}
                and (n, j) in cited & _positions(index, m["evidence"])
                and _plain(core) != core and "<<" not in word
                and ((unit == "gur" and last < j and all(_plain(w) != "gur"
                     for w in words[last + 1:j])) or (unit != "gur" and j == last + 1))
                and (n, last) in _positions(index, m["evidence"]) | cited,
                f"{key}: unmarked or detached unit")
    return dict(record_id=key, field=field)


def repair(record, plan, original):
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({p["claim"] for p in plan}), "Empty or repeated unit plan")
    additions, seen = [], set()
    for step in plan:
        key = step["claim"]
        q = index[key]
        qid = "q_unit_reading_" + key
        meaning = all(row["mode"] == "meaning" for row in step["readings"])
        impact = "meaning" if meaning else "evidence_dependence"
        require(all((row["mode"] == "meaning") == meaning for row in step["readings"])
                and qid not in index and q in record["qualifications"] and q["support"] == "well_supported"
                and impact in q["impact"] and "alternatives" not in q
                and (not meaning or set(q["impact"]) == {"meaning", "permitted_use"})
                and "null_reason" not in q and step["readings"]
                and binding(record, index, step) == step["pin"], f"{key}: stale unit reading")
        targets = [_check(record, index, text, lines, q, row) for row in step["readings"]]
        for target in targets:
            pair = target["record_id"], target["field"]
            require(pair not in seen, "Repeated unit target")
            seen.add(pair)
        additions.append(dict(id=qid, targets=targets, support="well_supported",
                              impact=[impact], reasoning_ref=q["reasoning_ref"]))
    record["qualifications"].extend(additions)
    return [dict(id=q["id"], premise=p["claim"], targets=q["targets"])
            for p, q in zip(plan, additions, strict=True)]
