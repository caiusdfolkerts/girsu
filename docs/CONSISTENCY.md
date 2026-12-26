# Consistency and source inspection

The baseline is commit `f22104f3deb148b2a05964afe0cff5b50e683e0d`. The screens cover all 18,409 selected current records there, including historically held material. They compare the underlying evidence records, before any public-view masking. The unit is a source ID, with each record bound to its stated original by hash and byte length. Different witnesses keep separate IDs even when their numbered text agrees.

The inspection files live under [maintenance/evidence/inspections](../maintenance/evidence/inspections). The [summary](../maintenance/evidence/inspections/summary.json) records the baseline screen counts. The [sample](../maintenance/evidence/inspections/sample.csv) fixes the draw, original hashes, record versions, physical line counts and selection strata. One JSONL row gives a source-specific reading check, exact lines, record pointers, result and reason. Each row concerns the assertion inspected, with no transfer of the result to a later revision.

## Reproduction

Run from the repository root with Python 3.11 or later. Use an existing checkout of the baseline as the read-only input for the historical screens.

```sh
python3 maintenance/consistency.py /tmp/girsu-baseline \
  --root /path/to/baseline-checkout \
  --exclude maintenance/evidence/inspections/excluded.csv \
  --inspections maintenance/evidence/inspections
cmp /tmp/girsu-baseline/sample.csv maintenance/evidence/inspections/sample.csv
cmp /tmp/girsu-baseline/summary.json maintenance/evidence/inspections/summary.json
python3 -m unittest discover -s tests -p test_consistency.py
```

The current reader can check the pinned inspections directly, resolving superseded payloads through the historical index. For a final check on the 40 reserved sources, add `--current-holdout`. This writes `holdout.csv` with the same positions and original hashes, binding the contemporary version of each selected record. All stratum and size fields retain the baseline draw. The script stops on a changed witness.

```sh
python3 maintenance/consistency.py /tmp/girsu-inspection \
  --frame maintenance/evidence/inspections/sample.csv \
  --inspections maintenance/evidence/inspections \
  --current-holdout
```

The verifier checks unique source IDs and draw positions, exact source and record bindings, line bounds and pointer resolution. It reports uninspected positions. The reading decisions still require examination of the original and the claim in context.

## Sampling

The [exclusion list](../maintenance/evidence/inspections/excluded.csv) is the union of source IDs from two earlier inspection samples. It removes 994 sources from the draw, leaving 17,415. Hash the UTF-8 string `seed|source_id` with SHA-256 and sort by ascending hexadecimal digest. First reserve the lowest 40 under `girsu-v1.2-holdout-02`. This is a separate uniform draw without replacement. Keep those sources out of the 360 reading positions.

Pool partial records in one cell. Split complete records by legacy workflow cohort, numbered line count (up to 8, 9–20 or above 20) and presence of `#`, `?`, brackets or standalone `x` in the numbered text. Reconstruction origin takes precedence over self-finalization, followed by absence of a current decision and then the recorded work kind. These are historical descriptors, independent of present eligibility.

Give each occupied cell one position. For each additional position choose the eligible cell maximizing N/(n+1)², where N is the remaining cell population after reserving the holdout and n is its current allocation. Break ties in lexical order. Rank within cells using `girsu-v1.2-reading-02`, then order the selected sources with `girsu-v1.2-reading-02-order`. The sample CSV gives each cell's population and allocation for weighting.

The 360 targeted inspections yielded 180 supported readings, 148 qualified readings, 13 divergences requiring contextual comparison, 18 defects and one unresolved check. The distribution describes the selected assertions. Different sampling fractions, purposeful choices within documents and earlier exclusions limit inferences about prevalence. A divergence can be an editorial choice. A qualified reading retains the limitations recorded in its evidence.

## Corpus screens

Each generated table can be joined on source ID to `structure.csv`, which records the exact hashes, cohort and counts of lines, entries, measurements, dates, mentions, relations and qualifications. `items.csv` holds 141,196 occurrences with a native term ID, a type and the source path. These counts concern recorded designations and exclude items with no native term ID. Repeated lexical designations can support different readings depending on their use.

`pairs.csv` groups nonempty sequences of numbered ATF lines after removing numbering and normalizing space separators. It preserves line boundaries, spelling and editorial marks, and includes numbered seal or envelope text. The exact pass found 54 groups with 180 sources and 1,184 pairs. The largest group has 46 witnesses. The near pass replaces leading numeric coefficients before parentheses, compares multisets of lines, and requires at least four shared lines and 80% multiset Jaccard similarity. A candidate needs a shared normalized line of at least three tokens occurring in 2–64 sources. The resulting 52 near pairs are a bounded search. Differences compare the distributions of recorded codes and counts, independent of local identifier order.

For example, P226242 and P226244 have the same eight numbered lines of RIME 3/2.01.02.10. Both record the royal construction purpose and divine beneficiary. One uses eight entries, while the other uses one, with a different representation of the epithet and house affiliation. P110365 and P131170 share six bread allocations. Their day numbers differ, and P131170 also has a sheep and travel clause. These examples show why the review must include the complete individual witness.

`formulas.csv` records full-line matches for a narrow set of unmarked formulas. The role test asks whether any mention anchored on that physical line has the expected participant or place role anywhere in the record. For example, 6,018 of 6,077 `ki …-ta` hits carry a source role and 2,900 of 2,957 `giri3` hits carry an intermediary role. The seal formula has no single required role. The test measures co-occurrence, leaving the correct bearer and attachment scope to source inspection.

`scope.csv` contains four review signals.

| Signal | Rows | Sources | Evidence tested |
| --- | ---: | ---: | --- |
| Written calculation | 36 | 18 | A calculation entry cites a term on a line beginning with a recap or comparison marker. |
| Shared terms | 157 | 49 | Multiple measurements repeat the same ordered, nonempty term-evidence sequence. |
| Unmatched numeral | 34 | 22 | A complete record has a leading numeral on a line without term or date evidence. |
| Closing date | 3,139 | 375 | A measured non-calculation entry lacks a documentary link to the single closing calendar or a descendant. |

The date screen requires a cited month or year line and a calendar anchor within three physical lines of the last numbered line. It follows `base_ref` transitively. Separate events, period captions, subsections and local date roles require individual assessment. The numeral screen uses physical line coverage, so a present anchor can still omit a term. Repeated impressions or copied envelope text can explain unmatched lines, as in P112405. A rate and an amount can legitimately share terms. Written subtotal clauses such as those in P103863 and P109981 warrant checking whether the transcription supplies the quantity directly. P115131 illustrates the different problem of a closing month without a documentary attachment on the preceding food entries.
