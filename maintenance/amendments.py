"""Reproduce the source-specific encoding decisions made on the reconciled records."""

from copy import deepcopy
from functools import cache
from pathlib import Path

from . import (
    absence, account_captions, account_frames, account_parties, account_receipt, account_repeats,
    action_nulls, agency_links, allotment_captions, allowance_receipts, amount_restrictions, annotations,
    archival_tags, assessed_counterparts, assigned_charges, attachments, attribution, bala_pairs,
    balance_links, basket_receipts, bearers, boat_replay, body_markers, branch_nulls, bringing_roles,
    bundle_rates, calendar_adoptions, calendar_boundaries, calendar_deletions, calendar_keys,
    calendar_occurrences, calendar_scope, calendar_words, calf_facets, cancelled_allowances,
    caption_assessments, caption_candidates, caption_contacts, caption_mentions, caption_only,
    caption_places, caption_support, caption_values, captions, carried_materials, carried_standards,
    case_endings, child_captions, citations, class_rates, classifications, clauses, closing_dates,
    closing_roles, coefficient_words, collective_places, column_parties, commodity_occurrences, common_acts,
    companion_repeats, competing_keys, component_support, composite_keys, conditional_dates,
    conditional_endpoints, conditional_parties, conditional_scope, contextual_units, continuations,
    contract_dates, copper_weights, corrected_subtractions, correspondence, counterpart_offices,
    counterpart_use, crew_roles, custody_bearers, dated_issue, day_extents, day_roles, descriptor_fields,
    designations, direction_signs, docket_parties, document_contexts, document_genres, document_index,
    documentary, durations, duty_parties, editorial_words, elided_gur, epithets, equid_classes,
    family_panels, farmer_sources, feed_replay, feeding_exposures, feeding_panels, field_classes,
    field_counterparts, field_losses, field_parties, field_rate_notes, fig_lengths, flock_captions,
    flock_pairs, fodder_panels, food_qualities, fragment_parties, future_actions, giri_scope, grain_lists,
    grain_panels, grain_scope, granaries, group_associations, group_status, hearings, held_recaps,
    held_spellings, held_standards, held_targets, identity_limits, identity_options, identity_targets,
    implicit_rates, intermediaries, interval_occurrences, item_codes, item_context, item_holds, item_support,
    joint_allocations, journey_panels, jurisdictions, key_conditions, kimash_year, kin_contexts, labor_basis,
    layered_members, legend_parents, lexical, linen_material, listed_totals, livestock_ages,
    livestock_limits, local_basis, local_designations, local_durations, local_wording, lost_beneficiaries,
    marginal_scope, marker_scope, mass_captions, measured_contexts, mention_classes, menu_parties,
    mixed_day_roles, mixed_stock, month_boundaries, movement_contexts, movement_direction, named_facilities,
    named_objects, native_terms, nominal_links, oaths, occurrence_ids, office_affiliations,
    office_codes, office_edges,
    office_holders, oil, oil_choices, oil_denominations, oil_limits, oil_portions, open_classes,
    opening_grain, operator_context, operator_links, option_accounts, option_rules, ordinals, outer_cases,
    overseer_panels, paired_applications, paired_weights, panel_applications, panel_days, panel_designations,
    panel_limits, panel_losses, panel_minima, panel_parties, panel_roles, parallel_offices,
    parallel_spellings, parcel_groups, parents, partitive_amounts, partitive_balances, partitive_scopes,
    party_keys, pending_stages, performed_oaths, period_guards, period_introductions, period_words, periods,
    person_scope, personal_keys, personnel_positions, phase_items, physical, place_channels, place_phrases,
    portions, posting_attributions, posting_dates, posting_references, predicates, product_equivalents,
    profile_parties, proposed_keys, proposed_readings, provision_counterparts, provision_routes,
    provision_spellings, purpose_functions, purpose_links, purpose_scope, quality_limits, queried_names,
    rate_denominators, rate_endings, rate_material, rate_periods, ration_actions, recap_classes,
    recap_counterparts, recap_types, recaps, receipt_clauses, receipt_layers, receipt_scopes,
    reciprocal_roles, reference_years, register_heads, registered_balances, repayment_clauses,
    repayment_parties, repeat_use, repeated_parties, restatements, restored_kinds, restored_materials,
    return_days, return_scopes, reused_occurrences, reverse_fragment, reviewed_premises, role_designations,
    role_nulls, role_scope, roleanchors, roster_classes, roster_links, roster_predicates, roster_spellings,
    route_occurrences, royal_contexts, royal_years, schedules, scope_companions, seal_claims,
    seal_correspondence, seal_pairs, sealing, sex_attributes, shared_choices, shared_food, shared_heading,
    silver_rates, silver_words, source_runs, stage_contexts, standard_claims, standing_order,
    stated_conditions, stock_panels, stock_status, store_sites, subtractions, suckling_classes, supplied,
    supplied_parties, support_paths, supporting_dates, survey_actors, takings, temporal_options, territories,
    textile_grades, travel_contexts, unit_citations, unit_readings, unnamed_bearers, value_pairs, vessel_counts, wage_fields,
    witness_absence, witness_pair, witness_use, work_amounts, work_counterparts, work_equivalents,
    work_grades, worker_days, worker_facets, worker_scopes, year_extensions, year_introductions,
)
from .storage import canonical, decisions_for, digest, encode, require
from .validator import _witness, local_index
from .validator.search import loss_only


def _unreadable(record, plan, original=None):
    """Retain every occurrence and split loss from any still-supported claim."""
    index = local_index(record)
    changes = []
    remaining = set(plan["retained"])
    for item in plan["keys"]:
        key, claim, reason = item["mention"], item["claim"], item["reason"]
        mention = index[key]
        old = mention["search_form"]
        require(loss_only(old), f"{key}: expected unreadable spelling")
        target = dict(record_id=key, field="/search_form")
        for q in list(record["qualifications"]):
            if target not in q["targets"]:
                continue
            require("alternatives" not in q, f"{key}: branch-dependent spelling")
            if q["id"] == claim:
                require(q["targets"] == [target] and q["reasoning_ref"] == reason,
                        f"{key}: unexpected spelling scope")
            elif len(q["targets"]) == 1:
                require(q["support"] == "well_supported", f"{key}: losing a hold")
                record["qualifications"].remove(q)
                record["reasoning"].remove(index[q["reasoning_ref"]])
            else:
                q["targets"].remove(target)
                note = q["reasoning_ref"]
                if note in remaining:
                    index[note].update(plan["retained"][note])
                    remaining.remove(note)
        if claim not in index:
            require(reason not in index, f"{key}: duplicate reason ID")
            index[claim] = dict(id=claim, targets=[target], reasoning_ref=reason)
            index[reason] = dict(id=reason, premise_refs=[])
            record["qualifications"].append(index[claim])
            record["reasoning"].append(index[reason])
        require(index[claim]["targets"] == [target] and index[claim]["reasoning_ref"] == reason,
                f"{key}: conflicting assessment")
        index[claim].update(support="unresolved", null_reason="unreadable",
                            impact=["meaning", "evidence_dependence", "permitted_use"])
        index[reason].update(text=item["text"], evidence_refs=item["refs"])
        mention["search_form"] = None
        changes.append(dict(id=key, prior=old, assessment=claim))
    require(not remaining, "unbound shared assessment")
    return changes


def _unreadable_plans():
    path = Path(__file__).with_name("evidence") / "unreadable.jsonl"
    with path.open("rb") as stream:
        for raw in stream:
            row = canonical(raw)
            yield row["source_id"], (row["version_hash"], row)


@cache
def plans():
    """Each pass acts on one attested prior version, before incrementing its revision."""
    result = {}
    modules = (
        correspondence, oil, oil_denominations, oil_portions, option_rules,
        durations, case_endings, classifications, attribution, marker_scope, sealing, local_designations, ordinals, calendar_keys,
        receipt_scopes, held_spellings, item_holds, identity_options, intermediaries, closing_dates, annotations, rate_material,
        native_terms, calendar_deletions, attachments, item_context, office_codes, absence, periods, period_guards,
        jurisdictions, legend_parents, subtractions, day_roles, grain_panels, supplied, takings,
        branch_nulls, role_nulls, action_nulls, shared_choices, oaths, citations, item_codes, bearers,
        farmer_sources, office_holders, oil_choices, standard_claims,
        parents, portions, reviewed_premises, reverse_fragment, worker_scopes,
        caption_assessments, item_support, account_repeats, boat_replay, calendar_adoptions,
        lexical, physical, reference_years, stock_panels,
        held_recaps, balance_links, document_contexts, field_counterparts, phase_items, predicates,
        purpose_links, recap_types, repeat_use, schedules, seal_pairs,
        feed_replay, caption_only, roster_classes, listed_totals, nominal_links, named_objects, hearings,
        crew_roles, roster_predicates, route_occurrences, reused_occurrences, commodity_occurrences,
        equid_classes, sex_attributes, silver_rates, bundle_rates, operator_links, work_equivalents,
        territories, collective_places,
        restatements, granaries, joint_allocations, continuations, opening_grain, roleanchors, party_keys,
        basket_receipts, component_support, operator_context, textile_grades, work_grades,
        interval_occurrences, local_durations, mixed_day_roles, month_boundaries, panel_parties, panel_roles,
        profile_parties, custody_bearers, field_parties, account_parties, food_qualities, year_introductions,
        posting_dates, giri_scope, role_scope, family_panels, silver_words, copper_weights, mass_captions,
        office_affiliations, unnamed_bearers, shared_food, shared_heading,
        counterpart_offices, common_acts, purpose_scope, worker_days, repayment_clauses, year_extensions,
        paired_weights, register_heads, place_phrases, scope_companions, period_introductions,
        parallel_offices, body_markers, amount_restrictions, contextual_units, feeding_exposures,
        unit_citations, unit_readings, personal_keys,
        option_accounts, class_rates, cancelled_allowances, witness_absence, posting_attributions,
        kimash_year, marginal_scope, reciprocal_roles, counterpart_use, future_actions, worker_facets,
        calf_facets, panel_designations, royal_contexts, travel_contexts, labor_basis, witness_use,
        partitive_scopes, partitive_balances, seal_correspondence, conditional_scope, key_conditions,
        conditional_endpoints, agency_links, panel_minima, support_paths, open_classes, fig_lengths,
        oil_limits, rate_denominators, carried_standards, calendar_words, temporal_options, calendar_scope,
        conditional_parties, dated_issue, product_equivalents, flock_pairs, linen_material,
        stated_conditions, identity_targets, local_basis, identity_limits, calendar_occurrences, grain_scope,
        registered_balances, assigned_charges, layered_members, work_amounts, receipt_layers, ration_actions,
        fodder_panels, column_parties, place_channels, provision_routes, caption_values, return_days,
        calendar_boundaries, composite_keys, competing_keys, caption_candidates, mention_classes,
        feeding_panels, proposed_keys, provision_spellings, outer_cases, roster_spellings,
        parallel_spellings,
        posting_references, paired_applications, allowance_receipts, account_receipt, assessed_counterparts,
        coefficient_words, editorial_words, document_genres, day_extents, conditional_dates,
        companion_repeats, caption_mentions, purpose_functions, proposed_readings,
        rate_periods, performed_oaths, receipt_clauses, source_runs, vessel_counts, return_scopes,
        allotment_captions, panel_days, epithets, panel_applications, carried_materials, work_counterparts,
        store_sites, supplied_parties, royal_years, movement_contexts, movement_direction,
        suckling_classes, pending_stages, value_pairs, caption_places, docket_parties, repeated_parties,
        person_scope, roster_links, contract_dates, account_frames, restored_materials, parcel_groups,
        account_captions, period_words,
        document_index, menu_parties, standing_order, field_rate_notes, local_wording, flock_captions,
        provision_counterparts, mixed_stock, quality_limits, livestock_limits, stock_status, livestock_ages,
        descriptor_fields, panel_losses, panel_limits, held_targets,
        archival_tags, overseer_panels, field_losses, kin_contexts, child_captions, stage_contexts,
        seal_claims, grain_lists, wage_fields, office_edges, restored_kinds, named_facilities,
        caption_support, rate_endings,
        repayment_parties, bringing_roles, bala_pairs, personnel_positions, group_status,
        corrected_subtractions, group_associations, caption_contacts, fragment_parties, closing_roles,
        measured_contexts, survey_actors, witness_pair, duty_parties, lost_beneficiaries, held_standards,
        partitive_amounts, queried_names, supporting_dates, journey_panels, direction_signs,
        recap_counterparts, field_classes, role_designations, implicit_rates, elided_gur, occurrence_ids,
    )
    passes = [
        ("legend_context", citations.context, decisions_for("legend_context", key=0).items()),
        ("operand_notes", citations.context, decisions_for("operand_notes", key=0).items()),
        ("panel_extensions", recaps.bind_members, decisions_for("panel_extensions", key="target").items()),
        ("counted_stock", classifications.counted_stock, decisions_for("counted_stock", key=1).items()),
        ("compared_offices", office_codes.compared, decisions_for("compared_offices", key=0, group=0).items()),
        ("status_people", classifications.status, decisions_for("status_people", key=0, group=0).items()),
        ("status_context", citations.context, decisions_for("status_context", key=0).items()),
        ("coordinated_keys", case_endings.reviewed_keys, decisions_for("coordinated_keys", key=0).items()),
        ("personal_provisions", classifications.personal_provisions, decisions_for("personal_provisions", key=1).items()),
        ("recap_classes", recap_classes.repair, recap_classes.decisions().items()),
        ("context_notes", citations.context, decisions_for("context_notes", key=0).items()),
        ("reviewed_keys", case_endings.reviewed_keys, decisions_for("reviewed_keys", key=0).items()),
        ("stock_more", classifications.stock, decisions_for("stock_more", key=1).items()),
        ("closing_evidence", citations.context, decisions_for("closing_evidence", key=0).items()),
        ("item_unknown", item_holds.repair, decisions_for("item_unknown", key="claim").items()),
        ("lost", absence.losses, decisions_for("lost", key=0).items()),
        ("item_labels", designations.apply, designations.decisions("item_labels.jsonl").items()),
        ("unreadable", _unreadable, _unreadable_plans()),
        ("year_occurrences", ordinals.repair, ordinals.year_decisions().items()),
        ("documentary_statements", closing_dates.repair,
         decisions_for("documentary_statements", key=0).items()),
        ("duration_links", periods.repair, decisions_for("duration_links", key=0).items()),
        ("pairings", correspondence.repair, decisions_for("pairings", key=0).items()),
        ("mothers", clauses.mothers, decisions_for("mothers", key="parentage").items()),
        ("speakers", clauses.speakers, decisions_for("speakers", key="entry").items()),
        ("beneficiaries", classifications.provisions, decisions_for("beneficiaries", key=1).items()),
        ("place_keys", case_endings.place_keys, decisions_for("place_keys", key=0).items()),
        ("field_name", case_endings.field_name, decisions_for("field_name", key=0).items()),
        ("exact_endings", case_endings.exact, decisions_for("exact_endings", key=0).items()),
        ("terminatives", case_endings.repair, decisions_for("terminatives", key=0).items()),
        ("institutions", case_endings.institutions, decisions_for("institutions", key=0).items()),
        ("stock", classifications.stock, decisions_for("stock", key=1).items()),
        ("surveys", recaps.surveys, decisions_for("surveys", key="target").items()),
        ("caption_scopes", captions.scopes, decisions_for("caption_scopes", key="relation").items()),
        ("caption_cores", captions.cores, decisions_for("caption_cores", key="relation").items()),
        ("custody", captions.custody, decisions_for("custody", key="entry").items()),
        ("time_roles", periods.attachments, decisions_for("time_roles", key=1).items()),
        ("dated_postings", closing_dates.measurements, decisions_for("dated_postings", key=0).items()),
        ("queried_operands", supplied.queries, decisions_for("queried_operands", key="term").items()),
        ("context_dates", closing_dates.statements, decisions_for("context_dates", key=0).items()),
        ("date_extensions", closing_dates.statements, decisions_for("date_extensions", key=0).items()),
        ("closing_links", closing_dates.repair, decisions_for("closing_links", key=0).items()),
        ("balances", classifications.repair, decisions_for("balances", key=1).items()),
        ("shared_purposes", native_terms.shared, decisions_for("shared_purposes", key=0).items()),
        ("office_complements", office_codes.repair, decisions_for("office_complements", key=0).items()),
        ("office_links", jurisdictions.repair, decisions_for("office_links", key="affiliation").items()),
        ("matched_names", citations.matches, decisions_for("matched_names", key="reason").items()),
        ("marked_offices", office_codes.marked, decisions_for("marked_offices", key=0).items()),
        ("marked_terms", item_context.repair, decisions_for("marked_terms", key=0, group="items").items()),
        ("panels", recaps.bind_members, decisions_for("panels", key="target").items()),
        ("recap_cases", recaps.reclassify, decisions_for("recap_cases", key=0).items()),
    ]
    passes.extend((m.__name__.rsplit(".", 1)[-1], m.repair, m.decisions().items()) for m in modules)
    passes.append(("duplicate_relations", attachments.remove_redundant_relations,
                   decisions_for("duplicate_relations", key=0).items()))
    for kind, repair, rows in passes:
        for sid, (version, plan) in rows:
            actions = result.setdefault((sid, version), {})
            require(kind not in actions, f"{sid}: conflicting {kind} amendments")
            actions[kind] = repair, plan
    return result


def successor(raw, original):
    record = canonical(raw)
    doc = record["document"]
    sid = doc["source_id"]
    version = digest(raw)
    actions = plans().get((sid, version))
    if not actions:
        return None
    _witness(doc, original)
    edits = {}
    for kind, (repair, plan) in actions.items():
        # A handler may retain parts of its input in the returned edit log.
        edits[kind] = repair(record, deepcopy(plan), original)
        require(edits[kind], f"{sid}: empty {kind} amendment")
    doc = record["document"]
    documentary.check_dependencies(record, version, edits.get("attribution"))
    important = {q["id"] for q in record["qualifications"]
                 if q["support"] in {"ambiguous", "unresolved"} and q["impact"]}
    if important != set(doc.get("important_uncertainty", ())):
        doc["important_uncertainty"] = sorted(important)
    doc["supersedes"] = dict(source_id=sid, revision=doc["revision"], bytes=len(raw),
                             sha256=version)
    doc["revision"] += 1
    return encode(record), edits
