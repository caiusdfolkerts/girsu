"""Round-trip supported occurrences through the actual search filters in both views."""

import argparse
import json
from collections import defaultdict

from names.query import Index, selection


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

    def compare(groups, *fields):
        expected = additional = 0
        for value, wanted in groups.items():
            values = (value,) if len(fields) == 1 else value
            filters = dict(zip(fields, values, strict=True))
            tables, where, args = selection(layer=layer, **filters)
            found = {oid for (oid,) in db.execute('SELECT o.id' + tables + ' WHERE ' + where, args)}
            # Spelling expansion can retrieve more results, including homonyms.
            if not wanted <= found or ('name' not in filters and wanted != found):
                raise ValueError(
                    f'Unexpected results for {layer} {filters}: {sorted(wanted ^ found)[:5]}'
                )
            expected += len(wanted)
            additional += len(found - wanted)
        return dict(queries=len(groups), expected=expected, additional=additional)

    return dict(
        authority=compare(entries, 'authority'),
        normalized=compare(labels, 'normalized'),
        label=compare(labels, 'name'),
        writing=compare(writings, 'name'),
        writing_and_pos=compare(tagged, 'name', 'pos'),
        published_form_and_pos=compare(variants, 'name', 'pos'),
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True)
    parser.add_argument('--lexical', required=True)
    args = parser.parse_args()
    with Index(args.db, args.lexical) as index:
        print(json.dumps({layer: check(index.db, layer) for layer in ('default', 'canonical')}))
