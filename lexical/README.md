# Girsu lexical index

Start with a field. In P114836, ePSD2 lemmatizes `udu` as a sheep word. Girsu classifies the item as `sheep_skin`. The index lets you retrieve the field by either description, examine the same witness, and keep both decisions intact.

This is a read-only companion to the [Girsu graph](../docs/SEMANTICS.md). Python 3.11+ and its standard library suffice. Run from the repository root with the database and resources beside the checkout.

## Getting started

The [release files](release/README.md) include all current written fields, the vocabulary and a small Python example that needs no build or network access. To run the queries below, build the full SQLite index once. The six [source archives](SOURCES.md) total about 775 MiB and the derived database occupies about 1.8 GiB. Allow additional space for SQLite temporary files.

```sh
db=../girsu-lexical.sqlite3
python3 -m lexical fetch --resources ../resources
python3 -m lexical --db "$db" build --resources ../resources
python3 -m lexical --db "$db" verify
```

If Python lacks an up-to-date CA bundle, use the [HTTPS download instructions](SOURCES.md#downloading-the-archives). Every archive must match the pinned SHA-256 before import. Once the files are local the full workflow runs offline.

```sh
db=../girsu-lexical.sqlite3
python3 -m lexical --db "$db" search --kind item --expression udu --lemma udu --code sheep_skin
python3 -m lexical --db "$db" inspect P114836 /entries/2/items/0/native_term_id
python3 -m lexical --db "$db" search --kind item --expression 'siki mug' --accounting --limit 1
```

`search` writes one JSON object per matching (source, field pointer) in source partition order. `matched_by` lists the successful evidence routes for each required reading. `inspect` returns the complete accounting context, cited anchors and original lines, selected pieces, alignment groups, alternative readings, compound members, catalogue, resource hashes and, in the default view, graph evidence, qualifications and neighbours where available. To retrieve an entire original record, use [Graph](../docs/COOKBOOK.md).

## Administrative numbers and alternate spellings

See [conventions, counts and worked examples](CONVENTIONS.md) for the supplementary searches. Add `--completion administrative` to select fully annotated fields allowing explicit administrative numeral tags. Use `--route number`, `saga`, `prefix`, `group`, `attested` or `aform` to examine a specific kind of evidence. The spelling comparisons are opt-in. The default readings, original resolution and original coverage figures are unchanged.

## Search

```sh
python3 -m lexical --db "$db" search --kind item --technical 'še-bi' --morph '~,bi' --sense barley --count field
python3 -m lexical --db "$db" search --kind item --ref P100166.82.1 --lemma 'še' --count span
python3 -m lexical --db "$db" search --kind item --value 'atf:siki%23-bi' --lemma siki --marked --count span
python3 -m lexical --db "$db" search --kind item --expression 'siki mug' --lemma siki --also-lemma mug --count field
python3 -m lexical --db "$db" search --kind item --identifier o0037915 --scope whole --route dictionary --limit 2
python3 -m lexical --db "$db" search --kind relation_value --code title --value-code overseer --lemma ugula --limit 2
python3 -m lexical --db "$db" search --kind action --code receipt --state source_asserts_completed --passage --lemma 'šu teŋ' --analysis psu --count accounting
python3 -m lexical --db "$db" search --kind item --meaning wool --limit 3
python3 -m lexical --db "$db" search --route mtaac_manual --segm 'zid[flour]' --xpos N --limit 1
python3 -m lexical --db "$db" forms 'siki mug'
python3 -m lexical --db "$db" entry o0037915
```

* **Field filters** work even without lexical evidence. `--value` matches the stored value, including percent escapes. `--expression` matches the complete decoded text. `--technical` equates ATF and Unicode encodings with whitespace folded. `--key` additionally ignores common editorial flags and brackets. These preserve case, determinatives, sign indices, suffixes and word boundaries. A key match alone implies no analysis. For example, `--technical 'siki-bi'` excludes `siki#-bi`, while `--key 'siki-bi'` includes both spellings. Use `--source`, `--owner`, `--pointer`, `--code`, `--search-form`, `--value-code`, `--state`, `--location` and `--resolution` to narrow results.
* **Reading filters** apply together to one analysis. `--lemma` accepts citation forms in ATF or Unicode. `--form` matches a linked glossary spelling, including any disambiguator. `--meaning` searches English guide words and sense meanings by case-insensitive substring. `--sense` requires exact sense text. Grammatical and edition fields include `--pos`, `--epos`, `--norm`, `--base`, `--morph`, `--cont`, `--lang`, `--aform`, `--exoprj` and `--node`. Use `--analysis word|psu|cof|form|mtaac` for a node class. `--also-lemma` adds a separate existential condition in the same field. It imposes neither order nor adjacency. The same analysis can satisfy two filters. A repeated condition does not require two occurrences. Competing candidate routes cannot establish co-occurrence.
* **Identifiers** accept a bare entry or sense OID such as `o0038944` or `o0012073`, or a qualified entry, sense or form such as `sux:o0038944.3`. The Ur III glossaries use `sux` and `qpn`, the master glossary `epsd2`, and supplemental glossaries their project and language, e.g. `epsd2/admin/lagash2/sux`. Local IDs can collide. `entry` returns the complete downloaded glossary entry and credits. `forms` searches all glossaries independently of account use, flagging spellings with a disambiguator.
* **Scope** defaults to either a constituent or the whole expression. `--scope whole` requires one analysis covering the entire field. `--scope part` isolates members. `--passage` instead asks which words the field's evidence cites. This includes role and action codes without attributing a lemma to the code. A phrase requires all members in the citation. Passage searches use aligned words and compounds only. Inspect the separate `cited_words` and `cited_compounds` for alternatives and disagreements.
* **Counting** uses `--count field` for field pointers, `object` for nearest source-local ID-bearing owners, `accounting` for enclosing entries, mentions, relations, dates or purposes, and `source` for distinct documents. `span` counts distinct nonempty ordered selections of physical slices per source, excluding fields with no direct selection. It measures the field selection even in passage searches. `--accounting` returns each enclosing record once with all matching fields. A limit then applies to those records. None of these units measures economic transactions, quantities or historical individuals.

For reverse lookup use `--ref` for an ORACC written word or `--node` for an individual lemma or compound node. Many barley fields in P100166 refer to the same written word `P100166.82.1`. The occurrence has lemma node `P100166.l02192` and a single physical selection.

Open the index once for a batch. All CLI reading and field filters have Python equivalents, with underscores in place of hyphens. `None` filters a field for null. A second reading can have its own set of filters.

```python
from lexical.query import Index

with Index("../girsu-lexical.sqlite3") as index:
    q = dict(kind="item", expression="siki mug", lemma="siki",
             also=[dict(lemma="mug", pos="N")])
    print(index.count(**q), index.count(by="span", **q))
    for row in index.accounting(limit=2, **q):
        print(row["source"], row["pointer"], row["accounting"]["items"])
    detail = index.inspect("P100166", "/entries/43/items/0/native_term_id")
    for reading in detail["readings"]:
        print(reading["route"], reading["cf"], reading["sense"], reading["morph"])
```

## What qualifies as evidence

A query with reading filters defaults to unmarked contextual evidence. Field-only queries without a completion filter inventory all matching fields, including held nulls and marked spellings. `--marked` admits marked hits, including restorations. An unmarked word can occur inside an otherwise marked expression. Inspect the field and hit flags separately.

| Single `--route` | Meaning |
| --- | --- |
| `context` | A lemmatized word or attested compound aligned to complete selected groups |
| `dictionary` | One compatible glossary identification for the spelling, without a contextual assertion |
| `ambiguous` | Multiple compatible dictionary identifications, all retained |
| `variant` | A bounded sign or determinative correspondence between differing readings |
| `conflict` | A residual edition disagreement or a form lookup touching that disagreement |
| `tag` | A source POS tag without a citation form, often numeric |
| `mtaac_manual`, `mtaac_projected` | Separate MTAAC columns filtered with `--segm` and `--xpos` |

Cumulative `--level context`, `dictionary`, `candidates` and `all` successively add dictionary matches, ambiguous and variant candidates, then conflicts. Direct searches for tags and MTAAC require their own explicit route. Passage searches can find a cited ORACC word by POS even if it lacks a citation form. The result is labelled `passage`. `inspect` always exposes the full evidence.

The default layer follows Girsu's current research records. `--layer canonical` selects the stored canonical view for those same current sources. See [provenance](../docs/PROVENANCE.md). The two views overlap. Never add their counts. Targets cover items, `attribute.<key>`, mentions, actions, participants, place/date/purpose links, relation labels and values, code-only relations, purposes, months, year formulae, ordinals, units, native standards and components. For `native_component` the indexed value is the unit key, while its pointer addresses the coefficient.

A field's `location` records dedicated verbatim evidence (`exact`), a single literal sequence within a broader citation (`localized`), competing positions (`ambiguous`), unverified wording (`nonliteral`), a code (`code_only`) or a null (`missing`). Only the first two supply pieces. A physical line is one-based and includes directives. Token, character and group offsets are zero-based, end-exclusive. Character offsets count Unicode code points.

For example, P129972 `/entries/0/action/native_label` selects `szu-du8-a-ni` and `in-gub` on separate lines. The field retains its line break. The technical key accepts a space there. ORACC supplies both constituent readings and a single PSU for the whole field. A dictionary phrase alone cannot span a line break.

For located fields `resolution=context` means contextual coverage of all pieces. A phrase can attain it through separate word readings. A PSU may have separated members, which must occur in the annotated order. Its hit range spans the endpoints. Use the member references for the actual words. `dictionary` covers an entire spelling or each word separately. Shorter dictionary phrases remain searchable but never imply a segmentation of a longer expression. `mixed` combines contextual and unique dictionary coverage. `partial` leaves gaps, `ambiguous` records competing form candidates, `conflict` flags an edition disagreement even if a variant is available, and `unresolved` has no usable lexical identification. The remaining fields keep their location status. The per-hit route and extent carry more detail than this summary.

## Build and update

```sh
db=../girsu-lexical.sqlite3
# Existing archives are checked and reused.
python3 -m lexical fetch --resources ../resources
python3 -m lexical --db "$db" build --resources ../resources
python3 -m lexical --db "$db" update --resources ../resources
python3 -m lexical --db "$db" verify
python3 -m lexical --db "$db" report
python3 -m lexical --db "$db" inventory --kind item > ../item-vocabulary.jsonl
python3 -m lexical --db "$db" inventory --all-kinds > ../vocabulary.jsonl
```

`inventory` groups non-null expressions by kind and exact spelling. It includes a representative value, source and pointer, and counts fields, sources and distinct physical selections. `ambiguous_location` counts competing positions and `ambiguous` counts competing lexical identifications. `any_context`, `context` and `whole_context` measure some direct evidence, complete piece coverage and a single whole-expression annotation, respectively. They overlap. Controlled roles without literal expressions remain in `report` and `search`. Physical selections can recur in other kinds, so use `--count span` for a combined query.

Run `update` after each new Girsu export with its regenerated manifest and partitions. It checks the input files, reader, policy, builder and resource pins. For unchanged input it verifies the database. For changed input it regenerates the entire index, automatically including additions and dropping obsolete associations. Rebuilding the release takes minutes and avoids a second incremental merge algorithm. No daemon or network request runs on search. Keep an existing index open for one immutable snapshot only and reopen it after replacement.

Builds use a temporary file beside the destination, check bindings and relational integrity and install it atomically. Allow space for both copies and SQLite temporary files. Use a separate path outside `data/`. An unexpected archive checksum stops the import. Keep the pinned ZIPs even if the public URLs later change. To adopt a new edition, review its format, attribution, identifiers and joins, update the pins in [build.py](build.py), rebuild and repeat [validation](validation/README.md). Never substitute a live file for a pinned edition.

`verify` recomputes input and table digests, verifies the schema, provenance, foreign keys, source hashes and occurrence constraints. The table digests use primary-key order. For supplementary evidence join `completion` on target and `comparison` on analysis. Query `attestation` with EXISTS to avoid multiplying one reading by the number of supporting glossaries. Compare those across SQLite versions because physical database layouts can differ. Opening `Index` checks source partitions and schema without rescanning every derived row. For raw SQL, open read-only and use `current_target` or `canonical_target`, joining `hit` to `analysis` and `piece` to `alignment` separately to avoid multiplying results. See [schema.sql](schema.sql), [indexes.sql](indexes.sql) and the glossary tables in [oracc.py](oracc.py). Cite source, view, version, original and default hashes, pointer and slices, plus the ORACC project, archive digest and node or the MTAAC path and row ID. Integer row IDs are local to one build.

[Sources and alignment](SOURCES.md) · [Validation and measurements](validation/README.md)
