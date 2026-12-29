# Progressive source readings

The first 760 positions in a fixed order of the 18,747 current source IDs at `e000b36` form 19 disjoint blocks of 40. The order uses SHA-256 of the fixed seed, a vertical bar and each source ID. The original 80 positions and the full order have separate checksums. Previous inspections and changes remained eligible. The earlier discovery draw and intervention checks are separate.

AI readers were asked to write expectations from the full transliteration before comparing it with the inspected record and its research default. They checked both missing and unsupported claims. The initial assessments were 181 supported, 387 qualified, 38 divergent, 131 defect and 23 unresolved. Each document then received one disposition at the highest impact identified. A substantive issue could concern a missing link, a misleading search boundary or a numerical claim. Minor findings include isolated wording errors. A retained reading can preserve uncertainty.

## Results at each inspection

“Flagged” counts initial defect assessments. Retain, minor and substantive are the adjudicated counts. “Changed” counts distinct versions at adjudication, including 27 retained and 10 minor cases as well as all 156 substantive cases. Four minor findings had no version change then. Of 193 changes, 172 were direct successors. The next two columns count changes reached through intervening versions and changes on another branch. The verifier also reports `later_changed` for each block. This compares the release version with the adjudication version, using the inspected version when no successor was recorded. It can overlap any decision column.

| Block | Flagged | Retain | Minor | Substantive | Changed | Indirect | Replacement |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 8 | 27 | 1 | 12 | 12 | 0 | 0 |
| 2 | 12 | 27 | 0 | 13 | 13 | 0 | 0 |
| 3 | 9 | 29 | 0 | 11 | 12 | 0 | 0 |
| 4 | 6 | 32 | 1 | 7 | 7 | 0 | 0 |
| 5 | 6 | 33 | 0 | 7 | 8 | 0 | 0 |
| 6 | 5 | 30 | 1 | 9 | 10 | 0 | 2 |
| 7 | 13 | 24 | 4 | 12 | 14 | 0 | 5 |
| 8 | 7 | 30 | 1 | 9 | 11 | 0 | 5 |
| 9 | 13 | 27 | 1 | 12 | 17 | 0 | 2 |
| 10 | 3 | 32 | 1 | 7 | 14 | 0 | 0 |
| 11 | 3 | 36 | 0 | 4 | 5 | 0 | 0 |
| 12 | 5 | 27 | 2 | 11 | 22 | 3 | 0 |
| 13 | 6 | 33 | 0 | 7 | 7 | 0 | 0 |
| 14 | 7 | 33 | 0 | 7 | 8 | 0 | 0 |
| 15 | 10 | 30 | 0 | 10 | 10 | 0 | 3 |
| 16 | 1 | 36 | 2 | 2 | 5 | 0 | 0 |
| 17 | 7 | 34 | 0 | 6 | 8 | 0 | 0 |
| 18 | 7 | 33 | 0 | 7 | 7 | 0 | 1 |
| 19 | 3 | 37 | 0 | 3 | 3 | 0 | 0 |
| All | 131 | 590 | 14 | 156 | 193 | 3 | 18 |

Corrections continued between blocks. The combined counts describe these inspections and cannot estimate a final corpus error rate. The readings confer no production approval. Checksums cannot establish reading order, identity or scholarly correctness. Comparing normalized reader labels with available author and review labels in the checked histories found elm at position 7 on P108476 (later). Earlier and later refer to recorded version ancestry. One earlier approved P113479 draft has no separately retained author label.

## Reproduction

Run [the reading checks](../README.md#reproduction) from the release root. The optional count and evidence digest must equal 19 and `3878cbe93aebd546203bdcd3ce6cb6d74841e2849bcc8d7c77aee1c2de2946e3`.

- `resolved.jsonl` contains the expectation, initial assessment, line and field locators, decision, explanation, inspected hashes and any successor. `blocks.jsonl` fixes the ordered draws, reconstructed packets, readings, explicit dispositions and resolved rows.
- `prior_drafts.jsonl` binds eight earlier approved drafts to their review decisions. `selected_steps.jsonl` supplies 21 superseded steps needed to reconstruct working versions and their prerequisites.
- `earlier_findings.jsonl` fixes 23 historical diagnostics on four exact versions. Two applied to the adjudication version of P203216, three and sixteen to the inspected versions of P108658 and P108481 respectively, and two to an earlier step for P120657. Each current sampled record must pass publication.
- `earlier_signs.jsonl` preserves eight additional diagnostics on three inspected versions under the later literal unit citation check. They concern P116417, P135699 and P378231. They are checked separately so the original findings remain reproducible.

The verifier checks witness bytes, ledger continuity, version membership, pointers, inspected defaults, block commitments and superseded diagnostics. It pins adjudication counts and transitions. It reports each non-direct transition by rank, ID and relation, all initial and adjudicated counts per block, normalized reader-label matches and a digest of the 760 ordered ID and release hash pairs. Comparisons with the final selection depend on the verified release.
