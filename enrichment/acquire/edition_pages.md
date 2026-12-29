# Printed passages in RT 18

Vincent Scheil, “Le culte de Gudéa sous la IIe dynastie d’Ur”, *Recueil de travaux relatifs à la philologie et à l’archéologie égyptiennes et assyriennes* 18, livraisons 1–2 (Paris, Émile Bouillon, 1896), pp. 64–74. See the [printed cover](https://archive.org/download/recueildetravaux18masp/recueildetravaux18masp_bw.pdf#page=1), [article opening](https://archive.org/download/recueildetravaux18masp/recueildetravaux18masp_bw.pdf#page=74) and [Harold B. Lee Library scan at the Internet Archive](https://archive.org/details/recueildetravaux18masp), sponsored by Brigham Young University. The cover gives 1896 although the archive metadata gives 1870. Retrieval and visual checks took place on 26 December 2026. SHA-256 for the black-and-white PDF is `87a7adb5cc25afed0ec650eda58105b0406fa800ee93119743edfae93f76f494`. Only references, comparison findings and links are included. Consult the repository’s [terms](https://archive.org/about/terms).

Scheil presents the texts on pp. 65–74 in typeset cuneiform. Item numbers supplied in the modern catalogues are retrospective. The evidence gives the page, position and a short identifying observation for each passage. The printed page plus ten gives the PDF page. Some entries occupy two pages. French translation links cover the particular passage printed alongside the signs. At p. 74 only the second seal of P128378 has a translation on that page.

All 20 in-scope CDLI links to publication 1648784 were checked individually against the printed pages and the corresponding catalogue transliterations. A further association to P110661 follows the published concordance and TCTI 1 no. 791. An edition link confirms a published passage. The physical object, any missing inventory, and the correctness of individual readings remain separate questions. Neither visual resemblance nor similar subject matter creates a new object association.

## Differences between the witnesses

- [Page 66, middle text](https://archive.org/download/recueildetravaux18masp/recueildetravaux18masp_bw.pdf#page=76) corresponds to P128363. [Sallaberger, ZA 82 (1992), p. 138](https://epub.ub.uni-muenchen.de/6413/1/6413.pdf#page=7) and [Sallaberger 1993, II, p. 58, table 28 n. a](https://epub.ub.uni-muenchen.de/27703/1/Sallaberger_Walther_Der_kultische_Kalender_der_Ur_III-Zeit.pdf#page=66) explicitly equate RT 18 p. 66 b with historical ITT II/1 no. 761 and TCTI 1 no. 791. P110661 links to the latter. One quantity differs. CDLI also associates the same passage with P110631, whose transliteration concerns a barley payment. That disputed reference remains a candidate without an attributed edition or translation resource. The three P records stay distinct.
- [Page 70 n. 1](https://archive.org/download/recueildetravaux18masp/recueildetravaux18masp_bw.pdf#page=80) contains P128379’s six-month list. P128372 and P128373 are the two legends on p. 71. The following three seal legends appear on p. 72. CDLI groups two of them under P128375. Their shared position on the page does not determine a physical join.
- The [tablet beginning on p. 72](https://archive.org/download/recueildetravaux18masp/recueildetravaux18masp_bw.pdf#page=82) continues on p. 73. The intervening prose explicitly connects it to the following two-column seal. P128387 and P128377 receive separate locators and a qualified relation.

## Rebuild

Run from the repository root with Python 3.11 or newer. The reviewed table retains the CDLI work, link ID and exact reference for each comparison. A changed anchor requires new review. The optional scan argument checks the file hash.

```sh
python3 -m enrichment.acquire.edition_pages
python3 -m enrichment.acquire.edition_pages --pdf "$CACHE/recueildetravaux18masp_bw.pdf"
python3 -m unittest enrichment.tests.test_edition_pages
```
