"""Reproducible coverage counts. The unit is a field unless otherwise indicated."""
from .query import rows

EXAMPLES = ('sze-bi','siki#-bi','siki-gi','siki mug','udu','GAN2')


def report(db):
    def one(sql):
        return next(rows(db, sql))

    result = {
        'documents': one("""SELECT count(*) AS current, count(catalogue) AS catalogue,
            count(oracc) AS oracc, sum(EXISTS(SELECT 1 FROM word w WHERE w.source=d.source))
            AS with_words FROM document d"""),
        'dictionary': list(rows(db, """SELECT namespace, count(*) AS entries, count(oid) AS oids
            FROM lex_entry GROUP BY namespace ORDER BY namespace""")),
        'alignments': list(rows(db, """SELECT match, count(*) AS groups, sum(end-start) AS local_tokens,
            sum(stop-first) AS external_words, sum(marked) AS marked_groups
            FROM alignment GROUP BY match ORDER BY match""")),
        'annotations': list(rows(db, """SELECT kind, count(*) AS nodes, count(entry_id) AS defined,
            count(form_id) AS linked_forms FROM analysis WHERE source IS NOT NULL GROUP BY kind ORDER BY kind""")),
        'by_field': list(rows(db, """SELECT kind, location, resolution, count(*) AS fields, sum(marked) AS marked,
            count(DISTINCT expression) AS expressions FROM current_target
            GROUP BY kind, location, resolution ORDER BY kind, location, resolution""")),
        'examples': list(rows(db, """SELECT expression, resolution, count(*) AS fields, sum(marked) AS marked
            FROM current_target WHERE kind='item' AND expression IN (?,?,?,?,?,?)
            GROUP BY expression, resolution ORDER BY expression, resolution""", EXAMPLES)),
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
            sum(has_variant) AS with_sign_variant FROM (
            SELECT t.id, t.expression, t.resolution,t.marked,
            max(h.route='context') AS has_context,
            max(h.route='context' AND h.scope='whole') AS has_whole,
            max(h.route='dictionary') AS has_dictionary,
            max(h.route='context' AND a.kind IN ('psu','cof')) AS has_compound,
            max(h.route='variant') AS has_variant
            FROM {table} t LEFT JOIN hit h ON t.id=h.target LEFT JOIN analysis a ON a.id=h.analysis
            WHERE t.kind='item' AND t.expression IS NOT NULL GROUP BY t.id)""")
    return result
