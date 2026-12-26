"""A reading always carries the source vector, even when no scalar is licensed."""
from dataclasses import dataclass
from fractions import Fraction
import re

from .arithmetic import Incompatible, NativeVector, Scale, Value, check_expression, vector
from .evidence import Evidence, parts
from .units import GUR_LADDER, RULES, VERSION

MODES = ("native", "strict", "conventional")


def _designation(a, evidence):
    if evidence.work_sar:
        return "irrigation work"
    return (a.get("standard_ref") or (a.get("native_standard") or {}).get("native_term_id")
            or ("scoped " + " / ".join(evidence.labels) if evidence.royal else None))


@dataclass(frozen=True)
class Reading:
    source: str
    version: str
    default_hash: str
    witness: str
    pointer: str
    mode: str
    entry_id: str
    kind: str | None
    action: dict
    item: dict
    measurement: dict
    evidence: tuple[Evidence, ...]
    value: Value | None
    reason: str | None
    assumptions: tuple = ()
    dependencies: tuple = ()
    rule_version: str = VERSION
    verified_vector: bool = False
    posting_uncertain: bool = False

    @property
    def id(self):
        return self.measurement["id"]

    @property
    def function(self):
        return self.measurement.get("function")

    @property
    def native(self):
        return self.measurement.get("adopted")

    def native_vector(self):
        if self.measurement.get("derivation") and not (self.value or self.verified_vector):
            raise Incompatible("unverified recipe")
        return self._components()

    def _components(self):
        if self.function == "rate" or self.reason not in (
                None, "native vector", "no attested standard", "partial standard scope",
                "incommensurable units"):
            raise Incompatible("no supported native amount")
        a = self.native
        ev = self.evidence[0]
        if ev.problem or any(not rule for _, _, rule in self.rules):
            raise Incompatible("unsupported native standard or unit")
        scope = (self.source, self.default_hash, self.function, a["dimension"], _designation(a, ev))
        components = vector(a["components"])
        return NativeVector(scope, tuple(sorted((u, n) for u, n in components.items() if n)))

    @property
    def rules(self):
        return tuple((a.get("dimension"), u, ev.rule(a.get("dimension"), u))
                     for ev, a in zip(self.evidence, parts(self.native))
                     for u in a.get("components") or {})


def _oil(context, entry, item):
    """The ordinary messenger ladle only, never a count of vessels."""
    if not context.messenger_oil or entry.get("kind") != "detail":
        return False
    if item.get("native_term_id") not in {"atf:i3", "atf:i3-gesz", "atf:%3Ci3%3E",
                                         "atf:i3%5D-gesz", "atf:i3%23", "atf:%5Bi3%5D"}:
        return False
    if item.get("type_id") not in {"oil", "unclassified"} or context.uncertain(item["id"]):
        return False
    text = " ".join(context.literal(k) for k in entry.get("evidence") or [])
    if re.search(r"gin2-ta|sila3-ta|\{uruda\}", text):
        return False
    foods = {i.get("type_id") for i in entry.get("items") or [] if i}
    return bool("Messenger" in context.lines[0] or
                ("beer" in foods and foods & {"bread", "flour"} and entry.get("participants")) or
                re.search(r"\b(?:sukkal|kas4|kaskal-sze3|sza3-iri)\b", text))


def _scalar(a, ev, mode, context, entry, item, m, assumptions):
    dim = a.get("dimension")
    components = vector(a.get("components"))
    if not dim:
        raise ValueError("unresolved dimension")
    if (ev.problem == "royal grain designation" and mode == "conventional"
            and item.get("type_id") == "barley" and not context.uncertain(item["id"])
            and not context.uncertain(m["id"], target="/subject_ref")):
        assumptions.append("royal grain wording, standard not identified")
    elif ev.problem == "contextual royal code" and mode == "conventional":
        assumptions.append("contextual royal code, literal gur lugal unverified")
    elif ev.problem:
        raise ValueError(ev.problem)
    # No standard is needed to retain a single native coefficient. Keeping
    # its scale local prevents back-door conversion or cross-source pooling.
    tag = _designation(a, ev)
    # Even a direct royal label need not license a guru₇ or gin₂ factor
    # (P110297 q17, P108484 q25). Retain an isolated coefficient as written.
    partial = ev.royal and not components.keys() <= GUR_LADDER
    if partial and mode == "conventional":
        assumptions.append("ordinary Ur III units outside the royal gur ladder")
    if mode == "conventional" and dim == "capacity" and "atf:ba-ri2-ga" in components:
        assumptions.append("Ur III capacity ba-ri₂-ga as 60 sila₃ (Powell IV B.1e)")
    unit = next(iter(components))
    first = ev.rule(dim, unit)
    if first and first.condition == "local" and len(components) == 1:
        local = first.base if mode == "conventional" else unit
        if local != unit:
            assumptions.append(f"restored {unit} as {first.base}")
        return Value(components[unit], Scale(dim, local, f"local:{context.local}"))
    if dim not in ("count", "ratio") and (mode == "native" or (mode == "strict" and (not ev.royal or partial))):
        if len(components) != 1:
            if partial and mode == "strict":
                raise ValueError("partial standard scope")
            raise ValueError("native vector" if mode == "native" else "no attested standard")
        if not first or first.condition not in ("ordinary", "irrigation work"):
            raise ValueError("unsupported unit")
        return Value(components[unit], Scale(dim, unit, f"local:{context.local}:{tag or '-'}"))
    if ev.work_sar:
        assumptions.append("irrigation work, 60 gin₂ per sar")
        n = sum(number * ev.rule(dim, u).factor for u, number in components.items())
        return Value(n, Scale(dim, "sar", f"work-sar:{context.local}"))
    total, base = Fraction(0), None
    for unit, number in components.items():
        rule = ev.rule(dim, unit)
        if rule is None:
            raise ValueError("unsupported unit")
        if base and base != rule.base:
            raise ValueError("incommensurable units")
        if rule.condition == "messenger oil":
            if (mode != "conventional" or context.uncertain(m["id"], target="/subject_ref")
                    or not _oil(context, entry, item)):
                raise ValueError("unestablished ladle")
            assumptions.append("ordinary messenger oil ladle")
        elif rule.condition == "explicit day":
            role = unit[4:].split("%")[0]
            if not context.workday(m, role):
                raise ValueError("no explicit workday")
        elif rule.condition == "workday component":
            if not any(RULES.get((dim, u)) and RULES[dim, u].condition in ("ordinary", "explicit day")
                       for u in components):
                raise ValueError("unresolved work gin2 basis")
        elif rule.condition == "encoded two-thirds":
            if abs(number) != Fraction(2, 3):
                raise ValueError("unconfirmed fraction sign")
        elif rule.condition == "leading mina fraction":
            terms = [t for t in (m.get("expression") or {}).get("terms") or ()
                     if t and not t.get("deleted")]
            if (number != Fraction(2, 3) or len(terms) < 2 or terms[0]["unit"] != unit
                    or terms[1]["unit"] != "gin2" or terms[1]["op"] != "add"
                    or not (item.get("native_term_id") or "").startswith("atf:ku3")
                    or context.uncertain(item["id"]) or context.uncertain(m["id"], target="/subject_ref")):
                raise ValueError("unconfirmed mina fraction")
            assumptions.append("leading two-thirds ša before counted shekels as a mina fraction")
        elif rule.condition == "written reciprocal":
            denominator = 5 if unit == "atf:igi-5%28disz%29-gal2" else 15
            if len(components) != 1 or number != Fraction(1, denominator):
                raise ValueError("unconfirmed reciprocal")
            if mode != "conventional":
                return Value(number, Scale(dim, unit, f"local:{context.local}"))
        elif rule.condition == "YOS 1, 24":
            if context.source != "P142063" or not {"atf:ninda", "atf:kusz3"} <= components.keys():
                raise ValueError("unidentified hand unit")
            assumptions.append("Friberg's reading of šu as šu-si")
        elif rule.condition == "Fs Attinger 39–63":
            if context.source != "P432384":
                raise ValueError("unidentified length abbreviation")
            assumptions.append("Brunke's field plan, editorial n in ninda")
        elif rule.condition != "ordinary":
            raise ValueError("incommensurable units")
        base = rule.base
        total += number * rule.factor
    standard = "ur-iii"
    if ev.royal:
        if mode == "strict":
            standard = "royal:" + tag
        else:
            assumptions.append(f"royal capacity from {tag}")
    elif dim not in ("count", "ratio"):
        assumptions.append(f"ordinary Ur III {dim}")
    return Value(total, Scale(dim, base, standard))


def _measured_basis(context, item, m, num, den):
    """Distinguish a written reduction, increment or work norm from an exchange."""
    pop = m["adopted"].get("population_ref")
    basis = context.items.get(pop, {})
    kind = item.get("type_id")
    if (not item or context.uncertain(item["id"]) or context.uncertain(m["id"], target="/subject_ref")
            or not any(context.supported(m["id"], f) for f in ("/adopted", "/function"))):
        return False
    words = {w for k in m.get("evidence") or () for w in context.literal(k).split()}
    if num.scale.dimension == "count" and kind == "wooden_object":
        return pop == item["id"] and den.scale.dimension == "mass" and "gu2-na" in words
    if num.scale.dimension != den.scale.dimension:
        return False
    if words & {"masz", "masz2", "masz-bi", "ga2-ga2-dam"}:
        return kind in ("silver", "barley") and (not pop or basis.get("type_id") == kind)
    if den.scale.dimension == "capacity":
        if "im-tur" in words and pop == item["id"]:
            return True
        return (kind == "barley" and basis.get("type_id") == "service"
                and basis.get("native_term_id") == "atf:a2" and "a2" in words)
    return False


def _rate(context, entry, item, m, num, den, assumptions):
    a = m["adopted"]
    dim = den.scale.dimension
    if den.number <= 0:
        raise ValueError("nonpositive denominator")
    # Keep commodity-denominated clauses and price evidence native. This
    # layer supplies neither commodity equivalences nor a price series.
    pop, time = a.get("population_ref"), a.get("time_basis_ref")
    term = item.get("native_term_id") or ""
    silver = item.get("type_id") == "silver" or term.startswith("atf:ku3")
    predicate = (entry.get("action") or {}).get("native_label") or ""
    measured = dim in ("capacity", "mass")
    if "sa10" in predicate:
        raise ValueError("commodity or price basis")
    if measured and not _measured_basis(context, item, m, num, den):
        if (dim == num.scale.dimension == "capacity" and "gur" in a["denominator"]["components"]
                and "sila3" in a["numerator"]["components"]):
            raise ValueError("native sila-per-gur clause")
        raise ValueError("commodity or price basis")
    if dim == "count" and num.scale.dimension == "mass":
        basis = context.items.get(pop, {})
        labor = basis.get("type_id") == "personnel" and time in context.dates
        # A valuation may name only the animal or jar, omitting the silver.
        animal = basis.get("type_id") in {"donkey", "ox", "sheep", "goat"} or (
            basis.get("native_term_id") in {"atf:gu4%20ansze-bi", "atf:amar"})
        if (silver and not labor) or (animal and not term) or term == "atf:dug-kam":
            raise ValueError("commodity or price basis")
    if not pop:
        unwritten = (dim == "time" or measured) and context.supported(
            m["id"], "/adopted/population_ref", missing=True)
        if dim not in ("area", "length", "volume") and not unwritten:
            raise ValueError("unresolved population")
    elif pop not in context.populations:
        # A count measurement can itself identify the population. Never
        # substitute its magnitude for the adopted rate denominator.
        population = context.measures.get(pop, {})
        if population.get("function") != "amount" or (population.get("adopted") or {}).get("dimension") != dim:
            raise ValueError("unresolved population")
    if time is not None:
        if time not in context.dates and context.measures.get(time, {}).get("function") != "duration":
            raise ValueError("unresolved time basis")
    elif "time_basis_ref" in a:
        fields = ("/adopted", "/adopted/time_basis_ref")
        if not any(context.supported(m["id"], f, missing=True) for f in fields):
            raise ValueError("unresolved time basis")
        assumptions.append("time basis explicitly unwritten")
    if context.uncertain(pop, time):
        raise ValueError("qualified rate basis")
    basis = (context.local, pop, time, m.get("subject_ref") or m["id"])
    return Value(num.number / den.number, num.scale, den.scale, basis)


def normalize(row, context, entry, item, m, pointer, mode):
    if mode not in MODES:
        raise ValueError(mode)
    source = row["source_id"]
    a = m.get("adopted") or {}
    quantities = parts(a)
    paths = ("",) if len(quantities) == 1 else ("/numerator", "/denominator")
    evidence = tuple(context.resolve(entry, m, q, p) for q, p in zip(quantities, paths))
    qids = {qid for ev in evidence for qid in ev.qualifications}
    assumptions = [f"selected default {qid}" for qid in
                   sorted({q for _, _, q in context.selected} & qids)]
    value = reason = None
    try:
        if not a:
            raise ValueError("no adopted value")
        function = m.get("function")
        if not function or (function == "rate") != (len(quantities) == 2):
            raise ValueError("unresolved function")
        if m.get("expression"):
            reconstruction = context.reconstruction(m)
            check_expression(m["expression"], quantities[0].get("components"), reconstruction)
            if reconstruction:
                assumptions.append("reconstructed amount, written coefficient unknown")
        elif not m.get("derivation"):
            raise ValueError("missing expression")
        values = [_scalar(q, ev, mode, context, entry, item, m, assumptions)
                  for q, ev in zip(quantities, evidence)]
        if function == "rate":
            value = _rate(context, entry, item, m, *values, assumptions)
        else:
            value = values[0]
    except (ValueError, ZeroDivisionError) as error:
        reason = str(error)
    action = entry.get("action") or {}
    uncertain = (context.uncertain(m["id"], target="/subject_ref")
                 or context.uncertain(item.get("id"), action.get("id")))
    return Reading(source, row["version_hash"], row["default_record_sha256"], row["original_hash"],
                   pointer, mode, entry["id"], entry.get("kind"), action, item, m, evidence, value,
                   reason, tuple(dict.fromkeys(assumptions)), posting_uncertain=uncertain)
