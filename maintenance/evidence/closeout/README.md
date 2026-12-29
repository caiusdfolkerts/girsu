# Source readings and correction checks

This evidence continues the [initial inspections](../../../docs/CONSISTENCY.md) from the unpublished checkpoint `e000b367fd3edccefa36da26b50bd276ebc6491f`. Each reading applies to the recorded witness, version and question. For example, a reader can support the distinction between two quantities while finding a missing qualification elsewhere in the record. The readings are AI assessments. The [review ledger](../../../docs/REVIEW.md) records the separate decisions required for research revisions.

## Source samples

* The [12 controls](controls.jsonl) checked earlier unchanged sources. The recorded frame had 3,253 eligible sources. The [draw](draw_controls.py) reproduces the 14 prior targeted inspections skipped before filling those 12 positions. Four readings were supported and eight qualified.
* The [restricted discovery draw](discovery/README.md) examined 40 sources outside the earlier review and inspection sets. The [successive readings](outcomes/README.md) instead used the first 760 positions in a fixed order of the full current population, in 19 blocks of 40. They include previously inspected sources. Corrections continued between blocks.
* The [last draw](fresh/draw.jsonl) used a [fixed rule](fresh/protocol.json) and a [frozen population](fresh/freeze.json). Of 18,747 current sources, 14,179 had exclusions for earlier inspections, formal review or other documented prior use. The first 40 of the remaining 4,568 by seeded hash were read without replacement. [The notes](fresh/resolved.jsonl) keep the source-first expectations, initial assessments, adjudications and subsequent versions separate. Fourteen were supported, 19 qualified, three divergent and four flagged as defects. Seven received substantive revisions after adjudication, including two divergences and one qualified reading. Twelve more received literal unit citations and 21 were retained. [One proposal](fresh/returned.jsonl) was returned before its replacement was accepted.

The last draw tests an intentionally restricted population before those corrections. The different samples and eligibility rules do not support pooling the results, estimating a final corpus error rate or assuming steady improvement.

## Checks of large corrections

The [correction frame](inspections/frame_checks.py) groups 341 amendment types into [136 families](inspections/families.py). It reconstructs the eligible source and family pairs from the ledger through the [inspected versions](inspections/cut.json). The [draw](inspections/draw.jsonl) takes four distinct sources per family, starting with the smallest families and using each source once. It seeks a general example, a single change, a high change count and a different production cohort where available.

Readers recorded expectations from the source before examining the original field, edit and effective default. The [544 readings](inspections/readings.jsonl) supported 367 targeted changes and qualified 177. Five [additional findings](inspections/decisions.jsonl) concerned surrounding evidence or explanations. Two required substantive corrections to the scope of a supplied amount and a restored parent. Three concerned a date explanation, a bread citation and a reason in the change ledger.

The later [unit citations](../unit_citations.jsonl) have a separate [draw and checker](check_unit_readings.py). The frame groups additions by unit, adjacency and whether the measurement also needed the citation. It excludes the 544 and the last 40, then takes three distinct sources from each of 12 groups. The [36 readings](unit_readings.jsonl) supported 34 citations and qualified two cases of separated `gur`. These checks concern the written sign for an existing operand. They do not establish the underlying quantity independently.

In the earlier [intervention notes](../interventions.jsonl), the intact comparison name in P108616 is on physical line 8 (`m30`, `ev87`). The reference to line 13 is to a comment. The restored and damaged occurrences at lines 69 and 76 remain distinct. The historical note is preserved verbatim.

## Reproduction

From a clean release checkout with the [maintenance dependency](../../../docs/VALIDATION.md) installed, make a detached checkout of the checkpoint in a new directory. A Git bundle with the release history supports this offline.

```sh
git worktree add --detach ../girsu-checkpoint e000b367fd3edccefa36da26b50bd276ebc6491f
evidence=maintenance/evidence/closeout
python3 -B "$evidence/draw_controls.py" .
python3 -B "$evidence/reading_status.py" .
python3 -B "$evidence/check_readings.py" ../girsu-checkpoint .
python3 -B "$evidence/check_unit_readings.py" .
```

The checkers replay draws and check hashes, line ranges, record pointers, version chains and recorded decisions. The controls and status report identify historical bindings. Software cannot verify reader independence or decide whether a reading is philologically correct.
