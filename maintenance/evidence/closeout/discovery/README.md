# Restricted discovery inspection

The 40 sources in holdout.csv were drawn from the eligible current records at e000b367fd3edccefa36da26b50bd276ebc6491f. The rank uses the seed `girsu-1.2-e000b36-outcome-01`. The exclusions are the baseline sample, holdout, intervention, control, prior reading, exclusion and review IDs. The CSV's `holdout` label is the original draw label. This restricted discovery set is separate from the full-frame outcome blocks.

Each reader's source-first notes appear in readings/*.source.txt. The paired JSONL preserves the initial observations, physical line ranges, pointers into the inspected canonical version and original assessment labels. Nine were supported, 22 qualified, one divergent, six flagged as defects and two unresolved. These are inspection labels for the selected records.

## Follow-up

The five pairs in selections.jsonl and decisions.jsonl record the exact independently reviewed submissions. Four address initial defect flags. P101707 withholds the unit of the lost operand and qualifies the paired axes. P131480 carries the native standard to the recap and assesses the supplied title. P380325 holds the unreadable subject class. P108503 revises the field, calf, recap and closing year links. The fifth, initially unresolved P380364, retains Lu-saga as intended recipient with q4 now targeting link4. Its review also covers the damaged amount and native designation.

P316072 received a jurisdiction amendment linking rel9 to rel8 for the office and place at lines 16–17. The changes to P110426 concern month names. The named object amendment on P109071 concerns the boat. These changes leave the readings discussed below in place.

## Closeout decisions

**P110426, retain.** The initial defect flag concerned the boundary between the personal name and the designation on line 18. The sequence {d}nin-mar{ki}-ka occurs before dumu ur-im-nun in P108613 line 41, before i3-dab5 in P108471 line 104 and before engar in P108410 line 20. Compare kiszib3 al-la lu2-gesztin in P116766 line 10 and a-hu-szu-ni lu2-gesztin in P108466 line 390. These usages support a local personal name followed by a designation in the receipt clause. Final -ke4 need not make the designation a separate name. This judgment concerns the local occurrence and leaves identities across documents open.

**P109071, retain.** The initial reader left the name or predicate question unresolved. The line 7 sequence kiszib3 ba-na-ti also occurs in P110579 line 7 and follows a quantified bread expression in P109966 line 28. Compare ki ba-na-ti-ta in P123066 line 6, P206143 line 7 and P380268 line 6. These parallels support the personal reading in the seal attribution. The separate legend remains distinct. The judgment concerns this occurrence.

The closeout decisions postdate the original readings. parallels.jsonl binds the cited lines to the exact baseline record and witness hashes. ba-na-ti.jsonl preserves the earlier comparative extract with source ID, line, numbered tokens, indexed mention, action, role and adjacent physical lines. The indexed fields describe the earlier extraction.

## Verification

Run [the reading checks](../README.md#reproduction) from the release root.

The checker reproduces the restricted order, validates bindings and locators, and checks the cited lines, preserved readings and later review records. map52.json records the 21 changed discovery heads at the working checkpoint as triples of original version, candidate version and witness hash. The checker requires those versions and the five reviewed submissions in the release ledger, whether current or historical. The remaining 19 records had the original head at that checkpoint. The release may contain later descendants.
