# Occurrence review

An independent computational review compared 138 proposed links in 138 distinct sources. All 138 had contextual support, with 0 indeterminate and 0 incorrect. There were 124 exact and 14 segmented links, including 27 links with editorial marks across both classes. Line pairing used parallel order for 75, matching runs for 24, bracketed gaps for 14, edges for 13 and renumbering for 12.

The review tests whether both passages point to the same textual occurrence. It cannot establish corpus-wide precision, recall, lexical or economic correctness, the validity of restorations, or the physical layout of the tablets. The selection deliberately emphasizes difficult cases. There was no specialist adjudication, and the proposed spans were visible during review.

## Selection

From current Girsu witnesses paired to ePSD2 admin/ur3, draw.py considers only exact or segmented proposals. It ranks candidates by SHA-256 of a fixed seed, group, source ID, physical line and starting token, retaining the lowest rank per source in each group. It takes the lowest remaining ranks in the following order, excluding all sources selected earlier.

* Three each for siki#-bi, siki-gi, siki mug, sze-bi, udu and GAN2. The first requires that exact witness spelling. The others use the alignment key. For siki mug the selected token is mug directly following siki, or the whole group if joined.
* Twelve each for repeated lines in a shifted or relabelled run, shifted token starts, shifted line ordinals, renumbered lines with different labels, bracketed gaps, edges, segmented spans, envelopes or seals, editorial marks, and unmarked parallel exact matches.

Group membership can overlap before sampling. The actual match and basis columns describe each proposal independently of its selection group. The sample covers textual occurrences, including numerals. It does not sample downstream accounting fields.

## Review

For each selected pair, compare the two written spans, the remainder of the line, and the preceding and following available lines. Check directives and expand context when labels differ or a copy competes. A distinctive shared passage or a repeat distinguished by its neighbors and position supports a match. An unresolved tie would be indeterminate. A competing occurrence clearly required by the passage would make the proposed match incorrect.

For P133140, ORACC r 6 starts the same nine lines as the tablet after the five envelope lines move to the beginning. For P340550, the second copy lacks an envelope label in ORACC, but its restored date at r 12–13 distinguishes it. Both judgments concern textual order only.

In review.csv, line counts physical witness lines from one, including directives. Both ranges are zero-based and half-open. The ORACC line reference identifies the source line, and first and stop count written words within it. In the generated passages, witness labels show the physical line followed by the printed number. ORACC passages display fragments when available, while form records the form used for alignment.

## Inline blank review

The revised line matcher compares an inline ATF blank with three ORACC placeholders. Redrawing the sample retained 137 passages unchanged. The P249065 link at witness line 21 still maps to the same reverse opening, but its basis changed from bracketed to parallel, so it left the bracketed sample. Its replacement, P128454 at line 18, follows the ba-ti line and ends with siki tug2 us2 szar3. The next line has 3(disz)-kam after tug2. ORACC opens a damage mark earlier on the sampled line without closing it, so the marked flag is conservative.

Separately, blank-review.csv records all 22 supplied additions across three other sources. All 22 were supported, with 0 indeterminate and 0 incorrect. P109151 supplied 16 matches including four marked words. P109907 supplied five, with geme2-bara2-si-ga distinguishing two occurrences of geme2-sze-il2-la. The last match follows dumu-ni-me after an earlier line omitted by ORACC. In P110280 both editions place 2(barig) on line 21′ following SIG7-a lu2-{d}ba-ba6. The next three witness lines are absent from this ORACC sequence. Neither the placeholders nor the words inside the ATF blank were among the 22 links. This supplementary set is excluded from the sample counts.

## Reproduction

From the Girsu root, with the supplied archives in the adjacent oracc directory, run the following checks.

```sh
PYTHONPATH=. python3 lexical/validation/verify.py --archive ../oracc/epsd2-admin-ur3.zip
PYTHONPATH=. python3 lexical/validation/draw.py --archive ../oracc/epsd2-admin-ur3.zip > passages.csv
```

The first command checks the 138 sampled proposals and all 22 supplementary links and prints the digest of the displayed passages. The second redraws the sample from all eligible documents. Judgments are recorded separately and require reading the passages. The original draw used a compressed projection of the two sources. The earlier review reproduced the 137 retained passages from the original files. The replacement, the displaced proposal and the 22 supplementary links were checked against their original source records and archive members.

* Reviewed alignment module SHA-256 `97aff09018d47b871e2fb31013b8afdd872fe778ff19730f8d3a141a3b786a19`
* Passage digest from verify.py `1648fbff6e071ed72f70d079331f7dd961fda9e3203c0b79ecffee6935e15f77`
* Full UTF-8 passages.csv SHA-256 with LF endings `c01933f3e938366f9d49e6d5924b846b98334c360f723daa629e40db795017b9`
