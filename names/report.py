"""Keep source-field denominators separate from additional textual spans."""

from lexical.query import LAYERS, rows


def report(db, layer='default'):
    if layer not in LAYERS:
        raise ValueError('Unknown view')
    counts = list(
        rows(
            db,
            """
        SELECT CASE WHEN target IS NULL THEN 'text' ELSE 'mention' END origin,
               category,method,status,count(*) occurrences,sum(marked) marked
        FROM occurrence WHERE layer IN ('both',?)
        GROUP BY 1,2,3,4 ORDER BY 1,2,3,4""",
            (layer,),
        )
    )
    totals = list(
        rows(
            db,
            """
        SELECT CASE WHEN target IS NULL THEN 'text' ELSE 'mention' END origin, category,
               count(*) total,sum(status='supported') supported,sum(status='candidate') candidate,
               sum(status='conflict') conflict,sum(status='unresolved') unresolved,
               count(DISTINCT source) sources, count(DISTINCT normalized) distinct_labels,
               sum(instr(coalesce(normalized,''),'.')>0) dotted_labels
        FROM occurrence WHERE layer IN ('both',?) GROUP BY 1,2 ORDER BY 1,2""",
            (layer,),
        )
    )
    places = list(
        rows(
            db,
            """
        SELECT CASE WHEN o.target IS NULL THEN 'text' ELSE 'mention' END origin,a.pos,
               count(*) supported,count(g.entry_id) linked,count(DISTINCT g.entry_id) headwords_linked
        FROM occurrence o JOIN reading r ON r.occurrence=o.id AND r.part=0
        JOIN analysis a ON a.id=r.analysis LEFT JOIN gazetteer g ON g.entry_id=a.entry_id
        WHERE o.category='place' AND o.status='supported' AND o.layer IN ('both',?)
        GROUP BY 1,2 ORDER BY 1,2""",
            (layer,),
        )
    )
    links = list(
        rows(
            db,
            """
        SELECT o.category,b.kind,count(DISTINCT o.id) mentions,count(*) paths
        FROM occurrence o JOIN target t ON t.id=o.target
        JOIN accounting b ON b.source=t.source AND b.owner=t.owner
        WHERE o.status='supported' AND o.layer IN ('both',?) AND b.layer IN ('both',?)
        GROUP BY 1,2 ORDER BY 1,2""",
            (layer, layer),
        )
    )
    manual = list(
        rows(
            db,
            """
        SELECT a.pos, count(*) compared, sum(c.agrees) agreed, count(DISTINCT a.source) sources
        FROM comparison c JOIN analysis a ON a.id=c.analysis GROUP BY a.pos ORDER BY a.pos""",
        )
    )
    return dict(
        manual_tags=manual,
        view=layer,
        documents=db.execute('SELECT count(*) FROM document').fetchone()[0],
        totals=totals,
        methods=counts,
        geographical=places,
        accounting=links,
    )
