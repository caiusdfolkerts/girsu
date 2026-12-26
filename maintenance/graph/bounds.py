"""Sign-aware propagation of nonnegative count constraints with explicit proof DAGs."""
from fractions import Fraction


CONDITIONS = [
    "Only domain-certified amount measurements in detail, group, total or subtotal entries are assumed nonnegative counts.",
    "Bounds on calculated recap or balance variables are conditional algebraic constraints, not newly recovered physical quantities.",
    "No integrality, unit conversion, identity merge or interpretation acceptance is asserted.",
]


def closure(premises, equations):
    bounds, proofs, conflicts = {}, [], []

    def add(variable, side, value, certificate):
        previous = bounds.get((variable, side))
        if previous is not None:
            current = Fraction(previous["value"])
            if (value <= current if side == "lower" else value >= current):
                return
        identifier = "bound" + str(len(proofs) + 1)
        fields = {"variable": variable, "side": side, "value": str(value)}
        proofs.append(dict(fields, id=identifier, certificate=certificate))
        bounds[variable, side] = dict(fields, proof_id=identifier)
        other = bounds.get((variable, "upper" if side == "lower" else "lower"))
        if other is not None and (value > Fraction(other["value"]) if side == "lower" else value < Fraction(other["value"])):
            conflicts.append({"variable": variable, "proof_ids": [identifier, other["proof_id"]]})

    for premise in premises:
        add(premise["variable"], "lower", Fraction(0), {"rule": premise["rule"]})
    rounds = 0
    while not conflicts and rounds < 100:
        rounds += 1
        previous = len(proofs)
        for i, equation in enumerate(equations):
            coefficients = equation["coefficients"]
            for variable, coefficient in sorted(coefficients.items()):
                constant = Fraction(equation["rhs"]) / Fraction(coefficient)
                for side in ("lower", "upper"):
                    terms, value = [], constant
                    for key, raw in sorted(coefficients.items()):
                        if key == variable:
                            continue
                        factor = -Fraction(raw) / Fraction(coefficient)
                        required = side if factor > 0 else ("upper" if side == "lower" else "lower")
                        source = bounds.get((key, required))
                        if source is None:
                            break
                        terms.append({"variable": key, "factor": str(factor), "side": required,
                                      "proof_id": source["proof_id"]})
                        value += factor * Fraction(source["value"])
                    else:
                        add(variable, side, value, {"rule": "sign_aware_equality_bound",
                                                   "equation_index": i, "constant": str(constant),
                                                   "terms": terms})
        if len(proofs) == previous:
            break
    status = "inconsistent" if conflicts else "fixed_point" if len(proofs) == previous else "round_limit"
    return {"status": status, "rounds": rounds, "proofs": proofs, "conflicts": conflicts,
            "bounds": [bounds[key] for key in sorted(bounds)]}


def count_bounds(network, linear):
    for i, component in enumerate(linear["components"]):
        if component.get("basis", {}).get("dimension") != "count" or component["status"] != "underdetermined":
            continue
        variables = {var["local_id"]: var for var in component["variables"]}
        domains = []
        prior = {}
        for local, ref in variables.items():
            entry = network.entries[network.entry_of[local]]
            function = network.measurements[local]["function"]
            if function == "amount" and entry["kind"] in {"detail", "group", "total", "subtotal"}:
                domains.append({"variable": local, "pointer": ref["json_pointer"], "function": function,
                                "entry_kind": entry["kind"], "entry_id": entry["id"],
                                "rule": "nonnegative_physical_count_premise"})
                prior[local, "lower"] = "0"
        for inference in linear["inferences"]:
            local = inference["output"]["local_id"]
            if local in variables:
                value = inference["value"]["components"].get("count")
                if value is not None:
                    prior[local, "lower"] = prior[local, "upper"] = value
        for bound in linear["bounds"]:
            local = bound["output"]["local_id"]
            if local in variables:
                for side in ("lower", "upper"):
                    prior[local, side] = bound[side]
        equations = [{"coefficients": eq["coefficients"], "rhs": eq["rhs"].get("count", "0"),
                      "linear_combination": eq["linear_combination"]}
                     for eq in component["elimination"]["rows"]]
        result = closure(domains, equations)
        if result["status"] != "fixed_point":
            continue
        novel = []
        for bound in result["bounds"]:
            local, side = bound["variable"], bound["side"]
            previous = prior.get((local, side))
            if previous is not None:
                current, old = Fraction(bound["value"]), Fraction(previous)
                if (current <= old if side == "lower" else current >= old):
                    continue
            entry = network.entries[network.entry_of[local]]
            novel.append(dict(bound, output=variables[local], output_entry_kind=entry["kind"],
                              output_function=network.measurements[local]["function"],
                              previous_bound=previous, assertion_layer="derived_conditional"))
        if novel:
            yield {"binding": linear["binding"], "component_index": i, "basis": component["basis"],
                   "original_equations": component["equations"], "normalized_equalities": equations,
                   "premises": component["premises"], "qualifications": component["qualifications"],
                   "conditions": [*component["conditions"], *CONDITIONS], "domain_premises": domains,
                   "closure": result, "novel_bounds": novel}
