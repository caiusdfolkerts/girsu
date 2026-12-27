# Validation at f22104f

The current population has 18,409 documents, excluding three archival selections. The default index contains 1,382,627 fields across 24 kinds. 334,834 reproduce a dedicated selection and 239,158 can be located uniquely in wider citations. The remainder include 689,955 code-only fields, 50,864 nulls, 67,537 fields with no verified literal selection and 279 with competing locations. In particular 11,825 native component keys have no unit evidence of their own.

Of 957,143 imported ORACC words, 857,816 have a one-to-one match and 23,938 belong to 15,182 segmented groups. The rest are paired disagreements (26,272), lost or excluded (44,537), or unpaired (4,580). At least one exact or segmented group occurs in 17,662 documents. All 639,260 lemmatized words and 12,461 PSUs resolve to their own project entry, sense and form, including nodes with no accounting link. No COF occurs in the selected texts. The tests exercise one in P330548 elsewhere in the Ur III archive.

The full inventory groups 641,808 non-null expressions into 150,795 distinct pairs of field kind and spelling. There are 109,964 distinct strings across kinds. All 1,005,033 stored pieces, including those confined to one view, reproduce their original slices. The release suite checks every accepted group for complete sign correspondence and disjoint word ranges in each edition. Reusing the same group for multiple accounting fields is permitted.

The [administrative and spelling supplement](../CONVENTIONS.md) adds a separate measurement of explicit numerical annotation and an additional blinded review of 56 positions. The original measurements below use their original definitions.

## Written item designations

All 141,196 non-null item designations across 13,762 expressions reproduce their cited witness slices. There are 167,028 item slots and 116,151 distinct nonempty physical selections, of which 102,415 have complete contextual coverage. The following field counts partition the written subset, including marked evidence.

| Resolution | Fields | Of which marked |
| --- | ---: | ---: |
| Complete contextual coverage | 126,624 | 8,759 |
| Dictionary | 942 | 127 |
| Mixed | 1,186 | 105 |
| Partial | 3,307 | 1,226 |
| Ambiguous | 2,715 | 560 |
| Conflict | 4,799 | 753 |
| Unresolved | 1,623 | 1,037 |

134,060 designations (94.95%) have some direct contextual evidence. All pieces are covered for 126,624 (89.68%), including 117,865 (83.48%) with no marks. 109,506 (77.56%) have a single whole-expression contextual analysis. These counts overlap. A complete example occurs for 8,323 distinct expressions. The 480 designations linked to PSUs form a subset. None of these figures measures correctness. A dictionary-only candidate or supplemental morphological annotation never enters contextual coverage.

| Expression | Fields | Complete context | Distinct selections | Example to inspect |
| --- | ---: | ---: | ---: | --- |
| `sze-bi` | 5,281 | 5,242 | 2,503 | P100166 entry 43 has `še`, barley, morphology `~,bi` |
| `siki#-bi` | 420 | 420 | 4 | P109290 entry 15 preserves `atf:siki%23-bi`, `siki` and `~,bi`. All 420 require `--marked` for contextual search |
| `siki-gi` | 115 | 114 | 92 | P100888 entry 8 has its own citation form `sikigi` and OID `o0037927` |
| `siki mug` | 57 | 57 | 54 | P100965 entry 0 has separate contextual `siki` and `mug`. The master phrase `o0037915` is a dictionary match in 56 fields. P133008 entry 2 selects lines 7 and 9 |
| `udu` | 3,587 | 3,524 | 3,445 | P114836 entry 2 is classified `sheep_skin` |
| `GAN2` | 5,720 | 5,609 | 5,281 | P100166 entry 0 has `iku`, an area unit, alongside the accounting code `land` |

Entry numbers are zero-based. The first item pointer is `/entries/0/items/0/native_term_id`. For an occupational title inspect P100145 `/relations/0/value/native_term`. For the receipt in P100164 `/entries/0/action/type` the PSU `šu teŋ` belongs to the cited passage. The controlled action has no direct lexical designation.

The largest residual groups illustrate different causes. 537 `sze` fields have competing dictionary identifications, 280 `zi3` have dictionary evidence and 282 `[...]` are unresolved. Of 341 conflicts for `kasz saga`, 313 have a sign candidate. In P100888 entry 27 the full `tug2 usz-bar` supports a candidate against `{tug₂}uš-bar`. The isolated `tug2` at P108486 entry 7 item 1 cannot inherit a garment reading. Across all designations, 2,154 have sign candidates and 765 have determinative candidates. An apparent total in the two editions, `szunigin` and `šu+nigin₂`, illustrates why a sign match to a citation form cannot settle sense.

## Accounting and source checks

The default view has full contextual coverage on 125,845 of 149,429 mentions, 33,288 of 36,525 title slots, 15,616 of 21,772 item attribute slots, 4,969 of 130,707 action fields and 10,725 of 13,777 purpose fields. These denominators include nulls and controlled codes. Only 5,457 action fields have a uniquely located literal label. `--passage` provides a separate search of cited context for codes. Of the 26,182 written items coded `unclassified` in the default view, 22,380 have complete contextual readings. The canonical audit's 26,185 is a different view.

`accounting.py` selects twelve contextual fields per stratum from thirteen strata using a fixed SHA-256 rank and excluding previously selected sources. Strata include PSUs, titles, attributes, participants, actions, purposes, units, year formulae, relation labels, relation values, mentions, items and multiline labels. It adds one field from each of the ten supplemental ePSD2 texts. All 166 fields in 166 sources passed the mechanical checks, comprising 57 exact and 109 localized selections, 29 of them marked. The script compares the reader's field and witness, anchor and slice, raw CDL node and refs, compound links, spelling and full sense title. It bypasses the production extractor, CDL parser, line matcher and resolver, sharing the encoding key. It checks consistency of the imported links, including partial fields.

The supplemental test rereads all 3,281 CoNLL rows from 138 files, compares aligned group spellings and checks the scope and attribution of links. The manual evidence reaches 1,217 default fields in 64 sources and the external projection reaches 648 in 71. Eighty rows with `?` for segmentation remain in the source stream without producing a hit.

### Multiline fields

Comparing the original single-line lookup in `9450611` with `602b73f` adds 9,914 localized fields in 3,243 current sources. The added fields cite 7,141 distinct physical selections. Of the added fields, 9,280 have at least one contextual reading and 3,050 have all pieces covered. Of 39 newly localized titles, 24 have complete readings. Comparing all rows confirmed that every prior selection and reading survived. Only the field, piece and hit tables changed. Of those fields, 9,561 reproduce every cited span with explicit line breaks, 85 reproduce a unique run of complete spans in a wider citation and 268 match uninterrupted words across a line or face break. In P134603 two spans of relation 2 overlap. In P100855 relation 27 cites lines 64, 60 and 63, in that order. These combinations stay unlocalized. A word can still be found in the cited context.

Three independent computational reviewers saw the field text, cited ranges and the two transcriptions for 30 cases. They were given the literal selection rules. The software's choices, source IDs, classifications and lemmata were hidden. For each of six field kinds we took two explicit span selections and two continuous selections. Six controls tested reversals, gaps and omitted words. The draw used the lowest SHA-256 ranks within groups, distinct sources outside the three earlier draws, at most 42 numbered lines and 180 words per edition, and fields of at most 16 tokens. Six repeated judgments agreed.

All 24 proposed field selections agreed with the review. Five controls were withheld on both sides. The remaining one, P116065 (M23), crossed a lone `@reverse` directive. Allowing that face turn while preserving adjacency recovered 14 fields in 13 texts. A seal, envelope, blank line or intervening word still blocks a continuous match. The replay of M23 tests the correction on a known case.

The 24 original selections also test 54 within-line ranges against ORACC. The 49 proposed complete ranges agreed exactly and both sides withheld three. The reviewer recognized both remaining positions in P109464 (M27) despite `har` versus `HAR`. The index locates those positions but retains the conflicting readings, so neither counts as a fully matched range. A positional correspondence alone cannot justify transferring a lemma. See [the frozen comparisons](multiline-review.csv). The ranges in that file use one-based line and word numbers, inclusive, on each side. A dash means no complete range. The Girsu side uses physical lines and the ORACC side uses line ordinals.

## Blinded occurrence review

Four computational reviewers saw the two ordered transcriptions and the selected Girsu words, without source IDs, predictions, lemmata, accounting labels or selection groups. They identified a complete ORACC span or withheld a match. They compared names, quantities, neighboring lines, repeated passages and tablet sections. They allowed encoding, damage flags and segmentation differences. An incompatible reading, deletion, lost sign or proper subset of a word could not establish a match. The reviewers had no access to the matching code. These were model-based checks without specialist adjudication.

The first draw used `7bde003`, before the layout corrections. It sampled complete, single-line item selections from documents with at most 40 nonempty numbered lines and 180 tokens on each side. The baseline pool contained 70,733 distinct physical selections. Draw by fixed SHA-256 rank, using each source once across the four groups. The final group deliberately tests rejected proposals where the same spelling occurs somewhere in ORACC.

| First draw | Cases | Proposed span supported | Both withheld | Missed span |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 90 | 85 | 5 | 0 |
| Different word boundaries | 10 | 10 | 0 | 0 |
| Repeated spelling | 10 | 10 | 0 | 0 |
| Withheld despite same spelling | 10 | 0 | 7 | 3 |

All 105 accepted spans agreed exactly with the blinded readings. No case was indeterminate. The 24 independently repeated judgments agreed. The three misses were P317482 (a numbered blank), P110001 (opposite face order) and P128257 (several lines combined in the other edition). The current matcher recovers those three. Their successful replay tests the correction on known cases and supplies no independent accuracy estimate.

Comparing every ORACC and supplemental alignment before and after the correction found 323 additional accepted groups in 36 texts (318 exact and five segmented). No prior group changed location, match class or marking. The basis changed for 89 retained groups. A further 40 new disagreements and four unreadable groups stayed excluded. The identical lists on both faces of P110723 give no independent evidence for a swap. In P128257 the block with a repeated oil ration in only one edition still fails the full passage comparison.

Four fresh reviewers checked the other 33 affected sources. For each, take the new accepted group of lowest SHA-256 rank of `layout-v1|source|physical line|starting token`, and a separate control from new conflicts or unreadable groups when present. This follow-up covers words including numerals. All 33 placements agreed (21 changed line breaks, 11 blanks, one swapped face), all 14 controls were withheld and the nine repeated judgments agreed. None of these samples estimates corpus-wide accuracy or assesses the scholarly annotations themselves.

`blind-review.csv` and `layout-review.csv` preserve the original proposals, reviews and per-passage hashes. Physical lines start at one. Witness token positions are zero-based, end-exclusive. Reviewed ORACC line ordinals and inclusive word positions start at one. Three zeroes mean no match and three negative ones denote an indeterminate decision. The replay compares the same locations on every run. `--redraw` samples the available build afresh and can select different cases after a correction.

## Review with visible proposals

An independent computational review compared 138 proposed links in 138 distinct sources. All 138 had contextual support, with 0 indeterminate and 0 incorrect. There were 124 exact and 14 segmented links, including 27 links with editorial marks across both classes. Line pairing used parallel order for 75, matching runs for 24, bracketed gaps for 14, edges for 13 and renumbering for 12.

The review tests whether both passages point to the same textual occurrence. It cannot establish corpus-wide precision, recall, lexical or economic correctness, the validity of restorations, or the physical layout of the tablets. The selection deliberately emphasizes difficult cases. There was no specialist adjudication, and the proposed spans were visible during review.

### Selection

From current Girsu witnesses paired to ePSD2 admin/ur3, draw.py considers only exact or segmented proposals. It ranks candidates by SHA-256 of a fixed seed, group, source ID, physical line and starting token, retaining the lowest rank per source in each group. It takes the lowest remaining ranks in the following order, excluding all sources selected earlier.

* Three each for siki#-bi, siki-gi, siki mug, sze-bi, udu and GAN2. The first requires that exact witness spelling. The others use the alignment key. For siki mug the selected token is mug directly following siki, or the whole group if joined.
* Twelve each for repeated lines in a shifted or relabelled run, shifted token starts, shifted line ordinals, renumbered lines with different labels, bracketed gaps, edges, segmented spans, envelopes or seals, editorial marks, and unmarked parallel exact matches.

Group membership can overlap before sampling. The actual match and basis columns describe each proposal independently of its selection group. The sample covers textual occurrences, including numerals. It does not sample downstream accounting fields.

### Review

For each selected pair, compare the two written spans, the remainder of the line, and the preceding and following available lines. Check directives and expand context when labels differ or a copy competes. A distinctive shared passage or a repeat distinguished by its neighbors and position supports a match. An unresolved tie would be indeterminate. A competing occurrence clearly required by the passage would make the proposed match incorrect.

For P133140, ORACC r 6 starts the same nine lines as the tablet after the five envelope lines move to the beginning. For P340550, the second copy lacks an envelope label in ORACC, but its restored date at r 12–13 distinguishes it. Both judgments concern textual order only.

In review.csv, line counts physical witness lines from one, including directives. Both ranges are zero-based and half-open. The ORACC line reference identifies the source line, and first and stop count written words within it. In the generated passages, witness labels show the physical line followed by the printed number. ORACC passages display fragments when available, while form records the form used for alignment.

### Inline blank review

The revised line matcher compares an inline ATF blank with three ORACC placeholders. Redrawing the sample retained 137 passages unchanged. The P249065 link at witness line 21 still maps to the same reverse opening, but its basis changed from bracketed to parallel, so it left the bracketed sample. Its replacement, P128454 at line 18, follows the ba-ti line and ends with siki tug2 us2 szar3. The next line has 3(disz)-kam after tug2. ORACC opens a damage mark earlier on the sampled line without closing it, so the marked flag is conservative.

Separately, blank-review.csv records all 22 supplied additions across three other sources. All 22 were supported, with 0 indeterminate and 0 incorrect. P109151 supplied 16 matches including four marked words. P109907 supplied five, with geme2-bara2-si-ga distinguishing two occurrences of geme2-sze-il2-la. The last match follows dumu-ni-me after an earlier line omitted by ORACC. In P110280 both editions place 2(barig) on line 21′ following SIG7-a lu2-{d}ba-ba6. The next three witness lines are absent from this ORACC sequence. Neither the placeholders nor the words inside the ATF blank were among the 22 links. This supplementary set is excluded from the sample counts.

### Deleted copies

Repeated words can flank a scribal deletion. In P107116 `kusz udu <<udu>>` ends the first numbered line. In P116432 `sze <<gur>> gur lugal` has the live copy second. A remaining word is recoverable under this rule only when removing entire, individually bracketed deletions makes all surviving words match the paired line in order. The original witness, coordinates and deleted text stay intact.

Comparing the two alignment runs across all relevant witnesses found 21 new accepted positions in 21 documents, with no removal or reassignment. Both passages and their adjacent lines supported all 21 cases, recorded in deletion-review.csv. This targeted review and the blank review are separate from the sample. In particular P207569 cites the second live `zi3` on reverse 1, just before `kaskal-sze3`. For P320412 the second obverse line is distinguished by `5(disz)` instead of `2(u)`. A further guard requires the individual parts of each multi-token alignment group to remain consecutive and ordered even if an accounting field selects pieces out of physical order.

## Reproduction

Run from the Girsu root. The first suite uses miniature offline fixtures. The second enables the real-archive and pinned-database regressions, including the original reader tests. When adopting a new Girsu snapshot, rerun the audits and review the checkpoint-specific expectations separately.

```sh
db=../girsu-lexical.sqlite3
zip=../resources/epsd2-admin-ur3.zip
python3 -m unittest discover -s tests
GIRSU_ORACC_ZIP="$zip" GIRSU_LEXICAL_DB="$db" python3 -m unittest discover -s tests -v
python3 -m lexical --db "$db" verify
PYTHONPATH=. python3 lexical/validation/accounting.py --resources ../resources --db "$db" > ../accounting.csv
PYTHONPATH=. python3 lexical/validation/blind.py --db "$db" --draw > ../blind-cases.txt
PYTHONPATH=. python3 lexical/validation/blind.py --db "$db" > ../blind-comparison.csv
PYTHONPATH=. python3 lexical/validation/blind.py --db "$db" --layout --draw > ../layout-cases.txt
PYTHONPATH=. python3 lexical/validation/blind.py --db "$db" --layout > ../layout-comparison.csv
PYTHONPATH=. python3 lexical/validation/verify.py --archive "$zip"
PYTHONPATH=. python3 lexical/validation/draw.py --archive "$zip" > ../passages.csv
```

The passage verifier checks the 138 sampled proposals and the 22 blank and 21 deletion cases and prints the digest of the displayed passages. The last command redraws the sample from all eligible documents. Judgments are recorded separately and require reading the passages. The original draw used a compressed projection of the two sources. The earlier review reproduced the 137 retained passages from the original files. The replacement, the displaced proposal and the 22 supplementary links were checked against their original source records and archive members.

The upstream `python3 girsu.py verify` command reports a pre-existing checksum mismatch for `README.md` at f22104f. A separate comparison found no other mismatch in the 592 manifest entries. This release branch adds a README link and updates its manifest entry, the new lexical files and the aggregate sizes. All source partitions, indices and their recorded checksums are unchanged. Run `python3 girsu.py verify` for the whole checkout.

* Reviewed alignment module SHA-256 `14a64eca8686ef3ef6d7652421b754ca74d01ec446e846c568768e46e3bffd54`
* Masked item passages SHA-256 `12474018ab46574c19a35fd1bb96fa32949be2ada3738e7c7797f3f87028aca8`
* Masked layout passages SHA-256 `a42474a6c67d35c181e2c94deccea374c5e0cfd01f433ccd66657183b0d6aa0b`
* Masked multiline passages SHA-256 `3996549c3c4c7069b6ce274322e92561daeeb7bb765c382bce760ccc00b26998`
* Passage digest from verify.py `1648fbff6e071ed72f70d079331f7dd961fda9e3203c0b79ecffee6935e15f77`
* Full UTF-8 passages.csv SHA-256 with LF endings `c01933f3e938366f9d49e6d5924b846b98334c360f723daa629e40db795017b9`
* Full UTF-8 accounting.csv SHA-256 with LF endings `d89a3c7fd3b28b27f47c2fb99faf1f7068feb4b3ba5aa32188ceb3862f310203`
