# Reading the graph

The graph provides one default reading of each source. `Graph.record`, `pointer`, `research_value`, `research`, `search`, `search_all`, `search_page`, `connected`, `neighbours`, `typed_nodes` and `typed_relations` all use that same precomputed reading. Where the default policy cannot select a branch, its target is held null. Ordinary queries neither offer a second competing reading nor search rejected alternatives as if they were accepted facts.

The selected records preserve source-local structures and native vocabulary. Revisions can change a reading, role, scope or classification. Check the [data dictionary](DATA_DICTIONARY.md) for field meanings and [review evidence](REVIEW.md) for decisions on specific versions.

## A value and its qualifications

`research_value(source_id, pointer)` returns one `value` together with its source ID, original record `version_hash`, original witness hash and exact pointer. It also returns the separate hash of the materialized default record. The reader checks the release policy fingerprint in the default index.

The accompanying `qualifications` identify the applicable targets and their reasoning and evidence references. The `branches` annotations retain decision status, targets, evidence and option pointers, dependencies and applicable hashes. Diagnostics and coverage metadata describe what the bounded policy did; they do not certify that it understood every statement in the source.

Despite its name, `branches` includes qualification-only annotations as well as identified choice sets. Each annotation distinguishes these with `is_identified_branch` and `annotation_kind`. `identified_branch_count` counts actual identified branches; `qualification_annotation_count` counts the other annotations. `has_branches` is true only when the identified count is positive. `has_ambiguity` is broader: it is true when the scope contains any preserved annotation or an applicable qualification marked ambiguous or unresolved.

Field access recalculates these counts and flags from overlapping targets and applicable qualifications. A selected branch can remain qualified, and a field can have `has_branches:false` but `has_ambiguity:true`. Well-supported qualifications can also exist without either flag. Neither flag measures probability or certainty. A qualification attached to another field or a linked object does not automatically qualify the field being read.

When an actual evidence field lies beneath an ancestor held null in the default, `research_value` returns null with `value_status='null_due_to_unresolved_ancestor'`, the ancestor pointer and the applicable context. It does not turn a misspelled path into a null field: invalid source paths still fail. Strict `pointer` traversal can raise an error beneath a null ancestor; use `research_value` when you need the annotated result.

## What the default policy can establish

A source may describe a reading as ambiguous, unresolved, restored, queried or well-supported. The default policy asks a separate question: can its supported rules establish a preference? `machine_reason_not_established` means that the machine did not establish one. It does not mean that the ancient text or its interpreter offered no reason.

The policy evaluates structured alternatives and a limited set of explicit retention instructions. Count identified branches separately from qualification annotations. Several decisions can affect one source, and one decision can affect several fields.

An annotation marked `source_qualified_not_machine_resolved` records ambiguity without a recognized choice set. Read its named targets and reasoning. The annotation alone does not establish a machine choice or require erasing intact fields.

Neither a single recorded option nor its position in an array is enough to select it. Coarse support labels, source IDs and mechanical edition priority are not selection rules either. A correlated option must be justified as a whole. Unproved dependencies, conflicting or overlapping bundles and joint-world constraints fail closed. A selected restoration keeps its original marks and its dependence on the evidence.

Held targets become null in the default; their source values and candidate bundles remain available through advanced evidence pointers. A qualification without a machine selection does not justify erasing unrelated intact values. Missing optional fields, explicit nulls, empty collections and zero continue to mean different things.

## Three examples

### P102673: a restoration is not an arithmetic correction

The restored counts 1, 1, 2, 2 have numeric evidence anchors checked against the exact bound original. They support the encoded conditional schedule of 177, rather than just the readable-details subtotal of 171. The difference of six does not itself prove those readings; their textual support is independent of whether they balance the account.

The written principal remains 217, with its discrepancy of 20. Calculated paths totaling 237 remain diagnostics. The policy does not replace the principal to reduce discrepancies, force two accounts to agree or supply missing people and events.

### P105740: a held title and a supported count

The seal gives `sza3-[tam]` and an editorial note records `di-[ku5]`. The former suggests an administrator, the latter a judge. Qualification `q12` preserves both readings. The default retains `sza3-[tam]` at `/relations/4/value/native_term` and holds `/relations/4/value/code` null. The restored owner’s search form is separately held under `q7`.

The tablet records one sheep in each of two postings. The envelope gives two. Membership `membership1` connects the two tablet amounts to the envelope total. Count two sheep at either level. The unresolved seal title does not prevent this comparison.

### P204204: an unclassified code can still carry an interpretation

In P204204 the default retains the queried native title `di?-ku5?` with coarse code `unclassified`. The primary reading suggests a judge, outside the specific title codes. The edition’s `ensi2` remains a separate editorial alternative. The two records illustrate why the native wording, code and qualification each matter.

## Quantities and calculations

Numbers are exact rational strings, such as `"1/2"`; null is never zero. Written expressions preserve term order, native units, unknown positions and editorial deletions. A measurement's subject, function, dimension, components, standard, population and time basis are distinct fields.

A native vector keeps unlike unit components separate. A standard label does not supply a conversion factor. A rate denominator is not the total population, and an absent time basis does not mean “per day.” Relative-work equivalents are not automatically observed hours. The foundation computes no cross-document grand total.

Explicit canonical recipes retain their calculation or reconstruction mode and their ordered dependencies. When a default decision changes a premise, an affected derived cache must be recomputed from supported default premises or held null. Its old result is not a fresh observation. Complete, partial and unresolved memberships must remain distinct, and repeated representations or overlapping operand scopes must not be counted twice. Default diagnostics report recomputation and withholding; preserved cached accounting artifacts remain advanced evidence rather than newly established default consequences.

## Connections and identity

Containment, source-local assertions and documentary connections serve different purposes. JSON containment says that one object is stored inside another; it does not establish historical identity or transfer every property from parent to child.

Source-local assertions include participant roles, kinship, titles, affiliations, seal ownership, local coreference, membership, summaries and balances. Their endpoints, evidence and scope remain explicit. Multi-party assertions retain typed incidences. Entries can represent postings, captions or recaps. Mentions count written occurrences.

A role belongs to an attachment. Check the referenced kind before counting people or places. An intermediary can appear in several postings under one shared clause. A repeated name can have separate occurrences on a tablet and seal. A place of reference need not be the destination of a movement. For a quantity, follow `subject_ref` rather than assigning the figure to every named object in the entry.

Documentary and vocabulary connections support retrieval through witnesses, exact shared native terms and controlled concepts. Equality at that level does not merge people, events, physical goods, standards or instants across sources. A local ID such as `m1` is unique only within its record. Supported local kinship and coreference are preserved; later global identity reconstruction is outside this release.

Default connectivity is rebuilt from default objects and references. An endpoint held null must not leave an asserted edge to its rejected source value. Candidate branches and historical convention edges remain evidence-only. Stable node keys are `(source_id, original record version, pointer)`; node indices are local to a presentation. When a source target lies beneath a null default object, the graph reports that disposition rather than inventing an endpoint.

## Native labels and dates

An unclassified relation preserves a `native_label` with its endpoints and evidence. Some labels are explanatory English. Inspect the cited span for the source wording. Fine distinctions in native items, titles and units can survive a coarse classification or a held code.

Calendar formulas, months and days, relative dates, intervals, durations, occurrences and applicability roles are separate structures. A seal ruler, oath ruler, reference year and body date are not automatically parts of one chronological assertion. Equal calendar descriptions do not establish the same historical instant. The release invents neither an absolute chronology nor missing date components.

## Searching and checking evidence

Search performs literal, case-insensitive scalar retrieval over the default. It does not normalize synonyms, transliterations or identities. Ordinary scalar search excludes reasoning, qualifications and branch-evidence metadata, so an alternative mentioned only in explanatory prose is not returned as an asserted default fact. That material remains available through explicit evidence inspection.

`search_page` limits work by sources and matches. Keep its exact cursor: it binds the release, query, population and position. An empty page can precede later matches. Only `exhausted` or a null next cursor establishes completion; a limited result is not a population denominator.

Evidence coordinates bind the exact original SHA, not whichever witness happens to be named registered or canonical. Physical lines are one-based. Token bounds and optional Unicode-code-point subtoken bounds are zero-based and end-exclusive. Qualifications lead to reasons and evidence anchors, but repeated citations of one anchor are not independent observations.

Use advanced `inspect` to compare the default with its selected evidence. A child introduced beneath a restored object can have `default_pointer_exists:true` and `evidence_pointer_exists:false`. A pointer missing from both representations still fails. For an earlier version, check `predecessor_link` and use `resolve_record_pointer` with the exact hash and `include_history=True`. Review decisions apply to the version cited. See [provenance](PROVENANCE.md) and [review evidence](REVIEW.md).
