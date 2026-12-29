# Consistency and source inspection

The baseline is commit `f22104f3deb148b2a05964afe0cff5b50e683e0d`. The screens cover all 18,409 selected current records there, including historically held material. They compare the underlying evidence records, before any public-view masking. The unit is a source ID, with each record bound to its stated original by hash and byte length. Different witnesses keep separate IDs even when their numbered text agrees.

The inspection files live under [maintenance/evidence/inspections](../maintenance/evidence/inspections). The [summary](../maintenance/evidence/inspections/summary.json) records the baseline screen counts. The [sample](../maintenance/evidence/inspections/sample.csv) fixes the draw, original hashes, record versions, physical line counts and selection strata. One JSONL row gives a source-specific reading check, exact lines, record pointers, result and reason. Each row concerns the assertion inspected, with no transfer of the result to a later revision.

## Reproduction

From the repository root with the [maintenance dependency](VALIDATION.md) installed, check the exact readings and regenerate the matched comparisons. Choose an unused path for the CSV.

```sh
python3 -m maintenance.inspections
python3 -m maintenance.comparisons --output /tmp/girsu-cues.csv
```

The [validation report](../data/VALIDATION.json) includes both summaries. The verifier checks the draws, line bounds, pointers and version chains, including superseded payloads. The judgments still require reading the source and interpretation together.

To reproduce the initial screens, use a checkout of the baseline as read-only input.

```sh
python3 maintenance/consistency.py /tmp/girsu-baseline \
  --root /path/to/baseline-checkout \
  --exclude maintenance/evidence/inspections/excluded.csv
cmp /tmp/girsu-baseline/sample.csv maintenance/evidence/inspections/sample.csv
cmp /tmp/girsu-baseline/summary.json maintenance/evidence/inspections/summary.json
```

## Sampling

The [exclusion list](../maintenance/evidence/inspections/excluded.csv) is the union of source IDs from two earlier inspection samples. It removes 994 sources from the draw, leaving 17,415. Hash the UTF-8 string `seed|source_id` with SHA-256 and sort by ascending hexadecimal digest. First reserve the lowest 40 under `girsu-v1.2-holdout-02`. This is a separate uniform draw without replacement. Keep those sources out of the 360 reading positions.

Pool partial records in one cell. Split complete records by legacy workflow cohort, numbered line count (up to 8, 9–20 or above 20) and presence of `#`, `?`, brackets or standalone `x` in the numbered text. Reconstruction origin takes precedence over self-finalization, followed by absence of a current decision and then the recorded work kind. These are historical descriptors, independent of present eligibility.

Give each occupied cell one position. For each additional position choose the eligible cell maximizing N/(n+1)², where N is the remaining cell population after reserving the holdout and n is its current allocation. Break ties in lexical order. Rank within cells using `girsu-v1.2-reading-02`, then order the selected sources with `girsu-v1.2-reading-02-order`. The sample CSV gives each cell's population and allocation for weighting.

The 360 targeted inspections yielded 180 supported readings, 148 qualified readings, 13 divergences requiring contextual comparison, 18 defects and one unresolved check. The distribution describes the selected assertions. Different sampling fractions, purposeful choices within documents and earlier exclusions limit inferences about prevalence. A divergence can be an editorial choice. A qualified reading retains the limitations recorded in its evidence.

Four successive groups of 40 provided fresh checks. Before each draw, [previous readings](../maintenance/evidence/inspections/prior_readings.csv) removed known overlaps from the remaining population. Fourteen of the original 40 reserved positions needed replacements. The [actual draw](../maintenance/evidence/inspections/holdout.csv) preserves all 160 positions. These checks yielded 50 supported, 56 qualified, nine divergent and 45 defective readings. Across the 520 inspections, the recorded follow-ups include 63 corrections, one clarification and three reconsiderations. Different selection and inspection procedures preclude an error-rate trend from these totals.

### Independent checks of the initial corrections

The [correction draw](../maintenance/interventions.py) excludes those 520 sources. It samples four different sources for each of 21 families, giving smaller families first choice and allowing each source only once. The four draws cover the family generally, a single change, the upper quarter by change count and another cohort where available. Positions are ranked by a family-specific SHA-256 seed. Each [assessment](../maintenance/evidence/interventions.jsonl) cites the transcription, a field before and after the change, and the effective default. The checker excludes the identified authors and reviewers of the sampled revision chain. AI readers found 68 supported and 16 qualified results. The draw tests for overcorrection, including loss of distinctions. It does not certify every change.

### Later source and correction samples

The [additional readings and checks](../maintenance/evidence/closeout/README.md) retain a separate checkpoint and the exact versions inspected. They include a restricted draw of 40 and 19 successive blocks of 40. Four different sources in each of 136 correction families were then checked for loss of distinctions against the original text, the prior field and the effective default. The 544 focused checks yielded 367 supported and 177 qualified readings. Five findings about surrounding fields led to two substantive and three minor corrections.

In a final draw of 40 from 4,568 sources outside documented earlier inspections and reviews, adjudication led to seven substantive revisions. Twelve more received citations to separately written units. A separate 36-source check covered all five units, including cases with a delayed `gur`. These observations refer to the specific versions and decisions in the inspection files. The [reproduction commands](../maintenance/evidence/closeout/README.md#reproduction) recover those versions from history.

## Matched comparisons

The [comparison code](../maintenance/comparisons.py) finds cues in the ATF before inspecting the representation. It compares all 18,409 original current sources with their latest selections under the same default policy. The 338 additions and 461 unselected sources are tabulated separately. Each row below counts cues with the indicated representation, including cases where context justifies a different treatment.

| Source cue and measured representation | Cues | Before | After | Mean gap between production routes, percentage points |
| --- | ---: | ---: | ---: | ---: |
| `ki …-ta`, source role | 6,077 | 6,018 | 6,054 | 0.42 → 0.24 |
| Same construction, person search key ending in `-ta` | 6,077 | 749 | 17 | 22.24 → 0.32 |
| Two-word `engar` line, general document party | 1,103 | 262 | 7 | 35.32 → 2.28 |
| Count and name-shaped word, general document party | 3,276 | 740 | 122 | 12.97 → 3.02 |
| Two-word `kiszib3` line, seal attribution | 3,043 | 2,454 | 2,908 | 10.88 → 4.09 |
| `szu ba-ti`, completed receipt | 3,817 | 3,589 | 3,802 | 5.53 → 1.04 |
| `zi-ga` or `zi-ga-am3`, multiple completed issues on the same cue | 2,996 | 876 | 156 | 18.62 → 7.50 |
| `sze-bi` document, completed grain receipt and receipt on a personnel rate entry | 1,295 | 43 | 1 | 3.47 → 0.14 |
| Numbered `gu4`, unclassified item | 2,077 | 242 | 356 | 2.79 → 4.41 |

Compare like document types and lengths (up to 8, 9–20 and over 20 numbered lines). Average each document's hit fraction within its group. For each pair of groups with at least five documents each, weight the absolute gap by the size of the smaller group. Comparisons by day, period before or from 25 October 2026 UTC, author and reviewer also match on production route. Baseline labels exist for 3,584 authorship assignments and 16,610 review assignments. A missing comparison means insufficient matched coverage. The results are descriptive and depend on the mixture of texts within each group.

## How to interpret the remaining differences

* A copied closing action can turn a list of personnel rates into apparent deliveries. Check what the receipt actually governs, distinguish detail from balance and recap, and preserve a common scope when explicit. P203946 retains a receipt on mixed personnel and barley entries. Its closing `i3-dab5` concerns the barley allocation, with workers as its basis. Do not count the workers as goods transferred or the repeated action as separate receipts.
* A counted word can designate an animal, product, institutional group or title. In the 3,276 count-shaped cues, person matches changed only from 2,790 to 2,788. The much larger change in document-party links chiefly concerns the role of a recorded person. A name in a purpose, journey, list or seal does not automatically identify a party to the whole document.
* The `gu4` difference grew. A designation can identify cattle without fixing sex, age or use. Retain the native wording and any supported qualifier. The [livestock checks](../maintenance/cattle.py) protect this distinction. A smaller gap alone would give no grounds for preferring ox.
* A dependent field can be held when a different field has competing assignments. Conversely, a recipient can be secure though completion remains open, as in P375059. In P142506 the next written expression survives a dispute about the preceding rate. The default still withholds an unsupported adopted amount.
* Written totals and computed sums can disagree. In P107183 the rates would give 137 sila3 under the stated assumptions. The written closing quantity gives 141. Shared unit conventions, an attractive balance or a more common reading alone do not license a correction.

### Reading cautions

In P464104 and P464106 the paternal names at line 7 survive as `lugal-{d}[...]` and `lu2-{d}nin-[...]` respectively. The two fragments belong to separate legends. In P120212 line 7 repeats the amount and unit of the first silver posting. The second silver reading depends on the explicit `ku3-babbar` on line 5.

P202272 and P320170 give eleven matching numbered lines under SEL 34-36, 265 no. 05. The first is marked as an envelope, the second as a tablet. Both report 48 gur of barley on the royal standard. They are separate source records. Whether they document independent amounts remains open. Check the original witnesses and the scope of any calculation before combining matching records.

## Baseline corpus screens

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
