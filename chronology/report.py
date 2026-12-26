"""Counts by source or object. Never add up expanded candidate rows."""

from collections import Counter, defaultdict
import re

from .catalogues import DOWNLOADS

PLAIN = re.compile(r"(?:SH|AS|SS|IS|UN)(?:0[1-9]|[1-9][0-9])")
CONTROLS = {
    "{d}amar-{d}suen lugal": "AS01",
    "{d}szu-{d}suen lugal": "SS01",
    "{d}i-bi2-{d}suen lugal": "IS01",
    "{d}amar-{d}suen lugal-e ur-bi2-lum{ki} mu-hul": "AS02",
}


def representation(token):
    """Explain exclusions from the exact ePSD2 year-code control in audit 08b."""
    if token is None:
        return "absent"
    if not token:
        return "blank"
    if "." in token:
        return "dotted"
    if "//" in token:
        return "alternatives"
    if token.endswith("+"):
        return "single_plus"
    if token.startswith("UN") and token[2:3].isalpha() and not token.endswith("XX"):
        return "lettered"
    if "XX" in token or token.endswith("00"):
        return "placeholder"
    return "other_qualified"


def cdli_references(db):
    """Compare like fields from the two CDLI exports, never an origin to a mention."""
    row = db.execute("""
        SELECT count(*) AS sources, sum(new.dates_referenced != '') AS nonempty,
               sum(new.alternative_years != '') AS with_alternatives,
               count(old.source_id) AS shared,
               sum(new.dates_referenced != old.dates_referenced) AS changed,
               sum(new.dates_referenced != '' AND old.dates_referenced = '') AS newly_filled,
               sum(new.is_provenience_uncertain) AS uncertain_provenience,
               sum(new.is_period_uncertain) AS uncertain_period,
               sum(new.period_comments != '') AS period_comments,
               sum(new.is_school_text) AS school_text,
               sum(new.is_artifact_fake) AS flagged_fake
        FROM catalogue new JOIN document d USING(source_id)
        LEFT JOIN catalogue old ON old.source_id=new.source_id
            AND old.authority='cdli' AND old.match_by='direct'
        WHERE d.current AND new.authority='cdli_2026'
    """).fetchone()
    return {key: value or 0 for key, value in dict(row).items()}


def coverage(index):
    """The audit 07/08b population is current, independent of reader preferences."""
    db = index.db
    current = {row[0] for row in db.execute("SELECT source_id FROM document WHERE current")}
    doc_dates = {(sid, key): clear for sid, key, clear in db.execute("""
        SELECT source_id,date_id,max(issues='[]') FROM attachment JOIN document USING(source_id)
        WHERE current AND role='document_date' AND date_id IS NOT NULL GROUP BY source_id,date_id
    """)}
    catalogues = defaultdict(set)
    external = defaultdict(set)
    origin_months, origin_days = defaultdict(set), defaultdict(set)
    oracc = {}
    linked = defaultdict(set)
    linked_years = set()
    for sid, name, raw, method in db.execute("""
            SELECT source_id,authority,date,match_by FROM catalogue JOIN document USING(source_id)
            WHERE current"""):
        if method != "direct":
            linked[method].add(sid)
            continue
        catalogues[name].add(sid)
        if name == "oracc":
            oracc[sid] = raw.split(" - ")[0]
    for sid, name, ruler, year, month, leap, day, method in db.execute("""
            SELECT source_id,authority,ruler,year,month,intercalary,day,match_by
            FROM attribution JOIN catalogue USING(source_id,authority,locator)
            JOIN document USING(source_id) WHERE current AND scope='origin'"""):
        if method != "direct":
            if year:
                linked_years.add(sid)
            continue
        if year:
            external[name, sid].add(f"{ruler}{year:02}")
        if month and leap is not None:
            origin_months[name, sid].add((month, leap))
        if day is not None:
            origin_days[name, sid].add(day)
    simple = {s for s, token in oracc.items() if PLAIN.fullmatch(token)}
    kinds, year_counts, months, audit = Counter(), Counter(), Counter(), Counter()
    years_by_source, named_by_source = defaultdict(set), defaultdict(set)
    days_by_source = defaultdict(set)
    year_sources, clear_sources = set(), set()
    qualified_sources, incomplete_sources, competing = set(), set(), set()
    direct_sources, edition_objects = set(), 0
    qualifications = Counter()
    for obj in index.dates():
        sid = obj["source_id"]
        if sid not in current:
            continue
        kind, readings = obj["kind"] or "held", obj["readings"]
        kinds[kind] += 1
        qualifications[readings[0]["certainty"]] += 1
        doc = (sid, obj["date_id"]) in doc_dates
        if doc and obj["day"] is not None:
            days_by_source[sid].add(obj["day"])
        if obj["month_name"]:
            slots = {(r["calendar"], r["month"], r["intercalary"]) for r in readings if r["standard_month"]}
            status = "established" if all(r["month_status"] == "established" for r in readings) else "possible"
            months[status if slots else "unresolved"] += 1
            if len(slots) > 1:
                months["multiple"] += 1
            if any(slot[2] for slot in slots):
                months["with_intercalary_candidate"] += 1
            if doc and status == "established" and len(slots) == 1:
                _, month, leap = next(iter(slots))
                if month is not None and leap is not None:
                    named_by_source[sid].add((month, leap))
        if not obj["year_formula"]:
            continue
        year_sources.add(sid)
        codes = {f"{r['ruler']}{r['year']:02}" for r in readings if r["position"]}
        edition_objects += any(r["year_basis"] == "edition" for r in readings)
        status = readings[0]["year_status"]
        if len(codes) > 1:
            status = "multiple"
        elif codes and any(r["year_status"] == "unplaced" for r in readings):
            status = "numbered_and_unplaced"
        year_counts[status] += 1
        if not doc:
            continue
        years_by_source[sid].update(codes)
        if any(r["position"] and r["year_basis"] == "formula" for r in readings):
            direct_sources.add(sid)
        if len(codes) > 1:
            competing.add(sid)
        if any(r["position"] is None for r in readings):
            incomplete_sources.add(sid)
        if codes and all(r["certainty"] == "definite" for r in readings) and doc_dates[sid, obj["date_id"]]:
            clear_sources.add(sid)
        else:
            qualified_sources.add(sid)
        audit["formula_objects"] += 1
        formula = obj["year_formula"].strip().removeprefix("mu ").strip()
        if formula in CONTROLS:
            audit["controls"] += 1
            if codes == {CONTROLS[formula]}:
                audit["concordance"] += 1
            if sid in simple:
                audit["comparable"] += 1
                audit["agreement"] += oracc[sid] == CONTROLS[formula]
        elif formula == "ur-bi2-lum{ki} ba-hul":
            audit["urbilum"] += 1
            audit["both_retained"] += codes == {"SH45", "AS02"}

    formula_docs = set(years_by_source)
    matched = {s for s in formula_docs if years_by_source[s]}
    single = {s for s in matched if len(years_by_source[s]) == 1}
    gaps = defaultdict(Counter)
    for sid in formula_docs - simple:
        group = gaps[representation(oracc.get(sid))]
        group["sources"] += 1
        group["with_text_candidate"] += sid in matched
        group["oracc_numbered"] += (("oracc", sid) in external)
    overlap = {}
    for name in DOWNLOADS:
        if name == "cdli_2026":
            continue  # The later export has no origin column.
        available = {sid for n, sid in external if n == name}
        comparable = available & matched
        month_docs = {sid for n, sid in origin_months if n == name} & named_by_source.keys()
        day_docs = {sid for n, sid in origin_days if n == name} & days_by_source.keys()
        mismatches = {s for s in month_docs if named_by_source[s].isdisjoint(origin_months[name, s])}
        overlap[name] = dict(
            catalogue=len(catalogues[name]), origin_year=len(available),
            formula_sources_with_origin=len(available & formula_docs),
            comparable=len(comparable),
            disjoint=sum(years_by_source[s].isdisjoint(external[name, s]) for s in comparable),
            month_comparable=len(month_docs),
            month_disjoint=len(mismatches),
            inserted_xi_vs_plain_xi=sum(named_by_source[s] == {(11, True)}
                                        and origin_months[name, s] == {(11, False)} for s in mismatches),
            day_comparable=len(day_docs),
            day_disjoint=sum(days_by_source[s].isdisjoint(origin_days[name, s]) for s in day_docs),
        )
    direct_external = {s for _, s in external}
    any_external = direct_external | linked_years
    return dict(
        current=len(current), object_certainty=dict(qualifications),
        with_definite_document_reading=len(clear_sources), simple_oracc_gaps=dict(gaps),
        objects=dict(kinds), formulas=dict(year_counts), named_months=dict(months),
        formula_sources=len(year_sources), document_formula_sources=len(formula_docs),
        with_text_candidate=len(matched), simple_oracc=len(simple),
        document_years=dict(
            one_number=len(single), several_numbers=len(matched - single),
            none=len(formula_docs - matched),
            one_with_unplaced_or_missing=len(single & incomplete_sources),
            one_all_objects_clear=len(single - qualified_sources),
            several_on_one_object=len(competing),
        ),
        with_direct_formula_candidate=len(direct_sources),
        with_edition_candidate_only=len(matched - direct_sources),
        edition_formula_objects=edition_objects,
        document_formula_simple_oracc=len(formula_docs & simple),
        without_simple_but_matched=len(matched - simple),
        external_only_on_formula_sources=len((formula_docs - matched) & any_external),
        no_year_candidate=len(formula_docs - matched - any_external),
        linked_catalogue_sources={method: len(ids) for method, ids in linked.items()},
        linked_origin_year=len(linked_years),
        linked_origin_year_only=len(linked_years - direct_external),
        audit=dict(audit), catalogues=overlap, cdli_2026_references=cdli_references(db),
        day_ordinals=db.execute("SELECT count(*) FROM temporal JOIN document USING(source_id) "
                                "WHERE current AND day IS NOT NULL").fetchone()[0],
        attachments=dict(db.execute("""
            SELECT coalesce(role,'held'), count(*) FROM attachment JOIN document USING(source_id)
            WHERE current AND date_id IS NOT NULL GROUP BY role""").fetchall()),
        unresolved_links=db.execute("SELECT count(*) FROM attachment JOIN document USING(source_id) "
                                    "WHERE current AND date_id IS NULL").fetchone()[0],
    )
