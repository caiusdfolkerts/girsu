# Searching names in Girsu

In P205120 the source and recipient have different written forms,
`lu2-{d}nin-gir2-su-ta` and `lu2-{d}nin-gir2-su`. Both have the ePSD2
headword LuNinŋirsukak[0]PN. Both occur in the same five entries.
Only the recipient is linked to the parent in relation rel1. A search
for either spelling finds both occurrences without merging their roles.

The optional index uses Python 3.11+ and SQLite through the standard library.
Run commands from the repository root. With the two databases beside the
checkout, put `--lexical ../girsu-lexical.sqlite3 --db ../girsu-names.sqlite3`
before the subcommand. With both in the working directory use the defaults.

```sh
python3 -m names search --name 'LuNinŋirsukak' --source P205120
python3 -m names search --name 'lu2-{d}nin-gir2-su-ta' --role recipient --count
python3 -m names search --name Girsu --kind place --role location --limit 3
python3 -m names search --pos FN --component Lagaš
python3 -m names search --gazetteer cigs:SUS --source P109985
python3 -m names search --category institution --name 'House of Ur-DUN'
python3 -m names search --category institution --name 'e₂ ur-dun-ta'
python3 -m names search --category institution --normalized 'e Ur.DUN' --count
python3 -m names search --source P205975 --entry entry2 --via contains --name 'House of Ur-DUN'
python3 -m names search --component-pos DN --category institution --limit 5
python3 -m names search --status all --source P105740 --owner m1
python3 -m names search --status candidate --method other_field --source P135702
python3 -m names variants qpn:x000201340
```

Search emits one JSON object per occurrence. Use `python3 -m names inspect ID`
with a result's integer ID in this build. For a permanent reference use
source, version, view and pointer, or source witness hash, physical line
and zero-based, end-exclusive token bounds. Cite the project, archive hash
and ORACC reference as well. Inspect includes the witness, word and
phrase links, forms, authorities, CDLI and available BDTNS links, local
relations, entries, qualifications and reasoning. For discontinuous or
partial-token mentions, consult `lexical.pieces` and the cited spans.

```python
from names.query import Index

with Index('../girsu-names.sqlite3', '../girsu-lexical.sqlite3') as g:
    row, = g.search(source='P205120', name='LuNinŋirsukak', role='recipient')
    evidence = g.inspect(row['id'])
    assert evidence['context']['relations']['rel1']['object_id'] == 'm3'
    for path in row['accounting']:
        if path['kind'] == 'participant' and path['role'] == 'recipient':
            entry = evidence['context']['entries'][path['entry']]
            print(entry['id'], entry['measurements'])
    print(list(g.variants(row['readings'][0]['entry_id'])))
```

## Interpretation

- `--name` expands citation forms, published forms, reviewed labels and
  spellings of supported whole readings in this view. For example, the
  glossary adds an editorial qualifier to the spelling in P110799 m2.
  A lookup can retrieve the contextual authority as well as a competing
  spelling-based one. Restrict to one source entry with `--authority`.
  For a supported sequence, a multiword query can match the documented
  forms of each word in order. A query never combines alternatives to
  reconstruct a sequence. One spelling may retrieve several headwords.
  Use `--normalized` for the exact supported label, including case,
  even for sequences with no single glossary entry.
  `--spelling` compares the entire local writing with encoding, case and
  editorial-mark folding.
  Use `--raw` for exact characters or `--search-form` for the supplied
  Girsu facet. No fuzzy matching or automatic suffix removal is used.
- `--pos` and `--authority` refer to the same whole analysis (part 0).
  `--component` and `--component-pos` refer to the same constituent
  (positive part numbers). For a mention, the part gives the starting
  local piece, counting from one. For an additional phrase, it gives
  the order of the external words. One institutional label may be a sequence of
  citation forms. An identical label can have different underlying entries.
  A reading’s `field_route` records the vocabulary match to a Girsu field,
  for example `context` or `ambiguous`. Additional spans have no field route.
- `--origin mention` selects original Girsu fields, including records
  lacking any supported annotation. `--origin text` selects additional
  textual spans, including year formulas and longer field names.
  The default includes both. Mentions and spans can overlap. Counts
  do not represent unique people, sites, institutions or transactions.
  A supplementary name word that also labels an entire accounting
  term can remain open. See [field examples](NAME_CONTEXT.md#competing-fields)
  and the `other_fields` pointers on these results.
- `accounting` lists paths for the designated mention. `--entry`, `--kind`
  and `--role` constrain that same path. `related_paths` labels paths of
  other mentions with equal, enclosing or enclosed spans. To filter on
  these instead, use `--via equal`, `--via inside` or `--via contains`.
  For example, in P205975 the house expression contains the mention
  cited in entry2. That mention keeps its own role. Always pair local IDs
  with a source.
  See [context](NAME_CONTEXT.md) for seals, kinship and scope.
- The default uses Girsu's current reading and only supported correspondences.
  Use `--layer canonical` to inspect evidence records with their alternatives.
  Archived versions stay in the original reader. Use `--status all` for
  candidates, conflicts and unresolved records as well.

| Status | Meaning |
|---|---|
| supported | Direct, unmarked, compatible word or complete phrase. Institutional sequences additionally require the documented span or relation evidence. |
| candidate | Spelling only, damage, ambiguous analyses, segmentation, embedded names, insufficient context or a withheld reading. |
| conflict | Edition disagreement, incompatible class or effective class, manual tag disagreement, conflicting analyses or a contradictory guide word. |
| unresolved | No adequate whole correspondence. Component readings and evidence remain accessible. |

Only supported results receive a normalized label. A label conveys an
annotation, including dotted sign readings. It makes no claim to a
phonetic reconstruction or historical identity. [Personal names](NAME_PEOPLE.md),
[geography](NAME_PLACES.md) and [institutions](NAME_INSTITUTIONS.md)
give the sources, evidence rules, examples and limitations. A complete
phrase must cover consecutive word groups in both editions. A split or
join inside a published phrase is allowed only if every external member
is present in order and both outer boundaries agree. An individual
external word spanning several local tokens remains a candidate.
For example, try `search --source P101961 --line 25 --pos PN --status candidate`.
A discontinuous match cannot supply a supported label.

## Coverage in this release

The current release at `f22104f` contains 18,409 sources. There are 17,774
Ur III, nine Lagash II and one Old Akkadian ePSD2 editions in the lexical
snapshot. These are project assignments. Of those 17,784 texts, 17,769
contain words in the export. For the other 625 sources outside the
catalogues, spelling candidates may still be available.
Every current Girsu mention in the four categories has a row. These are
the default-view counts, before including additional spans.

| Girsu mentions | Total | Supported | Coverage | Candidate | Conflict | Unresolved |
|---|---:|---:|---:|---:|---:|---:|
| Person | 107,934 | 78,339 | 72.6% | 14,894 | 6,392 | 8,309 |
| Place | 16,137 | 6,874 | 42.6% | 2,764 | 2,051 | 4,448 |
| Institution | 5,818 | 3,751 | 64.5% | 1,330 | 423 | 314 |
| Deity | 3,678 | 2,209 | 60.1% | 744 | 586 | 139 |

The following counts separate the methods that can supply a supported
label. A phrase is an ORACC phrasal semantic unit (PSU). A sequence has
word-level authorities and no single authority for the expression.

| Category and evidence | Supported mentions | Supported additional spans |
|---|---:|---:|
| Person, PN or RN word | 78,339 | 7,048 |
| Place, word | 5,567 | 7,974 |
| Place, phrase | 1,307 | 1,232 |
| Institution, TN word | 93 | 338 |
| Institution, common noun | 786 | 0 |
| Institution, phrase | 285 | 0 |
| Institution, sequence | 2,587 | 4 |
| Deity, DN word | 2,209 | 3,174 |

There are 2,622 supported place mentions with reviewed gazetteer links.
Of the supported personal mentions, 62,760 have at least one participant
link. An additional span often belongs to a date formula. For example,
5,965 of the extra settlement words carry the ORACC year-name flag.
Counts by status, method, place tag and kind of accounting link can be
regenerated with `report`. The two views overlap and must be counted
separately. `distinct_labels` counts different supported display strings.
`dotted_labels` counts supported rows whose labels contain a period,
including sign-by-sign citation forms. For example, 20,151 of the
78,339 supported personal mentions have a dotted citation form.
There are 6,730 distinct display strings among the 78,339 mentions.

An independent pass matched all 110,946 supported rows in the union of
the views to raw ORACC annotations and the original witness. There are
110,943 in the default view. A blinded model review reproduced the word
references and assessments for 150 selected passages, including controls
and repeated spellings. Both checks concern the transfer of annotations.
In a separate comparison, 261 of 291 comparable ePSD2 name words agreed
in class with manual MTAAC tags. The small overlap includes three
instances of the same disputed temple name. These checks do not estimate
historical accuracy.
See [validation](../names/validation/README.md) for the comparison rules,
the spelling experiment and reproducible checks.

## Regeneration

```sh
python3 girsu.py verify
export GIRSU_LEXICAL_DB="$PWD/../girsu-lexical.sqlite3"
export GIRSU_NAMES_DB="$PWD/../girsu-names.sqlite3"
export GIRSU_ORACC_ZIP="$PWD/../resources/epsd2-admin-ur3.zip"
python3 -m lexical fetch --resources ../resources
python3 -m lexical --db "$GIRSU_LEXICAL_DB" update --resources ../resources
python3 -m lexical --db "$GIRSU_LEXICAL_DB" verify
girsu_names() {
  python3 -m names --lexical "$GIRSU_LEXICAL_DB" --db "$GIRSU_NAMES_DB" "$@"
}
girsu_names build
girsu_names verify
girsu_names report
girsu_names report --layer canonical
python3 -m unittest discover -s tests
```

For a portable export in the default view, run
`girsu_names search --status all | gzip -n > ../girsu-names.jsonl.gz`.
Each line includes one occurrence with its analyses, source hashes and
links to entries. Use `inspect` with the database pair for the full record
context and spelling inventory.

Skip fetching when the pinned archives are available. An existing verified
vocabulary index from this release can be used as is. Skip the lexical
update in that case. For a revised release,
run lexical update and rebuild names. Both derive from current records and
their hash-bound originals. The names build checks the lexical binding,
creates a separate temporary database, checks references and fingerprints
and installs it atomically. Queries reject stale bindings. Full verification
checks stored rows separately in each database. If the upstream archives
have changed, retain the pinned copies or review and revalidate a new
vocabulary release before rebuilding.

The [ORACC JSON](https://oracc.museum.upenn.edu/doc/opendata/json/)
exports supply CC0 annotations and glossaries. See
[the Ur III hub](https://oracc.museum.upenn.edu/epsd2/admin/ur3/hub.html),
[QPN](https://oracc.museum.upenn.edu/doc/help/languages/propernouns/)
and [vocabulary sources](../lexical/SOURCES.md) for versions and hashes. Girsu's
[provenance](PROVENANCE.md) and source-specific terms still apply.
The implementation imports the shared transliteration, alignment, lexical
and reader code. The bundled snapshot uses [vocabulary revision `d64a0ea`](../lexical/README.md).
Ur III IDs use `qpn:` and `sux:`. Lagash II and Old Akkadian IDs also
carry the full project prefix. The master dictionary uses `epsd2:`.
Occupational vocabulary stays in the lexical layer.

Set `GIRSU_NAMES_DB`, `GIRSU_LEXICAL_DB` and `GIRSU_ORACC_ZIP` to the
built files and Ur III ZIP to enable corpus regressions. Place the
pinned `mtaac-gold.zip` beside the Ur III ZIP for the CoNLL check. See
[geographical checks](NAME_PLACES.md) for `GIRSU_GAZETTEERS`.
[Validation](../names/validation/README.md) explains the independent
CDL and masked spelling audits.
