# Aula Orientalis editions

The Universitat de Barcelona hosts the three articles. Each citation links to the relevant printed page in the publisher’s PDF. The original pages were inspected on 26 December 2026. Only bibliographic and object metadata, short factual checks and links appear here. The authors and publisher retain their rights in the articles, copies and translations.

| Source | Printed pages | SHA-256 of PDF |
| --- | --- | --- |
| [M. Molina Martos, “Tablillas neosumerias de la Universidad de Santiago de Compostela (La Coruña)”, AuOr 10 (1992)](https://www.ub.edu/ipoa/wp-content/uploads/2021/07/19921AuOrMolina.pdf) | 87–94 | `e390adb346c699c8e9d5b05d672fdbd5ace623db75e3b1c3600daf5479686090` |
| [Pietro Mander, “A Minor Archive of Ur III Lagash for the Provisions of the Governor”, AuOr 16 (1998)](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19982AuOrMander.pdf) | 193–247 | `d8cd14534aeb9f13137723676ede07be4b46d3a3552a11fce98a0c9ad6d96e41` |
| [Lluís Feliu, “Cuneiform Texts from the Campalans Collection”, AuOr 35/1 (2017)](https://www.ub.edu/ipoa/wp-content/uploads/2021/07/20171AuOrFeliu.pdf) | 85–95 | `15f39cea374f18288e00213f3483ba1ee2a68248e933ffbb049a5053930dee0f` |

## Santiago de Compostela

P100882 and P100891 correspond to [Molina nos. 3 and 4](https://www.ub.edu/ipoa/wp-content/uploads/2021/07/19921AuOrMolina.pdf#page=3). Each entry distinguishes the tablet (a) and its envelope (b), including their different measurements. The unit is unstated and no conversion is applied. The article reports the university collection as of 1992. The suggestion that the tablets were acquired after the 1921 sale is not treated as an established transaction.

The [issue contents](https://www.ub.edu/ipoa/aula-orientalis/au-or-1992-101/) and printed pages give pp. 87–94. BDTNS B000750 gives pp. 71–80. CDLI points to the headings on pp. 89 and 90. The BDTNS tablet records point to the hand copies on pp. 93 and 94. Molina cites Amherst 44 and 53 as previous publications of the envelopes. The captions on [Pinches, *The Amherst Tablets* I, plate IV](https://archive.org/details/amhersttabletsbe00pinc/page/n244/mode/1up) assign these to figures 2 and 3, respectively. Molina reverses the figures. Both readings are retained.

## Mander’s editions

The [checked table](aula_orientalis.tsv) covers all 56 principal editions. Each is anchored by the CDLI work, citation ID, exact reference and museum field. Inventory marks in headings are compared numerically within their collection. When the heading cites another edition, an exact existing publication link provides a second check. The addendum [T.12bis, p. 242](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19982AuOrMander.pdf#page=50) explicitly names Erm 4088 and MVN 20 no. 127 (P143060).

- [Page 194](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19982AuOrMander.pdf#page=2) assigns no. 17 to SAT 1 no. 60 and no. 18 to BM 21797. [Pages 204–205](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19982AuOrMander.pdf#page=12) print T.17 for BM 21797 (P145468) and T.18 for SAT 1 no. 60, BM 20840 (P131169). CDLI has p. 204 no. 17 for both. The article index and edition numbers are recorded separately.
- [Page 196 n. 8](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19982AuOrMander.pdf#page=4) specifies centimetres for the British Museum measurements. Forty are complete and five include unknown extents. The printed order, decimal punctuation and qualifications remain in `details.printed_dimensions`. The display field uses decimal points and the multiplication sign. No orientation, thickness or missing amount is inferred.
- `details.heading_date` transcribes the author’s date label. The evidence flags differences within the article at T.18, T.28, T.44 and T.48. Table references locate the author’s rows on annual distribution, rations and scribal hands. An empty table cell makes no claim about an individual tablet. Resource links distinguish the text, English translation and three partial hand copies. At T.24 and T.44 the transcription begins on the page after the heading.
- [Page 195 n. 4](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19982AuOrMander.pdf#page=3) and [p. 213 n. 12](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19982AuOrMander.pdf#page=21) name additional museum numbers. BM 13872, BM 13859 and BM 24570 are individual mentions. Two endpoints of a group are retained only as candidates. No intermediate numbers are assigned.

## Campalans and Haverford

[Feliu, Text 4, pp. 86–87](https://www.ub.edu/ipoa/wp-content/uploads/2021/07/20171AuOrFeliu.pdf#page=2) names P109922, BDTNS 000920 and HLC 44 plate 13. The case bears the seal impression. Feliu records the unsealed tablet and opened case separately, without a measurement unit. The [photographs on p. 92](https://www.ub.edu/ipoa/wp-content/uploads/2021/07/20171AuOrFeliu.pdf#page=8) show six views of the case. [Page 93](https://www.ub.edu/ipoa/wp-content/uploads/2021/07/20171AuOrFeliu.pdf#page=9) shows an enlarged impression, a drawing of the seal and a photograph of the tablet obverse. Feliu attributes the two other attestations of the seal (P104943 and P135896) to BDTNS. The links preserve this attribution.

On pp. 86–87 n. 4, Feliu cites Andrew Dix on 21 HLC numbers absent from the Oriental Institute’s catalogue and accession file. Fourteen match numbered HLC references in the corpus. The historical report is kept separate from museum and ownership fields. CDLI supplies Chicago marks for two of them, HLC 18 (A32058) and 21 (A31693). Dix gives A 32057–32059 as possible matches without assigning any particular HLC number. The evidence makes no inference about the present location of the other tablets.

## Rebuild

From the repository root with Python 3.11 or newer, run the first command for an offline rebuild. The optional scan check requires the three files from the table above in one directory and verifies their hashes.

```sh
python3 -m enrichment.acquire.aula_orientalis
python3 -m enrichment.acquire.aula_orientalis --scans "$CACHE"
python3 -m unittest enrichment.tests.test_aula_orientalis
```
