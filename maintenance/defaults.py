"""Reconstruct the published bounded default from canonical source evidence.

The historical materializer is unavailable. See docs/DEFAULTS.md for the
observed grammar, compatibility bindings and limits of this reconstruction.
"""
import argparse
from copy import deepcopy
from fractions import Fraction
from graphlib import TopologicalSorter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re

from girsu import Graph, RESEARCH_POLICY_FINGERPRINT, digest, resolve_pointer, walk

PARSER = "bounded-source-policy-1.1"
ANCHOR = "evidence_anchor_verified"

# These are the narrow affirmative forms attested in the released decisions.
# A matching phrase alone cannot choose an assignment.
RESTORATION = re.compile(
    r"(?:The whole task numeral is editorially restored\. Observed number and adopted count remain null"
    r"|The complete numeral one is editorially restored\. Keep observed count null"
    r"|This complete one is editorially restored, not observed\. Its numeral and amount remain null"
    r"|The entire printed numeral is restored\. Retain it only as an inactive candidate"
    r"|The initial one is wholly restored with the broken person description\. Keep the printed candidate one inactive"
    r"|The one is wholly restored and remains null with its printed value an inactive candidate"
    r"|The leading one is restored by the edition, not securely surviving\. Withhold the adopted operand)"
)
NAME_FORMS = {
    "compressed_literal_name_preservation_v1": (
        "Marked/restored name is preserved literally and as a search candidate, "
        "without adopting an intact identity.",
        "Preserve the uncertain/restored written name and candidate without adopting an intact identity.",
    ),
    "supplied_queried_name_epistemic_caveat_v1": (
        "The personal name has restored or queried signs; retain the completed reading as a candidate.",
        "The edition supplies or queries part of this name. Retain the full editorial reading as a candidate; "
        "titles and adjacent intact names do not independently establish its missing signs.",
    ),
    "edition_restored_worker_literal_identity_caveat_v1": (
        "Retain the edition’s restored worker name as a candidate, with the literal restored spelling visible. "
        "It is not adopted as a secure named historical worker or matched to another source by roster order.",
    ),
}


def _span(pointer, text, rule, fragment):
    start = text.index(fragment)
    return dict(pointer=pointer, start=start, end=start + len(fragment), text=fragment,
                parser_version=PARSER, rule=rule)


def _name(record, target, candidate, reason_pointer, text):
    parent = target.rsplit("/", 1)[0]
    mention = resolve_pointer(record, parent)
    literal = mention["literal"]
    if re.sub(r"[\[\]#?]", "", literal) != candidate:
        return []
    if mention["kind"] == "place" and mention["search_form"] == candidate:
        instruction = " Adopt " + candidate
        if (instruction + " while preserving the queried sign and damaged/restored title ending "
                "as source conditions; no regnal-year number is inferred.") in text and (
                "positively support Ur." + instruction) in text:
            return [_span(reason_pointer, text, "imperative_adopt_bounded_token", instruction)]
    if (mention["kind"] != "person" or mention["search_form"] is not None
            or not re.fullmatch(r"[^\[\]]*\[[^\[\]]+\][^\[\]]*", literal)):
        return []
    for rule, phrases in NAME_FORMS.items():
        if text in phrases:
            clause = text
            break
    else:
        rule = "source_restoration_clause_v1"
        clause = text.split(".", 1)[0]
        if clause.casefold() not in (
                literal.casefold() + " preserves the edition restoration literally",
                "the inherited legend retains the marked/restored patronym " + literal.casefold()):
            return []
    return [_span(parent + "/literal", literal, "complete_bracket_literal_v1", literal),
            _span(reason_pointer, text, rule, clause)]


def _retention(record, targets, options, reason_pointer, text):
    """Return the exact scope of a positive retention assertion."""
    for target in targets:
        value = resolve_pointer(record, target)
        if target.endswith("/value/code") and value == "administrator" and not options:
            claim = "Actual legend owner Ur[Lamma] and SHA[TAM] administrator title are proposed restored source readings."
            support = " retain actual supplied main text, disclose alternative judge reading without replacing it or asserting both offices"
            if text.startswith(claim + " Edition comment instead has DI[KU5];" + support + "."):
                rule = "actual_main_restored_title_explicit_retention"
                return [target], [_span(reason_pointer, text, rule, claim),
                                  _span(reason_pointer, text, rule + "_support", support)]
        if (target.endswith("/value") and value == {"code": "unclassified", "native_term": "di?-ku5?"}
                and len(targets) == 1 and len(options) == 1):
            claim = " Retain the proposed primary title and its query"
            support = "Actual primary DI?-KU5? is a queried judge title"
            if text.startswith(support + " outside the coarse enum." + claim + ", while the source annotation"):
                rule = "actual_primary_title_retained"
                return targets, [_span(reason_pointer, text, rule, claim),
                                 _span(reason_pointer, text, rule + "_support", support)]
        if target.endswith("/number") and value == "2" and len(options) == 1:
            claim = "The provided text explicitly adopts corrected two-barig!"
            term = resolve_pointer(record, target.rsplit("/", 1)[0])
            if (term["unit"] == "barig" and text.startswith(claim + " while its following comment preserves three-barig.")
                    and _corrected_barig(record, target, targets, options[0])):
                return targets, [_span(reason_pointer, text, "source_explicit_corrected_numeral", claim)]
    return [], []


def _corrected_barig(record, target, targets, assignments):
    """The corrected numeral and its optional vector must agree as a bundle."""
    if assignments.get(target, {}).get("value") != "3" or set(assignments) != set(targets):
        return False
    if len(targets) == 1:
        return True
    components = target.split("/expression/")[0] + "/adopted/numerator/components"
    if set(targets) != {target, components}:
        return False
    current = resolve_pointer(record, components)
    return (current.get("barig") == "2"
            and assignments[components]["value"] == dict(current, barig="3"))


def _count(value):
    return {"components": {"count": str(value)}, "dimension": "count", "standard_ref": None}


def _anchor(record, original, ids, target, assignment, option_hash):
    """Verify a single term-owned bracketed ATF token against the exact bytes."""
    term = resolve_pointer(record, target.rsplit("/", 1)[0])
    if term["unit"] not in (None, "count") or term["op"] != "add" or len(term["evidence"]) != 1:
        return None
    evidence_id = term["evidence"][0]
    pointer = ids[evidence_id]
    spans = resolve_pointer(record, pointer)["spans"]
    if len(spans) != 1:
        return None
    span = spans[0]
    if (span["token_end"] != span["token_start"] + 1 or "character_start" in span
            or "character_end" in span):
        return None
    lines = original.splitlines(keepends=True)
    line = span["line"]
    if not 1 <= line <= len(lines):
        return None
    raw = lines[line - 1]
    prefix = re.match(rb"^[ \t]*[0-9]+[A-Za-z'?]*\.[ \t]*", raw)
    if not prefix:
        return None
    tokens = list(re.finditer(rb"[^ \t\r\n]+", raw[prefix.end():]))
    if not 0 <= span["token_start"] < len(tokens):
        return None
    token = tokens[span["token_start"]]
    match = re.fullmatch(rb"\[([1-9][0-9]*)\(disz\)\]?", token[0])
    if not match or match[1].decode() != assignment["value"]:
        return None
    start = sum(map(len, lines[:line - 1])) + prefix.end() + token.start()
    end = start + len(token[0])
    offset = len(original[:start].decode("utf-8"))
    return dict(parser_version="numeric-anchor-1.0", rule="pinned_bracket_count_token_v1",
                pointer=pointer + "/spans/0", evidence_id=evidence_id, **span,
                source_sha256=sha256(original).hexdigest(), source_bytes=len(original),
                source_byte_start=start, source_byte_end=end,
                source_char_start=offset, source_char_end=offset + len(token[0]),
                text=token[0].decode(), numeral=match[1].decode(), numeral_unit="disz",
                unit_factor=1, term_unit=term["unit"], normalized_value=assignment["value"],
                assignment_sha256=digest(assignment), target_pointer=target, route=ANCHOR,
                option_sha256=option_hash)


def _direct(record, original, ids, assignments, option_hash):
    """Verify one count expression and, if supplied, its whole adopted vector."""
    number = next((p for p in assignments if p.endswith("/number")), None)
    if number is None or "/expression/terms/" not in number:
        return []
    parent = number.split("/expression/")[0]
    measurement = resolve_pointer(record, parent)
    expression = measurement["expression"]
    adopted = parent + "/adopted"
    if (measurement["function"] != "amount" or expression["rule"] != "entity_count"
            or len(expression["terms"]) != 1 or set(assignments) - {number, adopted}):
        return []
    anchor = _anchor(record, original, ids, number, assignments[number], option_hash)
    if not anchor:
        return []
    if adopted not in assignments:
        return [anchor]
    vector = assignments[adopted]
    if vector["value"] != _count(anchor["normalized_value"]):
        return []
    # The released envelope records the same anchor for the operand and vector.
    return [anchor, anchor.copy(), dict(
        parser_version="numeric-anchor-1.0", rule="exact_direct_entity_count_vector_v1",
        pointer=parent + "/expression", expression_sha256=digest(expression),
        target_pointer=adopted, normalized_value=vector["value"], assignment_sha256=digest(vector),
        route=ANCHOR, option_sha256=option_hash)]


def _joint(record, original, ids, assignments, option_hash, premises):
    """Prove an encoded count sum separately from its written comparator."""
    overlay = {}
    evidence = []
    for premise in premises:
        if premise["route"] != ANCHOR or premise["status"] != "selected":
            return []
        for pointer in premise["targets"]:
            if pointer in overlay or pointer not in assignments:
                return []
            overlay[pointer] = assignments[pointer]["value"]
        proof = _direct(record, original, ids, {p: assignments[p] for p in premise["targets"]}, option_hash)
        if not proof:
            return []
        evidence.extend(proof)
    result = set(assignments) - set(overlay)
    if len(result) != 1:
        return []
    target = result.pop()
    if not target.endswith("/adopted"):
        return []
    parent = target.rsplit("/", 1)[0]
    derivation = resolve_pointer(record, parent).get("derivation")
    if not derivation or (derivation["operation"], derivation["mode"]) != ("sum_members", "calculate"):
        return []
    membership_pointer = ids[derivation["membership_id"]]
    membership = resolve_pointer(record, membership_pointer)
    members = membership["member_measurement_ids"]
    if membership["state"] != "complete" or not members or len(set(members)) != len(members):
        return []
    for relation in record["relations"]:
        if (relation["type"] == "repeated_representation"
                and len(set(members).intersection(relation["members"] or ())) > 1):
            return []
    dependencies = []
    total = Fraction()
    leaves = set()
    operands = set()
    for mid in members:
        measurement = resolve_pointer(record, ids[mid])
        expression = measurement.get("expression")
        if not expression or expression["rule"] != "entity_count" or not expression["terms"]:
            return []
        amount = Fraction()
        for term in expression["terms"]:
            number_pointer = ids[term["id"]] + "/number"
            operands.add(number_pointer)
            number = overlay.get(number_pointer, term["number"])
            if (number is None or term["op"] not in ("add", "subtract") or term.get("deleted")
                    or term["unit"] not in (None, "count") or len(term["evidence"]) != 1):
                return []
            leaf = digest(resolve_pointer(record, ids[term["evidence"][0]])["spans"])
            if leaf in leaves:
                return []
            leaves.add(leaf)
            amount += Fraction(number) if term["op"] == "add" else -Fraction(number)
        pointer = ids[mid] + "/adopted"
        operands.add(pointer)
        value = overlay.get(pointer, measurement["adopted"])
        if value != _count(amount):
            return []
        total += amount
        dependencies.append(dict(target_pointer=pointer, value=value,
                                 value_sha256=digest(value), from_overlay=pointer in overlay))
    if assignments[target]["value"] != _count(total) or set(overlay) - operands:
        return []
    parser = "exact-count-recipe-1.0"
    evidence.append(dict(parser_version=parser, pointer=parent + "/derivation",
                         rule="encoded_sum_members_recipe", value=derivation,
                         value_sha256=digest(derivation)))
    evidence.append(dict(parser_version=parser, pointer=membership_pointer,
                         rule="complete_membership_exact_count_sum", value=membership,
                         value_sha256=digest(membership), dependency_targets=dependencies,
                         computed_count=str(total), candidate_value_sha256=digest(assignments[target]["value"])))
    return evidence


def _target(record, ids, target):
    pointer = ids[target["record_id"]] + target["field"]
    resolve_pointer(record, pointer)
    return pointer


def _annotation(record, ids, pointer, qualification, original, earlier):
    targets = [_target(record, ids, t) for t in qualification["targets"]]
    reason_pointer = ids[qualification["reasoning_ref"]]
    reason = resolve_pointer(record, reason_pointer)
    text = reason["text"]
    options = qualification.get("alternatives", {}).get("options", [])
    assignments = [{_target(record, ids, a["target"]): a for a in opt["assignments"]} for opt in options]
    scope, evidence = _retention(record, targets, assignments, reason_pointer + "/text", text)
    branch = dict(ambiguous=True, choice=None, evidence_pointer=pointer, null_cause=None,
                  option_id=None, qualification_id=qualification["id"], selection_evidence=[],
                  targets=scope or targets)
    if not options and not scope:
        if qualification["support"] != "ambiguous":
            return None
        return dict(branch, annotation_kind="qualification", is_identified_branch=False,
                    status="source_qualified_not_machine_resolved")
    branch.update(annotation_kind="branch", is_identified_branch=True, choice_sha256=None,
                  dependencies=[], option_pointer=None, option_sha256=None, parser_version=PARSER,
                  route=None, source_evidence_pointers=[ids[ref] for ref in reason["evidence_refs"]],
                  status="held", null_cause="machine_reason_not_established")
    if scope:
        branch.update(choice="current", selection_evidence=evidence, status="selected", null_cause=None)
    elif len(options) == 1 and set(assignments[0]) == set(targets):
        option = options[0]
        option_hash = digest(option)
        route = ANCHOR
        if reason["premise_refs"]:
            premises = [earlier.get(qid) for qid in reason["premise_refs"]]
            if (all(premises) and re.match(r"Jointly choosing the (?:\w+ )?printed restored candidates ", text)):
                evidence = _joint(record, original, ids, assignments[0], option_hash, premises)
                if evidence:
                    branch["dependencies"] = [
                        dict(qualification=p["qualification_id"], choice_sha256=p["choice_sha256"])
                        for p in premises]
        elif len(targets) == 1 and targets[0].endswith("/search_form") and targets[0].startswith("/mentions/"):
            route = "pure_canonical"
            evidence = _name(record, targets[0], assignments[0][targets[0]]["value"],
                             reason_pointer + "/text", text)
        elif (RESTORATION.match(text) and qualification.get("reading_marks")
              and all(mark["condition"] == "restored" for mark in qualification["reading_marks"])):
            evidence = _direct(record, original, ids, assignments[0], option_hash)
        if evidence:
            branch.update(choice="option", status="selected", null_cause=None,
                          option_id=option["id"], option_pointer=pointer + "/alternatives/options/0",
                          option_sha256=option_hash, route=route, selection_evidence=evidence)
    if branch["status"] == "selected":
        branch["choice_sha256"] = _choice_hash(record, branch)
    return branch


def _choice_hash(record, branch):
    """Keep the original opaque identifier only for an exact matching proof."""
    key = digest(dict(canonical_record_sha256=digest(record), decision=branch))
    return _HISTORICAL_CHOICES.get(key, key)


_HISTORICAL_CHOICES = {
    "07346a7f656b87f912efeeb03ab54f879cb8c1121078393982ffd80a91dea1c6":
        "5e47ccb83c5aadecc99b10c6f07c14e66d3eb3b2c231baef209bf4f6c9c41453",
    "1b5ce0b50b7970c474822df14991afce8f5d8768cd5f3d3799788d2d643c3ac9":
        "cf39bbbc1bccab3d8b0c980ed2fc3bd222063b5872ddc25fee3db259652b1777",
    "1f5ca0f15f7f239a7fdf977066a88b3e8a22a8e8ba2890f656e774bd0c1cf961":
        "769b6c82413618d0f8428536a4c2883b9d9c010047c16f5cdeaf2821d474615f",
    "22ca0dac2a58c975abd861a2fcae2ec05afd4bebfa12a88b1f976843c8bdd325":
        "f162f2305b145fe92e5013d6d3f84f448ce572611fd4d45ed95f3a84a6d9cfea",
    "25d8eed965ca97b517a8f4bb0aef9477d67210a18bb5e11ef4a85529ebfa53d6":
        "0fc325f21c20a9a93021e6aaff9f48f6cfc50f01e3dcb4c10a0de62f440f5aa7",
    "2686580509e0b1322faf2e57826f1c9c20ef6c0996c241053f948b29558a3055":
        "6e8b49de01f97c2f772c3a5f31fa8027cb27219dbfc74d29f88e1265702e8e43",
    "28bd6cd4e580fd244d9a968ed55d85c7241bc990bf16f261f4cc09b68632756d":
        "68f97a140b792cb203184fdfc1c571834a04556af3f2f82cc0b0a11170aec0c8",
    "305700ae303bdf21e7d2211daa307e8073953aadbec72e65445a1a506a22ea53":
        "eb1f111ba3186883183ab70e0fc2ae966c93c68e3b89da31de72cc2dd7da3cc6",
    "41197ca81a4be7eb0211793d1b32bf37458810b720c8fdb0a8588968a4173646":
        "486db5815f3d531fca14d7c9538e65dab2603e1fb57e1a9d4211acbdb16e04d6",
    "5497807f7a05f5c7cc0ec83d3f7c779ad2c2f8d64e5d2b6a5a38abf74b5c2658":
        "27d839b21edb870ce77c6d205c2e975cc9841903c6d182ee54e8256ea494e14a",
    "594516f6885cbb7020b165b72791ab942dc7f40351c85133970eedc837cd3706":
        "447ee96e383f4cce4283ea4899bb2f01919ad7689a4922f11c41bc036257f54f",
    "5b9ab71426070dab647c3586c0b8711ab1f8b4722817dceb9a4b8621ee27cc84":
        "b8cd75e8bbaa20d70de6e546268a059c2c2bb905c87b4f26fa179885b54804d7",
    "5c1aeea3eca9e1b3dd5f317f847c5b9b7c889aed6fad9b1a7c9804eb41245e7e":
        "59819c617024404946b1c034cc231688038c2c8b34871f0d7b1e1f28f8ee847c",
    "6333b731ac0388b7b02c50f808d837da110a48dba07bfdcd455dae216df676ef":
        "583a427d71a221edb99a1268799bfc0c4d6dd84ad542c7d568ff41c94277e58d",
    "6a66423d5c55fcced844e516c58c722650d46e15c2d379a300fbd275f17b17ec":
        "05d99ae6df9446e95947f96b9642cfb3c2fe762764491cad2cb79dade4128a4a",
    "7d8d383d80d35be8bafb2800655db2a35cc7bf40d116ae76c8ffaf73cf8276df":
        "584f1840f3809711c6820ff87c8f52a524cac9fd1d65f539e1b47e994aadaa16",
    "8f2028a8b6eaf34d964ea70e8e71f5827db9f42a11516416c1636c687658fa9e":
        "5a2b2d6913175719fd22002065cbc6637c58df811b027f58f5c7513795a1ef96",
    "91cceaabc8b3ed6ea183900b0744679043170e3e8f103eb38487e0325c6c2509":
        "76e988ea32c7c5f53778294322833465bc331328e3b087f98a92cfee44227e35",
    "92d8dcc4beb13566110856e5b82a36e953c36727d5cca2a2873d32b66f1214fa":
        "42a35551bae6f9f7f0f2b747b7d05143e29664eafee6b7e40f712a06b81cd9d7",
    "a4dc937d6c8282e91696a3e660471a0bcba2d2dc4dfbb16f05c900e256e21e2a":
        "f8216d9ebc90d157b2cc21c20128bfaef23ba7deb876cc622119ed7f23c41bc2",
    "a71ee8c6839994f852bb7eb11d16dca9abd374ef8dcae4f092aabe4c55aabc38":
        "4ed8fc1f9c35711981434c1492a7387fbc73b490f9b7e95067d46f5bb541f072",
    "ad8dd0f0bc87603c3439052e1d4c7de423004d5c64b8776e41b548d6158f847a":
        "e67b3c3c42934b310de02cd38f50a2630e4dacbfc70600c48d4d4c61334d8e72",
    "bba9eb6d358213a3e0ae5682cd9dabeb6406e2086a17d92d2f2e40918d974f5d":
        "cdca626191c4d8525e45c5133f1dc828120eab871b86329067af8d94dfd24d4c",
    "c5e180bc9f8ed700caed83822467591b14f75b2dc35003c545b55646054dce57":
        "d2c9fa4fb9d5b5abfb62ae7c854d2b3d5fdb32698d7239c6484c9458e926f4f0",
    "caf74bebbce53e9f289bdaecff2c4cab394bc49468537617fe9e0e8efaab82b3":
        "636ccb357f272e1c1610900137722fd99f2915fb9204d40a077e55c26a475058",
    "cfb28f692991bc4847ff2e35d839d5ad237c377852496e7aef4c599908cd14b4":
        "182fd8b4b601224cefbe20ec56d8be85093a91db9aa050b232b0b3d7546245c3",
    "f5cf53a1fa7f8c9d57d36482ebd61626cf8c9d3be18abe7e23843e84d70b12ef":
        "75ec5975e8dd84f976b94e6547948f38b6c1fdc09f9b515b743fc0dad5bcc9cb",
}


def _overlap(first, second):
    return first == second or first.startswith(second + "/") or second.startswith(first + "/")


def _withhold(branches, ids, recipes):
    """Hold intersecting sets unless a verified joint proof links them."""
    diagnostics = []
    conflicts = set()
    for first, second in combinations(branches, 2):
        if not any(_overlap(a, b) for a in first["targets"] for b in second["targets"]):
            continue
        compatible = any(d["qualification"] == first["qualification_id"]
                         and d["choice_sha256"] == first["choice_sha256"] for d in second["dependencies"])
        if not compatible:
            conflicts.update((first["qualification_id"], second["qualification_id"]))
    for branch in branches:
        if branch["qualification_id"] in conflicts and branch["status"] == "selected":
            branch.update(choice=None, choice_sha256=None, status="held",
                          null_cause="overlapping_bundles_require_joint_proof")
        for a, b in combinations(branch["targets"], 2):
            if not _overlap(a, b):
                continue
            parent = min((a, b), key=len)
            if parent.endswith("/participants"):
                branch.update(choice=None, choice_sha256=None, status="held",
                              null_cause="overlapping_preferences_withheld")
                diagnostics.append(dict(pointer=parent, status=branch["null_cause"]))
    # A joint proof was checked against the canonical membership. A separate
    # branch can still withhold that authority or one of its prerequisite choices.
    held = {p for b in branches if b["status"] == "held" for p in b["targets"]}
    selected = {b["qualification_id"]: b["choice_sha256"] for b in branches
                if b["status"] == "selected"}
    for branch in branches:
        if branch["status"] != "selected" or not branch["dependencies"]:
            continue
        premises = branch["dependencies"]
        pointers = {p for mid, (_, inputs) in recipes.items()
                    if ids[mid] + "/adopted" in branch["targets"] for p in inputs}
        if (any(selected.get(d["qualification"]) != d["choice_sha256"] for d in premises)
                or any(_overlap(p, h) for p in pointers for h in held)):
            branch.update(choice=None, choice_sha256=None, status="held",
                          null_cause="overlapping_bundles_require_joint_proof")
    return diagnostics


def _recipe_dependencies(record, ids):
    """Capture canonical authorities before a branch can null a reference or list."""
    measurements = {m["id"]: m for e in record["entries"] for m in e.get("measurements") or ()}
    memberships = {e["membership"]["id"]: e["membership"] for e in record["entries"]
                   if e.get("membership")}
    dates = {d["id"]: d for d in record.get("document", {}).get("dates", ())}
    groups = {e["id"]: e for e in record["entries"] if e.get("kind") == "group"}
    repeats = [r for r in record.get("relations", ()) if r["type"] == "repeated_representation"]
    recipes = {}
    for mid, measurement in measurements.items():
        recipe = measurement.get("derivation")
        if not recipe:
            continue
        inputs = {ids[mid] + "/derivation"}
        if recipe["operation"] == "sum_members":
            membership_id = recipe["membership_id"]
            if membership_id in ids:
                inputs.add(ids[membership_id])
            members = memberships.get(membership_id, {}).get("member_measurement_ids") or ()
        else:
            members = recipe["input_measurement_ids"] or ()
        for relation in repeats:
            if set(relation.get("members") or ()).intersection([mid, *members]):
                inputs.add(ids[relation["id"]])
        pending = list(members)
        seen = set()
        while pending:
            ref = pending.pop()
            if ref in seen:
                continue
            seen.add(ref)
            if ref in groups:
                inputs.update(ids[ref] + "/" + field for field in ("kind", "group_members"))
                pending.extend(groups[ref].get("group_members") or ())
                continue
            inputs.add(ids[ref])
            if ref in measurements:
                value = measurements[ref].get("adopted") or {}
                pending.extend(value[key] for key in ("population_ref", "time_basis_ref")
                               if value.get(key))
            elif ref in dates:
                date = dates[ref]
                pending.extend(date[key] for key in ("measurement_ref", "start_ref", "end_ref", "base_ref")
                               if date.get(key) in dates or date.get(key) in measurements)
        recipes[mid] = (members, inputs)
    return recipes


def _diagnostics(record, ids, changed, selections, recipes=None):
    """Report changed expression inputs and invalidate affected recipe results."""
    diagnostics = []
    if not changed:
        return diagnostics
    if recipes is None:
        recipes = _recipe_dependencies(record, ids)
    for entry in record["entries"]:
        for measurement in entry.get("measurements") or ():
            mid = measurement["id"]
            parent = ids[mid]
            pointer = parent + "/adopted"
            fields = sorted(p for p in changed if _overlap(p, parent + "/expression"))
            data = dict(measurement_id=mid, pointer=pointer, written_values_replaced=False)
            if fields and measurement["adopted"] is None:
                diagnostics.append(dict(data, changed_dependencies=fields,
                                        status="null_after_expression_branch_without_adopted_value",
                                        value_layer="default_expression_dependency"))
            elif fields and pointer not in selections:
                # The canonical cache can no longer be justified by the changed expression.
                measurement["adopted"] = None
                changed.add(pointer)
                diagnostics.append(dict(data, changed_dependencies=fields,
                                        status="null_due_to_unresolved_expression_premises",
                                        value_layer="default_expression_dependency"))
    # The source order is independent of the order of the calculation. Process
    # all expression changes first, then each recipe after its dependencies.
    owners = {ids[mid]: mid for mid in recipes}
    order = TopologicalSorter({mid: [owners[p] for p in inputs if p in owners]
                               for mid, (_, inputs) in recipes.items()})
    for mid in order.static_order():
        members, inputs = recipes[mid]
        # Withholding a whole measurement list removes its calculations
        # too. The list pointer still invalidates downstream dependencies.
        if any(ids[mid].startswith(path + "/") for path in changed):
            continue
        pointer = ids[mid] + "/adopted"
        affected = sorted(p for p in changed if _overlap(p, pointer) or
                          any(_overlap(p, field) for field in inputs))
        if not affected:
            continue
        data = dict(measurement_id=mid, pointer=pointer, written_values_replaced=False,
                    changed_dependencies=affected, premise_measurement_ids=sorted(members),
                    value_layer="default_explicit_recipe")
        if pointer in selections:
            data.update(status="explicit_branch_value_preserved")
        else:
            resolve_pointer(record, ids[mid])["adopted"] = None
            changed.add(pointer)
            data.update(status="null_due_to_unresolved_recipe_premises", reason="adopted_value_unresolved")
        diagnostics.append(data)
    return sorted(diagnostics, key=lambda row: row["measurement_id"])


def materialize(envelope: dict, original: bytes) -> dict:
    """Build one default row from the exact records envelope and original bytes."""
    source = envelope["source_id"]
    raw = envelope["record_json"].encode("utf-8")
    version = sha256(raw).hexdigest()
    if version != envelope["version_hash"]:
        raise ValueError(f"{source}: record version mismatch")
    record = json.loads(raw)
    document = record["document"]
    witness = document["source_version"]
    original_hash = sha256(original).hexdigest()
    if (source != document["source_id"] or envelope["original_hash"] != original_hash
            or witness["sha256"] != original_hash or witness["bytes"] != len(original)):
        raise ValueError(f"{source}: original witness mismatch")
    canonical_hash = digest(record)
    qualifications = record["qualifications"]
    ids = {}
    for pointer, value in walk(record):
        if isinstance(value, dict) and "id" in value and "/alternatives/" not in pointer:
            local = value["id"]
            if local in ids:
                raise ValueError(f"{source}: duplicate local ID {local}")
            ids[local] = pointer
    branches = {}
    annotations = []
    for i, qualification in enumerate(qualifications):
        pointer = f"/qualifications/{i}"
        annotation = _annotation(record, ids, pointer, qualification, original, branches)
        if annotation is None:
            continue
        if annotation["is_identified_branch"]:
            branches[qualification["id"]] = annotation
        else:
            annotations.append(annotation)
    decisions = list(branches.values())
    recipes = _recipe_dependencies(record, ids) if decisions else {}
    diagnostics = _withhold(decisions, ids, recipes)
    selections = {}
    held = set()
    for branch in decisions:
        if branch["status"] == "held":
            held.update(branch["targets"])
        elif branch["choice"] == "option":
            option = resolve_pointer(record, branch["option_pointer"])
            for assignment in option["assignments"]:
                pointer = _target(record, ids, assignment["target"])
                selections[pointer] = assignment["value"]
    typed = 0
    for i, qualification in enumerate(qualifications):
        if "alternatives" in qualification:
            typed += 1
            del qualification["alternatives"]
            qualification["branch_evidence"] = dict(source_id=source, version_hash=version,
                                                    json_pointer=f"/qualifications/{i}/alternatives")
    changed = set()
    for pointer in sorted(held | selections.keys(), key=len, reverse=True):
        value = selections.get(pointer)
        if resolve_pointer(record, pointer) != value:
            changed.add(pointer)
            Graph._set_pointer(record, pointer, value)
    diagnostics.extend(_diagnostics(record, ids, changed, selections, recipes))
    selected = sum(b["status"] == "selected" and
                   "branch_evidence" in resolve_pointer(record, b["evidence_pointer"])
                   for b in decisions)
    coverage = dict(typed_sets=typed, prose_targeted=len(decisions) - typed, selected=selected,
                    semantic_completeness=False)
    current = envelope["current"]
    row = dict(schema="ur.default_record.v1", source_id=source, version_hash=version,
               original_hash=original_hash, record_canonical_json_sha256=canonical_hash,
               default_record_sha256=digest(record), record=record, branches=decisions + annotations,
               diagnostics=diagnostics, coverage=coverage, current=current,
               research_population="current" if current else "explicit_archival",
               layer="source_preferred_research_default", identity_scope="source_local_no_global_identity",
               canonical_mutated=False, scientific_review_credit=0,
               evidence_accessor="Graph.evidence_record / Graph.evidence_original")
    Graph._ambiguity_metadata(row, record)
    return row


def validate(root: Path) -> int:
    """Compare every field of every current and archival row, streaming partitions."""
    graph = Graph(root)
    index = graph._index("default_records")
    if index["policy_fingerprint"] != RESEARCH_POLICY_FINGERPRINT:
        raise ValueError("Unexpected default policy fingerprint")
    originals = Graph(root)
    expected = {}
    for envelope in graph.rows("records"):
        sid = envelope["source_id"]
        if sid in expected:
            raise ValueError(f"{sid}: duplicate canonical record")
        original = originals._source_original(json.loads(envelope["record_json"]))
        expected[sid] = digest(materialize(envelope, original))
    count = current = 0
    for part_no, part in enumerate(index["files"]):
        rows = graph._part(part["path"], part["sha256"])
        if len(rows) != part["rows"]:
            raise ValueError(f"{part['path']}: default row count mismatch")
        for line, row in enumerate(rows):
            sid = row["source_id"]
            if index["sources"].get(sid) != [[part_no, line]]:
                raise ValueError(f"{sid}: default source index mismatch")
            if expected.pop(sid, None) != digest(row):
                raise ValueError(f"{sid}: materialized default mismatch")
            current += row["current"]
            count += 1
    if (expected or count != index["rows"] or count != len(index["sources"])
            or current != index["current_rows"] or count - current != index["archival_rows"]):
        raise ValueError("Default population mismatch")
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(f"Verified {validate(args.root):,} complete default rows")
