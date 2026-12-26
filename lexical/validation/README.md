# Occurrence review

An independent computational review compared 138 proposed links in 138 distinct sources. All 138 had contextual support, with 0 indeterminate and 0 incorrect. There were 124 exact and 14 segmented links, including 26 links with editorial marks across both classes. Line pairing used parallel order for 75, matching runs for 24, bracketed gaps for 14, edges for 13 and renumbering for 12.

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

## Reproduction

From the Girsu root, with the supplied archives in the adjacent oracc directory, run the following checks.

```sh
PYTHONPATH=. python3 lexical/validation/verify.py --archive ../oracc/epsd2-admin-ur3.zip
PYTHONPATH=. python3 lexical/validation/draw.py --archive ../oracc/epsd2-admin-ur3.zip > passages.csv
```

The first command checks the recorded proposals and prints the digest of the displayed passages. The second redraws the sample from all eligible documents. Judgments are recorded separately and require reading the passages. The original draw used a compressed projection of the two sources. All selected passages and proposals were reproduced directly from the original files.

* Reviewed alignment module SHA-256 `0a9ec120331fc38297f453b701226f887014a1629ba0551113fecf51f265c15c`
* Passage digest from verify.py `815923c689cb0b07a9079524a58db4b35abf0e3480ed701f58c9d6f738e246d0`
* Full UTF-8 passages.csv SHA-256 with LF endings `f5515ac90072ad4c9dab921ca7f86bcb41666bc5d6d1245d220eb5b02868a058`
