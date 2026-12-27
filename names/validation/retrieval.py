"""Round-trip occurrences, alternatives and references through search in both views."""

import argparse
import json
from collections import defaultdict

from names.query import Index, selection


def evidence(db, layer):
    """Constrain each external edition as a unit, including its scope and word."""
    counts = {}

    def require(oid, **filters):
        tables, where, args = selection(id=oid, layer=layer, status='all', **filters)
        if not db.execute('SELECT 1' + tables + ' WHERE ' + where, args).fetchone():
            raise ValueError(f'Cannot retrieve {layer} occurrence {oid} by {filters}')

    n = 0
    for oid, project, text, ref, cf, scope in db.execute(
        """
        SELECT e.occurrence,e.project,e.text_id,e.ref,e.cf,
               coalesce(json_extract(e.provenance,'$.kind'),'composite')
        FROM edition e JOIN occurrence o ON o.id=e.occurrence
        WHERE o.layer IN ('both',?)""",
        (layer,),
    ):
        require(oid, edition=project, edition_scope=scope, word=ref, text_id=text, alternate=cf)
        require(oid, word=ref)
        require(oid, alternate=cf)
        n += 1
    counts['edition'] = n

    # Also test conflicting unanalysed words lacking a normal reading link.
    n = 0
    for oid, ref, text in db.execute(
        """
        SELECT DISTINCT o.id,w.ref,json_extract(d.oracc,'$.textid')
        FROM occurrence o JOIN document d ON d.source=o.source
        JOIN piece p ON p.target=o.target JOIN alignment l ON l.id=p.alignment
        JOIN word w ON w.alignment=l.id JOIN analysis a ON a.word=w.id
        WHERE o.layer IN ('both',?) AND l.match='conflict'
          AND NOT EXISTS (SELECT 1 FROM reading r JOIN analysis b ON b.id=r.analysis
                          WHERE r.occurrence=o.id AND b.word=w.id)""",
        (layer,),
    ):
        require(oid, word=ref, text_id=text)
        n += 1
    counts['difference'] = n
    return counts


def check(db, layer):
    labels, writings, entries, tagged, variants = (defaultdict(set) for _ in range(5))
    for oid, label, raw, pos, entry in db.execute(
        """
        SELECT o.id,o.normalized,o.raw,a.pos,a.entry_id FROM occurrence o
        LEFT JOIN reading r ON r.occurrence=o.id AND r.part=0
        LEFT JOIN analysis a ON a.id=r.analysis
        WHERE o.status='supported' AND o.layer IN ('both',?)""",
        (layer,),
    ):
        labels[label].add(oid)
        writings[raw].add(oid)
        if entry:
            entries[entry].add(oid)
            tagged[raw, pos].add(oid)
    for entry, pos, form in db.execute("""
        SELECT f.entry_id,e.pos,f.form FROM lex_form f JOIN lex_entry e USING(entry_id)"""):
        if entry in entries:
            variants[form, pos].update(entries[entry])

    conditional_labels, conditional_writings, conditional_tags, parts = (
        defaultdict(set) for _ in range(4)
    )
    for oid, label, raw, part, pos, form in db.execute(
        """
        SELECT o.id,o.reported,o.raw,r.part,a.pos,w.form FROM occurrence o
        JOIN reading r ON r.occurrence=o.id JOIN analysis a ON a.id=r.analysis
        LEFT JOIN word w ON w.id=a.word WHERE o.layer IN ('both',?)
        AND (o.reported IS NOT NULL OR (o.status='supported' AND r.part>0))""",
        (layer,),
    ):
        if label:
            conditional_labels[label].add(oid)
            conditional_writings[raw].add(oid)
            if not part:
                conditional_tags[raw, pos].add(oid)
        if part and form:
            parts[form, pos].add(oid)

    def compare(groups, *fields, marked=False, status='supported'):
        expected = additional = 0
        for value, wanted in groups.items():
            values = (value,) if len(fields) == 1 else value
            filters = dict(zip(fields, values, strict=True))
            tables, where, args = selection(layer=layer, status=status, include_marked=marked, **filters)
            found = {oid for (oid,) in db.execute('SELECT o.id' + tables + ' WHERE ' + where, args)}
            # Spelling expansion can retrieve more results, including homonyms.
            if not wanted <= found or (
                not {'component', 'name'}.intersection(filters) and wanted != found
            ):
                raise ValueError(
                    f'Unexpected results for {layer} {filters}: {sorted(wanted ^ found)[:5]}'
                )
            expected += len(wanted)
            additional += len(found - wanted)
        return dict(queries=len(groups), expected=expected, additional=additional)

    opened, publications, alternatives, parallels = (defaultdict(set) for _ in range(4))
    for oid, raw, pos in db.execute(
        """
        SELECT o.id,o.raw,a.pos FROM occurrence o JOIN reading r ON r.occurrence=o.id
        JOIN analysis a ON a.id=r.analysis WHERE o.layer IN ('both',?) AND o.status!='supported'
          AND r.part=0 AND o.spelling!='' AND a.pos!=''""",
        (layer,),
    ):
        opened[raw, pos].add(oid)
    for oid, code, label in db.execute(
        """
        SELECT o.id,b.code,b.reader_label FROM bibliography b JOIN occurrence o ON o.id=b.occurrence
        WHERE o.layer IN ('both',?)""",
        (layer,),
    ):
        publications[code].add(oid)
        if label:
            alternatives[code, label].add(oid)
    for oid, label in db.execute(
        """
        SELECT o.id,b.reader_label FROM parallel p JOIN occurrence o ON o.id=p.occurrence
        JOIN bibliography b ON b.occurrence=p.example AND b.code=p.code
        WHERE o.layer IN ('both',?)""",
        (layer,),
    ):
        parallels[label].add(oid)

    return dict(
        authority=compare(entries, 'authority'),
        normalized=compare(labels, 'normalized'),
        label=compare(labels, 'name'),
        writing=compare(writings, 'name'),
        writing_and_pos=compare(tagged, 'name', 'pos'),
        published_form_and_pos=compare(variants, 'name', 'pos'),
        reported=compare(conditional_labels, 'name', marked=True),
        reported_writing=compare(conditional_writings, 'name', marked=True),
        reported_writing_and_pos=compare(conditional_tags, 'name', 'pos', marked=True),
        component_and_pos=compare(parts, 'component', 'component_pos', marked=True),
        open_writing_and_pos=compare(opened, 'name', 'pos', status='all'),
        reference=compare(publications, 'reference', status='all'),
        reference_label=compare(alternatives, 'reference', 'alternate', status='all'),
        parallel_label=compare(parallels, 'parallel_label', status='all'),
        evidence=evidence(db, layer),
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True)
    parser.add_argument('--lexical', required=True)
    args = parser.parse_args()
    with Index(args.db, args.lexical) as index:
        print(json.dumps({layer: check(index.db, layer) for layer in ('default', 'canonical')}))
