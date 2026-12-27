# Translation controls

[translations.tsv](../translations.tsv) contains 654 comparisons on
612 lines in 139 tablets. They cover 579 Girsu mentions and 75 other
text occurrences. There are 474 personal, 117 geographical, 59
institutional and four divine cases. The review includes difficult
dotted personal readings, contrary word classes, disputed designations
and broken lines. It cannot estimate accuracy across the corpus.
Many local translations already derive from the same edition.

The one-based physical line and zero-based, end-exclusive token span
locate the occurrence. A blank owner denotes an additional span. The
two hashes cover the complete numbered line and the immediately
following `#tr.en:` (608 comparisons) or `#tr.de:` (46). Both exclude
line endings and retain trailing spaces. A comparison requires the
complete anchor and the same ordered ORACC word references. In 72
cases without references the absence of an aligned word must also
persist. Changed evidence can cause the comparison to be withheld.

Of 619 search labels, 617 occur verbatim in the translation line.
The other two are readings of Kubātum from Weiershäuser. The 35 empty
labels avoid attaching an incomplete reading, a different person's
name or a common term to a name. The assessment describes the
comparison. It need not match the local status.

| Assessment | Count | Evidence |
|---|---:|---|
| alternate | 516 | A rendering in the other edition |
| different | 59 | The two sources give divergent personal readings |
| class | 37 | The passage corroborates the use of the expression |
| conflict | 19 | The translation gives a contrary use or class |
| partial | 9 | The translation omits or truncates part of the wording |
| candidate | 6 | A qualifier or identification remains uncertain |
| embedded | 5 | The word occurs in a larger expression |
| lexical_limit | 3 | Word analysis alone leaves the designation or sense open |

[published-readings.tsv](../published-readings.tsv) adds 62 article
renderings at the same anchors. See [passage references](../../docs/NAME_PASSAGES.md).
Use `--reference translation` or `--reference article` with `--status all`
to see them, including the disagreements. A translation alone cannot
promote an open name. For example, P109886 has a question on Susa.
P129808 has a local continuation in a comment after a truncated line.

## Other tablets

`--parallel-label` searches for a published rendering of the same PN
writing elsewhere. Both sides must be supported exact readings on
different tablets. Require the same unmarked local and ORACC spellings,
entry, sense, form, base, normalization and morphology. Only an
`alternate` label can supply a comparison. The index has 7,397 such
links reaching 3,346 dotted personal mentions. The [restricted
control set](translation-parallels.txt) of 171 citation codes reaches
1,746 of the same mentions. No label transfers to `normalized`.

## Rechecking

Run from the checkout root with the matching pair of databases.

```sh
python3 -m names.validation.translations --db ../girsu-names.sqlite3 --lexical ../girsu-name-sources.sqlite3 --published
python3 -m names.validation.translations --db ../girsu-names.sqlite3 --lexical ../girsu-name-sources.sqlite3 --table names/basket.tsv
```

Add `--pages PATH` for a separate check of saved CDLI HTML. Save each
distinct P-number from the table at `https://cdli.earth/artifacts/NUMBER`
as `NUMBER.html` without the initial P. Respect the site's access limits.
The check requires exactly one adjacent transliteration and translation
pair after stripping HTML and collapsing whitespace. A later edition
may differ from the pages checked on 26–27 December 2026.

## Attribution

Credit the [Cuneiform Digital Library Initiative](https://cdli.earth)
and its contributors under the [CDLI terms](https://cdli.earth/terms-of-use).
Named translations by Guillermo Chóliz and Enea Sagittario carry
credits in their citations. The translation and transliteration
credits on a page can differ. The tables include brief search labels,
hashes and comparison notes. Complete editions and images stay outside
the distribution. ORACC references point to [ePSD2 Ur III](https://oracc.museum.upenn.edu/epsd2/admin/ur3/).

* [Sergio Alivernini, CDLB 2017:1](https://cdli.earth/articles/cdlb/2017-1)
  and [Marcos Such-Gutiérrez, CDLJ 2015:3](https://cdli.earth/articles/cdlj/2015-3)
  carry [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with stated exceptions.
  Compare the Durham texts in §§2.22–23 against the CDLI labels.
* [Frauke Weiershäuser, GBAO 1 (2008)](https://epub.ub.uni-muenchen.de/34657/1/GBAO_Bd1_weiershaeuser.pdf#page=171),
  p. 163 n. 685, identifies the two tablet references for Kubātum.
  The book carries CC BY-NC-ND 2.0. Only the name and citation are recorded.
* [Robert K. Englund, *Versilberte Arbeit*](https://cdli.earth/files-up/publications/englund2012b.pdf),
  CDOG 4 (2012), no. 7 p. 137 and no. 12 p. 141. In P132748 compare
  Dingir-šaga with CDLI’s Dingir-saga.
* [Lance Allred, *Labor Assignments from the City of Girsu*](https://www.academia.edu/5400224/Labor_Assignments_from_the_City_of_Girsu),
  in P. Michalowski, ed., *On the Third Dynasty of Ur* (2008), pp. 11–19,
  text 4, lines 2, 10, 22–23, 34, 43 and 49. The article's continuous
  numbering differs from CDLI surface numbering. Line 23 has lugal-ka-gi
  where CDLI writes lugal-inim-gi.
* [P453060](https://cdli.earth/artifacts/453060) credits J. Nicholas Reid’s
  chapter [*Working for Royal Households and Temples at Girsu*](https://iho.ie/index.php?iho_function=1&iho_identifier=112365).
  The comparisons use the CDLI text.
