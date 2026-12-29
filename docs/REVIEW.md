# How to read review evidence

A source can have an accepted decision, a later withdrawal and an open review at the same time. Match the source ID, record hash and original hash first. The selected version can change while a decision remains valid evidence about its original target. The original here is a saved transcription. Neither an archived pipeline decision nor a new review constitutes independent human collation of the tablet.

## Baseline and overlap

At release `f22104f`, the 18,409 selected versions included 1,135 awaiting review. All 1,135 had a paused audit. The 2,532 paused audits also included 1,397 accepted versions. The 77 revoked deliveries included 43 of the 62 blocked versions, 27 researching and seven requiring correction. There were 623 authorized author self-checks with no separate current decision. Together these five categories covered 3,251 different versions. Another 23 had other unresolved review states, including one accepted record with a matching unverified audit, five pending acceptance with earlier unverified anchors, three in review and 14 researching.

Only an audit whose anchor matches the examined version applies directly. A prior unverified anchor is still worth tracing. Of 1,155 partition histories, 26 had cleared audit status. Ten of 13 recovery holds had exact resolutions. P112859, P112877 and P116040 retained earlier holds without corresponding resolution fields. The 91 reconstruction origins and 848 equal author and reviewer labels on active finalizations describe provenance. Label equality can follow a reviewer repairing a predecessor. Neither fact alone decides the scientific merits of a record. The original status columns remain available in the source ledger.

## Outcome in 1.2.0

The [assessment checker](../maintenance/assessments.py) reconciles the overlapping queues once per source. It also examines other unresolved states, partial readings, additions and sources with new decisions or research revisions.

| Evidence supporting the disposition | Five original queues | All cases including these queues |
| --- | ---: | ---: |
| New whole-source review | 2,455 | 5,117 |
| Retained historical acceptance | 730 | 730 |
| Blocked on missing evidence | 66 | 96 |
| **Distinct current sources** | **3,251** | **5,943** |

Of the 5,943 cases, 1,553 have an assessment on the selected version itself. For the other 4,390, a reproducible encoding revision intervened. The checker identifies the exact assessed predecessor. A change to the scope of a missing passage prevents automatic reliance on the earlier gap finding. The 96 blocks concern existing partial interpretations. The [175 drafts without current selections](COVERAGE.md) are counted separately.

Across all versions, 9,845 new AI decisions comprise 5,757 sound assessments, 3,728 requests for correction and 360 blocks. A returned proposal and its successor have separate histories. These counts therefore differ from the source counts. The original delivery, audit and review flags remain in the ledger.

## Recovering the local partition

The historical table [partition.jsonl.gz](../maintenance/evidence/reviews/partition.jsonl.gz) contains 1,460 decisions on 1,452 versions. Its `current` and `latest` refer only to the baseline above. Filter by exact source and version before using it. In particular, a previous acceptance can be followed by a request for correction on the same bytes. The table keeps seven such multiply decided baseline versions. Six ended in correction requests and one in acceptance.

Of the 1,135 awaiting review, 1,129 had local partition holds. Twenty of these had no retained decision on their baseline version. The other six awaiting review were in a separate old-source audit. For 1,109 with a matching saved decision, the latest local disposition was acceptance for 696 and correction requested for 413. Of these 413, 131 had later accepted candidates with intact version chains. Their chains contain 13 intermediate records in addition to the baseline and final candidate. The remaining 282 had no such accepted successor in this recovery. These are historical outcomes. None automatically authorizes a new selection, resolves a hold or overrides later evidence.

[Calibration and chain evidence](../maintenance/evidence/reviews/calibration.json) preserves the two reviewer contexts and their original canary adjudications. Each passed the sound case on the first attempt and the defective case after specific feedback. Adjudication preceded the archived decisions. The archive identifies an author distinct from the final reviewer on each reviewed version. It supplies no guarantee that these reviewers were blind to earlier submissions or free from shared mistakes.

The recovery checked the exact original and record members against SHA-256 and length, decision and finalization payloads and reviewer labels, the three literal whole-review flags, findings, version chronology and historical selection. It checked the original member even where the checks object lacked an explicit hash. This accounts for 143 latest decisions, of which 128 were acceptances. Twelve latest decisions and four successor acceptances had a batch still marked claimed when captured. Those finalizations survive as historical evidence with the batch state visible. Mechanical report hashes are references to the original reports where recorded. Local filesystem paths, queue credentials and lease state are omitted.

## New reviews

A reviewer reads the entire bound transcription, checks the complete structured interpretation against it in both directions and follows each qualification to the actual field, evidence and reasoning. For corrections, compare the affected claims and dependencies with the preceding version and retain whole-source responsibility. See the [review instructions](../prompts/REVIEWER_QUALITY_AND_OUTPUT.md). A source-first inspection of an individual claim in a reading sample is a different task and cannot supply whole-source acceptance.

The `data/reviews` table holds fresh version-specific decisions. Each reviewer supplies an explicit disposition, scope and assessment. A sound decision requires a complete record and all three checks. A correction requires specific evidence, pointers, material effect and a supported repair. A blocked review identifies unavailable evidence or unfinished scope. A changed record requires a new decision. Mechanical validation accompanies scientific review separately.

Some repairs preserve an unavoidable gap, such as a covered reverse. A reviewer can record `external_gap_only` when the entire supplied transcription and interpretation have been assessed and the only remaining obstacle is missing evidence. These findings name each gap by its exact pointer and cite lines from its evidence. Such a review stays blocked. It does not certify the missing text or remove a hold. Any additional problem precludes this designation.

The [withdrawn judgments](../maintenance/evidence/reviews/withdrawn.jsonl) retain assessments amended by their original reviewers after later checks. These include a copper determinative anchored to an entire object name, mixed additive membership and tablet–envelope mappings without the required dependencies. The review table records the correction on the same bytes. Any replacement receives a separate review. A blocked draft stays blocked when an additional defect is found.

## Reproduction

Run `python3 -m maintenance.review` offline to check the retained historical table and successor links. The release checker also calls `maintenance.review.validate(root)` to verify the record and witness bytes for every archived and new review. The evidence hash pins cover the original recovery inputs. They do not prove the correctness of a reading.

The [intake inventory](../maintenance/evidence/reviews/intake.json.gz) also protects proposals that were never selected. It fixes a minimum set of 13,510 submitted or recovered version hashes, 9,845 decision hashes and eight amended judgments. Later additions are allowed. A decision hash covers the reviewer and the submitted decision together as a two-element JSON array. An amended judgment hashes the complete earlier object. Both use the compact sorted UTF-8 encoding in `maintenance.review.encode`. The historical partition and its calibration metadata have a separate digest, independent of the regenerated release manifest.

The intake also records how many steps lead to each inherited or newly chosen research version and the SHA-256 of the corresponding ordered history. The hash covers the source ID and the steps together as a two-element array in the same compact encoding. Retaining an approved proposal in history cannot replace selecting it. Later corrections may extend the chain. The amendment checker separately requires every listed encoding change on its exact predecessor.

Re-extracting the private archive requires access to the owner's ur-reconstruction repository. The consolidation tree was `accb42db04a09233dc6795afab58ed041ab0b68d`, the transport tree `fe553944016e6738daa2a2d4e09b770cde9f0b63`. Supply the three files named in calibration.json from `checkpoints/girsu-consolidated-20261029/evidence/current`, `transport/v1/admission` and `transport/v1/recovery` respectively, plus the 34 referenced `transport/v1/objects/<archive_sha256>.json` files under `packages/`. Use an unmodified baseline checkout and a separate working tree for the command.

    python3 -m maintenance.review --recover PRIVATE_INPUT_DIRECTORY --baseline BASELINE_CHECKOUT

The command only reads the historical material and writes the two historical evidence files. It neither restarts a queue nor replays a decision.
