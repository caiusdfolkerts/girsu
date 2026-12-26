"""Exact rational elimination and conditional count bounds on canonical premises."""
from collections import defaultdict
from fractions import Fraction

from ..accounts import recipe_inputs
from .network import basis, vector


CONDITIONS = [
    "All quantities are conditional on the adopted canonical interpretation and field-scoped qualifications.",
    "No unit conversion, historical transaction identity or acceptance is asserted.",
    "Memberships are assumed to be independently supported, not justified only by the reconstructed result.",
]
PARTIAL = [
    "All listed and unlisted amounts in this additive scope are nonnegative physical counts.",
    "Partial membership remains partial; this is an inequality, never a complete-total equation.",
]


def strings(values):
    return {key: str(value) for key, value in values.items()}


def scaled(values, factor):
    return {key: value * factor for key, value in values.items()}


def subtract(left, right, factor, keep_zero):
    result = dict(left)
    for key, value in right.items():
        result[key] = result.get(key, 0) - factor * value
    return result if keep_zero else {k: v for k, v in result.items() if v}


def eliminate(equations, variables):
    rows = []
    for eq in equations:
        rows.append({"coefficients": {k: Fraction(v) for k, v in eq["coefficients"].items()},
                     "rhs": {k: Fraction(v) for k, v in eq["rhs"].items()},
                     "linear_combination": {eq["id"]: Fraction(1)}})
    rank = 0
    free = []
    for key in variables:
        pivot = next((i for i in range(rank, len(rows)) if rows[i]["coefficients"].get(key)), None)
        if pivot is None:
            free.append(key)
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        scale = 1 / rows[rank]["coefficients"][key]
        rows[rank] = {k: scaled(v, scale) for k, v in rows[rank].items()}
        for i, row in enumerate(rows):
            factor = row["coefficients"].get(key)
            if i == rank or not factor:
                continue
            rows[i] = {k: subtract(v, rows[rank][k], factor, k == "rhs") for k, v in row.items()}
        rank += 1
    result = [{k: strings(v) for k, v in row.items()} for row in rows]
    inconsistent = [row for row in result if not row["coefficients"] and any(Fraction(v) for v in row["rhs"].values())]
    return {"rank": rank, "free_variables": free, "rows": result, "inconsistent_rows": inconsistent}


def equation(key, ids, signs, values, ref):
    rhs = defaultdict(Fraction)
    coefficients, known = {}, {}
    for local, sign in zip(ids, signs):
        quantity = values[local]
        if quantity is None:
            coefficients[local] = str(sign)
            continue
        known[local] = vector(basis(quantity), quantity["components"])
        for unit, number in quantity["components"].items():
            rhs[unit] -= sign * Fraction(number)
    return {"id": key, "coefficients": coefficients, "rhs": strings(rhs),
            "known_inputs": known, "assertion": ref(key)}


def groups(equations):
    """Merge each newly encountered equation with its still-live components."""
    components = []
    for eq in equations:
        variables = set(eq["coefficients"])
        group = [eq]
        remaining = []
        for prior, equations in components:
            if prior & variables:
                variables.update(prior)
                group.extend(equations)
            else:
                remaining.append((prior, equations))
        components = [*remaining, (variables, group)]
    for variables, group in components:
        yield sorted(variables), group


class Linear:
    def __init__(self, network):
        self.network = network
        self.values = {k: m["adopted"] for k, m in network.measurements.items()}
        self.measurements = network.measurements
        self.equations, self.rejected, self.components, self.bounds, self.inferences = [], [], [], [], []

    def ref(self, local):
        ref = self.network.refs[local]
        return {k: ref[k] for k in ("version_hash", "json_pointer", "local_id")}

    def context(self, ids):
        ids = sorted(set(ids))
        scope = set(ids)
        for key in ids:
            if key in self.network.entry_of:
                scope.update(self.network.scopes[self.network.entry_of[key]])
        return {"premises": [self.ref(k) for k in ids],
                "qualifications": self.network.qualifications(scope)}

    def reject(self, key, reason, partial=False):
        result = {"assertion": self.ref(key), "reason": reason}
        if partial:
            result["constraint_type"] = "partial_nonnegative_bound"
        self.rejected.append(result)

    def partial(self, key, ids):
        target, *members = ids
        known = [k for k in ids if self.values[k] is not None]
        if all(k in known for k in members):
            return
        if any(self.measurements[k]["function"] != "amount" or
               self.network.entries[self.network.entry_of[k]]["kind"] not in {"detail", "group", "total", "subtotal"}
               for k in ids):
            self.reject(key, "unestablished_nonnegative_count_domain", True)
            return
        if target not in known or any("components" not in self.values[k] for k in known):
            self.reject(key, "quantity_unresolved_or_rate", True)
            return
        if any(self.values[k]["dimension"] is None for k in known):
            self.reject(key, "unknown_dimension", True)
            return
        if any(self.values[k]["dimension"] != "count" or set(self.values[k]["components"]) != {"count"} for k in known):
            self.reject(key, "partial_bounds_require_same_nonnegative_count_basis", True)
            return
        counts = {k: Fraction(self.values[k]["components"].get("count", "0")) for k in known}
        if any(v < 0 for v in counts.values()):
            self.reject(key, "unestablished_nonnegative_count_domain", True)
            return
        total = counts.pop(target)
        upper = total - sum(counts.values())
        if upper < 0:
            self.reject(key, "partial_known_counts_exceed_total_under_nonnegative_domain", True)
            return
        certificate = {"membership": self.ref(key), "total_count": str(total),
                       "known_listed_counts": strings(counts), "remaining_upper_bound": str(upper)}
        for local in members:
            if local in known:
                continue
            result = {"output": self.ref(local), "lower": "0", "upper": str(upper), "unit": "count",
                      "rule": "partial_membership_nonnegative_count_bound", **self.context([key, *ids]),
                      "unlisted_members_may_remain": True, "conditions": list(PARTIAL),
                      "inequality_certificate": certificate}
            self.bounds.append(result)
            if upper == 0:
                self.inferences.append(dict(result, value=vector(("count", None, None), {"count": 0}),
                                            assertion_layer="derived_conditional",
                                            already_in_one_unknown_closure=local in self.network.inferred))

    def eligible(self, key, ids):
        if any(self.measurements[k]["function"] in {None, "rate"} for k in ids):
            self.reject(key, "unresolved_or_nonquantity_function")
            return False
        known = [self.values[k] for k in ids if self.values[k] is not None]
        if any("components" not in v for v in known):
            self.reject(key, "quantity_unresolved_or_rate")
            return False
        if any(v["dimension"] is None for v in known):
            self.reject(key, "unknown_dimension")
            return False
        if len({basis(v) for v in known}) > 1:
            self.reject(key, "incompatible_dimension_or_standard")
            return False
        return True

    def prepare(self):
        for key, membership in self.network.memberships.items():
            if membership["state"] == "unresolved":
                continue
            ids = [membership["target_measurement_ref"], *membership["member_measurement_ids"]]
            if all(self.values[k] is not None for k in ids):
                continue
            if membership["state"] == "partial":
                self.partial(key, ids)
            elif self.eligible(key, ids):
                self.equations.append(equation(key, ids, [1] + [-1] * (len(ids) - 1), self.values, self.ref))
        for output, measurement in self.measurements.items():
            recipe = measurement.get("derivation")
            if not recipe or recipe["operation"] not in {"sum_members", "add", "subtract", "copy"}:
                continue
            if recipe["operation"] == "sum_members" and self.network.memberships[recipe["membership_id"]]["state"] != "complete":
                continue
            inputs = recipe_inputs(recipe, self.network.memberships)
            ids = [output, *inputs]
            if not inputs or all(self.values[k] is not None for k in ids):
                continue
            key = recipe["id"]
            if self.eligible(key, ids):
                signs = [1, -1] + [1 if recipe["operation"] == "subtract" else -1] * (len(inputs) - 1)
                self.equations.append(equation(key, ids, signs, self.values, self.ref))
        self.rejected.sort(key=lambda e: "constraint_type" not in e)
        self.equations.sort(key=lambda e: (int(e["assertion"]["json_pointer"].split("/")[2]),
                                          "measurements" in e["assertion"]["json_pointer"]))

    def component(self, variables, equations):
        ids = set(variables)
        for eq in equations:
            ids.update([eq["id"], *eq["known_inputs"]])
        pending = list(ids)
        for local in pending:
            if local not in self.measurements:
                continue
            measurement = self.measurements[local]
            recipe = measurement.get("derivation")
            amount = measurement.get("adopted") or {}
            if amount.get("population_ref"):
                ids.add(amount["population_ref"])
            if recipe:
                for key in [recipe["id"], *recipe_inputs(recipe, self.network.memberships)]:
                    if key not in ids:
                        ids.add(key)
                        pending.append(key)
        context = self.context(ids)
        context["conditions"] = list(CONDITIONS)
        result = {"variables": [self.ref(k) for k in variables], **context, "equations": equations}
        axes = {basis(value) for eq in equations for value in eq["known_inputs"].values()}
        if len(axes) != 1:
            return dict(result, status="unresolved_basis", reason="incompatible_or_unestablished_dimension_standard")
        axis = axes.pop()
        result["basis"] = vector(axis, {})
        del result["basis"]["components"]
        reduced = eliminate(equations, variables)
        result["elimination"] = reduced
        if reduced["inconsistent_rows"]:
            return dict(result, status="inconsistent_formal_equations")
        status = "underdetermined" if reduced["free_variables"] else "uniquely_solved"
        conflicts = []
        for row in reduced["rows"]:
            coefficients = row["coefficients"]
            if len(coefficients) != 1:
                if axis[0] == "count":
                    self.count_bound(row, context)
                continue
            local = next(iter(coefficients))
            value = vector(axis, row["rhs"])
            signed = any(Fraction(v) < 0 for v in row["rhs"].values())
            entry = self.network.entries[self.network.entry_of[local]]
            if signed and entry["kind"] not in {"balance", "calculation"}:
                conflicts.append({"output": self.ref(local), "formal_solution": row["rhs"],
                                  "reason": "negative_component_in_missing_physical_amount"})
                continue
            interpretation = "signed_formal_balance_vector" if signed else "conditional_component_quantity"
            self.inferences.append({"output": self.ref(local), "value": value,
                                    "rule": "exact_rational_linear_combination",
                                    "quantity_interpretation": interpretation,
                                    "linear_combination": row["linear_combination"], **context,
                                    "already_in_one_unknown_closure": local in self.network.inferred,
                                    "assertion_layer": "derived_conditional"})
            if axis[0] == "count" and not any(Fraction(v) for v in row["rhs"].values()):
                result.setdefault("forced_zero_certificates", {})[local] = {
                    "linear_combination": row["linear_combination"], "substituted_zero_outputs": [],
                    "requires_nonnegative_domain": False}
                status = "uniquely_solved_with_nonnegative_domain"
        if conflicts:
            self.inferences = [v for v in self.inferences if v["output"]["local_id"] not in variables]
            return dict(result, status="domain_conflict_or_conversion_required", domain_conflicts=conflicts)
        return dict(result, status=status)

    def count_bound(self, row, context):
        coefficients = row["coefficients"]
        if not coefficients or any(Fraction(n) <= 0 for n in coefficients.values()):
            return
        total = Fraction(row["rhs"].get("count", "0"))
        if total < 0 or any(self.measurements[k]["function"] != "amount" for k in coefficients):
            return
        for local, coefficient in sorted(coefficients.items()):
            self.bounds.append({"output": self.ref(local), "lower": "0", "upper": str(total / Fraction(coefficient)),
                                "unit": "count", "rule": "nonnegative_count_domain_and_positive_linear_equation",
                                "linear_combination": row["linear_combination"], **context,
                                "conditions": [*CONDITIONS, "These amount measurements represent nonnegative physical counts."]})

    def build(self):
        self.prepare()
        for variables, equations in groups(self.equations):
            self.components.append(self.component(variables, equations))
        if not self.components and not self.rejected and not self.bounds:
            return None
        return {"format": "canonical-linear-account-closure-v1", "binding": self.network.binding,
                "components": self.components, "rejected_equations": self.rejected,
                "bounds": self.bounds, "inferences": self.inferences}
