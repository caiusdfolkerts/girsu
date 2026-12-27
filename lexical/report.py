"""Reproducible coverage counts. The unit is a field unless otherwise indicated."""
from collections import Counter
import json
from .conventions import COMPLETIONS
from .query import LAYERS, SPAN_SQL, rows

EXAMPLES = ('sze-bi','siki#-bi','siki-gi','siki mug','udu','GAN2')


def inventory(db, kind='item', layer='default'):
    """One row per kind and preserved expression. Use kind=None for all kinds."""
    table = LAYERS[layer]
    restricted = 'AND t.kind=?' if kind is not None else ''
    counts = ', '.join(f"count(CASE WHEN c.basis='{k}' THEN 1 END) AS {k}" for k in COMPLETIONS)
    return rows(db, f"""
        WITH totals AS (
            SELECT t.kind, t.expression, count(*) AS fields, count(DISTINCT source) AS sources,
                count(DISTINCT t.source || '/' || {SPAN_SQL}) AS spans,
                sum(t.marked) AS marked,
                sum(EXISTS(SELECT 1 FROM hit h WHERE h.target=t.id
                    AND h.route='context')) AS any_context,
                sum(EXISTS(SELECT 1 FROM hit h WHERE h.target=t.id
                    AND h.route='context' AND h.scope='whole')) AS whole_context,
                sum(resolution='context' AND NOT t.marked) AS context_unmarked,
                sum(resolution='context') AS context, sum(resolution='partial') AS partial,
                sum(resolution='mixed') AS mixed, sum(resolution='dictionary') AS dictionary,
                sum(location='ambiguous') AS ambiguous_location,
                sum(resolution='ambiguous' AND location!='ambiguous') AS ambiguous,
                sum(resolution='conflict') AS conflict,
                sum(resolution='unresolved') AS unresolved, sum(resolution='nonliteral') AS nonliteral,
                {counts}, min(t.id) AS example
            FROM {table} t LEFT JOIN completion c ON c.target=t.id WHERE t.expression IS NOT NULL {restricted} GROUP BY t.kind,t.expression
        )
        SELECT t.value, t.technical, t.key, totals.*, t.source, t.pointer
        FROM totals JOIN target t ON t.id=totals.example
        ORDER BY totals.kind, fields DESC, totals.expression
    """, (kind,) if kind is not None else ())


def supplements(db):
    """Report fields separately from exact expressions. Evidence classes overlap."""
    fields = list(rows(db, """
        SELECT t.kind,c.basis,count(*) AS fields,sum(t.marked) AS marked,
               count(DISTINCT t.expression) AS expressions
        FROM completion c JOIN current_target t ON t.id=c.target
        GROUP BY t.kind,c.basis ORDER BY t.kind,c.basis"""))
    comparisons = list(rows(db, """
        WITH evidence AS (
            SELECT analysis,rule FROM comparison
            UNION ALL SELECT DISTINCT analysis,'attested' FROM attestation)
        SELECT e.rule,count(DISTINCT t.id) AS fields,
            count(DISTINCT CASE WHEN t.kind='item' THEN t.id END) AS items,
            count(DISTINCT CASE WHEN t.kind='item' THEN t.expression END) AS expressions
        FROM evidence e JOIN hit h USING(analysis) JOIN current_target t ON t.id=h.target
        GROUP BY e.rule ORDER BY e.rule"""))
    # Repeated selections of one expression can qualify by different routes.
    # Take the union before counting types.
    item = next(rows(db, """
        WITH items AS (
            SELECT t.expression, t.marked,
                t.resolution='context' OR coalesce(c.basis IN ('number','segmented_number'),0) AS administrative
            FROM current_target t LEFT JOIN completion c ON c.target=t.id
            WHERE t.kind='item' AND t.expression IS NOT NULL)
        SELECT sum(administrative) AS fields,
            sum(administrative AND NOT marked) AS unmarked,
            count(DISTINCT CASE WHEN administrative THEN expression END) AS expressions
        FROM items"""))
    return dict(by_field=fields, comparisons=comparisons, administrative_items=item)


def report(db):
    def one(sql):
        return next(rows(db, sql))

    # Keep padded catalogue identifiers as strings. BDTNS contributes a
    # cross-reference here, never a second transcription or sense.
    bdtns = sum(bool(json.loads(raw).get('bdtns_id')) for raw, in
                db.execute('SELECT catalogue FROM document WHERE catalogue IS NOT NULL'))
    result = {
        'supplements': supplements(db),
        'projects': dict(Counter(json.loads(r[0])['project'] for r in
                                 db.execute('SELECT oracc FROM document WHERE oracc IS NOT NULL'))),
        'documents': one("""SELECT count(*) AS current, count(catalogue) AS catalogue,
            count(oracc) AS oracc, sum(EXISTS(SELECT 1 FROM word w WHERE w.source=d.source))
            AS with_words FROM document d""") | {'with_bdtns_id': bdtns},
        'words': one("""SELECT count(*) AS total, count(alignment) AS paired,
            sum(alignment IS NULL) AS unpaired,
            sum(CASE WHEN l.match IN ('exact','segmented') THEN 1 ELSE 0 END) AS aligned
            FROM word w LEFT JOIN alignment l ON l.id=w.alignment"""),
        'mtaac': list(rows(db, """
            SELECT CASE WHEN path LIKE '%/external/%' THEN 'mtaac_projected'
                        ELSE 'mtaac_manual' END AS route,
                count(*) AS words, count(DISTINCT path) AS sources,
                sum(CASE WHEN match IN ('exact','segmented') THEN 1 ELSE 0 END) AS aligned,
                count(DISTINCT CASE WHEN d.catalogue IS NULL THEN a.source END) AS outside_catalogue
            FROM mtaac m JOIN analysis a ON a.id=m.analysis JOIN document d USING(source)
            GROUP BY route ORDER BY route""")),
        'mtaac_links': list(rows(db, """
            SELECT route, count(*) AS links, count(DISTINCT target) AS fields,
                count(DISTINCT source) AS sources, count(DISTINCT analysis) AS annotated_words
            FROM hit h JOIN current_target t ON t.id=h.target
            WHERE h.route IN ('mtaac_manual','mtaac_projected') GROUP BY route ORDER BY route""")),
        'dictionary': list(rows(db, """SELECT namespace, count(*) AS entries, count(oid) AS oids
            FROM lex_entry GROUP BY namespace ORDER BY namespace""")),
        'alignments': list(rows(db, """SELECT match, count(*) AS groups, sum(end-start) AS local_tokens,
            sum(stop-first) AS external_words, sum(marked) AS marked_groups
            FROM alignment GROUP BY match ORDER BY match""")),
        'annotations': list(rows(db, """SELECT kind, count(*) AS nodes, count(entry_id) AS defined,
            count(form_id) AS linked_forms FROM analysis WHERE source IS NOT NULL GROUP BY kind ORDER BY kind""")),
        'locations': list(rows(db, """SELECT location, count(*) AS fields
            FROM current_target GROUP BY location ORDER BY location""")),
        'item_status': list(rows(db, f"""SELECT resolution, count(*) AS fields,
            sum(marked) AS marked, count(DISTINCT source || '/' || {SPAN_SQL}) AS spans,
            count(DISTINCT expression) AS expressions
            FROM current_target t WHERE kind='item' AND expression IS NOT NULL
            GROUP BY resolution ORDER BY resolution""")),
        'by_field': list(rows(db, """SELECT kind, location, resolution, count(*) AS fields, sum(marked) AS marked,
            count(DISTINCT expression) AS expressions FROM current_target
            GROUP BY kind, location, resolution ORDER BY kind, location, resolution""")),
        'examples': list(rows(db, """SELECT expression, resolution, count(*) AS fields, sum(marked) AS marked
            FROM current_target WHERE kind='item' AND expression IN (?,?,?,?,?,?)
            GROUP BY expression, resolution ORDER BY expression, resolution""", EXAMPLES)),
        'sample_counts': list(rows(db, f"""SELECT expression, count(*) AS fields,
            count(DISTINCT source) AS sources, count(DISTINCT source || '/' || {SPAN_SQL}) AS spans
            FROM current_target t WHERE kind='item' AND expression IN (?,?,?,?,?,?)
            GROUP BY expression ORDER BY expression""", EXAMPLES)),
        'routes': list(rows(db, """SELECT route,scope,count(*) AS links,count(DISTINCT t.id) AS fields,
            sum(h.marked) AS marked_links FROM current_target t JOIN hit h ON t.id=h.target
            WHERE kind='item' GROUP BY route,scope ORDER BY route,scope""")),
        'gaps': list(rows(db, """SELECT expression, resolution, count(*) AS fields, min(source) AS example
            FROM current_target WHERE kind='item' AND expression IS NOT NULL AND resolution!='context'
            GROUP BY expression,resolution ORDER BY fields DESC, expression, resolution LIMIT 50""")),
    }
    for table in ('current_target', 'canonical_target'):
        result[table] = one(f"""SELECT count(*) AS designations, count(DISTINCT expression) AS expressions,
            sum(resolution='context') AS all_context,
            count(DISTINCT CASE WHEN resolution='context' THEN expression END) AS types_with_complete_example,
            sum(resolution='context' AND NOT marked) AS all_context_unmarked,
            sum(has_context) AS any_context, sum(has_whole) AS whole_context,
            sum(has_dictionary) AS with_dictionary, sum(has_compound) AS with_compound,
            sum(has_sign) AS with_sign_variant, sum(has_det) AS with_determinative_variant,
            sum(has_tag) AS with_pos_only_component FROM (
            SELECT t.id, t.expression, t.resolution,t.marked,
            max(h.route='context') AS has_context,
            max(h.route='context' AND h.scope='whole') AS has_whole,
            max(h.route='dictionary') AS has_dictionary,
            max(h.route='context' AND a.kind IN ('psu','cof')) AS has_compound,
            max(h.route='variant' AND v.basis IN ('cf','form')) AS has_sign,
            max(h.route='variant' AND v.basis='determinative') AS has_det,
            max(h.route='tag') AS has_tag
            FROM {table} t LEFT JOIN hit h ON t.id=h.target LEFT JOIN analysis a ON a.id=h.analysis
            LEFT JOIN variant v ON v.analysis=h.analysis
            WHERE t.kind='item' AND t.expression IS NOT NULL GROUP BY t.id)""")
    return result
