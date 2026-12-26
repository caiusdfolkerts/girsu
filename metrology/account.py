"""One default account at a time. Written results and checks remain separate."""
from collections import defaultdict
from dataclasses import dataclass, replace

from .arithmetic import Incompatible, NativeVector, Scale, Value
from .evidence import Context
from .normalize import MODES, normalize


@dataclass(frozen=True)
class Check:
    source: str
    pointer: str
    target: str
    operands: tuple
    operation: str
    expected: Value | NativeVector | None
    residual: Value | NativeVector | None
    reason: str | None
    version: str
    default_hash: str
    mode: str
    assumptions: tuple

    @property
    def status(self):
        if self.reason:
            return self.reason
        if isinstance(self.residual, NativeVector):
            return "different vector" if self.residual.components else "same vector"
        return "equal" if self.residual.number == 0 else "different"


def _sum(values):
    first, *rest = values
    return sum(rest, first)


def _product(a, b, context, notes):
    if b.value.per is None and a.value.per is not None:
        a, b = b, a
    x, y = a.value, b.value
    if y.per:
        if x.per or x.scale != y.per:
            raise Incompatible("rate denominator mismatch")
        rate = b.native
        population = rate.get("population_ref")
        if population and population not in (a.id, a.measurement.get("subject_ref")):
            raise Incompatible("population mismatch")
        if not population and x.scale.dimension == "count":
            raise Incompatible("missing population")
        if context.uncertain(a.id, target="/subject_ref"):
            raise Incompatible("uncertain population")
        time = rate.get("time_basis_ref")
        if y.per.dimension == "time":
            if a.function != "duration":
                raise Incompatible("requires a duration")
            date = context.dates.get(time, {})
            if ((date.get("kind") == "duration" and date.get("measurement_ref") != a.id)
                    or (time in context.measures and time != a.id)):
                raise Incompatible("duration mismatch")
            if time:
                notes.append(f"duration {time} from {a.id}")
        elif time:
            notes.append(f"one stated period {time}")
        return Value(x.number * y.number, y.scale)
    for factor, base in ((x, y), (y, x)):
        if factor.scale.dimension == "ratio":
            return base.times(factor.number)
    raise Incompatible("unsupported product")


def _calculate(operation, operands, context, notes, *, native=False):
    values = [r.native_vector() if native else r.value for r in operands]
    if operation in ("sum_members", "add") and values:
        return _sum(values)
    if operation == "copy" and len(values) == 1:
        return values[0]
    if len(values) != 2:
        raise Incompatible("invalid arity")
    x, y = values
    if operation == "subtract":
        return x - y
    if operation == "multiply":
        return _product(*operands, context, notes)
    if operation == "divide":
        if x.per or y.per:
            raise Incompatible("expected scalar quotient")
        return Value(x.ratio(y), Scale("ratio", "ratio", "ur-iii"))
    raise Incompatible("unsupported operation")


def _subject(item):
    return (item.get("type_id"), item.get("native_term_id"),
            tuple(sorted((k, v.get("value")) for k, v in (item.get("attributes") or {}).items() if v)))


def _explicit_standard(reading):
    a = reading.native.get("numerator", reading.native)
    return a.get("standard_ref"), (a.get("native_standard") or {}).get("native_term_id")


class Account:
    """A detached default envelope and its exact, query-only readings."""

    def __init__(self, row, original, mode="strict", *, messenger_oil=False):
        if mode not in MODES or (messenger_oil and mode != "conventional"):
            raise ValueError("choose native, strict or conventional (optionally with messenger_oil)")
        self.row = row
        self.mode = mode
        record = row["record"]
        self.context = Context(row, original, messenger_oil)
        entries = [(i, e) for i, e in enumerate(record["entries"]) if e]
        self.items = self.context.items
        self.readings = {}
        self.memberships = {}
        self.recipes = {}
        self._entry_copies = defaultdict(set)
        self._repeat = {}
        self._unsafe = set()
        self._checks = {}
        self._active = set()
        self._edges = defaultdict(set)
        for i, e in entries:
            group = e.get("membership")
            if group:
                self.memberships[group["id"]] = (f"/entries/{i}/membership", group)
                target = group.get("target_measurement_ref")
                self._edges[target].update(group.get("member_measurement_ids") or ())
            for j, m in enumerate(e.get("measurements") or []):
                if not m:
                    continue
                mid = m["id"]
                if mid in self.readings:
                    raise ValueError(f"duplicate measurement {mid}")
                item = self.items.get(m.get("subject_ref"), {})
                pointer = f"/entries/{i}/measurements/{j}"
                self.readings[mid] = normalize(row, self.context, e, item, m, pointer, mode)
                if m.get("derivation"):
                    self.recipes[mid] = m["derivation"]
        for mid, recipe in self.recipes.items():
            group = self.memberships.get(recipe.get("membership_id"), (None, {}))[1]
            deps = tuple((group.get("member_measurement_ids") if group else
                          recipe.get("input_measurement_ids")) or ())
            self._edges[mid].update(deps)
            self.readings[mid] = replace(self[mid], dependencies=deps)
        self._representations(record.get("relations") or [])
        for mid in self.recipes:
            self._derive(mid)

    def __getitem__(self, mid):
        return self.readings[mid]

    def __iter__(self):
        return iter(self.readings.values())

    def _representations(self, relations):
        for rel in relations:
            if not rel or rel.get("type") != "repeated_representation":
                continue
            ids = set(rel.get("members") or ())
            if ids and not ids.intersection(self.readings):
                for key in list(ids):
                    ids.update(self._entry_copies[key])
                for key in ids:
                    self._entry_copies[key] = ids - {key}
                continue
            for key in list(ids):
                ids.update(self._repeat.get(key, ()))
            if not ids <= self.readings.keys() or self.context.uncertain(rel["id"]):
                self._unsafe.update(ids)
            for key in ids:
                self._repeat[key] = ids

    def _original(self, key):
        """A copied premise still identifies the same input to a product."""
        seen = set()
        while key not in seen and self.recipes.get(key, {}).get("operation") == "copy":
            seen.add(key)
            deps = self[key].dependencies
            if len(deps) != 1:
                break
            key = deps[0]
        return min(self._repeat.get(key, {key}))

    def _scope(self, mid, *, contributions=False):
        """Expand transitive dependencies for overlap detection, never to fill a gap."""
        pending, seen = [mid], set()
        while pending:
            key = pending.pop()
            if key not in seen:
                seen.add(key)
                # A workforce or period used to scale two different portions
                # is a shared premise, not the same commodity contribution.
                operation = self.recipes.get(key, {}).get("operation")
                if not contributions or operation not in {"multiply", "divide"}:
                    pending.extend(self._edges.get(key, ()))
                else:
                    # Two copies of the same product are still one result.
                    deps = self[key].dependencies
                    args = tuple(self._original(x) for x in deps)
                    seen.add((operation, tuple(sorted(args)) if operation == "multiply" else args))
                    if operation == "multiply":
                        scalars = [self[x] for x in deps if x in self.readings and self[x].value
                                   and self[x].value.per is None]
                        if len(scalars) == 1 and len(deps) == 2:
                            # The same rate applied twice to overlapping parts
                            # of a population, even through different subtotals.
                            factor = scalars[0].id
                            rate = self._original(deps[1] if deps[0] == factor else deps[0])
                            seen.update(("portion", rate, k) for k in self._scope(factor))
                        elif any(r.value.scale.dimension == "ratio" for r in scalars):
                            pending.extend(r.id for r in scalars if r.value.scale.dimension != "ratio")
                pending.extend(self._repeat.get(key, ()))
        return seen

    def _written_part(self, target, ids):
        """A tablet can be checked against its own details despite a divergent envelope."""
        others = {other for mid in ids for other in self._repeat.get(mid, ()) if other != mid}
        if not others:
            return None
        record = self.row["record"]
        kinds = {p["id"]: p["kind"] for p in record["document"].get("parts") or ()
                 if p and p.get("kind") in ("tablet", "envelope") and not self.context.uncertain(p["id"])}
        written = {}
        for entry in record["entries"]:
            if not entry or entry.get("part_id") not in kinds or self.context.uncertain(entry["id"], target="/part_id"):
                continue
            for m in entry.get("measurements") or ():
                if m and m.get("function") == "amount" and m.get("expression") and not m.get("derivation"):
                    written[m["id"]] = entry["part_id"]
        part = written.get(target)
        if (part and all(written.get(k) == part and self[k].kind == "detail" for k in ids)
                and all(k in written and kinds[written[k]] != kinds[part] for k in others)):
            return part

    def _copies(self, mid, native, *, witness_only=False):
        def magnitude(r):
            return r.native_vector() if native else r.value

        r = self.readings.get(mid)
        if not r or magnitude(r) is None:
            raise Incompatible("unavailable operand")
        if witness_only:
            return {mid}
        copies = self._repeat.get(mid, {mid})
        if len(copies) > 1 or mid in self._unsafe:
            if copies & self._unsafe or any(
                    self[k].function != r.function or magnitude(self[k]) != magnitude(r)
                    or self.context.uncertain(k, target="/subject_ref")
                    or self.context.uncertain(self[k].item.get("id"))
                    or self[k].measurement.get("geometric_axis") != r.measurement.get("geometric_axis")
                    or not r.item or _subject(self[k].item) != _subject(r.item) for k in copies):
                raise Incompatible("unresolved repetition")
        return copies

    def _independent(self, ids, *, native=False, witness_only=False):
        """Collapse supported copies and reject dependent or conflicting contributions."""
        used, chosen, excluded, premises = set(), set(), set(), set()
        for mid in ids:
            copies = self._copies(mid, native, witness_only=witness_only)
            if chosen & copies:
                if mid in chosen:
                    raise Incompatible("duplicate operand")
                chosen.add(mid)
                continue
            scope = self._scope(mid, contributions=True)
            dependencies = self._scope(mid)
            # A shared premise may itself have several paired witnesses.
            entries = {self[k].entry_id for k in dependencies - premises if k in self.readings}
            if entries & excluded:
                raise Incompatible("unpaired repeated entries")
            for key in entries:
                excluded.update(self._entry_copies.get(key, ()))
            if used & scope or premises & copies or chosen & dependencies:
                raise Incompatible("overlapping operands")
            used.update(scope)
            premises.update(dependencies)
            chosen.add(mid)
            yield self[mid]

    def support(self, ids):
        """Return the full source-ordered record of copies and dependencies."""
        keys = set()
        for mid in ids:
            keys.update(self._scope(mid))
        return tuple(r for r in self if r.id in keys)

    def _check_reconstruction(self, target, total, known):
        """The minuend's independent membership must justify exactly this subtraction."""
        groups = [g for _, g in self.memberships.values() if g.get("target_measurement_ref") == total]
        if (len(groups) != 1 or groups[0].get("state") != "complete"
                or self.context.uncertain(groups[0]["id"])):
            raise Incompatible("unsupported reconstruction membership")
        members = groups[0].get("member_measurement_ids") or ()
        remaining = set(members)
        if target not in remaining or len(remaining) != len(members):
            raise Incompatible("invalid reconstruction membership")
        remaining.remove(target)
        premises = self._scope(known)
        linked = self._entry_copies.get(self[target].entry_id, ())
        totals = self._copies(total, self.mode == "native")
        self._copies(known, self.mode == "native")
        if target in totals or (totals | {target}) & premises or any(
                self[k].entry_id in linked for k in premises if k in self.readings):
            raise Incompatible("dependent reconstruction")
        # A known subtotal may collect members through several additions.
        pending, seen = [known], set()
        while pending:
            mid = pending.pop()
            if mid in remaining:
                remaining.remove(mid)
            elif mid not in seen and self.recipes.get(mid, {}).get("operation") in ("add", "sum_members", "copy"):
                pending.extend(self[mid].dependencies)
            else:
                raise Incompatible("reconstruction operand mismatch")
            seen.add(mid)
        if remaining:
            raise Incompatible("reconstruction operand mismatch")

    def _compare(self, pointer, target, ids, operation, rule, group=None):
        expected = residual = reason = None
        notes = [note for k in (target, *ids) if k in self.readings for note in self[k].assumptions]
        try:
            if group is not None:
                if group.get("state") != "complete":
                    raise Incompatible(group.get("state") or "unresolved membership")
                if self.context.uncertain(group["id"]):
                    raise Incompatible("qualified membership")
            if self.context.uncertain(rule["id"]):
                raise Incompatible("qualified rule")
            if rule.get("standard_ref"):
                raise Incompatible("unverified recipe standard")
            if not ids or len(ids) != len(set(ids)) or target in ids:
                raise Incompatible("invalid operand list")
            if operation != "sum_members" and len(ids) != (1 if operation == "copy" else 2):
                raise Incompatible("invalid arity")
            if rule.get("mode") == "reconstruct" and operation == "subtract":
                self._check_reconstruction(target, *ids)
            if operation == "sum_members" and any(target in self._scope(key) for key in ids):
                raise Incompatible("dependent membership")
            native = (self.mode == "native" and operation in {"copy", "add", "subtract", "sum_members"}
                      and target in self.readings and self[target].function != "rate")
            if operation in ("sum_members", "add"):
                part = self._written_part(target, ids) if rule is group else None
                if part:
                    notes.append(f"written membership on {part} only")
                inputs = list(self._independent(ids, native=native, witness_only=bool(part)))
            else:
                inputs = [self.readings.get(k) for k in ids]
                if not all(r and (native or r.value) for r in inputs):
                    raise Incompatible("unavailable operand")
            expected = _calculate(operation, inputs, self.context, notes, native=native)
            if native:
                # Formal disagreement may disappear on carrying. It is
                # never reported as a scalar discrepancy.
                observed = self[target].native_vector() if rule is group else self[target]._components()
                residual = observed - expected
            else:
                if target not in self.readings or not self[target].value:
                    raise Incompatible("unavailable target")
                result = self[target].value
                # The convention can compare independent witnesses with different
                # labels. A recipe still cannot silently change its input standard.
                if rule is not group and any(
                        r.value.scale.dimension == result.scale.dimension
                        and _explicit_standard(r) != _explicit_standard(self[target]) for r in inputs):
                    raise Incompatible("changed recipe standard")
                if operation == "copy" and result.per and not expected.per:
                    # A copy can supply the numerator only. The adopted rate owns
                    # its own independently supported one-period denominator.
                    den = self[target].native["denominator"]["components"]
                    if result.per.dimension == "time" and list(den.values()) == ["1"]:
                        expected = replace(expected, per=result.per, basis=result.basis)
                residual = result - expected
        except (Incompatible, ZeroDivisionError) as error:
            reason = str(error) or "division by zero"
        return Check(self.row["source_id"], pointer, target, ids, operation, expected, residual,
                     reason, self.row["version_hash"], self.row["default_record_sha256"], self.mode,
                     tuple(dict.fromkeys(notes)))

    def _derive(self, mid):
        if mid in self._checks or mid not in self.recipes:
            return
        if mid in self._active:
            self.readings[mid] = replace(self[mid], value=None, reason="cyclic recipe")
            return
        self._active.add(mid)
        op = self.recipes[mid].get("operation")
        for key in self[mid].dependencies:
            # Sums and reconstructions compare every representation. Verify the
            # corresponding recipes before inspecting their adopted values.
            if op in ("add", "sum_members") or self.recipes[mid].get("mode") == "reconstruct":
                for alias in sorted(self._repeat.get(key, {key})):
                    self._derive(alias)
            else:
                self._derive(key)
        self._active.remove(mid)
        r, recipe = self[mid], self.recipes[mid]
        group = None
        if op == "sum_members":
            group = self.memberships.get(recipe.get("membership_id"), (None, {}))[1]
        check = self._compare(r.pointer + "/derivation", mid, r.dependencies, op, recipe, group)
        self._checks[mid] = check
        if check.status not in ("equal", "same vector"):
            self.readings[mid] = replace(r, value=None, reason=r.reason or f"recipe: {check.status}")
        else:
            self.readings[mid] = replace(r, assumptions=check.assumptions,
                                         verified_vector=check.status == "same vector")

    def checks(self):
        """Membership is tested additively. A separate recipe owns its own sign/order."""
        for pointer, group in self.memberships.values():
            yield self._compare(pointer, group.get("target_measurement_ref"),
                                tuple(group.get("member_measurement_ids") or ()),
                                "sum_members", group, group)
        yield from self._checks.values()

    def class_rate(self, mid):
        """Compare allocations by exact descriptions, not by population identity."""
        r = self[mid]
        if (not r.value or not r.value.per or r.action.get("type") != "allocation"
                or self.context.uncertain(mid, target="/subject_ref")):
            raise Incompatible("requires a supported allocation rate")
        pop = self.items.get(r.native.get("population_ref"))
        for item in (pop, r.item):
            if (not item or not item.get("type_id") or not item.get("native_term_id")
                    or self.context.uncertain(item["id"])):
                raise Incompatible("unclassified or uncertain subject")
        time = r.native.get("time_basis_ref")
        if time is None and "time_basis_ref" in r.native:
            raise Incompatible("unwritten time basis")
        period = (r.source, r.default_hash, time) if time else None
        if not r.action.get("state") or self.context.uncertain(r.action.get("id")):
            raise Incompatible("uncertain allocation")
        return replace(r.value, basis=("class", _subject(r.item), _subject(pop),
                                       r.action["state"], period))

    def aggregate(self, ids, *, reviewed=()):
        """One posting cohort, one contribution per supported representation group."""
        ids = tuple(ids)
        if not ids:
            raise Incompatible("empty selection")
        rows = list(self._independent(ids, native=self.mode == "native"))
        first = rows[0]
        if not first.item or not first.item.get("type_id") or not first.item.get("native_term_id"):
            raise Incompatible("unclassified subject")
        restrictions = set()
        # A collapsed copy still contributes its action and qualifications.
        copies = {key for mid in ids for key in self._repeat.get(mid, (mid,))}
        for mid in sorted(copies):
            r = self[mid]
            if len(rows) > 1:
                if (r.kind != "detail" or r.measurement.get("geometric_axis")
                        or not r.action.get("type") or not r.action.get("state")):
                    raise Incompatible("requires explicit additive scope")
                exp = r.measurement.get("expression") or {}
                keys = [r.id, r.entry_id, r.item.get("id"), r.action.get("id"), exp.get("id"),
                        self.recipes.get(mid, {}).get("id")]
                keys.extend(t["id"] for t in exp.get("terms") or () if t and not t.get("deleted"))
                for key in keys:
                    for field, q in self.context.targets.get(key, ()):
                        if "permitted_use" in q["impact"] and not field.endswith(("standard_ref", "native_standard")):
                            restrictions.add(q["id"])
            if (r.function != "amount" or _subject(r.item) != _subject(first.item)
                    or r.kind != first.kind or r.action.get("type") != first.action.get("type")
                    or r.action.get("native_label") != first.action.get("native_label")
                    or r.action.get("state") != first.action.get("state")
                    or r.posting_uncertain):
                raise Incompatible("different or uncertain posting cohorts")
        if restrictions.difference(reviewed):
            raise Incompatible(f"review permitted use: {sorted(restrictions.difference(reviewed))}")
        return _sum([r.native_vector() if self.mode == "native" else r.value for r in rows])
