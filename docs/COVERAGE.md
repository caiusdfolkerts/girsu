# Tracking sources without a current interpretation

At the start of this revision, 18,409 of the 19,208 registered textual sources had a current canonical pointer. The [gap inventory](../maintenance/evidence/coverage.jsonl) records the other 799 once each. It is a historical list. To see which of those sources now have a current interpretation in your copy of the release, run the following command at the repository root.

```sh
python -m maintenance.coverage
```

The check compares each listed ID with the registered ATF bytes and the selected record, if any. It reports the original groups separately for IDs with and without a current pointer. It also checks that no previously current source has lost its pointer. A pointer and a scientific review decision answer different questions. For the latter, inspect the exact version in the source ledger and its review history.

## Outcome in 1.2.0

The release adds **338 current interpretations**, bringing the current population to **18,747**. All 331 research candidates and seven inscribed surfaces have complete readings and separate version-bound AI assessments. The seven are P226953, P226956, P226980, P235689, P432365, P472746 and P498052. Their explicit object and surface labels support the V1 block representation. P235689 supplies eleven lines and separately limits the photograph to lines 4–7. Three recovered first attempts survive as predecessors. The original queue events remain historical evidence.

The remaining **461** consist of 282 documentary records, one alias, three archival selections and 175 assessed drafts. The [draft inventory](../maintenance/evidence/reviews/drafts.jsonl) gives the author, reason and exact version in `data/history`. Join the version hash to `data/reviews` for the separate check. Six drafts also identify a recovered predecessor. None has a current pointer or a materialized default.

* 172 drafts delimit the unavailable evidence in `document.coverage.gaps`. The review reports identify the affected original lines and unresolved scope. For instance, P115266 retains a difference between the pinned rate and a reported secondary reading. No replacement coefficient or derived population was supplied.
* P132359, P133097 and P133493 have complete assessments of the supplied text. Their original conversion holds require two specific GRAIN33 review files governing chronology and title attachment. The recorded SHA-256 values are `8e109a8d2491cb4084a5609ce27e6055190044859a5393682c33cc13dae8495c` for `GRAIN33_CONTROLLING_REVIEW_OVERLAY_V1.json` and `0e0cb270d86d38671a5ea01e48eba55f0cba7a4eaf279b0f3714ed8f8a921bff` for `GRAIN33_BATCH_REVIEW.json`. Both files remain unavailable. A fresh reading cannot certify the contents of either file.

## Baseline groups

| Scope | Sources | Original evidence |
|---|---:|---|
| `documentary` | 282 | An availability record explains the absence of numbered transliteration. The ATF headers and editorial notes are available. No scientific payload was inferred from them. |
| `archival` | 3 | P110939, P111261 and P111282 have historical local acceptances. Their version hashes and exact payloads survive as archival selections. The ledger records the limits of the historical validation and review evidence. |
| `alias` | 1 | P142584 refers to P500235. The original alias disposition explicitly excludes a duplicate transaction and an identity merge. |
| `blocked` | 161 | The source registry records an active block at the snapshot. The export supplies no event resolving it. An apparently legible witness alone cannot establish that the specific hold was lifted. |
| `missing_evidence` | 21 | A ready or researching source still contains a concrete omission. The listed lines identify the editorial notice. Each case now has a draft that preserves the available material. |
| `research` | 331 | The remaining sources were candidates for source-by-source investigation. This designation alone certifies neither completeness nor acceptance. |

The three historical selections are among the 318 sources originally marked ready. The alias is one of 162 blocked IDs. After setting aside those four and the documentary group, 315 ready and 37 researching sources remained outside the blocked group. Those 352 split into the last two rows. Catalogue entries with no registered ATF fall outside all these counts.

## Evidence and limits

The physical lines in `evidence_lines` are one-based in the byte-bound registered witness. They locate source notes for the alias, 148 of the 161 other blocked sources and all 21 additional gaps. Some notes describe an enclosed tablet, a photograph, withheld signs or a transcription left to complete. These are inspection aids. The marks do not reconstruct the historical reason for an event. The other 13 blocked witnesses have empty locator lists. For instance, P115266 has a visible barley receipt and the saved queue state is still blocked.

A damaged passage may admit a complete assessment of what survives. In contrast, an editorial promise to transcribe a section later leaves an input missing. P211407 contains two such notices. P274432 has both an enclosed tablet and an envelope obverse invisible in the photograph, even though a local version reached the review queue. P388601 reports several numerical signs on the left without transcribing them. The scope judgments follow the [whole-source instructions](../prompts/QUALITY_OUTPUT.md) and [block handling](../prompts/JOB_THROUGHPUT.md). They leave the source text and historical states intact.

The saved 29 October recovery summary and draft index were joined by source ID and exact original SHA-256. The relevant historical Git tree is `fe553944016e6738daa2a2d4e09b770cde9f0b63` of the Girsu transport branch. The two compressed inventories under `transport/v1/recovery/` have the following decoded JSON digests.

| Historical file prefix | SHA-256 of decoded bytes |
|---|---|
| `extraction-20261029-summary-` | `f753ae29a3afc42d1b6ed8232d7bed800291a53c6f7b22aa1ea6c73783b395c0` |
| `extraction-20261029-drafts207-` | `51bff495b24b9fd9cdf1b4dd229b8ad8da940e358cd05b6a084b4f80785a62df` |

For 118 IDs the summary records a local version, with `local_author` and `local_version_sha256` preserved here. Three were accepted locally, 110 awaited review and five were in review. Only the first three have an acceptance in that inventory. A recorded hash alone proves neither recovery of the payload nor an authoritative predecessor for a fresh reading. Of the 115 unaccepted versions, 114 concern research candidates and one concerns P274432. The separate draft inventory covers 207 more IDs, of which 19 have saved artifact references. The `saved_artifact_count` includes scripts and requests as well as drafts. Zero means the historical search reported none in its scanned locations. The check runs offline without the old queue or transport branch.
