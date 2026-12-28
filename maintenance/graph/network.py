"""Build account networks from explicit links and native exact vectors."""
from collections import defaultdict
from fractions import Fraction

from ..accounts import evaluate_recipe, recipe_inputs
from .connected import walk


CONDITIONS = (
    "Canonical adopted values and encoded relationship are the premises; qualifications retain their exact field scope.",
    "Component arithmetic does not independently establish an economic event, metrological conversion, or historical truth.",
    "Same native-standard designation permits only formal within-record component algebra, never metrological equivalence or conversion.",
)


def basis(value):
    return value["dimension"], value.get("standard_ref"), value.get("native_standard", {}).get("native_term_id")


def vector(axis, components):
    dimension, standard, native = axis
    result = {"dimension": dimension, "standard_ref": standard,
              "components": {k: str(v) for k, v in sorted(components.items())}}
    if native is not None:
        result["native_standard"] = {"native_term_id": native}
    return result


def combine(values, coefficients=None):
    """Keep written units separate, including exact zero components."""
    total = defaultdict(Fraction)
    for i, value in enumerate(values):
        sign = coefficients[i] if coefficients is not None else 1
        for unit, number in value["components"].items():
            total[unit] += sign * Fraction(number)
    return vector(basis(values[0]), total)


def difference(left, right):
    return combine([left, right], [1, -1])


def is_zero(value):
    return all(Fraction(n) == 0 for n in value["components"].values())


def standard_unspecified(value):
    return value["dimension"] != "count" and value["standard_ref"] is None and not value.get("native_standard")


class Network:
    def __init__(self, record, row):
        self.record = record
        self.version = row["version_hash"]
        self.binding = {"source_id": row["source_id"], "version_hash": self.version}
        self.refs = {}
        self.entry_of = {}
        self.scopes = defaultdict(set)
        self.entry_targets = defaultdict(set)
        self.measurements, self.memberships = {}, {}
        self.entries = {e["id"]: e for e in record["entries"]}
        for pointer, obj, kind, _, candidate in walk(record):
            if candidate or "id" not in obj:
                continue
            local = obj["id"]
            self.refs[local] = {"version_hash": self.version, "json_pointer": pointer,
                                "local_id": local, "resolved": True}
            if pointer.startswith("/entries/"):
                entry = record["entries"][int(pointer.split("/")[2])]["id"]
                self.entry_of[local] = entry
                self.scopes[entry].add(local)
                # Keep the qualification targets on the objects copied into
                # entry rows. A link does not import its referent's assertions.
                if kind in {"entry", "measurement", "action", "item", "participant",
                            "date_link", "place_link", "purpose_link"}:
                    self.entry_targets[entry].add(local)
            if kind == "measurement":
                self.measurements[local] = obj
            elif kind == "membership":
                self.memberships[local] = obj
        self.qualification = defaultdict(set)
        for i, q in enumerate(record["qualifications"]):
            for target in q["targets"]:
                self.qualification[target["record_id"]].add(i)
        self.values = {k: m["adopted"] for k, m in self.measurements.items()}
        self.inferred = {}
        self.residuals = []
        self.dependencies = {}
        for local, value in self.measurements.items():
            if "derivation" in value:
                self.dependencies[local] = recipe_inputs(value["derivation"], self.memberships)
        self.formal_premises = {}

    def qualifications(self, ids):
        indexes = set()
        for local in ids:
            indexes.update(self.qualification.get(local, ()))
        return [self.record["qualifications"][i] for i in sorted(indexes)]

    def qualification_scope(self, local):
        """Include direct dependencies without importing another entry's other fields."""
        if local in self.memberships:
            return {local}
        scope = set(self.scopes[self.entry_of[local]]) if local in self.entry_of else set()
        if local in self.measurements:
            measurement = self.measurements[local]
            value = self.values[local] or {}
            direct = (measurement["subject_ref"], value.get("population_ref"),
                      value.get("time_basis_ref"), measurement.get("derivation", {}).get("membership_id"))
            scope.update(ref for ref in direct if ref in self.refs)
        return scope

    def entry_rows(self):
        for local, entry in self.entries.items():
            yield {
                "entry": self.refs[local], "kind": entry["kind"], "action": entry.get("action"),
                "measurements": [self.refs[m["id"]] for m in entry.get("measurements") or []],
                **{k: entry.get(k, []) for k in ("participants", "dates", "places", "purposes")},
                "items": entry.get("items"),
                "group_members": entry.get("group_members"), "allocation_basis": entry.get("allocation_basis"),
                "occurrence": entry.get("occurrence"), "qualifications": self.qualifications(self.entry_targets[local]),
            }

    def rates(self):
        for local, measurement in self.measurements.items():
            value = measurement["adopted"]
            if not value or "numerator" not in value:
                continue
            yield {"measurement": self.refs[local], "numerator_subject": self.refs.get(measurement["subject_ref"]),
                   "numerator": value["numerator"], "denominator": value["denominator"],
                   "population": self.refs.get(value["population_ref"]),
                   "time_basis": self.refs.get(value.get("time_basis_ref")),
                   "qualifications": self.qualifications([local, self.entry_of[local]]), "rule": "R1",
                   "implicit_multiplication": False}

    def edges(self):
        for relation in self.record["relations"]:
            kind, local = relation["type"], relation["id"]
            if kind in {"summarizes", "balance_of", "discharges"}:
                yield {"type": kind, "endpoints": [self.refs[k] for k in
                       (relation["subject_id"], relation["object_id"]) if k],
                       "assertion": self.refs[local], "direction": "subject_to_object",
                       "qualification_ids": [q["id"] for q in self.qualifications([local])],
                       "numerical_equation_asserted": False}
            elif kind == "repeated_representation":
                endpoints = relation["members"] or []
                yield {"type": kind, "endpoints": [self.refs[k] for k in endpoints],
                       "assertion": self.refs[local], "additive": False,
                       "documentary_correspondence": relation.get("documentary_correspondence"),
                       "qualifications": self.qualifications([local, *endpoints])}
        for entry in self.entries.values():
            if "membership" in entry:
                membership = entry["membership"]
                members = membership["member_measurement_ids"] or []
                endpoints = [membership["target_measurement_ref"], *members]
                yield {"type": "membership", "endpoints": [self.refs[k] for k in endpoints],
                       "assertion": self.refs[membership["id"]], "state": membership["state"],
                       "member_count": len(members), "non_additive_summary": True}
            for m in entry.get("measurements") or []:
                if "derivation" not in m:
                    continue
                recipe = m["derivation"]
                inputs = recipe_inputs(recipe, self.memberships)
                yield {"type": "derivation_input_to_output", "endpoints": [self.refs[k] for k in [*inputs, m["id"]]],
                       "assertion": self.refs[recipe["id"]], "operation": recipe["operation"],
                       "ordered_inputs": inputs, "output": m["id"]}

    def components(self, edges):
        neighbors = defaultdict(set)
        for edge in edges:
            if edge["type"] == "summarizes":
                continue
            ids = []
            for v in edge["endpoints"]:
                key = v["local_id"]
                if key in self.memberships:
                    key = self.memberships[key]["target_measurement_ref"]
                ids.append(self.entry_of[key])
            if ids:
                for local in ids[1:]:
                    neighbors[ids[0]].add(local)
                    neighbors[local].add(ids[0])
        remaining = set(self.entries)
        order = {k: i for i, k in enumerate(self.entries)}
        for local in self.entries:
            if local not in remaining:
                continue
            remaining.remove(local)
            group = [local]
            for member in group:
                candidates = neighbors[member] & remaining
                group.extend(candidates)
                remaining.difference_update(candidates)
            yield {"entries": [self.refs[k] for k in sorted(group, key=order.get)],
                   "component_basis": "explicit_account_membership_recipe_or_repeated_witness_edges",
                   "one_historical_transaction_asserted": False}

    def context(self, ids, rule):
        scope = set()
        periods = []
        pending = list(ids)
        seen = set()
        for local in pending:
            if local in seen:
                continue
            seen.add(local)
            pending.extend(self.dependencies.get(local, ()))
            pending.extend(self.formal_premises.get(local, ()))
            scope.update(self.qualification_scope(local))
            if local in self.values:
                value = self.values[local] or {}
                if value.get("time_basis_ref"):
                    periods.append((local, value["time_basis_ref"]))
                    scope.add(value["time_basis_ref"])
        periods = [time for _, time in sorted(periods)]
        return {"rule": rule, "premises": [self.refs[k] for k in [*ids, *sorted(set(periods))]],
                "assertion_layer": "derived_conditional",
                "inherited_time_basis": [self.refs[k] for k in periods],
                "qualification_scope_ids": sorted(scope), "qualifications": self.qualifications(scope),
                "conditions": list(CONDITIONS)}

    def solve(self, output, value, ids, rule, dependencies):
        owner = self.entry_of[output]
        context = self.context([output, owner, *ids], rule)
        if any(Fraction(v) < 0 for v in value["components"].values()):
            self.residuals.append({"type": "domain_conflict", "object": self.refs[output],
                                   "status": "unresolved", "formal_solution": value,
                                   "reason": "signed_native_vector_cannot_be_adopted_as_physical_amount_without_conversion",
                                   **context})
            return
        if standard_unspecified(value):
            context["conditions"].append("Standard unspecified: formal denomination arithmetic only, not established physical-standard equivalence.")
        result = {"id": "derived:" + output, "output": self.refs[output], "value": value,
                  "type": "complete_membership_unique_unknown" if rule == "M1" else "explicit_recipe_closure",
                  **context, "depends_on_derived": dependencies}
        if rule == "M1":
            result["nonnegative"] = True
        self.formal_premises[output] = [key for key in ids
                                        if key in self.measurements or key in self.memberships]
        self.inferred[output] = result
        self.values[output] = value

    def quantity_function(self, key):
        return self.measurements[key]["function"] in {"amount", "duration", "relative_work"}

    def recipe_functions(self, output, recipe, inputs):
        # A recipe can check an adopted rate numerator, but cannot supply the
        # missing denominator, population or period of a withheld rate.
        if not self.quantity_function(output):
            target = self.measurements[output]
            if target["function"] != "rate" or "numerator" not in (target["adopted"] or {}):
                return False
        return all(self.quantity_function(k) or
                   (recipe["operation"] == "multiply" and self.measurements[k]["function"] == "rate")
                   for k in inputs)

    def close(self):
        """Close unique missing terms and explicit recipes without overwriting source values."""
        failed = set()
        while True:
            previous = len(self.inferred)
            for key, membership in self.memberships.items():
                if membership["state"] != "complete":
                    continue
                ids = [membership["target_measurement_ref"], *membership["member_measurement_ids"]]
                unknown = [k for k in ids if self.values[k] is None]
                if len(unknown) != 1 or unknown[0] in failed or not all(map(self.quantity_function, ids)):
                    continue
                output = unknown[0]
                known = [k for k in [*ids[1:], ids[0]] if k != output]
                values = [self.values[k] for k in known]
                if not values or any("components" not in v or v["dimension"] is None for v in values):
                    continue
                if len({basis(v) for v in values}) != 1:
                    continue
                signs = [1 if output == ids[0] or k == ids[0] else -1 for k in known]
                answer = combine(values, signs)
                self.solve(output, answer, [key, *known], "M1", [k for k in known if k in self.inferred])
                failed.add(output)
            for key, measurement in self.measurements.items():
                if self.values[key] is not None or not measurement.get("derivation") or key in failed:
                    continue
                recipe = measurement["derivation"]
                inputs = recipe_inputs(recipe, self.memberships)
                if not self.recipe_functions(key, recipe, inputs):
                    continue
                value = self.calculate(recipe, inputs)
                if value is not None:
                    self.solve(key, value, [recipe["id"], *inputs], "D1", [k for k in inputs if k in self.inferred])
                    failed.add(key)
            if previous == len(self.inferred):
                break

    def calculate(self, recipe, inputs):
        if not inputs or any(self.values[k] is None for k in inputs):
            return None
        values = [self.values[k] for k in inputs]
        if recipe["operation"] == "sum_members" and self.memberships[recipe["membership_id"]]["state"] != "complete":
            return None
        if recipe["operation"] in {"add", "subtract", "sum_members", "copy"}:
            if any("components" not in v or v["dimension"] is None for v in values):
                return None
            if len({basis(v) for v in values}) != 1:
                return None
            signs = [1] + [-1 if recipe["operation"] == "subtract" else 1] * (len(values) - 1)
            return combine(values, signs)
        measurements = {k: dict(self.measurements[k], adopted=self.values[k]) for k in inputs}
        try:
            calculated = evaluate_recipe(recipe, measurements, self.memberships)
        except (ValueError, KeyError, ZeroDivisionError, TypeError):
            return None
        if calculated is not None:
            dimension, (standard, native), components = calculated
            return vector((dimension, standard, native), components)
        return None

    def equation(self, key, membership):
        state = membership["state"]
        target = membership["target_measurement_ref"]
        members = membership["member_measurement_ids"] or []
        ids = [target, *members]
        result = {"membership": self.refs[key], "target": self.refs[target], "members": [self.refs[k] for k in members],
                  "state": state, **self.context([self.entry_of[key], key, *ids], "M1" if state == "complete" else "M2"),
                  "uses_inferred_values": [k for k in ids if k in self.inferred]}
        values = [self.values[k] for k in members]
        if state == "unresolved":
            return dict(result, status="unresolved", reason="membership_unresolved")
        if state == "partial" and any(v and "components" in v and v["dimension"] is None for v in values):
            return dict(result, status="unresolved", reason="unknown_dimension")
        if not values or any(v is None for v in values):
            return dict(result, status="unresolved", reason="adopted_value_unresolved")
        if any("components" not in v for v in values):
            return dict(result, status="unresolved", reason="quantity_unresolved_or_rate")
        if not all(map(self.quantity_function, members)):
            return dict(result, status="unresolved", reason="unresolved_or_nonquantity_function")
        if any(v["dimension"] is None for v in values):
            return dict(result, status="unresolved", reason="unknown_dimension")
        if len({basis(v) for v in values}) != 1:
            return dict(result, status="unresolved", reason="incompatible_dimensions_or_standards")
        subtotal = combine(values)
        result["known_members_sum"] = subtotal
        original = self.values[target]
        reason = None
        if original is None or "components" not in original:
            reason = "adopted_value_unresolved" if original is None else "quantity_unresolved_or_rate"
        elif not self.quantity_function(target):
            reason = "unresolved_or_nonquantity_function"
        elif original["dimension"] is None:
            reason = "unknown_dimension"
        elif basis(subtotal) != basis(original):
            reason = "incompatible_dimensions_or_standards"
        if reason == "incompatible_dimensions_or_standards":
            return dict(result, status="unresolved", reason=reason)
        if standard_unspecified(subtotal):
            result["conditions"].append("Standard unspecified: equality is formal in the recorded denomination, not established physical-standard equivalence.")
        if reason:
            if state == "complete":
                return dict(result, status="unresolved", reason="target_not_admissible_for_reconstruction",
                            target_unavailable_reason=reason)
            return dict(result, status="partial_subtotal_only", target_unavailable_reason=reason)
        delta = difference(original, subtotal)
        result["target_minus_known_members"] = delta
        if state != "complete":
            return dict(result, status="partial_signed_residual", residual_is_missing_allocation=False)
        return dict(result, status="componentwise_consistent" if is_zero(delta) else "componentwise_discrepancy")

    def derivation(self, key, recipe):
        inputs = recipe_inputs(recipe, self.memberships)
        result = {"output": self.refs[key], "recipe": recipe,
                  **self.context([self.entry_of[key], key, recipe["id"], *inputs], "D1")}
        if not self.recipe_functions(key, recipe, inputs):
            return dict(result, status="unresolved", reason="unresolved_or_nonquantity_function")
        if recipe["operation"] == "multiply" and any(
                "numerator" in (self.values[k] or {}) and not self.values[k].get("population_ref") for k in inputs):
            return dict(result, status="unresolved", reason="rate_population_not_identical")
        computed = self.calculate(recipe, inputs)
        if computed is None:
            reason = "adopted_value_unresolved"
            if all(self.values[k] for k in inputs):
                reason = "quantity_unresolved_or_rate"
                if any(self.values[k].get("dimension", True) is None for k in inputs):
                    reason = "unknown_dimension"
            if recipe["operation"] == "sum_members" and self.memberships[recipe["membership_id"]]["state"] != "complete":
                reason = "sum_members_requires_complete_membership"
            return dict(result, status="unresolved", reason=reason)
        result["computed"] = computed
        original = self.measurements[key]["adopted"]
        if original is None:
            return dict(result, status="conditionally_derived_missing_value")
        if "components" not in original:
            return dict(result, status="unresolved", reason="quantity_unresolved_or_rate")
        if basis(original) != basis(computed):
            return dict(result, status="unresolved", reason="incompatible_dimensions_or_standards")
        delta = difference(original, computed)
        return dict(result, difference=delta,
                    status="componentwise_consistent" if is_zero(delta) else "componentwise_discrepancy")

    def build(self):
        edges = list(self.edges())
        self.close()
        equations = [self.equation(k, m) for k, m in self.memberships.items()]
        derivations = [self.derivation(k, m["derivation"]) for k, m in self.measurements.items() if "derivation" in m]
        for kind, entries, key in (("equations", equations, "membership"), ("derivations", derivations, "output")):
            for entry in entries:
                status = entry["status"]
                if status in {"unresolved", "componentwise_discrepancy"}:
                    self.residuals.append({"type": kind, "object": entry[key], "status": status,
                                           "reason": entry.get("reason", "adopted_value_differs_from_encoded_equation"),
                                           "premises": entry["premises"]})
        return {"format": "canonical-account-network-v1", "binding": self.binding,
                "entries": list(self.entry_rows()), "edges": edges,
                "account_components": list(self.components(edges)),
                "equations": equations, "derivations": derivations, "rate_constraints": list(self.rates()),
                "residuals": self.residuals, "inferences": list(self.inferred.values()), "dependency_cycles": []}
