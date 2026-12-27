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
               category,method,status,count(*) occurrences,sum(marked) marked,count(reported) conditional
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
               count(reported) conditional,
               sum(status='supported' AND level IS 'name') whole_names,
               sum(status='supported' AND level IS 'lexical') lexical,
               sum(status='supported' AND level IS 'sequence') sequences,
               count(DISTINCT source) sources, count(DISTINCT normalized) distinct_labels,
               sum(instr(coalesce(normalized,''),'.')>0) dotted_labels,
               sum(marked) marked
        FROM occurrence WHERE layer IN ('both',?) GROUP BY 1,2 ORDER BY 1,2""",
            (layer,),
        )
    )
    places = list(
        rows(
            db,
            """
        SELECT CASE WHEN o.target IS NULL THEN 'text' ELSE 'mention' END origin,a.pos,
               count(*) supported,count(g.entry_id) linked,count(DISTINCT g.entry_id) headwords_linked,
               count(b.code) bibliography,
               sum(g.entry_id IS NOT NULL OR b.code IS NOT NULL) either,
               count(CASE WHEN json_extract(g.links,'$.location')='uncertain' THEN 1 END) uncertain_location
        FROM occurrence o JOIN reading r ON r.occurrence=o.id AND r.part=0
        JOIN analysis a ON a.id=r.analysis LEFT JOIN gazetteer g ON g.entry_id=a.entry_id
        LEFT JOIN bibliography b ON b.occurrence=o.id AND b.code GLOB 'rla:*'
        WHERE o.category='place' AND o.status='supported' AND o.layer IN ('both',?)
        GROUP BY 1,2 ORDER BY 1,2""",
            (layer,),
        )
    )
    # Count the actual first spelling, even if it is marked, unanalysed,
    # or classified differently in the edition. These are comparison
    # groups, not inferred QPN classes for the unresolved mentions.
    openings = list(
        rows(
            db,
            """
        SELECT substr(spelling,1,instr(spelling||' ',' ')-1) AS initial,
               count(*) total, sum(status='supported') supported,
               sum(status='supported' AND level IS 'name') whole_names,
               sum(status='supported' AND level IS 'lexical') lexical,
               sum(status='supported' AND level IS 'sequence') sequences,
               count(reported) conditional, sum(status='candidate') candidate,
               sum(status='conflict') conflict, sum(status='unresolved') unresolved
        FROM occurrence WHERE category='place' AND target IS NOT NULL AND layer IN ('both',?)
          AND initial IN ('a-sza3','i3-dub','{gesz}kiri6','i7','e2-duru5','gan2')
        GROUP BY 1 ORDER BY 1""",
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
        FROM tag_comparison c JOIN analysis a ON a.id=c.analysis GROUP BY a.pos ORDER BY a.pos""",
        )
    )
    master = list(
        rows(
            db,
            """
        SELECT CASE WHEN o.target IS NULL THEN 'text' ELSE 'mention' END origin,
               o.category, a.pos, count(*) dictionary, count(mw.form_id) same_word
        FROM master_link ml JOIN analysis a ON a.entry_id=ml.entry_id
        JOIN reading r ON r.analysis=a.id JOIN occurrence o ON o.id=r.occurrence
        LEFT JOIN master_word mw ON mw.analysis=a.id
        WHERE o.status='supported' AND o.layer IN ('both',?) AND r.part=0
        GROUP BY 1,2,3 ORDER BY 1,2,3""",
            (layer,),
        )
    )
    references = list(
        rows(
            db,
            """
        SELECT substr(b.code,1,instr(b.code,':')-1) publication,o.category,o.status,
               count(DISTINCT o.id) occurrences,count(DISTINCT o.source) sources
        FROM bibliography b JOIN occurrence o ON o.id=b.occurrence WHERE o.layer IN ('both',?)
        GROUP BY 1,2,3 ORDER BY 1,2,3""",
            (layer,),
        )
    )
    editions = list(
        rows(
            db,
            """
        SELECT e.project,o.category,o.status,coalesce(json_extract(e.provenance,'$.kind'),'composite') scope,
               count(*) readings,count(DISTINCT o.source) sources,
               sum(CASE WHEN o.status='supported' AND o.normalized=e.cf AND EXISTS
                  (SELECT 1 FROM reading r JOIN analysis a ON a.id=r.analysis
                   WHERE r.occurrence=o.id AND r.part=0 AND a.pos=e.pos) THEN 1 ELSE 0 END) same_cf_pos
        FROM edition e JOIN occurrence o ON o.id=e.occurrence WHERE o.layer IN ('both',?)
        GROUP BY 1,2,3,4 ORDER BY 1,2,3,4""",
            (layer,),
        )
    )
    return dict(
        master=master,
        references=references,
        editions=editions,
        manual_tags=manual,
        view=layer,
        documents=db.execute('SELECT count(*) FROM document').fetchone()[0],
        totals=totals,
        methods=counts,
        geographical=places,
        place_openings=openings,
        accounting=links,
    )
