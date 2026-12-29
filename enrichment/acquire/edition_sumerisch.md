# Sumerisch, 2023

The open LMU publisher PDFs supplied the three parts of *Sumerisch. Eine Einführung in Sprache, Schrift und Texte*, edited by Laurent Colonna d’Istria and Walther Sallaberger, PeWe-Verlag, Gladbeck, 2023. Checked on 27 December 2026.

- [I, Die sumerische Sprache](https://epub.ub.uni-muenchen.de/105074/), Walther Sallaberger, DOI 10.5282/ubm/epub.105074. The exercise pages, answers and verb index supply the line locators in `details.grammar`. The plus signs in the index indicate further occurrences.
- [II, Sumerische Texte in Keilschrift. Zeichenlisten](https://epub.ub.uni-muenchen.de/105075/), Laurent Colonna d’Istria, translated by Walther Sallaberger, DOI 10.5282/ubm/epub.105075, BDTNS B007485. The title page distinguishes the author and translator. Printed p. 212 identifies L.C.I. as the draughtsman. The copies, photographs and seal drawing retain their own credits.
- [III, Die Texte in Bearbeitung. Glossar](https://epub.ub.uni-muenchen.de/105076/), Walther Sallaberger, DOI 10.5282/ubm/epub.105076, BDTNS B007484. This volume contains transliterations, commentary and German translations. Its place index on p. 324 and archive table on p. 356 supplement the printed P numbers in II.

## Coverage and limitations

Checking the printed CDLI identifiers in the three volumes against the fixed 30,256 records gave six distinct matches. Each also agrees with the BDTNS number, the collection mark or marks, and at least one previous edition in CDLI. This selection covers the four letters T.33–36 and the two court documents T.43–44. Earlier Girsu inscriptions outside the corpus are excluded. Indirect mentions without a numbered text or printed P identifier could remain.

| Text | CDLI | BDTNS | Copy in II | Edition in III | Translation in III |
| --- | --- | --- | --- | --- | --- |
| T.33 | P145702 | 015141 | 259 | 364 | 400 |
| T.34 | P145700 | 015139 | 260 | 364–365 | 400 |
| T.35 | P145596 | 047626 | 261 | 365–366 | 400 |
| T.36 | P129868 | 015130 | 261 | 366 | 400 |
| T.43 | P128443 | 000730 | 269 | 371–372 | 401–402 |
| T.44 | P110613 | 001879 | 270 | 372–373 | 402 |

Measurements follow the printed order and unit. In T.34, the tablet in Geneva and envelope in Istanbul have separate photographic credits and only one reported size. No measurement is assigned individually to the parts. T.43 has no printed size and T.44 reports only 9.3 cm with no axis. The date range for T.43 is Sallaberger’s proposal from the panel of judges.

Two internal discrepancies remain visible. I p. 145 cites T.33 line 9, while III p. 364 gives only seven lines and the same form appears at T.34 line 9. On I p. 146, two entries point to T.36 line 9. The second matches line 6 in III. These observations leave the original references unchanged.

Earlier editions cited in III are marked as indirect citations with `cited_by`, `cited_at` and `citation_url`. Their locators come from the commentary. For T.44, [Undena’s recent titles](https://undena.com/recent.html) and III p. 434 date the Hayes third edition to 2018. [The series listing](https://undena.com/ARTANES.html) gives 2019. The paper ISBN is a candidate identifier for the edition, with both bindings retained and no claim that a particular binding was consulted.

## Reproduction

Run from the checkout root.

```sh
python3 -m enrichment.acquire.edition_sumerisch
python3 -m unittest enrichment.tests.test_edition_sumerisch
```

The optional `--scans DIRECTORY` verifies SHA-256 digests of the three locally held PDFs before rebuilding. The local filenames are `Sallaberger_Sumerisch_Band_1.pdf`, `Colonna_Sumerisch_Band_2.pdf` and `Sallaberger_Sumerisch_Band_3.pdf`. Volumes II and III start at printed pages 179 and 317. The output supplies PDF page links and credits. LMU identifies the publisher copies as CC BY-NC-ND, with third-party image rights retained. The export contains factual observations and links only.
