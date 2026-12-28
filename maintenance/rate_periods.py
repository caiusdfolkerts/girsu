"""Follow a reviewed denominator assessment to its cited one-day or one-month link."""
from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("rate_periods", key="rate")


_TIME = "/adopted/time_basis_ref"
_MONTH = "The actual iti one-kam following this amount establishes a one-month rate basis."
_MARKS = {
    21: ("[iti 1(disz)-kam]", "The one-month basis depends on the supplied [iti 1(disz)-kam]."),
    42: ("iti 1(disz)-kam#", "The following iti 1(disz)-kam# gives the one-month basis with a damaged ending."),
    58: ("iti 1(disz)-[kam]", "The following iti 1(disz)-[kam] gives the one-month basis with a supplied ending."),
    72: ("iti 1(disz) [...]", "Only iti 1(disz) survives before the break. The one-month reading follows "
         "the same sequence of quantity and month as at L10–11 and L31–32. The ending is lost."),
}


def _points(ix, refs):
    return {(sp["line"], pos) for ref in refs for sp in ix[ref]["spans"] if "character_start" not in sp
            for pos in range(sp["token_start"], sp["token_end"])}


def _terms(ix, m):
    return _points(ix, [ref for term in m["expression"]["terms"] if not term.get("deleted")
                        for ref in term["evidence"]])


def _crew_note(ix, lines, n, words, mid, period, q):
    if n == 87:
        refs, positions = ["ev147", "ev155", "ev175", "ev223"], [39, 40, 51, 67]
        support = ix["q239"]
        require(q["id"] == "q241" and mid == "measure99"
                and words == "[geme2] 2(disz)-e u4 1(disz)-a [2(disz) szu-si i3]-tuku5-tuku5".split()
                and dict(record_id=ix[mid]["adopted"]["population_ref"], field="/type_id") in support["targets"]
                and ix["q244"]["support"] == "well_supported"
                and dict(record_id=mid, field="/adopted/numerator/components/atf:szu-si") in ix["q244"]["targets"],
                f"{mid}: changed crew designation or output")
        revision = ("The crew count 2(disz)-e and the one-day basis u4 1(disz)-a survive. "
                    "The supplied [geme2] follows the crew wording at L39, L40, L51 and L67. "
                    "The output reading is also supplied. Keep the norm for the two workers together.")
    else:
        refs, positions = ["ev147", "ev175", "ev244", "ev379"], [39, 51, 78, 131]
        support = ix["q246"]
        require(n == 92 and q["id"] == "q250" and mid == "measure102"
                and words[:7] == "geme2 1(disz)-e u4 [1(disz)-a] 1(u) 5(disz) gin2".split()
                and ix[mid]["adopted"]["numerator"]["components"] == {"gin2": "15"}
                and dict(record_id=period["id"], field="/adopted/components/u4") in support["targets"],
                f"{mid}: changed supplied day basis")
        revision = ("The crew of one and the marker u4 survive. The one-day basis depends on the "
                    "supplied [1(disz)-a], supported by the parallel comb clauses at L39, L51, L78 "
                    "and L131. The fifteen gin2 belongs to this process norm alone.")
    require(support["support"] == "well_supported" and "alternatives" not in support
            and set(refs) <= set(ix[support["reasoning_ref"]]["evidence_refs"]),
            f"{mid}: missing assessment of supplied reading")
    for ref, pos in zip(refs, positions, strict=True):
        tokens = line_tokens(lines[pos - 1])
        require(tokens[:3] == ["geme2", "1(disz)-e", "u4"] and tokens[3].startswith("1(disz)-a")
                and (n == 87 or "szu-pesz5-e" in tokens) and
                {(pos, j) for j in range(len(tokens))} == _points(ix, [ref]),
                f"{mid}: changed local parallel")
    return dict(revision=revision, parallels=refs)


def _step(record, ix, lines, mid, qid):
    doc = record["document"]
    sid = doc["source_id"]
    q, m = ix.get(qid, {}), ix.get(mid, {})
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and "meaning" in q["impact"] and "null_reason" not in q and "alternatives" not in q
            and dict(record_id=mid, field="/adopted/denominator") in q["targets"],
            f"{mid}: missing positive basis assessment")
    reason = ix[q["reasoning_ref"]]
    cited = _points(ix, reason["evidence_refs"])
    v = m.get("adopted") or {}
    date = ix.get(v.get("time_basis_ref"), {})
    period = ix.get(date.get("measurement_ref"), {})
    require(m.get("function") == "rate" and v and m.get("expression") and "derivation" not in m
            and date.get("kind") == "duration" and date in doc["dates"]
            and period.get("function") == "duration" and period.get("adopted")
            and period.get("expression") and "derivation" not in period
            and {mid, period["id"]} <= {x["id"] for e in record["entries"]
                                         for x in e.get("measurements") or ()},
            f"{mid}: missing rate or duration")
    month = sid in {"P101952", "P114739"}
    unit = "month" if month else "u4"
    require(period["adopted"] == dict(components={unit: "1"}, dimension="time", standard_ref=None)
            and expression_components(period["expression"]) == {unit: "1"}
            and expression_components(m["expression"]) == v["numerator"]["components"],
            f"{mid}: changed written value")
    rate, basis = _terms(ix, m), _terms(ix, period)
    require(rate and basis and rate | basis <= cited and len({n for n, _ in basis}) == 1
            and len({n for n, _ in rate}) == 1, f"{mid}: detached operand")
    n, j = max(basis)
    line = min(rate)[0]
    words = line_tokens(lines[n - 1])
    require(j > 0 and (n, j - 1) in cited and words[j - 1].lstrip("[") == ("iti" if month else "u4")
            and words[j].lstrip("[").startswith("1(disz)"), f"{mid}: missing one-unit clause")
    for prior in record["qualifications"]:
        for target in prior["targets"]:
            if target["record_id"] == mid:
                require(target["field"] not in {_TIME, "/adopted"}
                        and (not target["field"].startswith("/adopted/denominator")
                             or prior["id"] == qid), f"{mid}: pre-existing or disputed assessment")
            if target["record_id"] in {date["id"], period["id"]}:
                require(prior["support"] == "well_supported" and "alternatives" not in prior,
                        f"{mid}: disputed duration")
    den = v["denominator"]["components"]
    text = reason["text"]
    extra = {}
    if month:
        require(den == {"month": "1"} and v["population_ref"] is None and 1 <= n - line <= 3,
                f"{mid}: expected a monthly basis following the amount")
        if sid == "P114739":
            require(text.startswith(_MONTH), f"{mid}: changed monthly reading")
            if n in _MARKS:
                token, replacement = _MARKS[n]
                require(" ".join(words) == token and [x for x in record["qualifications"]
                        if x["reasoning_ref"] == reason["id"]] == [q], f"{mid}: changed month restoration")
                extra["revision"] = replacement + text[len(_MONTH):]
                if n == 72:
                    refs = ["ev6", "ev11", "ev55", "ev59"]
                    require([{sp["line"] for sp in ix[k]["spans"]} for k in refs] ==
                            [{10}, {11}, {31}, {32}] and all(
                            line_tokens(lines[k - 1]) == ["iti", "1(disz)-kam"] for k in (11, 32)),
                            f"{mid}: changed month parallels")
                    extra["parallels"] = refs
            else:
                require(words == ["iti", "1(disz)-kam"], f"{mid}: changed month wording")
        else:
            require("per month over six months" in text and words == [
                "iti", "1(disz)-a-kam", "iti", "6(disz)-sze3"], f"{mid}: wrong monthly frame")
    elif sid == "P378374":
        require(line == n and j >= 3 and words[j - 3].strip("[]") == "geme2"
                and den.get("count") in {"1", "2", "4"} and words[j - 2] == den["count"] + "(disz)-e"
                and "female crew and one-day basis" in text and min(rate) > (n, j),
                f"{mid}: changed whole-crew norm")
        if n in {87, 92}:
            require(text.startswith("The actual written female crew and one-day basis")
                    and [x for x in record["qualifications"] if x["reasoning_ref"] == reason["id"]] == [q],
                    f"{mid}: changed or shared norm assessment")
            extra = _crew_note(ix, lines, n, words, mid, period, q)
    else:
        require(sid in {"P110683", "P111441"} and den == {"worker-day": "1"}
                and n + 1 == line and words[j] == "1(disz)-sze3" and "one-day" in text
                and "gurusz" in words and "sar-ta" in line_tokens(lines[line - 1]),
                f"{mid}: changed worker-day norm")
    refs = set(reason["evidence_refs"] + extra.get("parallels", []))
    for obj in (m, period):
        refs.update(obj["evidence"])
        for term in obj["expression"]["terms"]:
            refs.update(term["evidence"])
    pin = digest(encode([sid, doc["source_version"], m, date, period, q, reason,
                         [ix[k] for k in sorted(refs)]]))
    return dict(rate=mid, claim=qid, date=date["id"], duration=period["id"],
                lines=[line, n], pin=pin, **extra)


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len(plan) == len({p["rate"] for p in plan}), "empty or duplicate rate panel")
    require(plan == [_step(record, ix, lines, p["rate"], p["claim"]) for p in plan],
            "changed rate basis decision")
    for step in plan:
        q = ix[step["claim"]]
        q["targets"].append(dict(record_id=step["rate"], field=_TIME))
        if "revision" in step:
            reason = ix[q["reasoning_ref"]]
            reason["text"] = step["revision"]
            reason["evidence_refs"].extend(step.get("parallels", []))
    return [dict(id=p["claim"], rate=p["rate"], date=p["date"]) for p in plan]
